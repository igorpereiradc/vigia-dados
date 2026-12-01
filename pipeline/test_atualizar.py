import gzip
import json
from pathlib import Path
import tempfile
import unittest

from atualizar import check_payload, merge_osm, stable_id
from importers import Observation


class GeographyFixture:
    def state(self, lat, lon):
        return "SC" if -30 <= lat <= -25 and -54 <= lon <= -48 else None


class RegionalContract(unittest.TestCase):
    def setUp(self):
        self.source = Observation(-28., -49., 80, 0., "fixo", None, "SC",
                                  "osm", "100", .74, "desconhecido", "2026-12-01T00:00:00+00:00")
        self.payload = {"schema": 2, "versao": 170, "uf": "SC", "camada": "odbl",
                        "radars": {stable_id(self.source): vars(self.source)}, "tombstones": []}

    def check(self):
        return check_payload(gzip.compress(json.dumps(self.payload).encode()), "SC", "odbl", 170, GeographyFixture())

    def test_accepts_valid_overlay(self):
        self.assertEqual(list(self.check()["radars"]), ["osm:100"])

    def test_rejects_invalid_coordinate_and_tombstone(self):
        self.payload["radars"]["osm:100"]["lat"] = -10.
        with self.assertRaises(ValueError):
            self.check()
        self.payload["radars"] = {}
        self.payload["tombstones"] = [{"id": "osm:100"}]
        with self.assertRaises(ValueError):
            self.check()

    def test_keeps_opposite_enforcement_directions(self):
        node = vars(self.source).copy()
        same = {**node, "id_origem": "r1:n100", "direcao": 2.}
        opposite = {**node, "id_origem": "r2:n100", "direcao": 180.}
        merged = merge_osm({"osm:100": node, "osm:r1:n100": same, "osm:r2:n100": opposite})
        self.assertEqual(set(merged), {"osm:100", "osm:r2:n100"})


if __name__ == "__main__":
    unittest.main()
