"""Build and verify regional, additive Vigia updates."""
import argparse
from collections import Counter, defaultdict
from dataclasses import asdict, replace
from datetime import datetime, timezone
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import shutil
import subprocess
import tempfile
from urllib.error import URLError
from urllib.request import Request, urlopen

from shapely import STRtree, make_valid
from shapely.geometry import Point, shape

from importers import Observation, USER_AGENT, download
from importers import antt, cttu_recife, osm

HERE = Path(__file__).resolve().parent
BASELINE = json.loads((HERE / "contagens-baseline.json").read_text(encoding="utf-8"))
UFS = dict(zip(
    "11 12 13 14 15 16 17 21 22 23 24 25 26 27 28 29 31 32 33 35 41 42 43 50 51 52 53".split(),
    "RO AC AM RR PA AP TO MA PI CE RN PB PE AL SE BA MG ES RJ SP PR SC RS MS MT GO DF".split(),
))
LAYERS = {"odbl": {"osm": osm.ATTRIBUTION, "cttu-recife": cttu_recife.ATTRIBUTION},
          "antt": {"antt": antt.ATTRIBUTION}}
DOWNLOAD = "https://github.com/igorpereiradc/vigia-dados/releases/download"
GEOGRAPHY = ("https://servicodados.ibge.gov.br/api/v3/malhas/paises/BR?"
             "formato=application/vnd.geo+json&qualidade=intermediaria&intrarregiao=UF")
PBF = "https://download.geofabrik.de/south-america/brazil-latest.osm.pbf"
MAX_COMPRESSED = 5_000_000
MAX_JSON = 16_000_000
MAX_ROWS = 50_000
MIN_APP = 17


def require(condition, message):
    if not condition:
        raise ValueError(message)


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
            + "\n").encode()


class Geography:
    def __init__(self, raw):
        items = json.loads(raw)["features"]
        require({str(item["properties"]["codarea"]) for item in items} == UFS.keys(), "Malha incompleta")
        self.codes = [UFS[str(item["properties"]["codarea"])] for item in items]
        self.index = STRtree([make_valid(shape(item["geometry"])) for item in items])

    def state(self, lat, lon):
        if not -34 <= lat <= 6 or not -74 <= lon <= -28:
            return None
        matches = self.index.query(Point(lon, lat), predicate="covered_by")
        return min((self.codes[index] for index in matches), default=None)


def fetch_geofabrik(url, destination):
    if shutil.which("curl"):
        subprocess.run(["curl", "--fail", "--silent", "--show-error", "--location", "--ipv4",
                        "--retry", "3", "--retry-all-errors", "--connect-timeout", "20",
                        "--max-time", "900", "--user-agent", USER_AGENT, url,
                        "--output", str(destination)], check=True)
    else:
        request = Request(url, headers={"User-Agent": USER_AGENT})
        with urlopen(request, timeout=180) as source, destination.open("wb") as output:
            shutil.copyfileobj(source, output, length=1024 * 1024)


def extract_osm(path, scratch):
    if path is None:
        path = scratch / "brasil.osm.pbf"
        checksum = scratch / "geofabrik.md5"
        fetch_geofabrik(PBF + ".md5", checksum)
        require(checksum.stat().st_size <= 256, "Arquivo MD5 inesperado")
        expected = checksum.read_text(encoding="ascii").split()[0]
        fetch_geofabrik(PBF, path)
        with path.open("rb") as file:
            require(hashlib.file_digest(file, "md5").hexdigest() == expected, "MD5 do PBF não confere")
    if shutil.which("osmium"):
        import osmium
        with osmium.io.Reader(str(path)) as reader:
            stamp = reader.header().get("osmosis_replication_timestamp")
        require(stamp, "PBF sem data de replicação")
        subset = scratch / "fiscalizacao.osm.pbf"
        subprocess.run(["osmium", "tags-filter", str(path), "r/type=enforcement", "n/highway=speed_camera",
                        "n/device=speed_camera",
                        "n/enforcement=maxspeed,traffic_signals,average_speed,maxspeed_section,red_light_camera,maxspeed;traffic_signals,traffic_signals;maxspeed",
                        "-o", str(subset)], check=True)
        return osm.read_pbf(subset, stamp)
    return osm.read_pbf(path)


def stable_id(row):
    if row.fonte == "osm":
        return "osm:" + row.id_origem
    return row.fonte + ":" + hashlib.sha256(row.id_origem.encode()).hexdigest()[:24]


