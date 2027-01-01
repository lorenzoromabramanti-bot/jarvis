# -*- coding: utf-8 -*-
"""« Allume mon PC » et « combien de téléchargements » : bonnes phrases, bon paquet, jamais un faux « c'est fait ».
    python _test_options_serveur.py"""
import os
import socket

import requests

from tools import reveil_pc as rp, telechargements as tel

envois = []


class FauxSocket:
    def __init__(self, *a): pass
    def __enter__(self): return self
    def __exit__(self, *a): pass
    def setsockopt(self, *a): pass
    def sendto(self, donnees, cible):
        if FauxSocket.panne:
            raise OSError("réseau coupé")
        envois.append((donnees, cible))


FauxSocket.panne = False
rp.socket.socket = FauxSocket

os.environ["JARVIS_PC_MAC"] = "A1-B2-C3-D4-E5-F6"
for phrase in ("allume mon PC", "Jarvis, allume l'ordinateur", "tu peux allumer mon ordi ?", "Réveille le PC s'il te plaît", "démarre mon pc fixe"):
    envois.clear()
    assert "Signal envoyé" in (rp.reveil_pc(phrase) or ""), phrase
    assert ("255.255.255.255", 9) in [c for _, c in envois], phrase
    assert all(d == b"\xff" * 6 + bytes.fromhex("a1b2c3d4e5f6") * 16 for d, _ in envois)
envois.clear()
for phrase in ("éteins le pc", "allume le salon", "depuis combien de temps le pc est allumé", "allume la lumière du pc", "pourquoi mon pc démarre lentement", "allume mon pc et lance steam"):
    assert rp.reveil_pc(phrase) is None, phrase
assert not envois
FauxSocket.panne = True
assert "pas pu" in rp.reveil_pc("allume mon pc")
for mauvaise in ("", "A1-B2", "pas une adresse"):
    os.environ["JARVIS_PC_MAC"] = mauvaise
    assert "JARVIS_PC_MAC" in rp.reveil_pc("allume mon pc"), mauvaise

VERSIONS = [{"tag_name": "v1.7.0", "assets": [{"download_count": 3}]}, {"tag_name": "v1.3.0", "assets": [{"download_count": 13}, {"download_count": 1}]}]
assert tel.resumer(VERSIONS) == "JARVIS a 17 téléchargements, dont 3 pour la version 1.7.0. Encore 33 pour arriver à 50."
assert tel.resumer([]) == "JARVIS a 0 téléchargement. Encore 10 pour arriver à 10."
for phrase in ("combien de fichiers dans le dossier téléchargements", "ouvre mes téléchargements", "combien font 12 fois 8"):
    assert tel.telechargements(phrase) is None, phrase


def panne(*a, **k):
    raise requests.ConnectionError("coupé")


tel.requests.get = panne
assert "pas pu compter" in tel.telechargements("combien de téléchargements ?")
print("OK")
