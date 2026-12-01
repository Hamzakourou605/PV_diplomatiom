"""Catalogue des motifs : classification + formulation des PV."""
import re

from .text import norm

# famille -> comment la phrase de conséquence est construite
#   damage  : diplôme endommagé / inutilisable
#   print   : anomalie d'impression
#   rectif  : information erronée à corriger
#   remplacement : duplicata
CATEGORIES = [
    # key, label, regex sur motif normalisé, famille, avec_detail
    ("decrets_ar", "Erreur texte décrets (arabe)", r"decret.*arabe|arabe.*decret", "rectif", False),
    ("decrets", "Mise à jour références décrets", r"decret", "rectif", False),
    ("abet", "Insertion logo ABET", r"abet", "rectif", False),
    ("date_jury", "Date du jury erronée", r"date (du|de) jury", "rectif", True),
    ("option", "Option erronée / modifiée", r"(changement|correction|manque) de l option", "rectif", True),
    ("intitule", "Intitulé de filière erroné", r"intitule de filiere", "rectif", False),
    ("duplicata", "Duplicata pour perte", r"duplicata", "remplacement", False),
    ("identite", "Erreur d'état civil / CIN / passeport",
     r"prenom|nom en|date de naissance|lieu de naissance|numero de la cin|numero du passeport|numero de cin", "rectif", True),
    ("signature_err", "Erreur de signature", r"^signature du president", "rectif", True),
    ("directeur_these", "Directeur de thèse", r"directeur de these", "rectif", True),
    ("bourrage", "Bourrage papier", r"bourrage", "damage", False),
    ("parametrage", "Paramétrage imprimante", r"parm?etrage", "print", False),
    ("double", "Double impression", r"double impression", "print", False),
    ("inversee", "Impression inversée", r"impression inversee", "print", False),
    ("degradation", "Dégradation qualité d'impression", r"degradation de la qualite", "print", False),
    ("defaut_impression", "Défaut d'impression", r"defaut d impression", "print", False),
    ("endommage", "Diplôme / papier endommagé", r"endommag|papier diplome|dechir", "damage", False),
]
_COMPILED = [(k, l, re.compile(rx), f, d) for k, l, rx, f, d in CATEGORIES]
BY_KEY = {k: {"key": k, "label": l, "family": f, "detail": d} for k, l, _, f, d in _COMPILED}
BY_KEY["autre"] = {"key": "autre", "label": "Autre motif", "family": "rectif", "detail": True}


def classify(motif):
    n = norm(motif)
    for k, _l, rx, _f, _d in _COMPILED:
        if rx.search(n):
            return BY_KEY[k]
    return BY_KEY["autre"]


def _promo(ctx):
    s = f" de la promotion {ctx['annee']}" if ctx.get("annee") else ""
    if ctx.get("programme"):
        s += f" du programme {ctx['programme']}"
    return s


def _lower_first(s):
    return s[:1].lower() + s[1:] if s else s


def cause(key, ctx):
    """Complément de « Suite à … » (sans la majuscule)."""
    promo = _promo(ctx)
    m = ctx.get("motif", "")
    sur = f"figurant sur les diplômes{promo}"
    scope = f"des diplômes{promo}"
    return {
        "bourrage": f"un incident de bourrage survenu lors de l’impression {scope}",
        "parametrage": f"un défaut de paramétrage de l’imprimante survenu lors de l’impression {scope}",
        "double": f"une double impression survenue lors de l’impression {scope}",
        "inversee": f"une impression inversée survenue lors de l’impression {scope}",
        "degradation": f"une dégradation de la qualité d’impression constatée lors de l’impression {scope}",
        "defaut_impression": f"un défaut d’impression constaté lors de l’impression {scope}",
        "endommage": f"un endommagement du papier constaté lors de la vérification de l’état {scope}",
        "decrets": f"une mise à jour du texte relatif aux références des décrets {sur}",
        "decrets_ar": f"une erreur dans le texte des références des décrets en langue arabe {sur}",
        "abet": f"l’insertion du logo ABET sur les diplômes{promo}",
        "intitule": f"une erreur dans l’intitulé de la filière {sur}",
        "date_jury": f"une erreur de saisie de la date du jury {sur} ({_lower_first(m)})",
        "duplicata": f"une demande de duplicata pour perte de diplôme{promo}",
    }.get(key, f"la constatation du motif suivant, relatif aux diplômes{promo} : « {m} »")


# complément de « Nous avons donc procédé … et à la réimpression »
CORRECTION = {
    "decrets": "à la mise à jour du texte des références des décrets",
    "decrets_ar": "à la correction du texte des références des décrets en arabe",
    "abet": "à l’insertion du logo ABET",
    "intitule": "à la correction de l’intitulé du programme",
    "date_jury": "à la correction de la date du jury",
    "option": "à la correction de l’option",
    "duplicata": "à l’établissement d’un duplicata",
    "identite": "à la correction des informations d’identité",
}
DEFAULT_CORRECTION = "à la rectification des informations concernées"
