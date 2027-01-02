# -*- coding: utf-8 -*-
"""« Allume mon PC » : réveille une machine du réseau local (Wake-on-LAN). Utile quand Bramio tourne ailleurs que
sur ce PC (SERVEUR.md). Le signal ne reçoit jamais de réponse : on dit qu'il est parti, pas que le PC est allumé."""

import os
import re
import socket

import psutil

from . import outil, sans_accents

_ORDRE = re.compile(r"(?:(?:bramio|jarvis) )?(?:(?:tu peux|peux tu|est ce que tu peux) )?(?:allume|allumer|reveille|reveiller|demarre|demarrer)(?: moi)? "
                    r"(?:le|mon|l) ?(?:pc|ordi|ordinateur)(?: (?:fixe|de bureau|a distance|de la maison|de ma chambre))?(?: (?:s il te plait|stp|bramio|jarvis))?")


def paquet(mac):
    """Le paquet magique, ou None si l'adresse n'a pas 6 octets."""
    brut = re.sub(r"[^0-9a-f]", "", str(mac or "").lower())
    return b"\xff" * 6 + bytes.fromhex(brut) * 16 if len(brut) == 12 else None


def _diffusions():
    """Une adresse par carte réseau : « 255.255.255.255 » seule part parfois dans Docker ou un VPN."""
    locales = {a.broadcast for cartes in psutil.net_if_addrs().values() for a in cartes
               if a.family == socket.AF_INET and a.broadcast}
    return sorted(locales | {"255.255.255.255"})


@outil(nom="reveil_pc", priorite=5, description="Allumer le PC à distance (Wake-on-LAN)")
def reveil_pc(texte):
    t = re.sub(r"[^a-z0-9]+", " ", sans_accents(texte)).strip()
    if not _ORDRE.fullmatch(t):
        return None
    magie = paquet(os.getenv("JARVIS_PC_MAC"))
    if not magie:
        return ("Je ne connais pas encore l'adresse de ton PC. Mets son adresse MAC dans JARVIS_PC_MAC, "
                "dans le fichier .env, puis redémarre-moi.")
    partis = 0
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        for adresse in _diffusions():
            try:
                s.sendto(magie, (adresse, 9))
                partis += 1
            except OSError as e:
                print(f"[REVEIL] {adresse} : {e}")
    if not partis:
        return "Je n'ai pas pu envoyer le signal : le réseau ne répond pas."
    return "Signal envoyé à ton PC. Laisse-lui une minute ; je ne peux pas vérifier qu'il s'est allumé."
