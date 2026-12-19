"""Evidence-only one-to-many and many-to-one boundary comparison."""
from __future__ import annotations
import hashlib, json, math
from datetime import date, datetime
from scripts.geometry_validation import GeometryValidationError, assess_polygon_topology
from scripts.spatial_comparison_engine import ALLOWED_PROJECTED_CRS, MAX_COORDINATES

MAX_DENSIFIED_COORDINATES = 500_000
MAX_SEGMENT_DEGREES = 0.1

class BoundaryGroupComparisonError(ValueError):
    pass

def _digest(value):
    raw=json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    return hashlib.sha256(raw).hexdigest()

def compare_boundary_groups(previous,current,*,projected_crs,recorded_at,max_features=100,max_coordinates=MAX_COORDINATES):
    """Compare one historical boundary with N current boundaries, or vice versa."""
    if projected_crs not in ALLOWED_PROJECTED_CRS:
        raise BoundaryGroupComparisonError("projected_crs must be an approved Kenya projected CRS")
    for name,value,maximum in (("max_features",max_features,100),("max_coordinates",max_coordinates,MAX_COORDINATES)):
        if not isinstance(value,int) or isinstance(value,bool) or not 1<=value<=maximum:
            raise BoundaryGroupComparisonError(f"{name} must be between 1 and {maximum}")
    if not isinstance(previous,list) or not isinstance(current,list):
        raise BoundaryGroupComparisonError("previous and current must be lists")
    if not ((len(previous)==1 and 2<=len(current)<=max_features) or (len(current)==1 and 2<=len(previous)<=max_features)):
        raise BoundaryGroupComparisonError("comparison must be one-to-many or many-to-one")
    try:
        observed=datetime.fromisoformat(recorded_at.replace("Z","+00:00"))
        if observed.tzinfo is None or observed.utcoffset() is None: raise ValueError
    except (AttributeError,TypeError,ValueError) as exc:
        raise BoundaryGroupComparisonError("recorded_at must be timezone-aware ISO date-time") from exc
    total=0
    seen=set()
    for group_name,group in (("previous",previous),("current",current)):
        for index,item in enumerate(group):
            if not isinstance(item,dict): raise BoundaryGroupComparisonError(f"{group_name}[{index}] must be an object")
            for field in ("place_id","version_ref","source_ref","source_record_ref"):
                if not isinstance(item.get(field),str) or not item[field].strip():
                    raise BoundaryGroupComparisonError(f"{group_name}[{index}].{field} is required")
            if not item["place_id"].startswith("ANW-"):
                raise BoundaryGroupComparisonError(f"{group_name}[{index}].place_id must be an Anwani ID")
            key=(item["source_ref"],item["source_record_ref"])
            if key in seen: raise BoundaryGroupComparisonError("source record references must be unique across both groups")
            seen.add(key)
            try: date.fromisoformat(item.get("valid_from"))
            except (TypeError,ValueError) as exc:
                raise BoundaryGroupComparisonError(f"{group_name}[{index}].valid_from must be an ISO date") from exc
            geometry=item.get("geometry")
            if not isinstance(geometry,dict): raise BoundaryGroupComparisonError(f"{group_name}[{index}].geometry is required")
            try: report=assess_polygon_topology(geometry,max_coordinates=max_coordinates)
            except GeometryValidationError as exc: raise BoundaryGroupComparisonError(f"{group_name}[{index}]: {exc}") from exc
            if not report["valid"]: raise BoundaryGroupComparisonError(f"{group_name}[{index}] has invalid topology")
            total+=report["coordinate_count"]
            if total>max_coordinates: raise BoundaryGroupComparisonError("combined groups exceed coordinate processing limit")
    try:
        import pyproj, shapely
        from pyproj import CRS, Transformer
        from shapely import get_coordinates, segmentize
        from shapely.geometry import shape
        from shapely.ops import transform, unary_union
    except ImportError as exc:
        raise BoundaryGroupComparisonError("install requirements-geo.txt in isolated GIS worker") from exc
    try:
        target=CRS.from_user_input(projected_crs)
        if not target.is_projected or not target.axis_info or any(
            not math.isclose(axis.unit_conversion_factor or 0,1.0,rel_tol=0,abs_tol=1e-12)
            for axis in target.axis_info[:2]):
            raise BoundaryGroupComparisonError("comparison CRS must use projected metre axes")
        transformer=Transformer.from_crs("EPSG:4326",target,always_xy=True)
        densified_coordinate_count = 0
        def project(group):
            nonlocal densified_coordinate_count
            projected = []
            for item in group:
                geographic = shape(item["geometry"])
                # Densify in the source coordinate space before projection.
                # This keeps a long edge and the same edge split across adjacent
                # records geometrically comparable after nonlinear map projection.
                dense = segmentize(geographic, max_segment_length=MAX_SEGMENT_DEGREES)
                densified_coordinate_count += len(get_coordinates(dense))
                if densified_coordinate_count > MAX_DENSIFIED_COORDINATES:
                    raise BoundaryGroupComparisonError("densified groups exceed the coordinate processing limit")
                projected.append(transform(transformer.transform, dense))
            return projected
        old_geometries,new_geometries=project(previous),project(current)
        old_union,new_union=unary_union(old_geometries),unary_union(new_geometries)
        if old_union.is_empty or new_union.is_empty or old_union.area<=0 or new_union.area<=0:
            raise BoundaryGroupComparisonError("both group unions must have positive area")
        intersection=old_union.intersection(new_union)
        union=old_union.union(new_union)
        overlap=sum(float(g.area) for g in new_geometries)-float(new_union.area)
        reverse_overlap=sum(float(g.area) for g in old_geometries)-float(old_union.area)
        values=(old_union.area,new_union.area,intersection.area,union.area,overlap,reverse_overlap)
        if any(not math.isfinite(float(v)) for v in values):
            raise BoundaryGroupComparisonError("geometry engine returned non-finite area")
        old_area,new_area=float(old_union.area),float(new_union.area)
        intersection_area,union_area=float(intersection.area),float(union.area)
        uncovered=float(old_union.difference(new_union).area)
        excess=float(new_union.difference(old_union).area)
        overlap=max(0.0,float(overlap)); reverse_overlap=max(0.0,float(reverse_overlap))
    except BoundaryGroupComparisonError: raise
    except Exception as exc: raise BoundaryGroupComparisonError(f"geometry comparison failed: {type(exc).__name__}") from exc
    kind="possible_split" if len(previous)==1 else "possible_merger"
    def records(group):
        return [{"place_id":x["place_id"],"version_ref":x["version_ref"],"source_ref":x["source_ref"],
                 "source_record_ref":x["source_record_ref"],"valid_from":x["valid_from"],
                 "geometry_sha256":_digest(x["geometry"])} for x in group]
    return {
        "observation_type":"boundary_group_comparison","candidate_change_type":kind,
        "previous_records":records(previous),"current_records":records(current),"recorded_at":observed.isoformat(),
        "comparison_crs":target.to_string(),"previous_union_area_m2":old_area,"current_union_area_m2":new_area,
        "intersection_area_m2":intersection_area,"union_area_m2":union_area,
        "intersection_over_union":intersection_area/union_area,
        "previous_coverage_by_current":intersection_area/old_area,
        "current_coverage_by_previous":intersection_area/new_area,
        "uncovered_previous_area_m2":uncovered,"new_area_outside_previous_m2":excess,
        "overlap_within_current_group_m2":overlap,"overlap_within_previous_group_m2":reverse_overlap,
        "software":{"shapely":str(shapely.__version__),"geos":str(shapely.geos_version_string),
                    "pyproj":str(pyproj.__version__),"proj":str(pyproj.proj_version_str)},
        "status":"spatial_evidence_only","review_required":True,"identity_decision":None,
        "historical_event_created":False,"records_merged":False,"candidate_promoted":False,"legal_effect_inferred":False
    }
