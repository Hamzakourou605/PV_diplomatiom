import re
import unicodedata


def norm(s):
    """minuscule, sans accents, ponctuation -> espace."""
    s = unicodedata.normalize("NFKD", str(s or ""))
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
        "août", "septembre", "octobre", "novembre", "décembre"]


def date_fr(d):
    return f"{d.day} {MOIS[d.month - 1]} {d.year}"


def _split(token):
    m = re.match(r"^(.*?)(\d+)$", token)
    return (m.group(1), int(m.group(2)), len(m.group(2))) if m else None


def _natural_key(t):
    p = _split(t)
    return (0, p[0], p[1]) if p else (1, t, 0)


def compress(values, min_run=3):
    """['0012007',...,'0012010'] -> ['de 0012007 à 0012010'] ; regroupe les suites consécutives."""
    seen, vals = set(), []
    for v in values:
        v = str(v).strip()
        if v and v not in seen:
            seen.add(v)
            vals.append(v)
    vals.sort(key=_natural_key)
    runs, cur = [], []
    for v in vals:
        p = _split(v)
        if cur and p:
            q = _split(cur[-1])
            if q and p[0] == q[0] and p[1] == q[1] + 1 and (p[2] == q[2] or p[0] == ""):
                cur.append(v)
                continue
        if cur:
            runs.append(cur)
        cur = [v]
    if cur:
        runs.append(cur)
    out = []
    for r in runs:
        if len(r) >= min_run:
            out.append(f"de {r[0]} à {r[-1]}")
        else:
            out.extend(r)
    return out


def join_fr(items):
    items = list(items)
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " et " + items[-1]


def listing(values):
    return join_fr(compress(values))
