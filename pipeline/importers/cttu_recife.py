"""Equipamentos de fiscalização do Recife. ODbL 1.0, Prefeitura do Recife/CTTU."""

import csv
from datetime import datetime, timezone
from io import StringIO
import json

from normalizar import speed_limit
from . import Observation, download

LABEL = "CTTU Recife"
PORTAL = "https://dados.recife.pe.gov.br"
SLUG = "equipamentos-de-monitoramento-e-fiscalizacao-de-transito"
ATTRIBUTION = dict(nome=LABEL, url=PORTAL + "/dataset/" + SLUG, licenca="ODbL 1.0", oficial=True)


def parse(body, stamp):
    try:
        text = body.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = body.decode("cp1252", errors="replace")
    rows = csv.DictReader(StringIO(text), delimiter=";")
    required = {"tipo_equipamento", "identificacao_equipamento", "latitude", "longitude", "velocidade_fiscalizada"}
    if not required.issubset(rows.fieldnames or []):
        raise ValueError("Colunas inesperadas no CSV de fiscalização.")
    output = []
    for row in rows:
        kind = row["tipo_equipamento"].strip().casefold()
        limit = speed_limit(row["velocidade_fiscalizada"])
        equipment = row["identificacao_equipamento"].strip()
        lat, lon = (float(row[key].strip().replace(",", ".")) for key in ("latitude", "longitude"))
        if not equipment:
            raise ValueError("Equipamento sem identificador.")
        category = "lombada eletrônica" if "lombada" in kind or "redutor" in kind else (
            "avanço de semáforo" if limit is None and any(x in kind for x in ("semaf", "foto", "misto")) else "fixo")
        serial = row.get("numero_serie_fabricante", "").strip()
        identifier = "|".join((equipment, serial, f"{lat:.7f}", f"{lon:.7f}"))
        output.append(Observation(lat, lon, limit if limit is not None and 20 <= limit <= 120 else None, None,
                                  category, row.get("local_instalacao"), None, "cttu-recife", identifier,
                                  0.9, "desconhecido", stamp))
    return list(dict.fromkeys(output))


def fetch():
    payload = json.loads(download(f"{PORTAL}/api/3/action/package_show?id={SLUG}"))
    package = payload["result"]
    if not payload["success"] or package["license_id"] != "odc-odbl":
        raise ValueError("A licença ODbL deixou de ser confirmada no catálogo.")
    resource, = (item for item in package["resources"] if item["format"].lower() == "csv" and
                 "fiscaliza" in item["name"].lower())
    if not resource["url"].startswith((PORTAL + "/", PORTAL + ":443/")):
        raise ValueError("Recurso fora do portal esperado.")
    stamp = datetime.fromisoformat(resource["last_modified"]).replace(tzinfo=timezone.utc).isoformat()
    return parse(download(resource["url"]), stamp)
