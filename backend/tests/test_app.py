import io
import json
import zipfile
from pathlib import Path

import pytest

from app import app
from pv.text import compress, listing
from pv.generator import build_texts

SAMPLE = Path(__file__).parent / "sample.xlsx"


@pytest.fixture(scope="module")
def client():
    return app.test_client()


@pytest.fixture(scope="module")
def parsed(client):
    r = client.post("/api/parse", data={"file": (io.BytesIO(SAMPLE.read_bytes()), "x.xlsx")})
    assert r.status_code == 200
    return r.get_json()


def test_compress():
    assert compress(["0012007", "0012008", "0012009", "0012010"]) == ["de 0012007 à 0012010"]
    assert listing(["011360", "011361", "011362", "011363", "011364", "011343"]) == "011343 et de 011360 à 011364"
    assert listing(["0801.459", "0801.459", "0801.410"]) == "0801.410 et 0801.459"


def test_parse(parsed):
    assert len(parsed["rows"]) > 200
    assert not parsed["missing_columns"]


def test_generate_all(client, parsed):
    rows = [r for r in parsed["rows"] if r["observations"].startswith("Sans PV")]
    body = {"rows": rows, "options": {"date": "2026-11-25"}}
    pv = client.post("/api/preview", json=body).get_json()["groups"]
    assert pv and all(g["annulation"]["body"] for g in pv)
    r = client.post("/api/generate", json=body)
    assert r.status_code == 200
    z = zipfile.ZipFile(io.BytesIO(r.data))
    assert len(z.namelist()) == 2 * len(pv)


def test_no_rows(client):
    assert client.post("/api/generate", json={"rows": []}).status_code == 400


def test_programme_uses_only_abbreviation():
    g = {
        "rows": [{
            "ancien_serie": "001",
            "nouveau_serie": "002",
            "ancien_diplome": "100",
            "nouveau_diplome": "101",
            "genre": "M",
            "filiere": "Sciences Mathématiques",
            "code": "SM",
        }],
        "cat": {"key": "duplicata", "family": "remplacement"},
        "code": "SM",
        "filiere": "Sciences Mathématiques",
        "annee": "2026",
        "motif": "Duplicata",
        "date_edition": "",
    }
    texts = build_texts(g, "reimpression", {"date": "2026-11-25"})
    assert "de la filière SM" in texts["heading"][0]
    assert "Sciences Mathématiques" not in " ".join(texts["heading"])
    assert "«" not in str(texts)
    assert "»" not in str(texts)
