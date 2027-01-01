# -*- coding: utf-8 -*-
"""
J.A.R.V.I.S — Catalogue des capacités
=====================================
Ce que JARVIS sait faire, ce que chaque chose exige, et ce qui est activé.

Source unique pour les deux modes d'installation : ils affichent la même
liste, ils la présentent différemment.

POURQUOI CE N'EST PAS UNE LISTE FIGÉE
Une liste écrite à la main diverge dès la première fonction ajoutée, et
personne ne s'en aperçoit — la nouvelle capacité n'apparaît simplement jamais
dans l'installeur. Ici chaque capacité déclare les points d'entrée qu'elle
couvre, et `verifier_coherence()` compare cette déclaration au CODE RÉEL :
142 points d'entrée existent aujourd'hui dans main2.py, et le test échoue si
l'un d'eux n'appartient à personne. Ajouter une action sans l'inscrire au
catalogue casse la suite de tests.

CE QUE « DISPONIBLE » VEUT DIRE
Une capacité peut être connue et indisponible : il manque une clé, un module
Python, ou le service ne répond pas. `catalogue()` le dit et donne la raison,
plutôt que de proposer à quelqu'un d'activer une chose qui ne marchera pas.

    venv\\Scripts\\python.exe catalogue.py
"""

import io
import json
import os
import re
import sys

import config

RACINE = config.RACINE

# ── Les capacités ────────────────────────────────────────────────────────
#
#   titre / description : ce que voit l'utilisateur. Sans jargon : le mode
#       simple les affiche tels quels.
#   reglages   : variables de .env exigées (voir config.REGLAGES)
#   capacites  : modules Python ou services exigés (voir config.capacites())
#   actions    : points d'entrée couverts — sert au contrôle de cohérence
#   niveau     : autorisation la plus élevée que la capacité peut demander,
#                sur l'échelle 1-10 de la passerelle
#   avance     : n'apparaît pas du tout en mode simple
#   defaut     : cochée d'office à l'installation

