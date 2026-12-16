# -*- coding: utf-8 -*-
"""
Voix Fish Audio pour JARVIS.
La clé vient de FISH_API_KEY (.env, saisie par lui dans le panneau Réglages). Sans clé ou en cas de
panne, vers_fichier() rend False et main2 retombe sur Edge TTS : JARVIS ne devient jamais muet.
"""
import json
import os
import urllib.request

URL = "https://api.fish.audio/v1/tts"
VOIX = "e13fa398a7f445a685316a3de6089ce7"   # la voix « JARVIS » de l'appli d'Eric (FISH_VOICE pour changer)
MODELE = "s2.1-pro-free"                     # gratuit, limité ; « s2.1-pro » est payant (402 sans crédit, vu le 07/12). FISH_MODEL pour changer


def cle():
    return os.environ.get("FISH_API_KEY", "").strip()


def vers_fichier(texte, chemin, ouvrir=urllib.request.urlopen):
    """Écrit `texte` en MP3 dans `chemin`. True si c'est fait."""
    if not cle() or not texte.strip():
        return False
    requete = urllib.request.Request(
        URL,
        data=json.dumps({"text": texte, "reference_id": os.environ.get("FISH_VOICE") or VOIX,
                         "format": "mp3", "latency": "balanced"}).encode("utf-8"),
        headers={"Authorization": "Bearer " + cle(), "Content-Type": "application/json",
                 "model": os.environ.get("FISH_MODEL") or MODELE},
    )
    try:
        with ouvrir(requete, timeout=20) as reponse:
            son = reponse.read()
        if len(son) < 500:                    # pas un vrai MP3
            raise ValueError("réponse trop courte")
        with open(chemin, "wb") as f:
            f.write(son)
        return True
    except Exception as e:                    # jamais la clé dans le journal : seulement le type et le code
        print("[FISH] voix indisponible (%s %s), retour à Edge" % (type(e).__name__, getattr(e, "code", "")))
        return False
