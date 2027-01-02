# -*- coding: utf-8 -*-
"""
Verifie les gardes de main2.py ajoutees en revue de securite (v1.2.0), sans
reseau, sans Home Assistant, sans toucher au clavier :

  - le WebSocket refuse les pages web etrangeres (en-tete Origin) ;
  - main2 lance en script s'enregistre sous son nom (pas de seconde copie) ;
  - desarmer l'alarme, deverrouiller une porte attendent un « oui » ;
  - depuis le telephone ou Discord, taper au clavier attend un « oui » ;
  - une panne du handler WebSocket est affichee ([WEB]), pas avalee (LOR-4).

    venv\\Scripts\\python.exe banc.py main2
"""

import asyncio
import contextlib
import io
import os
import sys
import types

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

echecs = []


def verifier(libelle, condition, detail=None):
    if condition:
        print("  OK  %s" % libelle)
    else:
        print("  X   %s" % libelle)
        if detail is not None:
            print("      ->", detail)
        echecs.append(libelle)


# ── #8 : l'alias est pose AVANT tout import qui ferait `import main2` ──
source = io.open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "main2.py"),
                 encoding="utf-8").read()
alias = source.find('sys.modules.setdefault("main2", sys.modules[__name__])')
verifier("main2 lance en script s'enregistre sous le nom main2, en tete de fichier",
          0 < alias < source.find("import google.genai"))

import main2  # noqa: E402
import catalogue  # noqa: E402
from tools import pc_controle  # noqa: E402

# ── #4 : Origin ─────────────────────────────────────────────────────────
for origine in (None, "", "http://localhost:5173", "http://127.0.0.1:8001",
                "http://[::1]:5173", "http://192.168.1.20:5173", "http://100.101.102.103"):
    verifier("origine acceptee : %r" % origine, main2._origine_autorisee(origine))
for origine in ("https://evil.example", "null", "http://localhost.evil.example",
                "http://8.8.8.8", "https://127.0.0.1.nip.io"):
    verifier("origine refusee : %r" % origine, not main2._origine_autorisee(origine))
_vieux = os.environ.get("JARVIS_ORIGINES")
os.environ["JARVIS_ORIGINES"] = "mon-pc.exemple.ts.net, autre.exemple"
verifier("JARVIS_ORIGINES : nom liste accepte", main2._origine_autorisee("https://mon-pc.exemple.ts.net"))
verifier("JARVIS_ORIGINES : autre nom refuse", not main2._origine_autorisee("https://pirate.exemple.ts.net"))
if _vieux is None:
    del os.environ["JARVIS_ORIGINES"]
else:
    os.environ["JARVIS_ORIGINES"] = _vieux

# ── #11 et #9 : confirmations ──────────────────────────────────────────
dits, services, frappes, reponse_modele = [], [], [], {"v": ""}
vrais = (main2.parler, main2.demander_ia, main2.ha_appeler_service,
         catalogue.action_autorisee, pc_controle.executer)


async def _parler(texte, *a, **k):
    dits.append(texte)


async def _demander_ia(*a, **k):
    return reponse_modele["v"]


main2.parler = _parler
main2.demander_ia = _demander_ia
main2.ha_appeler_service = lambda *a, **k: services.append(a)
catalogue.action_autorisee = lambda action: True
pc_controle.executer = lambda action, arg: frappes.append((action, arg)) or "fait"
os.environ["HA_ALARME_ENTITY"] = "alarm_control_panel.test"


async def dire(texte, **k):
    dits.clear()
    await main2.traiter_reponse_ia(texte, **k)
    await asyncio.sleep(0.05)
    return " | ".join(dits)


