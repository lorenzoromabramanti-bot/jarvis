# -*- coding: utf-8 -*-
"""« Tu avais dit que… » : une promesse avec un moment (« je ferai mes maths ce soir ») devient un rappel (04/12).

Elle rejoint la liste des rappels ("reminders"), que boucle_rappels déclenche déjà. « Oublie ça » l'enlève.
Volontairement strict : une phrase qui commence par « je », au futur (ou « je vais / je dois »), avec un moment,
sans question ni négation. Dans le doute, on ne note rien.
"""
import datetime as dt
import re
import time

MOMENT = re.compile(
    r"\b(?P<dans>dans (?P<n>\d{1,3}) ?(?P<unite>minutes?|min|heures?|h))\b"
    r"|\b(?P<demain>demain)(?: (?P<partie>matin|soir|apr[eè]s[- ]midi))?\b"
    r"|(?P<soir>\bce soir)\b|(?P<aprem>\bcet apr[eè]s[- ]midi)\b|(?P<tantot>\btout [aà] l['’ ]heure)\b"
    r"|(?P<repas>\bapr[eè]s (?:manger|le repas|le d[iî]ner))\b"
    r"|(?<!\w)[aà] (?P<h>[01]?\d|2[0-3]) ?(?:h|heures?)(?: ?(?P<m>[0-5]\d))?(?!\w)", re.I)
DEBUT = re.compile(r"^(?:(?:bramio|jarvis|ok|bon|alors|oui|promis|allez)[ ,]+)*(?P<corps>j(?:e |['’]).+)$", re.I)
FUTUR = re.compile(r"^j(?:e |['’])(?:(?:te )?promets|vais \w+(?:er|ir|re)\b|dois \w+(?:er|ir|re)\b"
                   r"|(?:me |m['’]|le |la |les |l['’]|te )?\w+rai\b)", re.I)
NON = re.compile(r"\?|\b(?:ne|pas|jamais|si|peut[- ]être)\b|\bn['’]", re.I)
OUBLIE = re.compile(r"^(?:(?:bramio|jarvis)[ ,]+)?(?:oublie (?:[çc]a|la promesse|ma promesse)|annule (?:la|ma) promesse)$", re.I)


def _quand(m, maintenant):
    a = lambda jour, h, mn=0: dt.datetime.combine(jour, dt.time(h, mn))
    plus_tard = lambda h, mn=0: max(a(maintenant.date(), h, mn), maintenant + dt.timedelta(minutes=45))
    if m["dans"]:
        n = int(m["n"])
        return maintenant + (dt.timedelta(hours=n) if m["unite"].lower().startswith("h") else dt.timedelta(minutes=n))
    if m["demain"]:
        partie = (m["partie"] or "soir").lower()
        return a(maintenant.date() + dt.timedelta(days=1), 8 if partie == "matin" else 14 if "midi" in partie else 18)
    if m["soir"]:
        return plus_tard(18)
    if m["aprem"]:
        return plus_tard(15)
    if m["repas"]:
        return plus_tard(20, 30)
    if m["tantot"]:
        return maintenant + dt.timedelta(hours=1)
    quand = a(maintenant.date(), int(m["h"]), int(m["m"] or 0))
    return quand if quand > maintenant else quand + dt.timedelta(days=1)


def analyser(texte, maintenant):
    """(« je ferai mes maths ce soir », datetime du rappel) ou None."""
    t = " ".join(texte.strip().rstrip(".! ").split())
    m = MOMENT.search(t)
    if not m or len(t) > 140 or NON.search(t):
        return None
    sans = " ".join((t[:m.start()] + " " + t[m.end():]).split()).strip(" ,")
    debut = DEBUT.match(sans)
    if not debut or not FUTUR.match(debut["corps"]):
        return None
    corps = DEBUT.match(t)
    return (corps["corps"] if corps else t), _quand(m, maintenant)


def repondre(texte, maintenant, charger, sauver):
    """La réponse de Bramio si la phrase est une promesse (ou « oublie ça » juste après), sinon None."""
    if OUBLIE.match(texte.strip().rstrip(".! ")):
        rappels = charger().get("reminders", [])
        miennes = [r for r in rappels if r.get("promesse") and not r.get("triggered")]
        if not miennes:
            return None
        rappels.remove(miennes[-1])
        sauver({"reminders": rappels})
        return "C'est oublié."
    trouve = analyser(texte, maintenant)
    if not trouve:
        return None
    corps, quand = trouve
    rappels = charger().get("reminders", [])
    rappels.append({"id": int(time.time() * 1000), "text": corps, "time": quand.strftime("%H:%M"),
                    "date": quand.strftime("%Y-%m-%d"), "triggered": False, "promesse": True})
    sauver({"reminders": rappels})
    jour = "" if quand.date() == maintenant.date() else "demain "
    return f"Noté. Je te le rappelle {jour}à {quand:%H h %M}. Dis « oublie ça » si je me trompe."


def phrase_rappel(r, nom):
    if r.get("promesse"):
        return f"{nom}, tu avais dit : « {r['text']} ». C'est le moment."
    return f"Rappel, {nom}. C'est l'heure de : {r['text']}."


if __name__ == "__main__":
    n = dt.datetime(2026, 12, 4, 16, 0)
    assert analyser("Je ferai mes maths ce soir.", n) == ("Je ferai mes maths ce soir", dt.datetime(2026, 12, 4, 18, 0))
    assert analyser("Bramio, ce soir je vais réviser l'anglais", n)[1].hour == 18
    assert analyser("je rangerai ma chambre demain matin", n)[1] == dt.datetime(2026, 12, 5, 8, 0)
    assert analyser("je dois appeler mamie dans 20 minutes", n)[1] == dt.datetime(2026, 12, 4, 16, 20)
    assert analyser("je finirai mon exposé à 17h30", n)[1] == dt.datetime(2026, 12, 4, 17, 30)
    assert analyser("je ferai ça à 9 h", n)[1] == dt.datetime(2026, 12, 5, 9, 0)
    assert analyser("je ferai mes devoirs ce soir", n.replace(hour=21))[1] == dt.datetime(2026, 12, 4, 21, 45)
    for non in ("est-ce que je ferai beau ce soir", "je ne ferai pas mes maths ce soir", "qu'est-ce que je fais ce soir ?",
                "je voudrais la météo demain", "je ferais bien une partie ce soir", "mets de la musique ce soir",
                "je ferai mes maths", "je vais bien ce soir", "quel temps fera-t-il demain"):
        assert analyser(non, n) is None, non
    boite = {"reminders": []}
    rep = repondre("je ferai mes maths ce soir", n, lambda: boite, boite.update)
    assert "18 h 00" in rep and boite["reminders"][0]["promesse"]
    assert "tu avais dit" in phrase_rappel(boite["reminders"][0], "Alex")
    assert repondre("oublie ça", n, lambda: boite, boite.update) == "C'est oublié." and not boite["reminders"]
    assert repondre("oublie ça", n, lambda: boite, boite.update) is None
    print("OK promesses")
