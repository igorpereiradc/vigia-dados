from dataclasses import dataclass
from datetime import datetime
from math import isfinite
from time import sleep
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

USER_AGENT = "Vigia-build/2.5"
TYPES = {"fixo", "lombada eletrônica", "avanço de semáforo", "trecho", "móvel"}


@dataclass(frozen=True)
class Observation:
    lat: float
    lon: float
    vel: int | None
    direcao: float | None
    tipo: str
    rodovia: str | None
    uf: str | None
    fonte: str
    id_origem: str
    confianca: float
    status: str
    atualizado_em: str

    def __post_init__(self):
        if not (isfinite(self.lat) and isfinite(self.lon) and -90 <= self.lat <= 90 and -180 <= self.lon <= 180
                and 0 <= self.confianca <= 1 and self.tipo in TYPES and self.fonte and self.id_origem
                and self.status in {"ativo", "desativado", "desconhecido"}
                and (self.vel is None or type(self.vel) is int and 20 <= self.vel <= 120)
                and (self.direcao is None or 0 <= self.direcao < 360)):
            raise ValueError(f"Observação inválida de {self.fonte}: {self.id_origem}")
        if datetime.fromisoformat(self.atualizado_em.replace("Z", "+00:00")).tzinfo is None:
            raise ValueError("Data de origem precisa de fuso horário.")


def download(url, limit=12_000_000):
    if not url.startswith("https://"):
        raise ValueError("Use HTTPS.")
    for attempt in range(3):
        try:
            with urlopen(Request(url, headers={"User-Agent": USER_AGENT}), timeout=40) as response:
                if not response.geturl().startswith("https://"):
                    raise ValueError("Redirecionamento sem HTTPS.")
                body = response.read(limit + 1)
            if not 0 < len(body) <= limit:
                raise ValueError("Resposta ausente ou maior que o limite.")
            return body
        except (URLError, TimeoutError) as error:
            if attempt == 2 or isinstance(error, HTTPError) and error.code not in {429, 500, 502, 503, 504}:
                raise
            value = error.headers.get("Retry-After", "") if isinstance(error, HTTPError) else ""
            sleep(max((2 ** attempt) * 3, int(value) if value.isdecimal() else 0))
