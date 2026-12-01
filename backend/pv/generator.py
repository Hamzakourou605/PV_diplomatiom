import datetime as dt
import io
import re
import zipfile
from collections import Counter, OrderedDict
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

import config
from . import motifs
from .text import date_fr, listing, norm

BASE = Path(__file__).resolve().parent.parent / "assets" / "base.docx"


# ───────────────────────── regroupement ─────────────────────────
def _norm_row(r):
    r = dict(r)
    for k in ("ancien_serie", "nouveau_serie", "ancien_diplome", "nouveau_diplome", "filiere", "code",
              "annee", "motif", "date_edition", "prenom", "nom"):
        r[k] = str(r.get(k) or "").strip()
    r["genre"] = r.get("genre") if r.get("genre") in ("F", "M") else ""
    r["cat"] = motifs.classify(r["motif"])
    return r


def group_rows(rows, by_edition_date=False):
    groups = OrderedDict()
    for raw in rows:
        r = _norm_row(raw)
        cat = r["cat"]
        key = (r["code"] or norm(r["filiere"]), r["annee"], cat["key"],
               norm(r["motif"]) if cat["detail"] else "",
               r["date_edition"] if by_edition_date else "")
        groups.setdefault(key, []).append(r)
    out = []
    for key, rs in groups.items():
        filiere = Counter(r["filiere"] for r in rs if r["filiere"]).most_common(1)
        dates = sorted({r["date_edition"] for r in rs if r["date_edition"]})
        out.append({
            "key": "|".join(key),
            "rows": rs,
            "cat": rs[0]["cat"],
            "code": rs[0]["code"],
            "filiere": filiere[0][0] if filiere else "",
            "annee": rs[0]["annee"],
            "motif": rs[0]["motif"],
            "date_edition": dates[-1] if dates else "",
        })
    return out


# ───────────────────────── textes ─────────────────────────
def _programme(g):
    if g["code"] and g["filiere"]:
        return f"{g['code']} « {g['filiere']} »"
    if g["filiere"]:
        return f"« {g['filiere']} »"
    return g["code"]


def _laureat(rs):
    """(nom accordé, article défini sing., pluriel) selon le genre."""
    if len(rs) == 1:
        gd = rs[0]["genre"]
        return {"F": "lauréate", "M": "lauréat"}.get(gd, "lauréat(e)")
    gds = {r["genre"] for r in rs}
    return "lauréates" if gds == {"F"} else "lauréat(e)s" if gds == {""} else "lauréats"


def _article_laureat(rs, prep="de"):
    """'du lauréat' / 'de la lauréate' / 'des lauréats'"""
    if len(rs) == 1:
        gd = rs[0]["genre"]
        if gd == "F":
            return f"{prep} la lauréate" if prep == "de" else "la lauréate"
        if gd == "M":
            return "du lauréat" if prep == "de" else "le lauréat"
        return "du/de la lauréat(e)" if prep == "de" else "le/la lauréat(e)"
    n = _laureat(rs)
    return f"des {n}" if prep == "de" else f"les {n}"


def _paragraphe_annulation(g, ctx, s, plural):
    fam = g["cat"]["family"]
    ca = motifs.cause(g["cat"]["key"], ctx)
    d = "les diplômes portant les numéros" if plural else "le diplôme portant le numéro"
    S = f"{d} de série {s}"
    if fam == "damage":
        eff = (f"{S} ont été endommagés et sont devenus inutilisables. Par conséquent, ils sont désormais "
               f"considérés comme invalides, et a été décidé d'annuler ces diplômes.") if plural else (
               f"{S} a été endommagé et est devenu inutilisable. Par conséquent, il est désormais "
               f"considéré comme invalide, et a été décidé d'annuler ce diplôme.")
    elif fam == "print":
        eff = (f"{S} présentent une anomalie d’impression et sont devenus inutilisables. Par conséquent, ils sont "
               f"désormais considérés comme invalides, et a été décidé d'annuler ces diplômes.") if plural else (
               f"{S} présente une anomalie d’impression et est devenu inutilisable. Par conséquent, il est "
               f"désormais considéré comme invalide, et a été décidé d'annuler ce diplôme.")
    elif fam == "remplacement":
        eff = (f"{S} ont dû être remplacés. Par conséquent, les diplômes initiaux ont été déclarés invalides "
               f"et leur annulation a été décidée.") if plural else (
               f"{S} a dû être remplacé. Par conséquent, le diplôme initial a été déclaré invalide "
               f"et son annulation a été décidée.")
    else:
        eff = (f"{S} ont nécessité une rectification afin de garantir l’exactitude et la conformité des "
               f"informations qui y figurent. Par conséquent, les diplômes initiaux ont été déclarés invalides "
               f"et leur annulation a été décidée.") if plural else (
               f"{S} a nécessité une rectification afin de garantir l’exactitude et la conformité des "
               f"informations qui y figurent. Par conséquent, le diplôme initial a été déclaré invalide "
               f"et son annulation a été décidée.")
    return f"Suite à {ca}, {eff}"


