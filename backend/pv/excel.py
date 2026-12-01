import datetime as dt
import io

from openpyxl import load_workbook

from . import gender
from .motifs import classify
from .text import norm

COLS = {
    "ancien_serie": ["ancien n de serie"],
    "nouveau_serie": ["nouveau n de serie"],
    "ancien_diplome": ["ancien n diplome"],
    "nouveau_diplome": ["nouveau n diplome"],
    "nom": ["nom"],
    "prenom": ["prenom"],
    "filiere": ["filiere"],
    "code": ["filiere agresso", "code filiere"],
    "annee": ["annee de diplomation", "annee"],
    "motif": ["motif"],
    "date_edition": ["date d edition diplome errone", "date d edition"],
    "observations": ["observations"],
    "sexe": ["sexe", "genre"],
}


def _s(v):
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v).strip()


def _find_header(wb):
    for ws in wb.worksheets:
        for i, row in enumerate(ws.iter_rows(min_row=1, max_row=15, values_only=True), start=1):
            names = [norm(c) for c in row]
            if "ancien n de serie" in names:
                return ws, i, names
    raise ValueError("Colonne « Ancien N° de Série » introuvable dans le fichier Excel.")


def parse_workbook(data: bytes):
    wb = load_workbook(io.BytesIO(data), data_only=True, read_only=True)
    ws, hrow, names = _find_header(wb)
    idx = {}
    for key, aliases in COLS.items():
        for a in aliases:
            if a in names:
                idx[key] = names.index(a)  # première occurrence
                break
    rows = []
    for rnum, r in enumerate(ws.iter_rows(min_row=hrow + 1, values_only=True), start=hrow + 1):
        def g(k):
            i = idx.get(k)
            return r[i] if i is not None and i < len(r) else None

        serie = _s(g("ancien_serie"))
        if not serie:
            continue
        prenom, filiere = _s(g("prenom")), _s(g("filiere"))
        nouveau = _s(g("nouveau_serie"))
        if "test" in (norm(prenom), norm(filiere)):
            continue
        d = g("date_edition")
        d = d.date() if isinstance(d, dt.datetime) else d if isinstance(d, dt.date) else None
        annee = _s(g("annee"))
        motif = _s(g("motif"))
        sx = gender.from_value(g("sexe")) if "sexe" in idx else None
        src = "excel" if sx else "deviné"
        sx = sx or gender.guess(prenom)
        code = _s(g("code"))
        rows.append({
            "id": rnum,
            "ancien_serie": serie,
            "nouveau_serie": "" if norm(nouveau) == "test" else nouveau,
            "ancien_diplome": _s(g("ancien_diplome")),
            "nouveau_diplome": _s(g("nouveau_diplome")),
            "nom": _s(g("nom")),
            "prenom": prenom,
            "filiere": "" if filiere == "-" else filiere,
            "code": "" if code == "-" else code,
            "annee": annee if annee.isdigit() else "",
            "motif": motif,
            "date_edition": d.isoformat() if d else "",
            "observations": _s(g("observations")),
            "genre": sx or "",
            "genre_source": src if sx else "inconnu",
            "categorie": classify(motif)["key"],
        })
    wb.close()
    return {
        "sheet": ws.title,
        "rows": rows,
        "has_gender_column": "sexe" in idx,
        "missing_columns": [k for k in ("ancien_serie", "nouveau_serie", "ancien_diplome", "filiere", "code",
                                        "annee", "motif") if k not in idx],
    }
