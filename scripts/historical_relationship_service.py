"""Scope-aware historical predecessor/successor lookup; never redirects destinations."""
from __future__ import annotations

from datetime import date, datetime
from scripts.place_registry import PLACE_ID_RE, PlaceRegistryError, Principal


class HistoricalRelationshipService:
    def __init__(self, repository):
        self.repository = repository

    @staticmethod
    def _require(principal, scope):
        if scope not in principal.scopes:
            raise PlaceRegistryError("PERMISSION_DENIED", f"Missing required scope: {scope}")

    def history_for_place(self, principal: Principal, place_id: str, as_of_date=None,
                          known_as_of=None, include_non_authoritative=True, limit=100):
        self._require(principal, "places:history:read")
        if not isinstance(place_id, str) or not PLACE_ID_RE.fullmatch(place_id):
            raise PlaceRegistryError("INVALID_PLACE_ID", "A valid permanent Anwani place ID is required.")
        if as_of_date is not None and (not isinstance(as_of_date, date) or isinstance(as_of_date, datetime)):
            raise PlaceRegistryError("INVALID_DATE", "as_of_date must be a calendar date.")
        if known_as_of is not None and not isinstance(known_as_of, datetime):
            raise PlaceRegistryError("INVALID_DATE", "known_as_of must be a timestamp.")
        try:
            events = self.repository.events_for_place(
                place_id, as_of_date, known_as_of, include_non_authoritative, limit
            )
        except ValueError as exc:
            raise PlaceRegistryError("INVALID_LIMIT", str(exc)) from exc

        related = []
        for event in events:
            subjects = event["subject_place_ids"]
            successors = event["successor_place_ids"]
            if place_id in subjects and place_id in successors:
                direction = "same_identity"
                related_ids = [item for item in successors if item != place_id]
            elif place_id in subjects:
                direction = "predecessor"
                related_ids = successors
            else:
                direction = "successor"
                related_ids = subjects
            related.append({
                **event,
                "direction_from_requested_place": direction,
                "related_place_ids": related_ids,
                "is_authoritatively_confirmed": event["status"] == "authoritatively_confirmed",
            })
        return {
            "place_id": place_id,
            "events": related,
            "historical_relations": related,
            "destination_redirected": False,
            "warning": (
                "Historical relationships are evidence records, not proof that a related place "
                "is the current destination. Confirm the current destination separately."
            ),
        }

    def lineage_graph(self, principal: Principal, place_id: str, max_depth=5,
                      max_nodes=100, include_non_authoritative=False,
                      as_of_date=None, known_as_of=None, event_limit=100):
        """Build a bounded evidence-preserving graph; never choose a destination."""
        self._require(principal, "places:history:read")
        if not isinstance(place_id, str) or not PLACE_ID_RE.fullmatch(place_id):
            raise PlaceRegistryError("INVALID_PLACE_ID", "A valid permanent Anwani place ID is required.")
        if not isinstance(max_depth, int) or isinstance(max_depth, bool) or not 0 <= max_depth <= 20:
            raise PlaceRegistryError("INVALID_GRAPH_DEPTH", "max_depth must be between 0 and 20.")
        if not isinstance(max_nodes, int) or isinstance(max_nodes, bool) or not 1 <= max_nodes <= 500:
            raise PlaceRegistryError("INVALID_GRAPH_SIZE", "max_nodes must be between 1 and 500.")
        if as_of_date is not None and (not isinstance(as_of_date, date) or isinstance(as_of_date, datetime)):
            raise PlaceRegistryError("INVALID_DATE", "as_of_date must be a calendar date.")
        if known_as_of is not None and not isinstance(known_as_of, datetime):
            raise PlaceRegistryError("INVALID_DATE", "known_as_of must be a timestamp.")

        nodes = {place_id: {"place_id": place_id, "depth": 0}}
        edges = {}
        queue = [(place_id, 0)]
        visited = set()
        truncated = False

        while queue:
            current, depth = queue.pop(0)
            if current in visited or depth >= max_depth:
                continue
            visited.add(current)
            try:
                events = self.repository.events_for_place(
                    current, as_of_date, known_as_of,
                    include_non_authoritative, event_limit
                )
            except ValueError as exc:
                raise PlaceRegistryError("INVALID_LIMIT", str(exc)) from exc

            for event in events:
                subjects = event["subject_place_ids"]
                successors = event["successor_place_ids"]
                participants = list(dict.fromkeys(subjects + successors))
                if current not in participants:
                    continue
                if event["event_type"] == "renamed":
                    kind = "same_identity"
                elif current in subjects:
                    kind = "successor" if current in successors else "successor_of"
                else:
                    kind = "predecessor"
                edge_key = event["event_id"]
                edges[edge_key] = {
                    "event_id": edge_key,
                    "event_type": event["event_type"],
                    "subject_place_ids": subjects,
                    "successor_place_ids": successors,
                    "status": event["status"],
                    "valid_from": event["valid_from"],
                    "valid_to": event["valid_to"],
                    "recorded_at": event["recorded_at"],
                    "evidence_refs": event["evidence_refs"],
                    "relationship_note": event["relationship_note"],
                }
                for related_id in participants:
                    if related_id not in nodes:
                        if len(nodes) >= max_nodes:
                            truncated = True
                            continue
                        nodes[related_id] = {"place_id": related_id, "depth": depth + 1}
                    if related_id not in visited and depth + 1 < max_depth:
                        if not any(item[0] == related_id for item in queue):
                            queue.append((related_id, depth + 1))

        adjacency = {node_id: set() for node_id in nodes}
        for edge in edges.values():
            participants = [item for item in edge["subject_place_ids"] + edge["successor_place_ids"]
                            if item in nodes]
            for left in participants:
                adjacency[left].update(item for item in participants if item != left)
        cycles = []
        # Detect undirected cycles conservatively; a cycle signals conflicting or
        # complex lineage, never a reason to pick a preferred branch.
        parent = {}
        def find(item):
            parent.setdefault(item, item)
            while parent[item] != item:
                parent[item] = parent[parent[item]]
                item = parent[item]
            return item
        for left in adjacency:
            for right in adjacency[left]:
                if left < right:
                    root_left, root_right = find(left), find(right)
                    if root_left == root_right:
                        cycles.append([left, right])
                    else:
                        parent[root_right] = root_left

        branch_points = []
        for event in edges.values():
            if event["event_type"] == "split" and len(event["successor_place_ids"]) > 1:
                branch_points.append({
                    "event_id": event["event_id"],
                    "predecessors": event["subject_place_ids"],
                    "successors": event["successor_place_ids"],
                })
        return {
            "root_place_id": place_id,
            "nodes": list(nodes.values()),
            "events": list(edges.values()),
            "branch_points": branch_points,
            "cycle_detected": bool(cycles),
            "cycle_edges": cycles,
            "truncated": truncated or bool(queue),
            "destination_redirected": False,
            "automatic_successor_selection": False,
            "warning": "Lineage is an evidence graph, not a current-address or delivery-routing decision.",
        }