async def scenario():
    reponse_modele["v"] = '{"action": "ha_alarme", "etat": "off"}'
    await dire("fais le necessaire pour la maison")
    verifier("alarme : rien n'est desarme sur la demande seule",
              not services and main2.ATTENTE_CONFIRMATION_ACTION is not None, dits)
    await dire("oui")
    verifier("alarme : desarmee apres « oui »",
              services and services[0][1] == "alarm_disarm", (services, dits))

    services.clear()
    await dire("fais le necessaire pour la maison")
    reponse_modele["v"] = "rien"
    await dire("oui mais plus tard")
    verifier("alarme : une phrase qui contient « oui » sans le dire ne desarme rien",
              not services and main2.ATTENTE_CONFIRMATION_ACTION is None, dits)
    reponse_modele["v"] = '{"action": "ha_alarme", "etat": "off"}'
    await dire("fais le necessaire pour la maison")
    await dire("non")
    verifier("alarme : « non » ne desarme rien",
              not services and main2.ATTENTE_CONFIRMATION_ACTION is None, dits)

    for dit in [n + " pourquoi mon pc rame" for n in ("bramio", "bram", "brami", "brani", "braggio", "bras miau", "ok braggio", "dramé", "granions")]:
        verifier(f"micro : « {dit} » l'appelle", main2.motif_eveil().search(main2.nom_entendu(dit))
                 and main2.nettoyer_commande(main2.nom_entendu(dit)) == "pourquoi mon pc rame", main2.nom_entendu(dit))
    for dit in ("le cerf brame en automne", "bravo pour ton match", "bramer", "branche la prise", "bras cassé", "brave chien"):
        verifier(f"micro : « {dit} » ne l'appelle pas", not main2.motif_eveil().search(main2.nom_entendu(dit)), dit)

    google = {"alternative": [{"transcript": "quelle heure est-il"}, {"transcript": "braggio quelle heure est-il"}]}
    verifier("micro : la proposition de Google qui a le nom passe devant", main2.oreille.choisir_phrase(google).startswith("braggio")
             and main2.oreille.choisir_phrase([]) == "" and main2.oreille.choisir_phrase({"alternative": google["alternative"][:1]}) == "quelle heure est-il")

    # Le micro reste ouvert entre deux écoutes, et se ferme avant qu'il parle
    class FauxMicro:
        stream, ouvertures, fermetures = None, 0, 0
        def __enter__(self): self.stream = object(); self.ouvertures += 1; return self
        def __exit__(self, *_a): self.stream = None; self.fermetures += 1
    micro, ecoutes, commandes, seuils = FauxMicro(), [], [], []
    class FauxReconnaisseur:
        phrase_threshold = energy_threshold = 0.3
        dynamic_energy_threshold = True
        def adjust_for_ambient_noise(self, *_a, **_k): pass
        def listen(self, source, **_k):
            assert source.stream is not None
            ecoutes.append(1); seuils.append(self.phrase_threshold)
            if len(ecoutes) < 4: raise main2.sr.WaitTimeoutError()
            if len(ecoutes) == 5: raise SystemExit
            return types.SimpleNamespace(get_raw_data=lambda **_k: b"\x10\x10" * 16000)
        def recognize_google(self, *_a, **_k): return {"alternative": [{"transcript": "braggio pourquoi mon pc rame"}]}
    async def faux_traiter(texte, **_k): commandes.append((texte, micro.stream))
    sauve = {n: getattr(main2, n) for n in ("detecter_microphone", "traiter_reponse_ia", "executer_action_pc", "_charger_config")}, main2.sr.Microphone, main2.sr.Recognizer
    main2.detecter_microphone, main2.traiter_reponse_ia, main2.executer_action_pc = (lambda: 1), faux_traiter, (lambda _c: None)
    main2._charger_config = lambda: {"oreille": "google"}
    main2.sr.Microphone, main2.sr.Recognizer = (lambda **_k: micro), FauxReconnaisseur
    def boucle():
        try: main2.ecouter()
        except SystemExit: pass
    await asyncio.to_thread(boucle)
    for n, v in sauve[0].items(): setattr(main2, n, v)
    main2.sr.Microphone, main2.sr.Recognizer = sauve[1:]
    main2.jarvis_actif = False
    verifier("micro : trois écoutes vides sans le rouvrir", micro.ouvertures == 3, (micro.ouvertures, micro.fermetures))  # calibration, écoute, après la réponse
    verifier("micro : fermé pendant qu'il répond", commandes == [("pourquoi mon pc rame", None)], commandes)
    verifier("micro : un « oui » court compte après une réponse", seuils[0] == 0.3 and seuils[-1] == 0.1, seuils)

    # Fermer un navigateur emporte tous les onglets : jamais sans un « oui »
    fermes, vrai = [], (pc_controle.navigateurs_ouverts, pc_controle.fermer_navigateurs, main2.os.name)
    pc_controle.navigateurs_ouverts = lambda: ["chrome.exe"]
    pc_controle.fermer_navigateurs = lambda exes: fermes.append(exes) or "C'est fermé."
    main2.os.name = "nt"
    dit = await dire("ferme chrome")
    verifier("ferme chrome : la question d'abord", "Je ferme Chrome, avec tous ses onglets" in dit and not fermes, (dit, fermes))
    await dire("non")
    verifier("ferme chrome : « non » ne ferme rien", not fermes, fermes)
    await dire("ferme chrome")
    dit = await dire("oui")
    verifier("ferme chrome : fermé après « oui »", fermes == [["chrome.exe"]] and "C'est fermé." in dit, (dit, fermes))
    pc_controle.navigateurs_ouverts, pc_controle.fermer_navigateurs, main2.os.name = vrai

    await dire("tape bonjour", mobile_ws=object(), target_pc=True)
    verifier("telephone : « tape » attend un « oui », rien n'est frappe",
              not frappes and main2.ATTENTE_CONFIRMATION_ACTION is not None, dits)
    await dire("oui", mobile_ws=object(), target_pc=True)
    verifier("telephone : frappe apres « oui »", frappes == [("taper", "bonjour")], frappes)


# ── LOR-4 : les erreurs du handler WebSocket sont loggees, pas avalees ──
async def scenario_ws():
    class FauxWs:
        request_headers = {"Origin": "http://localhost:5173"}

        def __aiter__(self):
            return self

        async def __anext__(self):
            raise ConnectionError("panne simulee")

        async def send(self, *args, **kwargs):
            pass

        async def close(self, *args, **kwargs):
            pass

    async def auth_ok(_ws):
        return True

    async def briefing_nulle(_ws):
        await asyncio.sleep(0)

    vrai_auth, vrai_brief = main2._authentifier_ws, main2._briefing_demarrage
    main2._authentifier_ws, main2._briefing_demarrage = auth_ok, briefing_nulle
    tampon = io.StringIO()
    try:
        with contextlib.redirect_stdout(tampon):
            await main2.ws_handler(FauxWs())
    finally:
        main2._authentifier_ws, main2._briefing_demarrage = vrai_auth, vrai_brief
    sortie = tampon.getvalue()
    verifier("ws_handler : une panne imprime [WEB] Erreur WebSocket",
             "[WEB] Erreur WebSocket" in sortie and "panne simulee" in sortie,
             sortie)


try:
    asyncio.run(scenario())
    asyncio.run(scenario_ws())
finally:
    (main2.parler, main2.demander_ia, main2.ha_appeler_service,
     catalogue.action_autorisee, pc_controle.executer) = vrais

print()
if echecs:
    print("ÉCHECS : %d" % len(echecs))
    sys.stdout.flush()
    os._exit(1)
print("Gardes de main2 : conformes.")
sys.stdout.flush()
os._exit(0)
