# -*- coding: utf-8 -*-
"""La date d'anniversaire : bien comprise, gardée sans abîmer les autres réglages, oubliée sur demande.
    python _test_anniversaire.py"""
import datetime
import json
import os
import tempfile

from tools import anniversaire as a

a.FICHIER = os.path.join(tempfile.mkdtemp(), "jarvis_config.json")
lire = lambda: json.load(open(a.FICHIER, encoding="utf-8"))
with open(a.FICHIER, "w", encoding="utf-8") as f:
    json.dump({"user_name": "Alex"}, f)
jour = datetime.date(2027, 1, 1)
dire = lambda phrase, j=jour: a.anniversaire(phrase, j)

for phrase in ("mon anniversaire est le 3 mai 2012", "Jarvis, mon anniv c'est le 03/05/2012", "Je suis né le 3 mai 2012."):
    assert dire(phrase) == "C'est noté : le 3 mai 2012. Je te ferai une carte ce jour-là.", phrase
    assert lire() == {"user_name": "Alex", "anniversaire": "2012-05-03"}, phrase
assert dire("c'est quand mon anniversaire ?") == "Le 3 mai 2012. Tu auras 15 ans dans 122 jours."
assert "aujourd'hui" in dire("c'est quand mon anniversaire ?", datetime.date(2027, 5, 3))
assert a._dans(datetime.date(2012, 2, 29), datetime.date(2027, 2, 28)) == (0, 15)
for phrase in ("mon anniversaire est le 3 mai", "mon anniversaire est le 31/02/2012", "mon anniversaire est le 3 mai 2040"):
    assert "3 mai 2012" in dire(phrase) and lire()["anniversaire"] == "2012-05-03", phrase
for phrase in ("l'anniversaire de maman est le 3 mai 1980", "montre ma carte d'anniversaire", "idées pour mon anniversaire",
               "Newton est né le 4 janvier 1643"):
    assert dire(phrase) is None, phrase
assert "oublié" in dire("oublie mon anniversaire") and lire() == {"user_name": "Alex"}
assert "ne connais pas" in dire("c'est quand mon anniversaire")
with open(a.FICHIER, "w") as f:
    f.write("{abîmé")
assert "rien n'a changé" in dire("mon anniversaire est le 3 mai 2012") and open(a.FICHIER).read() == "{abîmé"
print("OK")
