"""ANTT CC BY, camada independente."""

from datetime import datetime, timezone
import json

from normalizar import speed_limit
from . import Observation, download

PORTAL = "https://dados.antt.gov.br"
ATTRIBUTION = dict(nome="ANTT/SUROD", licenca="Creative Commons Atribuição", url=PORTAL + "/dataset/radar")


def fetch(catalog=None, cached=None):
    metadata = json.loads(catalog.read_bytes() if catalog else
                          download(PORTAL + "/api/3/action/package_show?id=radar"))["result"]
    if metadata["license_id"] != "cc-by":
        raise ValueError("Licença ANTT mudou.")
    resource = max((r for r in metadata["resources"] if r["format"].lower() == "json"),
                   key=lambda r: r["last_modified"] or "")
    if not resource["url"].startswith(PORTAL + "/"):
        raise ValueError("Recurso fora do portal esperado.")
    stamp = datetime.fromisoformat(resource["last_modified"]).replace(tzinfo=timezone.utc).isoformat()
    body = cached.read_bytes() if cached else download(resource["url"])
    if cached and len(body) != int(resource["size"]):
        raise ValueError("Cópia ANTT não tem o tamanho declarado pelo recurso oficial.")
    entries = json.loads(body)["radar"]
    rows = []
    for item in entries:
        try:
            lat, lon = (float(str(item[key]).replace(",", ".")) for key in ("latitude", "longitude"))
        except (ValueError, TypeError):
            continue
        if not (-34 <= lat <= 6 and -74 <= lon <= -28):
            continue
        status = {"ativo":"ativo","inativo":"desativado","desativado":"desativado"}.get(
            str(item.get("situacao")).strip().casefold(),"desconhecido")
        road = item.get("rodovia")
        kind = "lombada eletrônica" if "redutor" in str(item.get("tipo_de_radar")).casefold() else "fixo"
        ident = "|".join(str(item.get(k) or "") for k in ("concessionaria","uf","rodovia","km_m","sentido","latitude","longitude"))
        speed = speed_limit(str(item.get("velocidade_leve") or ""))
        rows.append(Observation(lat, lon, speed if speed is not None and 20<=speed<=120 else None, None,
                                kind, road, item.get("uf"), "antt", ident, .95, status, stamp))
    return rows