def source_records(read, source, minimum, geography):
    raw = list(read())
    require(len(raw) >= minimum, f"Volume suspeito em {source}: {len(raw)}")
    slots = defaultdict(list)
    for entry in raw:
        require(entry.fonte == source, "Procedência inválida")
        uf = geography.state(entry.lat, entry.lon)
        if uf and (entry.uf is None or entry.uf == uf):
            row = replace(entry, uf=uf)
            slots[stable_id(row)].append(row)
    require(len(slots) >= minimum, f"Volume geográfico suspeito em {source}")
    active, inactive = {}, {}
    for key, records in slots.items():
        upserts = [row for row in records if row.status == "ativo" or
                   row.status == "desconhecido" and source != "antt"]
        if upserts:
            active[key] = asdict(max(upserts, key=lambda row: (row.atualizado_em, row.vel is not None,
                                                               row.direcao is not None, json_bytes(asdict(row)))))
        elif source == "antt" and all(row.status == "desativado" for row in records):
            status = max(records, key=lambda row: row.atualizado_em)
            inactive[key] = {"id": key, "fonte": "antt", "id_origem": status.id_origem,
                             "data": status.atualizado_em, "evidencia": antt.ATTRIBUTION["url"]}
    return active, inactive


def distance(left, right):
    latitude = (left["lat"] + right["lat"]) / 2
    dy = (left["lat"] - right["lat"]) * 111_195
    dx = (left["lon"] - right["lon"]) * 111_195 * math.cos(math.radians(latitude))
    return math.hypot(dx, dy)


def merge_osm(active):
    # Prefer a node's stable ID. Relation devices inherit metadata when the
    # direction is compatible, without collapsing multiple directions.
    rows = dict(active)
    for key, row in sorted(active.items()):
        if not key.startswith("osm:r") or ":n" not in key:
            continue
        node_id = "osm:" + key.split(":n", 1)[1]
        node = rows.get(node_id)
        if node is None or node["uf"] != row["uf"] or distance(node, row) >= 50 or node["tipo"] != row["tipo"]:
            continue
        left, right = node["direcao"], row["direcao"]
        if left is not None and right is not None and abs((left - right + 180) % 360 - 180) > 55:
            continue
        for field in ("rodovia", "vel", "direcao"):
            if node[field] is None:
                node[field] = row[field]
        rows.pop(key)
    return rows


def asset_name(uf, layer):
    return f"delta_{uf}{'_ANTT' if layer == 'antt' else ''}.json.gz"


def package_files(name, raw, max_bytes=MAX_COMPRESSED):
    if len(raw) <= max_bytes:
        return [(name, raw)]
    return [(f"{name}.part{index:03d}", raw[start:start + max_bytes])
            for index, start in enumerate(range(0, len(raw), max_bytes), 1)]


def read_package(folder, name, package, tag):
    size = package["tamanho"]
    require(type(size) is int and 0 < size <= 20_000_000, "Tamanho do pacote inválido")
    parts = package.get("partes")
    if parts is None:
        require(size <= MAX_COMPRESSED, "Pacote acima do limite sem divisão")
        return (folder / name).read_bytes()
    require(type(parts) is list and 2 <= len(parts) <= 4, "Número de partes inválido")
    raw = bytearray()
    for index, part in enumerate(parts, 1):
        filename = f"{name}.part{index:03d}"
        require(part["arquivo"] == filename and part["url"] == f"{DOWNLOAD}/{tag}/{filename}",
                "Origem da parte inválida")
        lim = part["tamanho"]
        require(type(lim) is int and 0 < lim <= MAX_COMPRESSED and len(raw) + lim <= size,
                "Parte acima do limite")
        content = (folder / filename).read_bytes()
        require(len(content) == lim and hashlib.sha256(content).hexdigest() == part["sha256"],
                "SHA-256 ou tamanho da parte divergente")
        raw.extend(content)
    return bytes(raw)


def check_evidence(item):
    require(type(item) is dict and set(item) == {"id", "fonte", "id_origem", "data", "evidencia"},
            "Tombstone inválido")
    require(item["fonte"] == "antt" and item["evidencia"] == antt.ATTRIBUTION["url"]
            and item["id"] == "antt:" + hashlib.sha256(item["id_origem"].encode()).hexdigest()[:24],
            "Tombstone sem vínculo oficial")
    require(datetime.fromisoformat(item["data"]).tzinfo is not None, "Data da evidência inválida")