CAPACITES = {
    "essentiel": dict(
        titre="Conversation et réglages",
        description="Parler à JARVIS, le configurer, l'entendre répondre.",
        reglages=["GEMINI_API_KEY", "JARVIS_ACCESS_TOKEN"],
        capacites=[], niveau=3, avance=False, defaut=True, obligatoire=True,
        actions=["user_input", "get_settings", "update_settings", "stop_audio",
                 "toggle_mic", "ecoute_directe", "toggle_fullscreen", "location_update",
                 "mobile_command", "torche_telephone",
                 "set_primary_model", "get_available_models",
                 "get_auto_diagnostic", "get_propositions", "envoyer_proposition",
                 "toggle_startup", "clear_cache", "dictee", "allow",
                 "mode_iron_man", "memoriser", "oublier", "lister_memoire",
                 "install_nemotron_deps", "uninstall_nemotron_deps",
                 "toggle_nemotron_asr", "av_speak",
                 "get_catalogue", "set_capacites"],
    ),
    "courrier": dict(
        titre="Courrier",
        description="Relève vos boîtes, trie ce qui compte, et prépare des "
                    "réponses que vous relisez avant envoi.",
        reglages=[], capacites=[], niveau=9, avance=False, defaut=False,
        comptes="Une adresse et un mot de passe d'application par boîte.",
        actions=["read_emails", "get_courrier", "lire_mail",
                 "proposer_reponse_mail", "envoyer_mail", "etat_envoi_mail"],
    ),
    "domotique": dict(
        titre="Maison connectée",
        description="Lumières, prises, chauffage, alarme et capteurs, "
                    "via Home Assistant ; LED RGB du PC via Prisme.",
        reglages=["HA_URL", "HA_TOKEN"], capacites=[], niveau=5,
        avance=False, defaut=False,
        actions=["prisme_rgb", "ha_alarme", "ha_anniversaires", "ha_aspirateur", "ha_batterie",
                 "ha_consommation", "ha_energie", "ha_humidite", "ha_lumiere",
                 "ha_oeufs", "ha_prise", "ha_scene", "ha_simulation",
                 "ha_temperature", "ha_thermostat", "ha_tiktok", "ha_verrou"],
    ),
    "media": dict(
        titre="Musique et vidéo",
        description="Contrôler Spotify, Deezer et YouTube à la voix.",
        reglages=[], capacites=["automation_clavier"], niveau=3,
        avance=False, defaut=False,
        actions=["spotify_lecture_pause", "spotify_ouvrir", "spotify_precedent",
                 "spotify_rechercher", "spotify_stop", "spotify_suivant",
                 "spotify_volume", "deezer_lecture_pause", "deezer_ouvrir",
                 "deezer_precedent", "deezer_rechercher", "deezer_stop",
                 "deezer_suivant", "deezer_volume"],
    ),
    "fichiers": dict(
        titre="Fichiers et dossiers",
        description="Chercher, ranger, renommer et ouvrir vos fichiers.",
        reglages=[], capacites=[], niveau=7, avance=False, defaut=False,
        actions=["chercher_fichier", "creer_dossier", "lister_dossier",
                 "deplacer_fichier", "renommer_fichier", "ouvrir_dossier",
                 "trier_complet", "trier_par_date", "trier_par_type",
                 "open_file_location", "delete"],
    ),
    "maintenance": dict(
        titre="Entretien de l'ordinateur",
        description="Mises à jour des logiciels, désinstallation, "
                    "nettoyage des restes.",
        reglages=[], capacites=["winget", "registre_windows"], niveau=8,
        avance=False, defaut=False,
        actions=["get_winget_upgrades", "run_winget_upgrade",
                 "get_installed_programs", "uninstall_program",
                 "clean_leftovers", "clean"],
    ),
    "securite": dict(
        titre="Analyse antivirus",
        description="Examiner les fichiers et les programmes qui démarrent "
                    "avec Windows.",
        reglages=[], capacites=["registre_windows"], niveau=8,
        avance=False, defaut=False,
        actions=["antivirus_scan", "av_scan_start", "av_scan_cancel",
                 "av_threat_action", "quarantine"],
    ),
    "vision": dict(
        titre="Voir l'écran et la webcam",
        description="JARVIS regarde votre écran ou votre caméra pour "
                    "répondre à ce qu'il y voit.",
        reglages=[], capacites=["capture_ecran"], niveau=6,
        avance=False, defaut=False,
        actions=["voir_ecran", "lance_camera", "screen_frame", "webcam_state",
                 "camera_capture_response", "vision_chercher_sur_site",
                 "vision_ecrire", "vision_navigateur", "recherche_images"],
    ),
    "navigateur": dict(
        titre="Navigation web",
        description="Ouvrir des pages, chercher, remplir des formulaires, démonter un site (REA).",
        reglages=[], capacites=[], niveau=6, avance=False, defaut=False,
        actions=["demontage_site", "open_browser", "close_browser", "dock_browser",
                 "undock_browser", "recherche_web", "restaurant_search"],
    ),
    "vpn": dict(
        titre="VPN",
        description="Se connecter à un réseau privé et changer de pays.",
        reglages=[], capacites=["powershell"], niveau=6,
        avance=False, defaut=False,
        actions=["vpn_connect", "vpn_disconnect", "vpn_get_countries",
                 "vpn_get_status", "vpn_cancel"],
    ),
    "notes": dict(
        titre="Notes",
        description="Créer et retrouver des notes dans un carnet Obsidian.",
        reglages=[], capacites=[], niveau=4, avance=False, defaut=False,
        actions=["obsidian_creer_note", "obsidian_lire_note", "obsidian_lister",
                 "obsidian_rechercher", "get_obsidian_notes",
                 "read_obsidian_note", "save_obsidian_note",
                 "delete_obsidian_note", "get_shopping_list",
                 "update_shopping_list"],
    ),
    "quotidien": dict(
        titre="Vie quotidienne",
        description="Météo, résultats sportifs, recettes, agenda.",
        reglages=[], capacites=[], niveau=3, avance=False, defaut=True,
        actions=["alerte_meteo", "meteo", "get_meteo",   # service public : aucun besoin de Home Assistant
                 "sport_classement", "sport_live", "sport_resultats",
                 "afficher_recette", "read_calendar", "create_doc",
                 "create_sheet", "write_doc", "whatsapp_appel"],
    ),
    "creation": dict(
        titre="Images et vidéos",
        description="Produire une image ou une courte vidéo à la demande.",
        reglages=[], capacites=[], niveau=5, avance=False, defaut=False,
        actions=["generer_image", "generer_video", "generate_image_selected"],
    ),
    "tache_nocturne": dict(
        titre="Tâches différées « cette nuit »",
        description="Met une demande en file pour un traitement en arrière-plan, "
                    "avec un compte-rendu au réveil. Aucune action irréversible "
                    "n'est prise sans validation explicite.",
        reglages=[], capacites=[], niveau=5, avance=True, defaut=False,
        actions=["tache_nocturne"],
    ),
    "juge": dict(
        titre="Le juge (webcam)",
        description="Si vous le demandez (« juge-moi »), JARVIS regarde votre webcam et votre écran toutes "
                    "les 3 minutes et vous fait une remarque quand vous ne faites rien. Les images vont au "
                    "modèle local et ne sont jamais enregistrées.",
        reglages=[], capacites=["webcam", "ollama_installe"], niveau=6, avance=False, defaut=False,
        actions=["juge"],
    ),
    "taches_agent": dict(
        titre="Tâches en plusieurs étapes",
        description="Un agent enchaîne les étapes seul (Pronote, agenda, mails en "
                    "lecture, web, notes) et annonce le résultat. Il n'envoie rien "
                    "à personne.",
        reglages=["GEMINI_API_KEY"], capacites=[], niveau=5, avance=False, defaut=True,
        actions=["tache_agent"],
    ),
    "orchestration": dict(
        titre="Sous-tâches en parallèle",
        description="Décompose une demande qui compare/analyse plusieurs "
                    "éléments distincts en sous-tâches traitées en même temps, "
                    "au lieu d'une réponse unique.",
        reglages=[], capacites=[], niveau=5, avance=True, defaut=False,
        actions=["orchestration_sous_taches"],
    ),
    "memoire_partagee": dict(
        titre="Mémoire partagée entre agents",
        description="Un vault que JARVIS et les agents de code (Claude Code, "
                    "OpenCode) lisent et écrivent en commun.",
        reglages=[], capacites=[], niveau=4, avance=False, defaut=False,
        actions=["get_memoire_resume", "memoire_ecrire", "memoire_lire",
                 "memoire_lister", "memoire_chercher", "memoire_supprimer"],
    ),
    "competences": dict(
        titre="Compétences ajoutées",
        description="Voir les compétences que JARVIS s'est écrites, en "
                    "éteindre une sans la supprimer, et savoir laquelle est "
                    "cassée.",
        reglages=[], capacites=[], niveau=6, avance=False, defaut=False,
        actions=["get_plugins", "toggle_plugin"],
    ),
    "presse_papiers": dict(
        titre="Presse-papiers intelligent",
        description="Traduire, résumer, expliquer ou corriger le texte que "
                    "vous venez de copier, sans le coller nulle part.",
        reglages=[], capacites=[], niveau=5, avance=False, defaut=False,
        actions=["presse_papiers"],
    ),
    "agenda_scolaire": dict(
        titre="Emploi du temps dans Google Agenda",
        description="Recopie les cours dans un agenda Google à part, et y "
                    "marque les cours annulés dès que Pronote les signale.",
        reglages=["HA_URL", "HA_TOKEN", "PRONOTE_SENSOR_PREFIX"], capacites=[],
        niveau=7, avance=False, defaut=False,
        comptes="Un compte Google autorisé, et Home Assistant avec l'intégration "
               "Pronote (hass-pronote) pour lire l'emploi du temps.",
        actions=["agenda_scolaire_sync", "get_agenda_scolaire", "get_devoirs_notes", "get_plan_revision"],
    ),
    "revisions": dict(
        titre="Révisions avant une évaluation",
        description="Chaque soir vers 17h30, prépare un quiz de 10 questions pour "
                    "chaque évaluation Pronote du lendemain (écrit sur l'ordinateur "
                    "par Ollama), puis vous interroge question par question quand "
                    "vous dites « fais-moi réviser ».",
        reglages=["HA_URL", "HA_TOKEN", "PRONOTE_SENSOR_PREFIX", "JARVIS_NIVEAU_SCOLAIRE"],
        capacites=["ollama_repond"], niveau=3, avance=False, defaut=False,
        comptes="Home Assistant avec l'intégration Pronote (hass-pronote).",
        actions=["get_revisions"],
    ),
    "notion": dict(
        titre="Notes sur Notion",
        description="Créer, lire, modifier et supprimer des notes dans votre "
                    "espace Notion, comme le coffre Obsidian mais en ligne.",
        reglages=["NOTION_API_KEY", "NOTION_PARENT_PAGE_ID"], capacites=[], niveau=6,
        avance=False, defaut=False,
        comptes="Une intégration Notion créée sur notion.so/my-integrations, "
               "partagée avec la page où les notes doivent vivre.",
        actions=["get_notion_notes", "read_notion_note", "save_notion_note", "delete_notion_note"],
    ),
    "veille": dict(
        titre="Veille de sujets",
        description="Surveiller des sujets choisis et signaler ce qui est "
                    "nouveau, une fois par jour, au briefing du matin.",
        reglages=[], capacites=[], niveau=3, avance=False, defaut=False,
        actions=["veille_lister", "veille_ajouter", "veille_retirer"],
    ),
    "rappels_os": dict(
        titre="Rappels qui survivent à l'extinction",
        description="Confier un rappel au Planificateur de tâches : il se "
                    "déclenche même si JARVIS est fermé, même après un "
                    "redémarrage.",
        reglages=[], capacites=["planificateur_taches"], niveau=6,
        avance=False, defaut=False,
        actions=["rappel_os_creer", "rappel_os_lister", "rappel_os_supprimer"],
    ),
    # ── Réservé au mode avancé ───────────────────────────────────────────
    "agents": dict(
        titre="Suivi des agents de développement",
        description="Repère Claude Code, Codex et OpenCode sur la machine, "
                    "et suit leur activité.",
        reglages=[], capacites=[], niveau=4, avance=True, defaut=False,
        actions=["get_agents", "get_agent_models", "set_agent_models",
                 "detect_apps"],
    ),
    "jarvis_os": dict(
        titre="JARVIS OS",
        description="Environnement d'exécution isolé pour les applications.",
        reglages=[], capacites=[], niveau=8, avance=True, defaut=False,
        actions=["jarvis_os_install", "jarvis_os_install_app",
                 "jarvis_os_open_shared", "jarvis_os_pick_folder",
                 "jarvis_os_restart", "jarvis_os_start", "jarvis_os_stop",
                 "jarvis_os_uninstall", "check_jarvis_os_status"],
    ),
    "shadowbroker": dict(
        titre="God's Eye View",
        description="Carte OSINT en 3D (God's Eye View + données ShadowBroker) : avions, navires, trains, incidents, front.",
        reglages=["GODSEYE_DIR", "SHADOWBROKER_DIR"], capacites=[], niveau=7,
        avance=True, defaut=False,
        comptes="God's Eye View et ShadowBroker, installés à part sur la machine.",
        actions=["open_shadowbroker"],
    ),
    "delegation_code": dict(
        titre="Confier du code à un agent",
        description="Sur demande, JARVIS lit et modifie des fichiers dans un projet "
                    "que vous avez déclaré, avec son agent intégré (contenu "
                    "envoyé à Gemini, aucune commande lancée, secrets refusés) "
                    "ou, à défaut, un agent externe (Claude Code, Codex, "
                    "OpenCode, Cursor, OpenClaw) qui peut aussi exécuter des "
                    "commandes dans le dossier du projet. Rien n'est enregistré "
                    "dans git : vous relisez avant de valider.",
        reglages=[], capacites=[], niveau=8, avance=True, defaut=False,
        actions=["delegation_code", "delegation_projets"],
    ),
}

