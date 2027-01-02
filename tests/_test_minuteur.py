# -*- coding: utf-8 -*-
"""Arrêter, allonger et raccourcir un minuteur agit vraiment sur la sonnerie.
« annule le minuteur » arrête vraiment le minuteur au lieu de demander une durée (il contient le mot « minuteur »).
La fonction est extraite de main2.py sans l'importer (importer main2 démarre tout Bramio).
    python banc.py minuteur"""
import ast
import asyncio
import json
import threading
import time
from pathlib import Path

source = (Path(__file__).resolve().parents[1] / "main2.py").read_text(encoding="utf-8")
noms = {"resoudre_extras_locaux", "_parse_duree_secondes", "_duree_dite", "_armer_minuterie"}
fonctions = [n for n in ast.parse(source).body
             if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name in noms]
envoyes = []
espace = {"asyncio": asyncio, "json": json, "threading": threading, "time": time, "_minuteries": {}, "CONNECTED_CLIENTS": set(),
          "nom_utilisateur": lambda: "Alex", "send_web_broadcast_sync": lambda m: envoyes.append(m)}
exec(compile(ast.Module(body=fonctions, type_ignores=[]), "main2.py", "exec"), espace)
dire = lambda phrase: asyncio.run(espace["resoudre_extras_locaux"](phrase))

for arret in ("annule minuteur", "Annule le minuteur", "arrête le minuteur", "stop minuteur"):
    assert "lancé" in dire("mets un minuteur de 7 minutes"), arret
    (minuterie,) = espace["_minuteries"].values()
    assert "arrêté" in dire(arret), arret
    assert not espace["_minuteries"] and minuterie.finished.is_set(), arret
assert dire("annule le minuteur") == "Aucun minuteur actif."
assert dire("ajoute 2 minutes au minuteur") == "Aucun minuteur actif."

dire("mets un minuteur de 5 minutes")
(avant,) = espace["_minuteries"].values()
assert dire("ajoute 2 minutes") == "Ajouté : il reste 7 minutes."
(apres,) = espace["_minuteries"].values()
assert avant.finished.is_set() and abs(apres.fin - time.time() - 420) < 2 and apres.interval == 420
assert envoyes == [{"action": "timer_set", "duration": 420}]
assert dire("enlève 1 minute 30 secondes au minuteur").startswith("Retiré : il reste 5 minutes 30")
assert "je ne change rien" in dire("retire 20 minutes au minuteur") and len(espace["_minuteries"]) == 1
assert "lancé" in dire("ajoute un minuteur de 3 minutes") and len(espace["_minuteries"]) == 2
assert "arrêté" in dire("supprime le minuteur") and not espace["_minuteries"]
assert [espace["_duree_dite"](n) for n in (45, 60, 90, 420, 3600, 7260)] == ["45 secondes", "1 minute", "1 minute 30", "7 minutes", "1 heure", "2 heures 1 minute"]
print("OK")
