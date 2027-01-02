# -*- coding: utf-8 -*-
"""« Mon anniversaire est le 3 mai 2012 » : retient la date, pour la carte que cartes.js montre ce jour-là.

La date reste sur cette machine (jarvis_config.json, jamais dans git). « Oublie mon anniversaire » l'efface."""

import datetime
import json
import os
import re

from config import RACINE

from . import outil, sans_accents

FICHIER = os.path.join(str(RACINE), "jarvis_config.json")
MOIS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre")
_MOIS_NUS = [sans_accents(m) for m in MOIS]
_SUJET = re.compile(r"\bmon anniv(?:ersaire)?\b|^(?:(?:bramio|jarvis) )?je suis nee? le\b")
_DATE = re.compile(r"\b(\d{1,2})(?:er)?[ /.-]+(%s|\d{1,2})(?:[ /.-]+(\d{4}))?\b" % "|".join(_MOIS_NUS))


def _lire():
    if not os.path.exists(FICHIER):
        return {}
    with open(FICHIER, encoding="utf-8") as f:
        return json.load(f)


def _ecrire(date):
    donnees = _lire()   # illisible : l'erreur remonte, on n'écrase rien
    donnees.pop("anniversaire", None)
    if date:
        donnees["anniversaire"] = date.isoformat()
    with open(FICHIER + ".tmp", "w", encoding="utf-8") as f:
        json.dump(donnees, f, ensure_ascii=False, indent=2)
    os.replace(FICHIER + ".tmp", FICHIER)


def _dans(date, jour):
    """(jours avant le prochain anniversaire, âge ce jour-là). Un 29 février se fête le 28 les autres années."""
    for an in (jour.year, jour.year + 1):
        try:
            fete = date.replace(year=an)
        except ValueError:
            fete = datetime.date(an, 2, 28)
        if fete >= jour:
            return (fete - jour).days, an - date.year


def _en_lettres(d):
    return f"{'1er' if d.day == 1 else d.day} {MOIS[d.month - 1]} {d.year}"


@outil(nom="anniversaire", priorite=5, description="Retenir et rappeler la date d'anniversaire de l'utilisateur")
def anniversaire(texte, aujourdhui=None):
    t = re.sub(r"[^a-z0-9/.-]+", " ", sans_accents(texte)).strip(" .")
    if not _SUJET.search(t):
        return None
    jour = aujourdhui or datetime.date.today()
    try:
        if re.search(r"\b(?:oublie|efface|supprime)\b", t):
            _ecrire(None)
            return "C'est oublié : je ne connais plus ta date d'anniversaire."
        m = _DATE.search(t)
        if m:
            mois = _MOIS_NUS.index(m[2]) + 1 if m[2] in _MOIS_NUS else int(m[2])
            if not m[3]:
                return "Il me faut aussi l'année, pour compter les bougies. Par exemple : mon anniversaire est le 3 mai 2012."
            try:
                date = datetime.date(int(m[3]), mois, int(m[1]))
            except ValueError:
                return "Cette date n'existe pas. Par exemple : mon anniversaire est le 3 mai 2012."
            if not jour.year - 120 <= date.year or date > jour:
                return "Cette année de naissance ne va pas. Par exemple : mon anniversaire est le 3 mai 2012."
            _ecrire(date)
            return f"C'est noté : le {_en_lettres(date)}. Je te ferai une carte ce jour-là."
        if re.search(r"\b(?:quand|combien|date)\b", t):
            connue = _lire().get("anniversaire")
            if not connue:
                return "Je ne connais pas ta date. Dis-moi par exemple : mon anniversaire est le 3 mai 2012."
            date = datetime.date.fromisoformat(connue)
            reste, age = _dans(date, jour)
            if not reste:
                return f"C'est aujourd'hui ! Joyeux anniversaire, {age} ans !"
            return f"Le {_en_lettres(date)}. Tu auras {age} ans dans {reste} jour{'s' if reste > 1 else ''}."
    except (OSError, ValueError) as e:
        print(f"[ANNIVERSAIRE] {e!r}")
        return "Je n'arrive pas à lire ou écrire mes réglages : rien n'a changé."
    return None