FICHIER_CHOIX = "capacites.json"


# ── Ce que le code contient RÉELLEMENT ───────────────────────────────────

def actions_du_code():
    """Tous les points d'entrée présents dans main2.py, lus dans le fichier."""
    source = io.open(os.path.join(RACINE, "main2.py"), encoding="utf-8").read()
    actions = set(re.findall(r'action == "([a-z_0-9]+)"', source))
    handlers = set(re.findall(r'data\.get\("type"\) == "([a-z_0-9]+)"', source))
    return actions | handlers


def verifier_coherence():
    """
    Compare le catalogue au code. Renvoie (orphelines, fantomes).

    orphelines : présentes dans main2.py, réclamées par aucune capacité.
                 C'est le cas qui compte : une fonction ajoutée sans être
                 inscrite ici n'apparaîtrait jamais à l'installation.
    fantomes   : déclarées ici, absentes du code.
    """
    reelles = actions_du_code()
    declarees = set()
    for c in CAPACITES.values():
        declarees.update(c["actions"])
    return sorted(reelles - declarees), sorted(declarees - reelles)


# ── Disponibilité ────────────────────────────────────────────────────────

def _manques(capacite):
    """Ce qui empêche cette capacité de fonctionner ici. Vide = elle marche."""
    manques = []
    presents = {v for variables, p, _, _, _ in config.configuration()
                if p for v in variables}
    for reglage in capacite["reglages"]:
        if reglage not in presents:
            manques.append("le réglage %s n'est pas renseigné" % reglage)
    dispo = config.capacites()
    for besoin in capacite["capacites"]:
        if not dispo.get(besoin):
            manques.append("%s n'est pas disponible sur ce système" % besoin)
    return manques