def build_texts(g, kind, opts):
    """kind: 'annulation' | 'reimpression' → dict(title, heading[], body[], date)"""
    rs = g["rows"]
    n = len(rs)
    plural = n > 1
    ctx = {"annee": g["annee"], "programme": _programme(g), "motif": g["motif"]}
    anciens = listing(r["ancien_serie"] for r in rs)

    if opts.get("date_mode") == "edition" and g["date_edition"]:
        d = dt.date.fromisoformat(g["date_edition"])
    else:
        d = dt.date.fromisoformat(opts.get("date") or dt.date.today().isoformat())
    date_txt = f"Fait à {config.LIEU}, le {date_fr(d)}"
    warnings = []

    if kind == "annulation":
        title = "PV d’annulation des diplômes" if plural else "PV d’annulation de diplôme"
        heading = [f"Portant {'les numéros' if plural else 'le numéro'} de série : {anciens}"]
        body = [_paragraphe_annulation(g, ctx, anciens, plural)]
        return {"title": title, "heading": heading, "body": body, "date": date_txt, "warnings": warnings}

    # ── réimpression ──
    title = "PV de réimpression des diplômes" if plural else "PV de réimpression de diplôme"
    nom = _laureat(rs)
    prog = f" de la filière {g['filiere']}" if g["filiere"] else ""
    if g["code"]:
        prog += f" ({g['code']})"
    annee = f" de l'année {g['annee']}" if g["annee"] else ""
    art = "les" if plural else {"lauréate": "la", "lauréat": "le"}.get(nom, "le/la")
    heading = [f"Concernant {art} {nom}{prog}{annee}"]
    anc_dip = listing(r["ancien_diplome"] for r in rs if r["ancien_diplome"])
    if anc_dip:
        heading.append(f"{'Numéros' if plural else 'Numéro'} de diplôme : {anc_dip}")
    heading.append(f"Portant {'les numéros' if plural else 'le numéro'} de série : {anciens}")

    nouveaux = [r["nouveau_serie"] for r in rs if r["nouveau_serie"]]
    if len(nouveaux) < n:
        warnings.append(f"{n - len(nouveaux)} diplôme(s) sans « Nouveau N° de série » dans l'Excel.")
    nouveaux_txt = listing(nouveaux) if nouveaux else "à renseigner"

    cause_txt = motifs.cause(g["cat"]["key"], ctx)
    p1 = (f"Suite à {cause_txt}, {'les diplômes concernés ont été déclarés invalides et leur annulation a été décidée'
                                 if plural else 'le diplôme concerné a été déclaré invalide et son annulation a été décidée'}.")
    corr = motifs.CORRECTION.get(g["cat"]["key"])
    if g["cat"]["family"] in ("damage", "print"):
        action = "à la réimpression"
    else:
        action = f"{corr or motifs.DEFAULT_CORRECTION} et à la réimpression"
    cible = (f"des diplômes {_article_laureat(rs)} portant les numéros de série suivants"
             if plural else f"du diplôme {_article_laureat(rs)} portant le numéro de série suivant")
    p2 = f"Nous avons donc procédé {action} {cible} : {nouveaux_txt}."

    changed = [r for r in rs if r["nouveau_diplome"] and r["nouveau_diplome"] != r["ancien_diplome"]]
    if changed:
        nd = listing(r["nouveau_diplome"] or r["ancien_diplome"] for r in rs)
        p2 += (f" Les nouveaux numéros de diplôme sont : {nd}." if plural
               else f" Le nouveau numéro de diplôme est : {nd}.")
    else:
        p2 += " Les numéros de diplôme demeurent inchangés." if plural else " Le numéro de diplôme demeure inchangé."
    return {"title": title, "heading": heading, "body": [p1, p2], "date": date_txt, "warnings": warnings}


