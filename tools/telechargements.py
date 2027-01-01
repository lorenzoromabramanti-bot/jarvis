# -*- coding: utf-8 -*-
"""« Combien de téléchargements ? » : le compteur public des versions de JARVIS sur GitHub."""

import os
import re

import requests

from . import outil, sans_accents

_QUESTION = re.compile(r"\bcombien\b.*\btelechargements?\b|\btelechargements? (?:de |du projet )?jarvis\b|\bcombien\b.*\btelecharge(?:nt)? jarvis\b")
_PALIERS = (10, 50, 100, 250, 500, 1000, 5000, 10000)


def resumer(versions):
    total = sum(f["download_count"] for v in versions for f in v.get("assets", []))
    phrase = f"JARVIS a {total} téléchargement{'s' if total > 1 else ''}"
    if versions:
        derniere = sum(f["download_count"] for f in versions[0].get("assets", []))
        phrase += f", dont {derniere} pour la version {versions[0]['tag_name'].lstrip('v')}"
    suivant = next((p for p in _PALIERS if p > total), None)
    return phrase + (f". Encore {suivant - total} pour arriver à {suivant}." if suivant else ".")


@outil(nom="telechargements", priorite=5, mode="bloquant", description="Nombre de téléchargements de JARVIS (GitHub)")
def telechargements(texte):
    t = sans_accents(texte)
    if not _QUESTION.search(t) or re.search(r"\b(?:dossier|fichiers?|chrome|navigateur)\b", t):
        return None
    depot = os.getenv("JARVIS_DEPOT", "").strip() or "lorenzoromabramanti-bot/jarvis"
    try:
        # shortcut: 100 versions au plus, paginer le jour où il y en a davantage
        r = requests.get(f"https://api.github.com/repos/{depot}/releases", params={"per_page": 100}, timeout=10)
        r.raise_for_status()
        return resumer(r.json())
    except requests.RequestException as e:
        print(f"[TELECHARGEMENTS] {e!r}")
        return "GitHub ne répond pas, je n'ai pas pu compter les téléchargements."