def catalogue(mode="avance"):
    """
    La liste à présenter. `mode` vaut "simple" ou "avance".

    En mode simple, les capacités marquées `avance` sont ABSENTES — pas
    grisées, pas désactivées : absentes. Le brief est explicite là-dessus.
    """
    sortie = []
    for cle, c in CAPACITES.items():
        if mode == "simple" and c.get("avance"):
            continue
        manques = _manques(c)
        sortie.append({
            "cle": cle,
            "titre": c["titre"],
            "description": c["description"],
            "disponible": not manques,
            "manques": manques,
            # Un réglage manquant se renseigne à l'étape suivante de
            # l'assistant : seul un prérequis système rend la carte grise.
            "bloquee": any(m.endswith("sur ce système") for m in manques),
            "niveau": c["niveau"],
            "defaut": c.get("defaut", False),
            "obligatoire": c.get("obligatoire", False),
            "comptes": c.get("comptes", ""),
            "reglages": c["reglages"],
        })
    return sortie


# ── Ce qui est activé ────────────────────────────────────────────────────

def _chemin_choix():
    return config.chemin_donnees(FICHIER_CHOIX, creer_dossier=True)


def activees():
    """Les clés activées. Au premier lancement : celles marquées par défaut."""
    chemin = _chemin_choix()
    try:
        with io.open(chemin, encoding="utf-8") as f:
            donnees = json.load(f)
        return set(donnees.get("activees", []))
    except Exception:
        return {c for c, v in CAPACITES.items() if v.get("defaut")}


