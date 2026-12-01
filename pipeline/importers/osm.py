"""OpenStreetMap via Geofabrik. ODbL 1.0, © colaboradores do OpenStreetMap."""

from math import atan2, cos, degrees, radians, sin

from normalizar import driving_direction, speed_limit
from . import Observation

ATTRIBUTION = dict(nome="OpenStreetMap", licenca="ODbL 1.0", url="https://www.openstreetmap.org/copyright", oficial=False)


def direction(a, b):
    x, y, dx = radians(a[0]), radians(b[0]), radians(b[1] - a[1])
    return degrees(atan2(sin(dx)*cos(y), cos(x)*sin(y)-sin(x)*cos(y)*cos(dx))) % 360


def kind(tags):
    description = (tags.get("camera:type") or "").lower()
    if tags.get("enforcement") in ("average_speed", "maxspeed_section") or any(x in description for x in ("section", "average")):
        return "trecho"
    declared = set(tags.get("enforcement", "").split(";")) if tags.get("enforcement") else set()
    if "maxspeed" not in declared and ({"traffic_signals", "red_light_camera"} & declared or any(x in description for x in ("red_light", "traffic_signals"))):
        return "avanço de semáforo"
    if any(x in description for x in ("speed_bump", "lombada", "hump")):
        return "lombada eletrônica"
    return "fixo"


def observation(lat, lon, ident, stamp, tags, heading=None):
    limit = speed_limit(tags.get("maxspeed") or "")
    return Observation(lat,lon,limit if limit is not None and 20<=limit<=120 else None,heading,kind(tags),
                       tags.get("ref"),None,"osm",str(ident),.74,"desconhecido",stamp)


def inactive(tags):
    return any(tags.get(key) == "speed_camera" for key in ("disused:highway", "abandoned:highway", "removed:highway"))


def read_pbf(path, stamp=None):
    import osmium
    if stamp is None:
        with osmium.io.Reader(str(path)) as reader:
            stamp = reader.header().get("osmosis_replication_timestamp")
    if not stamp:
        raise ValueError("PBF sem data de replicação OSM.")
    targets = {}
    relations = []
    accepted = {"maxspeed", "traffic_signals", "average_speed", "maxspeed_section", "red_light_camera"}
    def enforcement(tags):
        return bool(set((tags.get("enforcement") or "").split(";")) & accepted)
    relations_file = osmium.FileProcessor(str(path), osmium.osm.RELATION)
    relations_file.with_filter(osmium.filter.TagFilter(("type", "enforcement")))
    for obj in relations_file:
        tags = dict(obj.tags)
        if tags.get("type") != "enforcement" or not (enforcement(tags) or tags.get("device") == "speed_camera"):
            continue
        devices = [m.ref for m in obj.members if m.type == "n" and m.role == "device"]
        starts = [m.ref for m in obj.members if m.type == "n" and m.role == "from"]
        ends = [m.ref for m in obj.members if m.type == "n" and m.role == "to"]
        if not devices:
            continue
        relations.append((obj.id, tags, devices, starts, ends))
        targets.update(dict.fromkeys(devices + starts + ends))
    rows = []
    device_ids = {node for _, _, devices, _, _ in relations for node in devices}
    nodes = osmium.FileProcessor(str(path), osmium.osm.NODE)
    if targets:
        tracker = osmium.IdTracker()
        for ident in targets:
            tracker.add_node(ident)
        nodes.with_filter(tracker.id_filter())
        for node in nodes:
            if node.location.valid():
                targets[node.id] = (node.location.lat, node.location.lon, dict(node.tags))
    nodes = osmium.FileProcessor(str(path), osmium.osm.NODE)
    node_tags = [("highway", "speed_camera"), ("device", "speed_camera")]
    node_tags += [("enforcement", value) for value in (*accepted, "maxspeed;traffic_signals", "traffic_signals;maxspeed")]
    nodes.with_filter(osmium.filter.TagFilter(*node_tags))
    for node in nodes:
        if not node.location.valid():
            continue
        tags = dict(node.tags)
        if tags.get("highway") == "speed_camera" or tags.get("device") == "speed_camera" or (
                enforcement(tags) and (tags.get("camera:type") or node.id in device_ids)):
            if not inactive(tags):
                rows.append(observation(node.location.lat,node.location.lon,node.id,stamp,tags,driving_direction(tags.get("direction"))))
    for rid, tags, devices, starts, ends in relations:
        for device in devices:
            point = targets[device]
            if point is None:
                continue
            lat, lon, device_tags = point
            if inactive(device_tags):
                continue
            heading = driving_direction(device_tags.get("direction") or tags.get("direction"))
            if heading is None and len(starts) == 1 and targets[starts[0]] is not None:
                a = targets[starts[0]][:2]
                b = targets[ends[0]][:2] if len(ends) == 1 and targets[ends[0]] is not None else (lat,lon)
                if a != b:
                    heading = direction(a,b)
            rows.append(observation(lat,lon,f"r{rid}:n{device}",stamp,{**device_tags, **tags},heading))
    return rows
