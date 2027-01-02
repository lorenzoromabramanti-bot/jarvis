# -*- coding: utf-8 -*-
"""
La fenêtre noire de Bramio, pour quelqu'un qui n'est pas développeur.

Les print() techniques du projet vont dans bramio.log (réécrit à chaque lancement) ; l'écran ne montre que le
démarrage, le lien pour le téléphone et la conversation. La conversation, elle, n'est jamais écrite sur le disque.
Hors d'un vrai terminal (service, essai automatique) ou avec BRAMIO_JOURNAL=1, rien n'est filtré.

    python accueil_console.py   -> les vérifications
"""
import os
import re
import secrets
import sys
import threading

ICI = os.path.dirname(os.path.abspath(__file__))
JOURNAL = os.path.join(ICI, "bramio.log")
_CONVERSATION = ((re.compile(r"^\[HUD\] Commande clavier : (.+)"), "  Toi     "),
                 (re.compile(r"^\[BRAMIO\] \(canal \w+, \d+ caracteres\) (.+?)(?:\.\.\.)?$"), "  Bramio  "))
_ecran = sys.stdout


def trier(ligne):
    """(où, texte) : « ecran » pour la conversation, « journal » pour le reste."""
    for motif, qui in _CONVERSATION:
        m = motif.match(ligne.strip())
        if m:
            return "ecran", qui + m[1]
    return "journal", ligne


class _Filtre:
    def __init__(self, vrai, journal):
        self._vrai, self._journal, self._reste, self._verrou = vrai, journal, "", threading.Lock()

    def write(self, texte):
        with self._verrou:
            *lignes, self._reste = (self._reste + texte).split("\n")
            for ligne in lignes:
                ou, t = trier(ligne)
                print(t, file=self._vrai if ou == "ecran" else self._journal, flush=True)
        return len(texte)

    def flush(self):
        self._vrai.flush()

    def __getattr__(self, nom):
        return getattr(self._vrai, nom)


def installer():
    """À appeler une fois, au tout début de main2.py."""
    global _ecran
    _ecran = sys.stdout
    if os.environ.get("BRAMIO_JOURNAL") == "1" or not sys.stdout.isatty():
        return False
    try:
        journal = open(JOURNAL, "w", encoding="utf-8", errors="replace")
    except OSError:                       # dossier protégé : mieux vaut trop de texte que rien
        return False
    if os.name == "nt":
        import ctypes
        ctypes.windll.kernel32.SetConsoleOutputCP(65001)      # accents et QR code
    sys.stdout, sys.stderr = _Filtre(sys.stdout, journal), journal

    def arret(genre, erreur, trace):
        sys.__excepthook__(genre, erreur, trace)
        journal.flush()
        dire(f"\n  Bramio s'est arrêté à cause d'une erreur : {erreur}\n  Le détail est dans {JOURNAL}\n")
    sys.excepthook = arret
    return True


def dire(texte=""):
    """Une phrase pour tout le monde, toujours à l'écran."""
    try:
        print(texte, file=_ecran, flush=True)
    except (UnicodeEncodeError, ValueError, OSError):
        pass


def cle_telephone():
    """Le secret du lien téléphone : créé une fois, gardé avec les données de Bramio."""
    from config import chemin_donnees
    chemin = chemin_donnees("cle_telephone.txt", creer_dossier=True)
    try:
        cle = chemin.read_text(encoding="utf-8").strip()
    except OSError:
        cle = ""
    if not re.fullmatch(r"[\w-]{12,}", cle):
        cle = secrets.token_urlsafe(12)
        chemin.write_text(cle, encoding="utf-8")
    return cle


def qr(texte):
    """Le QR code en caractères (clair sur fond noir, comme un terminal), ou "" sans OpenCV."""
    try:
        import cv2
        grille = cv2.QRCodeEncoder.create().encode(texte) > 127          # vrai = clair
    except Exception:
        return ""
    h, l = grille.shape
    clair = lambda y, x: not (0 <= y < h and 0 <= x < l) or bool(grille[y, x])
    return "\n".join("    " + "".join(" ▄▀█"[2 * clair(y, x) + clair(y + 1, x)] for x in range(-2, l + 2)) for y in range(-2, h + 2, 2))


def accueil(version):
    dire(f"\n  BRAMIO {version}\n\n  Je démarre, ça prend quelques secondes...")


def pret(page, lien, interface):
    """Le message qui reste à l'écran."""
    if not interface:
        dire("\n  L'interface n'a pas pu s'ouvrir. Il lui faut Node.js : https://nodejs.org (version LTS), puis relance Bramio."
             "\n  En attendant, tu peux lui parler.")
        return
    dire(f"\n  Bramio est prêt.\n\n  Sur ce PC         sa fenêtre s'ouvre toute seule. Sinon : {page}"
         "\n  Dans une appli    appuie sur Ctrl + Alt + J, puis écris ta demande"
         "\n  À la voix         dis « Bramio », puis ta demande")
    if lien:
        code = qr(lien)
        dire("\n  Sur ton téléphone, connecté au même Wi-Fi :" + (f"\n\n{code}\n\n    Vise ce code avec l'appareil photo, ou ouvre :" if code else " ouvre") + f"\n    {lien}"
             "\n    Ensuite : Partager, puis « Sur l'écran d'accueil »."
             "\n    Ce lien permet de commander ce PC : ne l'envoie à personne."
             "\n    Si Windows demande d'autoriser Node.js, accepte pour les réseaux privés."
             + ("\n    Hors de chez toi : lance ACCES_TELEPHONE.bat." if os.name == "nt" else ""))
    dire("\n  Pour arrêter : dis ou écris « quitte Bramio ». Garde cette fenêtre ouverte, tu peux la réduire.\n")


if __name__ == "__main__":
    assert trier("[HUD] Commande clavier : quelle heure ?") == ("ecran", "  Toi     quelle heure ?")
    assert trier("[BRAMIO] (canal ecrit, 15 caracteres) Il est 14 h 05....") == ("ecran", "  Bramio  Il est 14 h 05.")
    assert trier("[MIC] Recherche sur tous les périphériques")[0] == "journal"
    import io
    ecran, journal = io.StringIO(), io.StringIO()
    f = _Filtre(ecran, journal)
    print("[WEB] serveur", "prêt", file=f); print("[HUD] Commande clavier : bonjour", file=f)
    assert ecran.getvalue() == "  Toi     bonjour\n" and "bonjour" not in journal.getvalue() and "[WEB] serveur prêt" in journal.getvalue()
    _ecran = sys.stdout
    accueil("essai"); pret("http://localhost:5173/cartes.html", "http://192.168.1.20:5173/cartes.html?cle=exemple-exemple1", True)
    print("OK")
