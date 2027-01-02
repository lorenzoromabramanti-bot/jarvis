"""Commandes qui pilotent le HUD lui-même : thème (clair / sombre / automatique) et ouverture des réglages.

Fonction pure, appelée par resoudre_commandes_locales (main2.py) avant le filet « ouvre X inconnu » :
sans elle, le modèle répondait des explications inventées (« c'est l'application qui doit l'appliquer »)."""
import re
import unicodedata

PHRASES_THEME = {
    "sombre": "Mode sombre.",
    "clair": "Mode clair.",
    "auto": "Thème automatique : clair le jour, sombre la nuit.",
}
_VERBES = r"mets?|mettre|remets?|passe|passer|active|activer|desactive|desactiver|bascule|basculer|change|changer|enleve|enlever|retire|retirer|arrete|arreter|quitte|quitter"
_NEGATIF = r"\b(?:desactive|desactiver|enleve|enlever|retire|retirer|arrete|arreter|quitte|quitter)\b"
_AUTRE_CIBLE = r"\b(?:youtube|windows|chrome|opera|edge|discord|spotify|telephone|iphone|ecran|pc|ordinateur|site|clim|lumiere|lampe)\b"
_QUESTION = r"\b(?:c est quoi|qu est|pourquoi|comment|est ce que)\b"
_PANNEAUX = {   # nom attendu par src/orbe/orbe.js -> ce qu'on peut dire après « montre »
    "musique": r"(?:la )?musique|ce qui joue",
    "appareils": r"(?:les |mes )?appareils(?: allumes| de la maison)?",
    "pc": r"(?:le |mon )?pc|l ordinateur|mon ordinateur",
    "courses": r"(?:la |ma )?liste (?:de|des) courses|(?:les |mes )courses",
}


def _normaliser(texte):
    t = "".join(c for c in unicodedata.normalize("NFD", str(texte or "").lower()) if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9?]+", " ", t).strip()


def analyser(texte):
    """('theme', 'sombre'|'clair'|'auto'), ('reglages', None), ('panneau', nom), ou None si la phrase ne parle pas du HUD."""
    t = _normaliser(texte)
    mots = t.split()
    # « Ouvre les réglages », sans rien après : ceux de Bramio (07/12). « … Windows », « … du son » restent à Windows.
    # Avant la garde des questions : la voix donne souvent « tu peux ouvrir les réglages ? ».
    poli = re.sub(r"\b(?:bramio|jarvis|s il te plait|stp|est ce que|tu peux|peux tu|moi|maintenant)\b|\?", " ", t)
    if re.fullmatch(r"\s*(?:me\s+)?(?:ouvre|ouvrir|affiche|afficher|montre|montrer)\s+(?:(?:les|le|des)\s+)?(?:reglages?|parametres?)\s*", poli):
        return "reglages", None
    # Panneaux de l'orbe (08/12). « montre / affiche » seulement : « ouvre la musique » lance une application,
    # et la phrase doit s'arrêter là (« montre-moi des photos de mon PC » n'est pas un panneau).
    for panneau, cible in _PANNEAUX.items():
        if re.fullmatch(rf"\s*(?:me\s+)?(?:affiche|afficher|montre|montrer)\s+(?:{cible})\s*", poli):
            return "panneau", panneau
    if "?" in t or re.search(_QUESTION, t) or re.search(_AUTRE_CIBLE, t):
        return None
    # Thème : « mode/thème sombre|clair », « thème auto(matique) » (pas « mode auto » : c'est celui de la clim).
    m = re.search(r"\b(?:mode|theme)\s+(sombre|clair)\b", t) or re.search(r"\btheme\s+(auto|automatique)\b", t)
    if m and (re.search(rf"\b(?:{_VERBES})\b", t) or len(mots) <= 4):
        theme = "auto" if m.group(1).startswith("auto") else m.group(1)
        if theme != "auto" and re.search(_NEGATIF, t):
            theme = "clair" if theme == "sombre" else "sombre"
        return "theme", theme
    # Réglages du HUD : il faut « tes / ses / Bramio » pour ne pas prendre les paramètres de Windows.
    if (re.search(r"\b(?:reglages|parametres|settings)\b", t)
            and re.search(r"\b(?:ouvre|ouvrir|affiche|afficher|montre|montrer|va|vas|aller)\b", t)
            and re.search(r"\b(?:tes|ses|bramio|jarvis)\b", t)):
        return "reglages", None
    return None
