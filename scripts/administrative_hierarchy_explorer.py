"""Build source-scoped administrative hierarchy views from explicit parent refs.

This is a read-only explorer model. It never joins different source systems,
infers parentage from names, or treats a census EA as a village.
"""
from __future__ import annotations

from copy import deepcopy
from datetime import date

from scripts.administrative_parent_resolver import (
    ALLOWED_PARENT_CLASSES,
    ParentResolutionError,
    resolve_parent_references,
)


class HierarchyExplorerError(ValueError):
    pass


def _date(value, field):
    if value is None:
        return None
    if not isinstance(value, str):
        raise HierarchyExplorerError(f"{field} must be an ISO date or null")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise HierarchyExplorerError(f"{field} must be an ISO date or null") from exc


class AdministrativeHierarchyExplorer:
    def __init__(self, records):
        if not isinstance(records, list):
            raise HierarchyExplorerError("records must be a list")
        self._records = {}
        for index, raw in enumerate(records):
            if not isinstance(raw, dict):
                raise HierarchyExplorerError(f"records[{index}] must be an object")
            source = raw.get("source_ref")
            ref = raw.get("source_record_ref")
            classification = raw.get("record_classification")
            namespace = raw.get("source_namespace")
            name = raw.get("source_name")
            if not all(isinstance(v, str) and v.strip() for v in (source, ref, classification, namespace, name)):
                raise HierarchyExplorerError(f"records[{index}] requires source, record ref, namespace, classification and name")
            key = (source, ref)
            if key in self._records:
                raise HierarchyExplorerError("duplicate source-scoped record key")
            start = _date(raw.get("effective_from"), f"records[{index}].effective_from")
            end = _date(raw.get("effective_to"), f"records[{index}].effective_to")
            if start and end and end < start:
                raise HierarchyExplorerError(f"records[{index}] has reversed effective dates")
            if classification not in ALLOWED_PARENT_CLASSES:
                raise HierarchyExplorerError(f"records[{index}] has unsupported classification")
            self._records[key] = deepcopy(raw)
        try:
            self._parent_checks = resolve_parent_references(list(self._records.values()))
        except ParentResolutionError as exc:
            raise HierarchyExplorerError(str(exc)) from exc

    def explore(self, *, source_ref, namespace, as_of_date=None, root_record_ref=None):
        if not isinstance(source_ref, str) or not source_ref.strip():
            raise HierarchyExplorerError("source_ref is required")
        if not isinstance(namespace, str) or not namespace.strip():
            raise HierarchyExplorerError("namespace is required")
        cutoff = _date(as_of_date, "as_of_date")
        visible = {}
        for key, record in self._records.items():
            if key[0] != source_ref or record["source_namespace"] != namespace:
                continue
            start = _date(record.get("effective_from"), "effective_from")
            end = _date(record.get("effective_to"), "effective_to")
            if cutoff and ((start and start > cutoff) or (end and end < cutoff)):
                continue
            visible[key] = record
        if root_record_ref is not None:
            root_key = (source_ref, root_record_ref)
            if root_key not in visible:
                return self._empty(source_ref, namespace, cutoff, root_record_ref)
        else:
            root_key = None

        parent_map = {}
        unresolved = []
        for check in self._parent_checks:
            child = (check["child"]["source_ref"], check["child"]["source_record_ref"])
            if child not in visible:
                continue
            parent = (source_ref, check["parent_source_record_ref"])
            if check["status"] == "resolved_source_parent":
                parent_record = self._records.get(parent)
                if parent_record is None:
                    status = "unresolved_missing_parent"
                elif parent_record.get("source_namespace") != namespace:
                    status = "unresolved_cross_namespace_parent"
                elif parent not in visible:
                    status = "parent_outside_time_window"
                else:
                    parent_map.setdefault(child, []).append(parent)
                    continue
                unresolved.append({
                    "child": {"source_ref": child[0], "source_record_ref": child[1]},
                    "parent_source_record_ref": check["parent_source_record_ref"],
                    "status": status,
                })
            else:
                unresolved.append({
                    "child": {"source_ref": child[0], "source_record_ref": child[1]},
                    "parent_source_record_ref": check["parent_source_record_ref"],
                    "status": check["status"],
                })

        self._assert_acyclic(visible, parent_map)
        children = {}
        for child, parents in parent_map.items():
            for parent in parents:
                children.setdefault(parent, []).append(child)

        def node(key, trail):
            if key in trail:
                raise HierarchyExplorerError("cycle detected in visible hierarchy")
            record = visible[key]
            parent_keys = parent_map.get(key, [])
            child_keys = sorted(set(children.get(key, [])))
            return {
                "source_ref": key[0],
                "source_record_ref": key[1],
                "source_name": record["source_name"],
                "source_namespace": record["source_namespace"],
                "record_classification": record["record_classification"],
                "source_status": record.get("source_status"),
                "effective_from": record.get("effective_from"),
                "effective_to": record.get("effective_to"),
                "parent_refs": [{"source_ref": p[0], "source_record_ref": p[1]} for p in sorted(parent_keys)],
                "children": [node(child, trail | {key}) for child in child_keys],
                "identity_inferred": False,
                "cross_source_link_inferred": False,
            }

        if root_key is not None:
            roots = [root_key]
            included = set()
            def collect(key):
                if key in included:
                    return
                included.add(key)
                for child in children.get(key, []):
                    collect(child)
            collect(root_key)
        else:
            roots = sorted(key for key in visible if not parent_map.get(key))
            included = set()
            def collect(key):
                if key in included:
                    return
                included.add(key)
                for child in children.get(key, []):
                    collect(child)
            for key in roots:
                collect(key)
        detached = sorted(set(visible) - included)
        return {
            "source_ref": source_ref,
            "namespace": namespace,
            "as_of_date": cutoff.isoformat() if cutoff else None,
            "roots": [node(key, set()) for key in roots],
            "root_count": len(roots),
            "visible_record_count": len(visible),
            "reachable_record_count": len(included),
            "detached_or_cyclic_record_refs": [
                {"source_ref": key[0], "source_record_ref": key[1]} for key in detached
            ],
            "unresolved_parent_references": unresolved,
            "source_systems_merged": False,
            "names_matched": False,
            "identity_inferred": False,
            "national_coverage_claimed": False,
        }

    @staticmethod
    def _assert_acyclic(records, parent_map):
        state = {}
        def visit(key):
            if state.get(key) == 1:
                raise HierarchyExplorerError("cycle detected in explicit parent references")
            if state.get(key) == 2:
                return
            state[key] = 1
            for parent in parent_map.get(key, []):
                if parent in records:
                    visit(parent)
            state[key] = 2
        for key in records:
            visit(key)

    @staticmethod
    def _empty(source_ref, namespace, cutoff, root_ref):
        return {
            "source_ref": source_ref, "namespace": namespace,
            "as_of_date": cutoff.isoformat() if cutoff else None,
            "roots": [], "root_count": 0, "visible_record_count": 0,
            "reachable_record_count": 0, "detached_or_cyclic_record_refs": [],
            "unresolved_parent_references": [], "requested_root_not_found": root_ref,
            "source_systems_merged": False, "names_matched": False,
            "identity_inferred": False, "national_coverage_claimed": False,
        }