def check_payload(raw, uf, layer, version, geography):
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as stream:
        data = stream.read(MAX_JSON + 1)
    require(len(data) <= MAX_JSON, "JSON excede o limite")
    payload = json.loads(data)
    require(payload["schema"] == 2 and payload["uf"] == uf and payload["camada"] == layer
            and payload["versao"] == version, "Cabeçalho do pacote divergente")
    require(type(payload["radars"]) is dict and len(payload["radars"]) <= MAX_ROWS
            and type(payload["tombstones"]) is list, "Contagem inválida")
    for key, row in payload["radars"].items():
        record = Observation(**row)
        require(stable_id(record) == key and record.uf == uf and record.fonte in LAYERS[layer]
                and record.status != "desativado" and geography.state(record.lat, record.lon) == uf,
                f"Registro inválido na UF {uf}")
    deleted = set()
    for item in payload["tombstones"]:
        require(layer == "antt", "Remoção em camada sem fonte oficial habilitada")
        check_evidence(item)
        require(item["id"] not in deleted and item["id"] not in payload["radars"], "Tombstone duplicado")
        deleted.add(item["id"])
    require(len(deleted) <= BASELINE["byState"][uf] * .05, "Limite de remoções excedido")
    return payload


def verify(folder, geography, previous=None):
    manifest = json.loads((folder / "manifest.json").read_bytes())
    tag, stamp, version = manifest["tag"], manifest["data"], manifest["versao"]
    when = datetime.fromisoformat(stamp)
    require(type(version) is int and version > 0 and int(when.timestamp()) == version and
            tag == when.strftime("dados-%Y-%m-%d"), "Identificação inválida do release")
    require(manifest["schema"] == 2 and manifest["minApp"] in (MIN_APP, 18)
            and manifest["baseline"] == BASELINE["count"] and set(manifest["ufs"]) == set(UFS.values()),
            "Manifest incompatível")
    result, ids = {}, set()
    for uf, region in manifest["ufs"].items():
        baseline = BASELINE["byState"][uf]
        require(region["baseline"] == baseline and region["minimoEfetivo"] == baseline
                and set(region["pacotes"]) == set(LAYERS), "Baseline ou camadas divergentes")
        result[uf] = {}
        for layer, package in region["pacotes"].items():
            name = asset_name(uf, layer)
            require(package["arquivo"] == name and package["url"] == f"{DOWNLOAD}/{tag}/{name}"
                    and package["fontes"] == sorted(LAYERS[layer]), "Origem do pacote inválida")
            blob = read_package(folder, name, package, tag)
            require(0 < len(blob) <= 20_000_000 and len(blob) == package["tamanho"]
                    and hashlib.sha256(blob).hexdigest() == package["sha256"], "SHA-256 ou tamanho inválido")
            payload = check_payload(blob, uf, layer, version, geography)
            rows = set(payload["radars"])
            require(len(rows) == package["contagem"] and not ids.intersection(rows), "Contagem ou ID divergente")
            ids.update(rows)
            if previous:
                prior = set(previous[uf][layer]["radars"])
                tombstones = {item["id"] for item in payload["tombstones"]}
                require(prior - rows <= tombstones, "Remoção sem evidência")
            result[uf][layer] = payload
    return manifest, result