def definir_activees(cles, mode="avance"):
    """
    Enregistre la sélection. Renvoie (retenues, refusees).

    Les capacités obligatoires sont ajoutées d'office : les retirer laisserait
    JARVIS incapable de répondre. Les capacités avancées sont refusées si le
    mode est simple — sinon l'interdiction ne tiendrait qu'à l'affichage.
    """
    retenues, refusees = set(), []
    for cle in cles:
        c = CAPACITES.get(cle)
        if c is None:
            refusees.append("%s : capacité inconnue" % cle)
            continue
        if mode == "simple" and c.get("avance"):
            refusees.append("%s : réservée au mode avancé" % cle)
            continue
        retenues.add(cle)
    retenues |= {c for c, v in CAPACITES.items() if v.get("obligatoire")}

    chemin = _chemin_choix()
    tmp = str(chemin) + ".tmp"
    io.open(tmp, "w", encoding="utf-8", newline="\n").write(
        json.dumps({"mode": mode, "activees": sorted(retenues)},
                   ensure_ascii=False, indent=2))
    os.replace(tmp, chemin)
    return sorted(retenues), refusees


def mode_installe():
    """"simple" ou "avance", tel qu'enregistré. "avance" si rien n'est écrit."""
    try:
        with io.open(_chemin_choix(), encoding="utf-8") as f:
            return json.load(f).get("mode", "avance")
    except Exception:
        return "avance"


def action_autorisee(action):
    """
    L'action fait-elle partie d'une capacité activée ?

    Garde d'exécution : décocher une capacité doit la rendre INOPÉRANTE, pas
    seulement la cacher de l'interface. Sans ce contrôle, l'installeur ne
    ferait que masquer des boutons — le modèle, lui, continuerait à émettre
    les actions correspondantes.

    Sans fichier de choix (installation neuve lancée sans l'assistant), ce
    sont les capacités par défaut qui s'appliquent, via activees() : tout
    autoriser faisait d'une installation neuve la plus permissive de toutes.
    """
    permises = activees()
    for cle, c in CAPACITES.items():
        if action in c["actions"]:
            return cle in permises
    return True     # action non cataloguée : on ne bloque pas sur un oubli


