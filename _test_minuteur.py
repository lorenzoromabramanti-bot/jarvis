# -*- coding: utf-8 -*-
"""« annule le minuteur » arrête vraiment le minuteur au lieu de demander une durée (il contient le mot « minuteur »).
La fonction est extraite de main2.py sans l'importer (importer main2 démarre tout JARVIS).
    python _test_minuteur.py"""
import ast
import asyncio
import json
import threading
from pathlib import Path

source = (Path(__file__).resolve().parent / "main2.py").read_text(encoding="utf-8")
noms = {"resoudre_extras_locaux", "_parse_duree_secondes"}
fonctions = [n for n in ast.parse(source).body
             if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name in noms]
espace = {"asyncio": asyncio, "json": json, "threading": threading, "_minuteries": {}, "CONNECTED_CLIENTS": set(),
          "nom_utilisateur": lambda: "Alex"}
exec(compile(ast.Module(body=fonctions, type_ignores=[]), "main2.py", "exec"), espace)
dire = lambda phrase: asyncio.run(espace["resoudre_extras_locaux"](phrase))

for arret in ("annule minuteur", "Annule le minuteur", "arrête le minuteur", "stop minuteur"):
    assert "activé" in dire("mets un minuteur de 7 minutes"), arret
    (minuterie,) = espace["_minuteries"].values()
    assert "arrêté" in dire(arret), arret
    assert not espace["_minuteries"] and minuterie.finished.is_set(), arret
assert dire("annule le minuteur") == "Aucun minuteur actif."
print("OK")