def generate(args, geography):
    previous_version, previous = 0, None
    if args.previous:
        manifest, previous = verify(args.previous, geography)
        previous_version = manifest["versao"]
    stamp = datetime.fromisoformat(args.date).astimezone(timezone.utc).replace(microsecond=0) if args.date else datetime.now(timezone.utc).replace(microsecond=0)
    version, tag = int(stamp.timestamp()), stamp.strftime("dados-%Y-%m-%d")
    require(version > previous_version, "Versão precisa ser posterior à publicada")
    regions = {uf: {layer: ({}, {}) for layer in LAYERS} for uf in sorted(UFS.values())}
    prior_by_id = {}
    for uf, layers in (previous or {}).items():
        for layer, old in layers.items():
            active, deleted = regions[uf][layer]
            active.update(old["radars"])
            deleted.update((item["id"], item) for item in old["tombstones"])
            prior_by_id.update((key, uf) for key in active.keys() | deleted.keys())
    warnings, updated = {}, Counter()
    if args.antt_data:
        warnings["antt"] = "Recurso oficial em cópia local, conferido com o catálogo na data indicada no arquivo."
    with tempfile.TemporaryDirectory(dir=args.output.parent) as scratch:
        loaders = {"osm": (lambda: extract_osm(args.pbf, Path(scratch)), 1_000),
                   "cttu-recife": (cttu_recife.fetch, 30),
                   "antt": (lambda: antt.fetch(args.antt_catalog, args.antt_data), 500)}
        for source, (load, minimum) in loaders.items():
            print(f"Obtendo {source}", flush=True)
            try:
                active, inactive = source_records(load, source, minimum, geography)
            except (ValueError, KeyError, OSError, URLError, RuntimeError, subprocess.CalledProcessError) as error:
                if previous is None or not any(row["fonte"] == source for layers in previous.values()
                        for payload in layers.values() for row in payload["radars"].values()):
                    raise
                warnings[source] = f"{type(error).__name__}: {error}"[:200]
                continue
            if source == "osm":
                active = merge_osm(active)
            layer = "antt" if source == "antt" else "odbl"
            for key, row in active.items():
                uf = row["uf"]
                if prior_by_id.get(key, uf) != uf:
                    continue
                target, deleted = regions[uf][layer]
                target[key] = row
                deleted.pop(key, None)
                updated[source] += 1
            for key, evidence in inactive.items():
                uf = prior_by_id.get(key)
                if uf is not None:
                    target, deleted = regions[uf][layer]
                    if key in target and len(deleted) < math.floor(BASELINE["byState"][uf] * .05):
                        deleted[key] = evidence
                        target.pop(key)
    manifest = {"schema": 2, "versao": version, "data": stamp.isoformat(), "tag": tag, "minApp": MIN_APP,
                "baseline": BASELINE["count"], "fontes": LAYERS, "ufs": {}, "avisos": warnings}
    differences = Counter()
    args.output.mkdir(parents=True, exist_ok=True)
    for uf, layers in regions.items():
        floor = BASELINE["byState"][uf]
        manifest["ufs"][uf] = {"baseline": floor, "minimoEfetivo": floor, "pacotes": {}}
        for layer, (active, tombstones) in layers.items():
            if len(tombstones) > math.floor(floor * .05):
                raise ValueError(f"Tombstones acima do limite em {uf}")
            name = asset_name(uf, layer)
            prior = previous[uf][layer]["radars"] if previous else {}
            for key in active.keys() | prior.keys():
                action = ("adicionados" if key not in prior else "removidos" if key not in active else
                          "ajustados" if active[key] != prior[key] else None)
                if action:
                    differences[uf, (active.get(key) or prior[key])["fonte"], action] += 1
            compressed = gzip.compress(json_bytes({"schema": 2, "versao": version, "uf": uf,
                "camada": layer, "radars": active, "tombstones": list(tombstones.values())}), mtime=0)
            require(len(compressed) <= 20_000_000, f"Pacote de {uf}/{layer} acima de 20 MB")
            files = package_files(name, compressed)
            for filename, content in files:
                (args.output / filename).write_bytes(content)
            item = {"arquivo": name, "url": f"{DOWNLOAD}/{tag}/{name}",
                    "tamanho": len(compressed), "sha256": hashlib.sha256(compressed).hexdigest(),
                    "contagem": len(active), "fontes": sorted(LAYERS[layer])}
            if len(files) > 1:
                manifest["minApp"] = 18
                item["partes"] = [
                    {"arquivo": filename, "url": f"{DOWNLOAD}/{tag}/{filename}",
                     "tamanho": len(content), "sha256": hashlib.sha256(content).hexdigest()}
                    for filename, content in files
                ]
            manifest["ufs"][uf]["pacotes"][layer] = item
    (args.output / "manifest.json").write_bytes(json_bytes(manifest))
    verify(args.output, geography, previous)
    lines = [f"# Atualização {tag}", "", "Contagens do overlay, com a base 2.4 preservada no app.", "",
             "| UF | Fonte | Alteração | Quantidade |", "|---|---|---|---:|"]
    lines.extend(f"| {uf} | {source} | {action} | {count} |"
                 for (uf, source, action), count in sorted(differences.items()))
    if warnings:
        lines += ["", "Cópia anterior preservada para " + ", ".join(sorted(warnings)) + "."]
    (args.output / "CHANGELOG.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{tag}: 27 UFs, 54 pacotes; registros recentes por fonte: {dict(updated)}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("build", "verify"))
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--previous", type=Path)
    parser.add_argument("--pbf", type=Path)
    parser.add_argument("--malha", type=Path)
    parser.add_argument("--date")
    parser.add_argument("--antt-catalog", type=Path)
    parser.add_argument("--antt-data", type=Path)
    args = parser.parse_args()
    if bool(args.antt_catalog) != bool(args.antt_data):
        parser.error("Informe catálogo oficial e recurso em conjunto.")
    geography = Geography(args.malha.read_bytes() if args.malha else download(GEOGRAPHY, 8_000_000))
    if args.mode == "verify":
        verify(args.output, geography)
        print("Manifesto, 54 pacotes, SHA-256, contagens e coordenadas verificados.")
    else:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        generate(args, geography)


if __name__ == "__main__":
    main()