# ───────────────────────── rendu docx ─────────────────────────
def _run(p, text, size, bold=False):
    r = p.add_run(text)
    r.font.size = Pt(size)
    r.bold = bold
    rPr = r._r.get_or_add_rPr()
    f = OxmlElement("w:rFonts")
    for a in ("asciiTheme", "hAnsiTheme", "cstheme"):
        f.set(qn(f"w:{a}"), "majorBidi")
    rPr.insert(0, f)
    lang = OxmlElement("w:lang")
    lang.set(qn("w:val"), "fr-FR")
    rPr.append(lang)
    return r


def _par(doc, text="", size=14, bold=False, align=None, after=6, line=1.0, container=None):
    p = (container or doc).add_paragraph()
    pf = p.paragraph_format
    pf.space_after, pf.space_before, pf.line_spacing = Pt(after), Pt(0), line
    if align is not None:
        p.alignment = align
    if text:
        _run(p, text, size, bold)
    return p


def render_docx(t):
    doc = Document(str(BASE))
    body = doc.element.body
    first = True
    for child in list(body):  # on garde seulement le 1er paragraphe (logo / en-tête)
        if child.tag == qn("w:sectPr"):
            continue
        if first and child.tag == qn("w:p"):
            first = False
            continue
        body.remove(child)

    C, J, R = WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.JUSTIFY, WD_ALIGN_PARAGRAPH.RIGHT
    _par(doc, size=22)
    _par(doc, size=22)
    _par(doc, t["title"], 16, True, C)
    for h in t["heading"]:
        _par(doc, h, 16, True, C)
    _par(doc)
    long = sum(len(x) for x in t["body"]) > 900
    for para in t["body"]:
        _par(doc, para, 14, False, J, after=12, line=1.5 if long else 2.0)
    _par(doc)
    _par(doc, t["date"], 14, False, R, after=12, line=1.5)

    tbl = doc.add_table(rows=2, cols=2)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    for ci, (nom, titre) in enumerate(config.SIGNATAIRES):
        for ri, txt in enumerate((nom, titre)):
            cell = tbl.cell(ri, ci)
            cell.width = Cm(8)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if ci == 0 else R
            p.paragraph_format.keep_with_next = ri == 0
            _run(p, txt, 14)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


# ───────────────────────── API haut niveau ─────────────────────────
def _safe(s):
    return re.sub(r"[^A-Za-z0-9._-]+", "_", norm(s)).strip("_")[:40]


def _filename(g, kind, idx):
    serials = [r["ancien_serie"] for r in g["rows"]]
    rng = serials[0] if len(serials) == 1 else f"{min(serials)}-{max(serials)}"
    parts = [f"PV_{'annulation' if kind == 'annulation' else 'reimpression'}",
             _safe(g["code"] or g["filiere"]) or "sans_filiere", g["annee"] or "", g["cat"]["key"], rng]
    return f"{idx:02d}_" + "_".join(p for p in parts if p) + ".docx"


def preview(rows, opts):
    out = []
    for g in group_rows(rows, opts.get("by_edition_date", False)):
        item = {
            "key": g["key"], "code": g["code"], "filiere": g["filiere"], "annee": g["annee"],
            "categorie": g["cat"]["label"], "motif": g["motif"], "count": len(g["rows"]),
            "serials": [r["ancien_serie"] for r in g["rows"]],
        }
        for kind in ("annulation", "reimpression"):
            item[kind] = build_texts(g, kind, opts)
        out.append(item)
    return out


def generate_zip(rows, opts):
    kinds = [k for k in ("annulation", "reimpression") if k in opts.get("types", ["annulation", "reimpression"])]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for i, g in enumerate(group_rows(rows, opts.get("by_edition_date", False)), start=1):
            for kind in kinds:
                z.writestr(f"{kind}/{_filename(g, kind, i)}", render_docx(build_texts(g, kind, opts)))
    buf.seek(0)
    return buf