# Activer une capacité de ce niveau ou plus depuis un client distant
# (WebSocket : app iOS, script) exige de recopier une phrase, comme pour
# retirer un garde-fou (garde_fous.desactiver). Pas d'apostrophe dedans : le
# clavier de l'iPhone la remplace par une apostrophe typographique.
NIVEAU_CONFIRMATION = 7
PHRASE_ACTIVATION = "je confirme activer une capacite sensible"


def changement_distant(cles, mode_demande=None, phrase=""):
    """
    Filtre une demande set_capacites venue du WebSocket.

    Renvoie (cles_admises, mode, refusees, confirmation_requise). Le mode est
    TOUJOURS celui de l'installation : le passer de simple à avancé depuis le
    réseau rendrait retirables les garde-fous que le mode simple verrouille.
    Désactiver reste libre ; activer une capacité de niveau élevé qui ne
    l'est pas déjà demande la phrase.
    """
    import garde_fous
    mode = mode_installe()
    refusees = []
    if mode_demande and mode_demande != mode:
        refusees.append("mode : se change dans l'assistant de configuration, "
                        "sur l'ordinateur")
    deja = activees()
    phrase_ok = (garde_fous._sans_accents(phrase).strip()
                 == PHRASE_ACTIVATION)
    admises, confirmation_requise = [], False
    for cle in cles:
        c = CAPACITES.get(cle)
        if (c and cle not in deja and c["niveau"] >= NIVEAU_CONFIRMATION
                and not phrase_ok):
            confirmation_requise = True
            refusees.append("%s : niveau %d, recopiez « %s » pour l'activer"
                            % (cle, c["niveau"], PHRASE_ACTIVATION))
            continue
        admises.append(cle)
    return admises, mode, refusees, confirmation_requise


def refus(action):
    """Le message à donner quand une action est bloquée. Nomme la capacité."""
    for cle, c in CAPACITES.items():
        if action in c["actions"]:
            return ("« %s » n'est pas activé sur cette installation. "
                    "Vous pouvez l'activer dans les réglages." % c["titre"])
    return "Cette fonction n'est pas activée sur cette installation."


def autorisation(action):
    """
    (autorise, message_refus_ou_None) — action_autorisee() + refus() en un
    appel. Ajoutee en revue de code (2026-09-18) : ws_handler (main2.py)
    recopiait ce couple a la main sur 27+ branches (import catalogue sous
    alias unique, verifier, sinon refuser), et 4 d'entre elles avaient
    oublie le controle. Un point de passage ne fait pas disparaitre les 27
    copies existantes d'un coup — trop risque a modifier toutes en une
    session sur un fichier deja charge de changements non valides — mais
    les nouvelles branches et les 4 corrigees dans cette session passent
    par ici plutot que de recopier le motif une fois de plus.
    """
    if action_autorisee(action):
        return True, None
    return False, refus(action)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    orphelines, fantomes = verifier_coherence()
    print()
    print("=" * 78)
    print("CATALOGUE DES CAPACITÉS")
    print("=" * 78)
    print("  %d capacités, %d points d'entrée dans le code"
          % (len(CAPACITES), len(actions_du_code())))
    print("  mode installé : %s" % mode_installe())
    print()
    for c in catalogue():
        marque = "x" if c["cle"] in activees() else " "
        etat = "" if c["disponible"] else "   <-- %s" % c["manques"][0]
        avance = " [avancé]" if CAPACITES[c["cle"]].get("avance") else ""
        print("  [%s] %-34s niveau %-2d%s%s"
              % (marque, c["titre"] + avance, c["niveau"], etat, ""))
    print()
    if orphelines:
        print("  %d ACTION(S) ORPHELINE(S) — présentes dans le code, "
              "réclamées par personne :" % len(orphelines))
        for a in orphelines:
            print("    %s" % a)
    else:
        print("  Toutes les actions du code appartiennent à une capacité.")
    if fantomes:
        print("  %d déclarée(s) ici mais absente(s) du code : %s"
              % (len(fantomes), ", ".join(fantomes)))
    print("=" * 78)
