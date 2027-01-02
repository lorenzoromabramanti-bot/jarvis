# from ursina import *  # DESACTIVE — interface web Three.js
import sys
import os
import warnings

# Lance en script, ce fichier s'appelle __main__ : un `import main2` ailleurs
# (bot Discord, navigateur securise) en executait une SECONDE copie, avec ses
# propres verrous, confirmations en attente et clients du HUD. On l'enregistre
# sous son nom avant tout autre import.
if __name__ == "__main__":
    sys.modules.setdefault("main2", sys.modules[__name__])

# Lance par pythonw (cle Run au demarrage de Windows), sys.stdout/stderr valent
# None : le sys.stdout.flush() plus bas tuait Bramio en silence, avant meme
# instance_unique. stderr va dans un fichier (ecrase a chaque demarrage) pour
# garder la trace d'un crash.
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "jarvis_stderr.log"), "w", encoding="utf-8")
# La cle Run lance Bramio avec C:\Windows\System32 comme dossier courant :
# instance_unique.est_jarvis() ne reconnaissait alors pas l'instance (doublons
# possibles) et les chemins relatifs (.env, fichiers) visaient System32.
os.chdir(os.path.dirname(os.path.abspath(__file__)))

# Node.js apporté par l'installeur quand le PC n'en a pas (amorceur.py), pour Bramio seulement.
if os.path.exists(os.path.join(os.getcwd(), ".node", "node.exe")):
    os.environ["PATH"] = os.path.join(os.getcwd(), ".node") + os.pathsep + os.environ.get("PATH", "")

# Supprimer les warnings python (comme la dépréciation de pkg_resources dans setuptools)
warnings.filterwarnings("ignore")
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "hide"

if sys.platform.startswith("win"):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except Exception:
        pass
import accueil_console  # la fenêtre noire : des phrases pour tout le monde, le technique dans bramio.log
if __name__ == "__main__":
    accueil_console.installer()
import logging
logging.getLogger("websockets").setLevel(logging.WARNING)

import threading
import asyncio
import hmac  # comparaison de jetons a temps constant (authentification)
from urllib.parse import urlparse, parse_qs, parse_qsl, urlencode  # controle d'acces du serveur mobile
import google.genai as genai
from google.genai import types
import speech_recognition as sr
import edge_tts
import oreille  # client de l'oreille (oreille.py) : urllib seulement, aucune DLL
import annonces  # pendant un quiz, les annonces de fond attendent la fin (annonces.py)
import parole_anticipee  # la 1re phrase d'une réponse vocale part pendant que la suite s'écrit
import journal_phrases  # chaque phrase de l'utilisateur, si « garder_phrases » est activé (désactivé par défaut)
import appels_outils  # faux appels d'outil du modèle (pseudo-XML) : jamais dits, affichés, ni exécutés
# --- Pygame (audio TTS) : optionnel ---
sys.stdout.flush()
sys.stderr.flush()
_main_os_redirected = False

try:
    _main_devnull_fd = os.open(os.devnull, os.O_WRONLY)
    _main_old_stdout_fd = os.dup(1)
    _main_old_stderr_fd = os.dup(2)
    os.dup2(_main_devnull_fd, 1)
    os.dup2(_main_devnull_fd, 2)
    _main_os_redirected = True
except Exception:
    pass

_main_old_sys_stdout = sys.stdout
_main_old_sys_stderr = sys.stderr
sys.stdout = open(os.devnull, 'w', encoding='utf-8')
sys.stderr = open(os.devnull, 'w', encoding='utf-8')

try:
    import pygame
except Exception:
    pygame = None
finally:
    try:
        sys.stdout.close()
    except Exception:
        pass
    try:
        sys.stderr.close()
    except Exception:
        pass
    sys.stdout = _main_old_sys_stdout
    sys.stderr = _main_old_sys_stderr

    if _main_os_redirected:
        try:
            sys.stdout.flush()
            sys.stderr.flush()
            os.dup2(_main_old_stdout_fd, 1)
            os.dup2(_main_old_stderr_fd, 2)
            os.close(_main_devnull_fd)
            os.close(_main_old_stdout_fd)
            os.close(_main_old_stderr_fd)
        except Exception:
            pass

if pygame is None:
    print("[AVERTISSEMENT] pygame non installe — l'audio TTS sera desactive.")
    print("  -> Pour l'installer : pip install pygame --only-binary :all:")
from dotenv import load_dotenv
import agent_model_manager
from config import _NOM_DEFAUT, PAGE_PAR_DEFAUT, VERSION, nom_utilisateur, sans_nom_vide

_JARVIS_CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "jarvis_config.json")

def _charger_config() -> dict:
    """Charge jarvis_config.json ou retourne un dict vide si absent/corrompu."""
    try:
        if os.path.exists(_JARVIS_CONFIG_PATH):
            import json
            with open(_JARVIS_CONFIG_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception:
        pass
    return {}


# Champs qui ne doivent JAMAIS sortir du processus.
_CHAMPS_SECRETS = ("password", "passwd", "mdp", "token", "secret", "api_key",
                   "apikey", "client_secret", "refresh_token", "access_token")


def _sans_secrets(donnees):
    """Copie de `donnees` avec toute valeur sensible remplacee par "".

    Le message `settings_data` envoie la configuration au frontend. Tant que
    tout tournait en local ce n'etait qu'un defaut ; des qu'un tunnel est
    ouvert, cela devient une fuite reseau. Ce filtre est la derniere barriere,
    en plus du deplacement des mots de passe vers .env.
    """
    if isinstance(donnees, dict):
        propre = {}
        for cle, valeur in donnees.items():
            sensible = any(motif in str(cle).lower() for motif in _CHAMPS_SECRETS)
            # Une valeur DEJA masquee est sûre : la reduire à "" ferait croire au
            # panneau de reglages qu'aucune cle n'est configuree.
            if sensible and not _est_masquee(valeur):
                propre[cle] = "" if not isinstance(valeur, (dict, list)) else _sans_secrets(valeur)
            else:
                propre[cle] = _sans_secrets(valeur)
        return propre
    if isinstance(donnees, list):
        return [_sans_secrets(element) for element in donnees]
    return donnees


def _config_pour_hud(config_data=None):
    """
    La configuration telle que le HUD doit la recevoir : le fichier, PLUS ce
    qui n'y est pas ecrit — micros branches, GPU, etat Nemotron, cles masquees.

    POURQUOI CETTE FONCTION EXISTE
    `settings_data` partait de QUATRE endroits et un seul y ajoutait la liste
    des micros. Enregistrer ses reglages passait par un des trois autres : le
    HUD recevait une configuration sans `mic_list`, en concluait « aucun micro
    detecte » et vidait la liste deroulante — juste apres que l'utilisateur y
    ait choisi son micro. Le micro etait pourtant bien enregistre ; seul
    l'affichage mentait. Un seul constructeur, donc un message de meme forme
    quel que soit l'expediteur.
    """
    donnees = dict(config_data if config_data is not None else _charger_config())
    donnees["interface_page"] = donnees.get("interface_page") or PAGE_PAR_DEFAUT

    micros, pyaudio_dispo = [], False
    try:
        if pyaudio:
            pyaudio_dispo = True
            _pa = pyaudio.PyAudio()
            try:
                for _i in range(_pa.get_device_count()):
                    try:
                        _info = _pa.get_device_info_by_index(_i)
                        if _info.get("maxInputChannels", 0) > 0:
                            micros.append({"index": _i,
                                           "name": _info.get("name", "Micro %d" % _i)})
                    except Exception:
                        pass
            finally:
                _pa.terminate()
    except Exception as _e_mic:
        # Enumeration impossible : on le DIT dans le journal plutot que de
        # renvoyer une liste vide, que le HUD lirait comme « aucun micro ».
        print("[MIC] Enumeration des micros impossible : %r" % (_e_mic,))
    donnees["mic_list"] = micros
    donnees["pyaudio_available"] = pyaudio_dispo

    donnees["nemotron_asr_available"] = _nemotron_asr_ok
    donnees["nemotron_asr_enabled"] = NEMOTRON_ASR_ENABLED
    try:
        donnees["gpu_available"] = detecter_gpu_nvidia()
    except Exception:
        donnees["gpu_available"] = False
    if _nemotron_instance:
        try:
            donnees["nemotron_device_info"] = _nemotron_instance.get_device_info()
        except Exception:
            pass

    # Cles API : envoyees MASQUEES. Le panneau doit montrer qu'une cle existe,
    # pas sa valeur — sinon toute personne atteignant le WebSocket repart avec.
    donnees["api_keys"] = {
        nom: _masquer_cle(os.getenv(nom, ""))
        for nom in ("GEMINI_API_KEY", "GROQ_API_KEY", "XAI_API_KEY",
                    "YOUTUBE_API_KEY", "SERPAPI_API_KEY",
                    "ANTHROPIC_API_KEY", "MISTRAL_API_KEY", "OPENAI_API_KEY")
    }
    return _sans_secrets(donnees)


# Caractere de masquage des cles API. Choisi hors alphabet base64/hex : aucune
# vraie cle ne peut le contenir, la detection au retour est donc sans ambiguite.
_MASQUE = "•"


def _masquer_cle(valeur: str) -> str:
    """Renvoie une cle API sous forme masquee, en gardant les 4 derniers caracteres.

    Le panneau de reglages doit montrer QU'UNE cle est configuree sans en
    reveler la valeur. Le frontend reaffiche simplement ce qu'il recoit et le
    renvoie tel quel : `_est_masquee()` reconnait alors le masque et laisse la
    vraie cle intacte. Aucune modification du frontend n'est necessaire.
    """
    if not valeur:
        return ""
    if len(valeur) <= 4:
        return _MASQUE * 8
    return _MASQUE * 8 + valeur[-4:]


def _est_masquee(valeur) -> bool:
    """Vrai si la valeur revient du frontend sans avoir ete modifiee.

    Reconnait aussi un masque ABIME EN TRANSIT. Incident reel du 2026-08-11 :
    un outil a renvoye le masque avec les puces transcodees en '?' par un
    shell mal configure. L'ancien test (presence de _MASQUE) repondait alors
    "ce n'est pas un masque", et la vraie cle API a ete ecrasee par douze
    caracteres inutiles. Un masque abime garde sa forme : huit caracteres
    identiques non alphanumeriques en tete, longueur 8 ou 12.

    Prudence volontaire sur la stricture : cette fonction sert aussi a
    _sans_secrets(). Y classer une VRAIE valeur comme "masquee" la laisserait
    sortir en clair vers le frontend. Les regles ci-dessous ne peuvent jamais
    correspondre a un secret plausible (elles exigent une repetition de
    caracteres non alphanumeriques), et la regle de longueur est
    volontairement placee ailleurs, dans _cle_ecrivable().
    """
    if not isinstance(valeur, str) or not valeur:
        return False
    if _MASQUE in valeur:
        return True
    if len(valeur) in (8, 12):
        tete = valeur[:8]
        if len(set(tete)) == 1 and not tete[0].isalnum():
            return True
    return False


def _cle_ecrivable(nom: str, valeur) -> bool:
    """Garde-fou avant d'ecrire une cle API dans .env.

    Une cle vide est acceptee : c'est un effacement volontaire. Une valeur
    non vide doit ressembler a une vraie cle. Sinon on refuse et on le DIT :
    ecraser une cle valide par une valeur corrompue doit rester impossible,
    et surtout ne jamais se produire en silence.

    Cette regle de longueur ne vit pas dans _est_masquee() a dessein : cette
    derniere sert aussi au filtrage de sortie, ou refuser les valeurs courtes
    ferait fuiter un mot de passe court vers le frontend.
    """
    if not isinstance(valeur, str):
        print(f"[SECURITE] Cle {nom} refusee : type inattendu ({type(valeur).__name__}).")
        return False
    if valeur == "":
        return True
    if len(valeur) < 16:
        print(f"[SECURITE] Cle {nom} refusee : {len(valeur)} caracteres, "
              f"trop court pour une cle valide. Ancienne valeur conservee.")
        return False
    if any(c.isspace() or not c.isprintable() for c in valeur):
        print(f"[SECURITE] Cle {nom} refusee : caracteres invalides "
              f"(espace ou non imprimable). Ancienne valeur conservee.")
        return False
    return True

def _charger_user_name():
    # Delegue a config : une seule lecture du fichier, un seul repli, un seul
    # cache. Cette fonction relisait le JSON de son cote, avec un prenom
    # fige en valeur par defaut — c'est ce doublon qui laissait diverger le nom reel
    # et celui que Bramio prononcait.
    nom = nom_utilisateur()
    return "l'utilisateur" if nom == _NOM_DEFAUT else nom  # ce nom-là va dans les consignes du modèle

def _charger_user_age():
    import json as _j
    try:
        _p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "jarvis_config.json")
        with open(_p, "r", encoding="utf-8") as _f:
            return _j.load(_f).get("user_age", "")
    except Exception:
        return ""

USER_NAME = _charger_user_name()
USER_AGE  = _charger_user_age()

import random
import math
import builtins
try:
    import winreg
except ImportError:                    # macOS, Linux : pas de registre
    from config import ModuleAbsent
    winreg = ModuleAbsent("winreg", "le registre est propre a Windows")
def _get_bat_path():
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "DEMARRER_JARVIS.bat")

def activer_demarrage_windows():
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE)
        bat_path = _get_bat_path()
        winreg.SetValueEx(key, "JARVIS", 0, winreg.REG_SZ, f'"{bat_path}"')
        winreg.CloseKey(key)
        print("[BRAMIO] Démarrage automatique avec Windows activé.")
    except Exception as e:
        print(f"[BRAMIO] Erreur activation démarrage Windows: {e}")

def desactiver_demarrage_windows():
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE)
        winreg.DeleteValue(key, "JARVIS")
        winreg.CloseKey(key)
        print("[BRAMIO] Démarrage automatique avec Windows désactivé.")
    except FileNotFoundError:
        pass
    except Exception as e:
        print(f"[BRAMIO] Erreur désactivation démarrage Windows: {e}")

# --- GLOBALS TTS/AUDIO ---
WEB_LOOP = None
is_speaking = False
speak_volume = 0.0
STOP_PARLER     = False
MIC_MUTED       = False
MIC_NEED_RELOAD = False
MIC_FORCED_INDEX = None  # Index imposé explicitement par l'utilisateur via les paramètres
NEMOTRON_ASR_ENABLED = False
_nemotron_instance = None  # Instance NemotronASR (lazy — chargée à la demande)
_skip_pc_audio = False
historique = []

# ── Gestionnaire de quota journalier Gemini TTS ───────────────────────────────
# Limite officielle : 100 req/jour sur gemini-2.5-flash-preview-tts
# On s'arrête à 90 pour garder une marge de sécurité.
_GEMINI_TTS_QUOTA_MAX  = 90   # seuil préventif (limite réelle = 100/jour)
_GEMINI_TTS_QUOTA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "jarvis_tts_quota.json")

def _tts_quota_charger() -> dict:
    """Charge le compteur de quota depuis le fichier JSON."""
    try:
        if os.path.exists(_GEMINI_TTS_QUOTA_FILE):
            with open(_GEMINI_TTS_QUOTA_FILE, "r", encoding="utf-8") as _f:
                return json.load(_f)
    except Exception:
        pass
    return {"date": "", "count": 0}

def _tts_quota_sauvegarder(data: dict) -> None:
    try:
        with open(_GEMINI_TTS_QUOTA_FILE, "w", encoding="utf-8") as _f:
            json.dump(data, _f)
    except Exception:
        pass

def _tts_quota_verifier() -> bool:
    """
    Retourne True si on peut encore appeler Gemini TTS aujourd'hui.
    Retourne False si le quota journalier est atteint → utiliser Edge TTS.
    """
    import datetime
    data = _tts_quota_charger()
    today = datetime.date.today().isoformat()
    if data.get("date") != today:
        # Nouveau jour → remise à zéro
        data = {"date": today, "count": 0}
        _tts_quota_sauvegarder(data)
    count = data.get("count", 0)
    if count >= _GEMINI_TTS_QUOTA_MAX:
        print(f"[GEMINI TTS] Quota journalier atteint ({count}/{_GEMINI_TTS_QUOTA_MAX}) — Edge TTS activé jusqu'à minuit.")
        return False
    return True

def _tts_quota_incrementer() -> None:
    """Incrémente le compteur de requêtes du jour."""
    import datetime
    data = _tts_quota_charger()
    today = datetime.date.today().isoformat()
    if data.get("date") != today:
        data = {"date": today, "count": 0}
    data["count"] = data.get("count", 0) + 1
    _tts_quota_sauvegarder(data)
    remaining = max(0, _GEMINI_TTS_QUOTA_MAX - data["count"])
    if remaining <= 10:
        print(f"[GEMINI TTS] ⚠ Quota : {data['count']}/{_GEMINI_TTS_QUOTA_MAX} — {remaining} requêtes restantes aujourd'hui.")

async def _gemini_tts_to_file(texte: str, voice_name: str, out_wav: str) -> bool:
    """
    Génère un fichier audio WAV via Gemini AI TTS.
    Retourne True si succès, False sinon (fallback Edge TTS sera effectué).

    Gestion automatique du quota journalier (100 req/jour sur le modèle preview).
    Bascule proprement sur Edge TTS avant d'atteindre la limite.
    """
    # ── 1. Vérification préventive du quota ───────────────────────────────────
    if not _tts_quota_verifier():
        return False  # Edge TTS prendra le relais silencieusement

    try:
        import wave as _wave
        _api_key = os.getenv("GEMINI_API_KEY", "")
        if not _api_key:
            print("[GEMINI TTS] Clé API manquante — fallback Edge TTS")
            return False

        import google.genai as _genai
        from google.genai import types as _gtypes

        _gclient = _genai.Client(api_key=_api_key)

        speech_cfg = _gtypes.SpeechConfig(
            voice_config=_gtypes.VoiceConfig(
                prebuilt_voice_config=_gtypes.PrebuiltVoiceConfig(voice_name=voice_name)
            )
        )

        response = _gclient.models.generate_content(
            model="gemini-2.5-flash-preview-tts",
            contents=texte,
            config=_gtypes.GenerateContentConfig(
                response_modalities=["AUDIO"],
                speech_config=speech_cfg,
            ),
        )

        # Extraire les données audio brutes (PCM 16-bit, 24 000 Hz, mono)
        audio_data = response.candidates[0].content.parts[0].inline_data.data

        # Écrire un fichier WAV valide
        with _wave.open(out_wav, "wb") as wf:
            wf.setnchannels(1)       # mono
            wf.setsampwidth(2)       # 16-bit
            wf.setframerate(24000)   # 24 kHz — fréquence native Gemini TTS
            wf.writeframes(audio_data)

        # ── 2. Incrémenter le compteur uniquement en cas de succès ────────────
        _tts_quota_incrementer()
        print(f"[GEMINI TTS] [OK] Audio généré avec la voix '{voice_name}' — {len(audio_data)} octets")
        return True

    except Exception as e:
        err_str = str(e).lower()
        # ── 3. Gestion spécifique du quota dépassé (429) ─────────────────────
        if "429" in err_str or "resource_exhausted" in err_str or "quota" in err_str:
            # Forcer le compteur à la limite pour éviter de réessayer inutilement
            import datetime
            data = _tts_quota_charger()
            data["date"] = datetime.date.today().isoformat()
            data["count"] = _GEMINI_TTS_QUOTA_MAX
            _tts_quota_sauvegarder(data)
            print("[GEMINI TTS] Quota Google épuisé pour aujourd'hui — Edge TTS activé jusqu'à minuit.")
        else:
            print(f"[GEMINI TTS] [ERREUR] {e} — fallback Edge TTS")
        return False




# ── ANIMATION VISUELLE & SYSTEME DE COMPETENCES AUTONOMES ─────────────────────

def _effet_visuel_iron_man(stop_event):
    """Affiche un effet de défilement de code et logs style Iron Man HUD dans la console et sur l'écran web."""
    import random
    import time

    # Passer l'orbe en état thinking immédiatement pour l'animer à l'écran
    send_web_broadcast_sync({"action": "set_state", "state": "thinking"})

    logs_fictifs = [
        ">>> SYSTEM: ALLOCATING COMPILATION SEGMENT ON CORE_0...",
        ">>> CONNECTING TO GEMINI NEURAL CORRELATOR (MODEL: gemini-3.5-flash)...",
        ">>> ENABLING THINKING MODE (BUDGET: 2048)...",
        ">>> SYNCHRONIZING THOUGHT MATRIX CONSTRAINTS...",
        ">>> HEAP ALLOC: 0x7FFA4C9E0000 [64MB]",
        "[SYSTEM] LOADING LIBRARIES: importlib.util, os, time, sys",
        "[COMPILE] Generating function signature: def executer(texte_utilisateur=None)",
        "[PARSER] Enforcing raw python rules: no markdown tags, pure source...",
        "[COMPILER] Building AST Nodes...",
        "[SYSTEM] COMPILING RESOURCE: plugins/competence_*.py",
        ">>> COMPACTING SOURCE CODE BUFFER...",
        ">>> INJECTING VOICE OUTPUT RETURN STRINGS...",
        ">>> SHIELD POWER STABILITY: 98.4%",
        ">>> SCANNING CORRUPTED SECTORS... OK",
        "[LOG] Dynamic loader thread instantiated.",
        "[INFO] Code integrity check: 100% compliant.",
        "[DEBUG] Temperature: 0.1 | Top-P: 0.95 | Top-K: 40",
    ]
    caracteres = "0123456789ABCDEFghijklmnopqrstuvwxyz[]{}()$#@!*&%^-_=+"

    print("\n\033[93m" + "="*60)
    print("   Bramio — PLUGINS SYSTEM: COMPILING NEW SKILL")
    print("="*60 + "\033[0m\n")

    iteration = 0
    while not stop_event.is_set():
        val = random.random()
        log_texte = ""
        if val < 0.3:
            log_texte = random.choice(logs_fictifs)
            print(f"\033[94m[HUD_LOG] {log_texte}\033[0m")
        elif val < 0.6:
            addr = f"0x{random.randint(0x10000000, 0xFFFFFFFF):X}"
            data = "".join(random.choice(caracteres) for _ in range(40))
            log_texte = f"{addr} : {data}"
            print(f"\033[92m[MATRICE] {log_texte}\033[0m")
        else:
            progress = random.randint(0, 100)
            bar = "=" * (progress // 5) + " " * (20 - (progress // 5))
            log_texte = f"COMPILING: [{bar}] {progress}%"
            print(f"\033[96m[SYSTEM] {log_texte}\033[0m")

        # Toutes les 12 itérations (~500ms), envoyer le log actuel au HUD web pour le défilement
        if iteration % 12 == 0:
            send_web_broadcast_sync({"action": "jarvis_text", "text": f"[HUD] {log_texte}"})

        iteration += 1
        time.sleep(0.04)

    print("\n\033[92m" + "="*60)
    print("   Bramio — SKILL SUCCESSFULLY INTEGRATED")
    print("="*60 + "\033[0m\n")

    # Restaurer l'état d'origine de l'orbe et du texte
    send_web_broadcast_sync({"action": "set_state", "state": "idle"})
    send_web_broadcast_sync({"action": "jarvis_text", "text": "COMPILATION TERMINÉE — COMPÉTENCE CHARGÉE"})


def jarvis_creer_competence(nom_competence: str, description_demande: str) -> str:
    """
    Appelle Gemini-3.5-flash avec thinking activé pour générer une compétence Python autonome.
    Sauvegarde le code généré dans le dossier plugins/ sous competence_<nom>.py.
    """
    import re
    import threading
    import os
    import builtins
    from google.genai import types as _gtypes

    # Valider le client API
    if not hasattr(builtins, "client") or not builtins.client:
        return "Erreur : le client Gemini n'est pas initialisé ou la clé API est invalide."

    nom_formate = re.sub(r'[^a-zA-Z0-9_]', '', nom_competence.lower().replace(" ", "_"))
    dossier_plugins = os.path.join(os.path.dirname(os.path.abspath(__file__)), "plugins")
    if not os.path.exists(dossier_plugins):
        os.makedirs(dossier_plugins, exist_ok=True)

    filename = os.path.join(dossier_plugins, f"competence_{nom_formate}.py")

    # Animation Iron Man
    stop_event = threading.Event()
    thread_anim = threading.Thread(target=_effet_visuel_iron_man, args=(stop_event,), daemon=True)
    thread_anim.start()

    try:
        system_instruction = (
            "Tu es l'agent de génération de compétences autonomes de Bramio.\n"
            "Tu dois écrire du code Python strict, propre et valide.\n\n"
            "RÈGLES CRITIQUES :\n"
            "1. Renvoie UNIQUEMENT le code Python pur. Ne mets AUCUNE balise de code markdown comme ```python ou ```. Pas de texte explicatif en dehors du code.\n"
            "2. Le script doit être entièrement autonome.\n"
            "3. Tu dois obligatoirement implémenter une fonction principale nommée `executer(texte_utilisateur=None)` qui prend un argument optionnel (string) et qui RETOURNE obligatoirement une string (le texte formaté que Bramio lira à voix haute).\n"
            "4. Évite tout appel externe nécessitant des credentials non fournis (clés d'APIs tierces) à moins que ce ne soit faisable via des APIs publiques ou des mocks. Tu peux utiliser des bibliothèques standards ou requests."
        )

        prompt = (
            f"Génère le code complet pour la compétence : '{nom_competence}'.\n"
            f"Objectif de la compétence : {description_demande}\n\n"
            "Écris le code Python pur respectant toutes les règles de structure."
        )

        # Appel Gemini-3.5-flash avec configuration Thinking
        response = builtins.client.models.generate_content(
            model="gemini-3.5-flash",
            contents=prompt,
            config=_gtypes.GenerateContentConfig(
                system_instruction=system_instruction,
                temperature=0.1,
                thinking_config=_gtypes.ThinkingConfig(thinking_budget=2048)
            )
        )

        code_genere = response.text.strip()

        # Nettoyage de sécurité en cas de balises markdown résiduelles
        if code_genere.startswith("```"):
            lines = code_genere.split("\n")
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].startswith("```"):
                lines = lines[:-1]
            code_genere = "\n".join(lines).strip()

        # Écriture du fichier compétence
        with open(filename, "w", encoding="utf-8") as f:
            f.write(code_genere)

        stop_event.set()
        thread_anim.join()

        print(f"[Bramio PLUGINS] Nouvelle compétence écrite dans {filename}")
        return f"La compétence '{nom_competence}' a été générée et installée avec succès. Elle est prête à être exécutée."

    except Exception as e:
        stop_event.set()
        thread_anim.join()
        print(f"[Bramio PLUGINS] Erreur lors de la création de compétence : {e}")
        return f"Désolé {nom_utilisateur()}, la génération de la compétence a échoué. Détail de l'erreur : {e}"


def jarvis_supprimer_competence(nom_competence: str) -> str:
    """Supprime proprement le fichier de compétence ciblée."""
    import re
    import os
    nom_formate = re.sub(r'[^a-zA-Z0-9_]', '', nom_competence.lower().replace(" ", "_"))
    filename = os.path.join(os.path.dirname(os.path.abspath(__file__)), "plugins", f"competence_{nom_formate}.py")

    if os.path.exists(filename):
        try:
            os.remove(filename)
            print(f"[Bramio PLUGINS] Compétence supprimée : {filename}")
            return f"La compétence '{nom_competence}' a été désinstallée et son fichier a été supprimé."
        except Exception as e:
            return f"Erreur lors de la suppression du fichier : {e}"
    else:
        return f"La compétence '{nom_competence}' n'est pas installée."


def executer_competence_vocale(nom_competence: str, texte_recu: str = None) -> str:
    """Importe et exécute dynamiquement la compétence vocale."""
    import re
    import os
    import sys
    import importlib.util

    nom_formate = re.sub(r'[^a-zA-Z0-9_]', '', nom_competence.lower().replace(" ", "_"))
    filename = os.path.join(os.path.dirname(os.path.abspath(__file__)), "plugins", f"competence_{nom_formate}.py")

    if not os.path.exists(filename):
        return f"Désolé {nom_utilisateur()}, la compétence '{nom_competence}' n'est pas disponible."

    # Interrupteur du gestionnaire de compétences. Placé ICI et pas dans
    # l'appelant : la compétence peut être demandée par la voix, par le HUD
    # ou par le modèle, et une extinction qui ne tiendrait qu'à l'interface
    # ne serait qu'un bouton caché — le même raisonnement que
    # catalogue.action_autorisee().
    import plugins_manager
    if not plugins_manager.est_actif(nom_formate):
        return plugins_manager.refus(nom_competence)

    try:
        # Importation à chaud
        module_name = f"plugins.competence_{nom_formate}"
        spec = importlib.util.spec_from_file_location(module_name, filename)
        if spec is None or spec.loader is None:
            return "Impossible de charger la spécification du module."

        module = importlib.util.module_from_spec(spec)
        sys.modules[module_name] = module
        spec.loader.exec_module(module)

        if hasattr(module, "executer"):
            res = module.executer(texte_recu)
            return str(res)
        else:
            return "Erreur : cette compétence ne possède pas de point d'entrée 'executer'."

    except Exception as e:
        print(f"[Bramio PLUGINS] Erreur lors de l'exécution de {nom_competence} : {e}")
        return f"Erreur d'exécution dans la compétence '{nom_competence}' : {e}"



# ── Gemini LIVE TTS (Live API — sans quota journalier) ────────────────────────
# Utilise gemini-2.5-flash-native-audio-latest via le Live API (streaming).
# Aucune limite de 100 req/jour — idéal pour une utilisation intensive.
# Voix disponibles : mêmes que le TTS standard (Fenrir, Puck, Aoede, etc.)

_GEMINI_LIVE_VOICE_MAP = {
    "gemini_live_fenrir": "Fenrir",   # Grave, posé, très humain
    "gemini_live_puck":   "Puck",     # Dynamique, énergique
    "gemini_live_aoede":  "Aoede",    # Naturel, apaisant
    "gemini_live_charon": "Charon",   # Clair, informatif
    "gemini_live_orus":   "Orus",     # Robuste, posé
    "gemini_live_zephyr": "Zephyr",   # Lumineux, expressif
}

async def _gemini_live_tts_to_file(texte: str, voice_name: str, out_wav: str) -> bool:
    """
    Génère un fichier audio WAV via le Gemini Live API.
    Sans quota journalier (facturation à l'usage).
    Retourne True si succès, False sinon (fallback Edge TTS).
    """
    try:
        import wave as _wave
        import google.genai as _genai
        from google.genai import types as _gtypes

        _api_key = os.getenv("GEMINI_API_KEY", "")
        if not _api_key:
            print("[GEMINI LIVE TTS] Clé API manquante — fallback Edge TTS")
            return False

        _gclient = _genai.Client(api_key=_api_key)

        speech_cfg = _gtypes.SpeechConfig(
            voice_config=_gtypes.VoiceConfig(
                prebuilt_voice_config=_gtypes.PrebuiltVoiceConfig(voice_name=voice_name)
            )
        )
        live_config = _gtypes.LiveConnectConfig(
            response_modalities=[_gtypes.Modality.AUDIO],
            speech_config=speech_cfg,
        )

        audio_data = bytearray()
        async with _gclient.aio.live.connect(
            model="gemini-2.5-flash-native-audio-latest",
            config=live_config
        ) as session:
            await session.send(input=texte, end_of_turn=True)
            async for response in session.receive():
                if response.server_content and response.server_content.model_turn:
                    for part in response.server_content.model_turn.parts:
                        if part.inline_data:
                            audio_data.extend(part.inline_data.data)
                if response.server_content and response.server_content.turn_complete:
                    break

        if not audio_data:
            print("[GEMINI LIVE TTS] Aucun audio reçu — fallback Edge TTS")
            return False

        with _wave.open(out_wav, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(24000)
            wf.writeframes(bytes(audio_data))

        print(f"[GEMINI LIVE TTS] [OK] Voix '{voice_name}' — {len(audio_data)} octets")
        return True

    except Exception as e:
        print(f"[GEMINI LIVE TTS] [ERREUR] {e} — fallback Edge TTS")
        return False


async def generer_et_chanter_musique(prompt_utilisateur: str) -> bool:

    """
    Se connecte à l'API Live Connect de Gemini pour générer une chanson chantée en mode audio direct,
    sauvegarde l'audio dans un fichier WAV et le lit via le mixer audio.
    """
    global _skip_pc_audio, speak_volume, STOP_PARLER
    try:
        import wave as _wave
        import google.genai as _genai
        from google.genai import types as _gtypes
        import base64
        import json
        import time
        import math
        import random as _rnd

        _api_key = os.getenv("GEMINI_API_KEY", "")
        if not _api_key:
            print("[MUSIQUE GEN] Clé API manquante.")
            return False

        _gclient = _genai.Client(api_key=_api_key)

        # Consigne créative stricte
        music_prompt = (
            f"Chante une courte chanson (maximum 20 secondes) répondant à la demande : {prompt_utilisateur}. "
            "Chante directement avec une vraie mélodie chantée, du rythme et de l'énergie (sois expressif). "
            "Ne parle pas, ne fais pas d'introduction ni de conclusion parlée. Commence directement à chanter."
        )

        audio_data = bytearray()
        config = _gtypes.LiveConnectConfig(
            response_modalities=[_gtypes.Modality.AUDIO]
        )

        print("[MUSIQUE GEN] Connexion à l'API Gemini Live...")
        async with _gclient.aio.live.connect(model="gemini-2.5-flash-native-audio-latest", config=config) as session:
            print("[MUSIQUE GEN] Session ouverte. Envoi de la demande créative...")
            await session.send(input=music_prompt, end_of_turn=True)

            print("[MUSIQUE GEN] Réception du flux audio...")
            async for response in session.receive():
                if response.server_content:
                    model_turn = response.server_content.model_turn
                    if model_turn:
                        for part in model_turn.parts:
                            if part.inline_data:
                                audio_data.extend(part.inline_data.data)

                if response.server_content and response.server_content.turn_complete:
                    break

        if len(audio_data) == 0:
            print("[MUSIQUE GEN] Aucun audio reçu.")
            return False

        # Sauvegarder l'audio temporaire
        tmp_wav = f"jarvis_chanson_{int(time.time()*1000)}.wav"
        with _wave.open(tmp_wav, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(24000)
            wf.writeframes(audio_data)

        print(f"[MUSIQUE GEN] [OK] Chanson générée avec succès : {tmp_wav} ({len(audio_data)} octets)")

        # Lecture de la chanson
        if _skip_pc_audio:
            # Lecture Mobile (WebSocket)
            if CONNECTED_CLIENTS:
                try:
                    with open(tmp_wav, "rb") as f:
                        audio_b64 = base64.b64encode(f.read()).decode('utf-8')
                    message = json.dumps({"action": "jarvis_audio", "text": "🎵 [Musique générée par Bramio] 🎵", "audio_b64": audio_b64})
                    await asyncio.gather(*[ws.send(message) for ws in CONNECTED_CLIENTS])
                except Exception as e:
                    print(f"[MOBILE] Erreur envoi musique : {e}")
            # Estimer la durée et attendre
            duration = (len(audio_data) / 2) / 24000
            await asyncio.sleep(duration + 1.0)
        elif pygame:
            # Lecture PC (Pygame)
            init_mixer()
            pygame.mixer.music.load(tmp_wav)
            pygame.mixer.music.play()
            while pygame.mixer.music.get_busy():
                if STOP_PARLER:
                    pygame.mixer.music.stop()
                    break
                # Animation de l'orbe
                t_audio = time.time() * 25
                base_vol = 0.5 + 0.3 * math.sin(t_audio) + 0.15 * math.sin(t_audio * 0.7)
                speak_volume = max(0.2, min(1.0, base_vol + _rnd.uniform(-0.15, 0.15)))
                await send_web_volume(speak_volume)
                await asyncio.sleep(0.05)
            # Reset volume
            await send_web_volume(0.0)

        # Supprimer le fichier temporaire après lecture
        try:
            os.remove(tmp_wav)
        except:
            pass

        return True

    except Exception as e:
        print(f"[MUSIQUE GEN] [ERREUR] Erreur : {e}")
        return False

def _retenir_parole(texte):
    """Ce que Bramio dit entre dans sa mémoire de conversation, sauf si c'est déjà sa dernière réplique."""
    if historique and len(historique) > 0:
        dernier_texte_modele = historique[-1].parts[0].text
        if dernier_texte_modele != texte:
            historique.append(types.Content(role="model", parts=[types.Part(text=f"[Information retournée par l'action et énoncée à voix haute]: {texte}")]))


async def parler(texte, memoire=True, apres=None, urgent=False):
    """Dit `texte` (ou l'envoie au canal écrit). Renvoie True si on lui a coupé la parole.

    memoire=False : la parole anticipée découpe une réponse en deux appels, et
    traiter_reponse_ia la retient une seule fois, entière (_retenir_parole).
    apres : tâche parler() de la 1re phrase ; on prépare la voix de la suite
    pendant qu'elle parle, puis on enchaîne (rien si on lui a coupé la parole).
    urgent : dit même pendant un quiz (minuteur, antivirus, micro coupé) ; les autres
    annonces de fond attendent la fin du quiz (annonces.py).
    """
    global is_speaking, speak_volume, STOP_PARLER, _skip_pc_audio, historique

    texte = sans_nom_vide(texte)
    # Dernier filet : un faux appel d'outil du modèle (pseudo-XML) ne part jamais à la voix ni au HUD (appels_outils.py).
    _propre = appels_outils.sans_appels(texte)
    if _propre != texte:
        texte = _propre
        if not texte.strip():
            return False

    texte = annonces.filtrer(texte, EN_REPONSE.get(), urgent, _quiz_en_cours())
    if texte is None:
        print("[ANNONCE] gardée pour après le quiz")
        return False

    # (Ici se trouvait un pansement : deux lignes identiques qui remplacaient
    # le prenom fige par le vrai nom au moment de parler. Il ne rattrapait que la
    # voix — le texte affiche dans le HUD, les journaux et les valeurs
    # renvoyees par les outils gardaient le mauvais nom. La cause est corrigee
    # a la source : plus aucun prenom n'est ecrit en dur.)

    # ENREGISTRER CE QUE Bramio DIT DANS SA MÉMOIRE
    if memoire:
        _retenir_parole(texte)

    # ── Canal ECRIT : livrer le texte entier, d'un bloc, sans le dire ──────
    #
    # Ce qui suit decoupe la reponse en phrases et en envoie UNE A LA FOIS,
    # calee sur la lecture vocale. C'est un affichage de sous-titres : chaque
    # phrase remplace la precedente. Parfait quand Bramio parle.
    #
    # Desastreux pour une question TAPEE : le HUD n'affichait que le premier
    # fragment d'une reponse fouillee, et un bloc de code se serait fait
    # decouper phrase par phrase puis lire a voix haute. Le modele produisait
    # bien la reponse complete — elle n'arrivait jamais entiere au navigateur.
    #
    # On envoie donc le texte integral en un seul message, et on NE SYNTHETISE
    # PAS : lire un bloc de code a voix haute pendant plusieurs minutes n'a
    # aucun interet quand la reponse est deja lisible a l'ecran.
    _sink_discord = DISCORD_SINK.get()
    if _sink_discord is not None:
        _sink_discord.append(texte)
        print(f"[BRAMIO] (canal discord, {len(texte)} caracteres) {texte[:120]}...")
        return

    if CANAL_COURANT.get() == "texte":
        print(f"[BRAMIO] (canal ecrit, {len(texte)} caracteres) {texte[:120]}...")
        await send_web_text(texte)
        await send_web_state("idle")
        return

    # Découpage du texte en phrases pour le TTS fluide (sentence-by-sentence)
    import re
    # Découpage intelligent par ponctuations de fin de phrase
    raw_phrases = [p.strip() for p in re.split(r'(?<=[.!?])\s+', texte) if p.strip()]
    phrases = []
    current_phrase = ""
    for p in raw_phrases:
        if current_phrase:
            # Si la phrase en cours + la nouvelle fait moins de 180 caractères, on les fusionne pour économiser le quota API
            if len(current_phrase) + len(p) < 180:
                current_phrase += " " + p
            else:
                phrases.append(current_phrase)
                current_phrase = p
        else:
            current_phrase = p
    if current_phrase:
        phrases.append(current_phrase)

    if not phrases:
        return

    # Dictionnaires de configuration des voix
    cfg = _charger_config()
    voix_choisie = cfg.get("voice", "male")

    GEMINI_VOICE_MAP = {
        "gemini_fenrir":  "Fenrir",
        "gemini_aoede":   "Aoede",
        "gemini_charon":  "Charon",
        "gemini_kore":    "Kore",
        "gemini_leda":    "Leda",
        "gemini_orus":    "Orus",
        "gemini_puck":    "Puck",
        "gemini_zephyr":  "Zephyr",
    }

    VOICE_MAP = {
        "female":    "fr-FR-DeniseNeural",
        "female2":   "fr-FR-EloiseNeural",
        "female3":   "fr-FR-VivienneMultilingualNeural",
        "female4":   "fr-CA-SylvieNeural",
        "female5":   "fr-CH-ArianeNeural",
        "male":      "fr-FR-HenriNeural",
        "male2":     "fr-FR-RemyMultilingualNeural",
        "male3":     "fr-CA-AntoineNeural",
        "male4":     "fr-CH-FabriceNeural",
        "male5":     "fr-BE-GerardNeural",
        "en_male":   "en-US-BrianMultilingualNeural",
        "en_female": "en-US-EmmaMultilingualNeural",
        "es_male":   "es-ES-AlvaroNeural",
        "es_female": "es-ES-ElviraNeural",
        "it_male":   "it-IT-GiuseppeMultilingualNeural",
        "it_female": "it-IT-ElsaNeural",
        "de_male":   "de-DE-FlorianMultilingualNeural",
        "de_female": "de-DE-SeraphinaMultilingualNeural",
        "pt_male":   "pt-BR-AntonioNeural",
        "pt_female": "pt-BR-ThalitaMultilingualNeural",
    }

    created_files = []

    async def pre_generate(index):
        if index >= len(phrases):
            return None
        phrase = phrases[index]
        phrase_tts = phrase.replace("**", "").replace("*", "").replace("#", "").replace("`", "").strip()
        if not phrase_tts:
            return None

        # Nom de fichier temporaire unique
        import time
        tmp_file = f"jarvis_tts_{int(time.time()*1000)}_{index}.mp3"
        created_files.append(tmp_file)

        try:
            # ── Voix Fish Audio (07/12) ; sans clé ou en panne, on tombe sur Edge plus bas ──
            if voix_choisie == "fish":
                import voix_fish
                if await asyncio.to_thread(voix_fish.vers_fichier, phrase_tts, tmp_file):
                    return tmp_file

            # ── Voix Gemini Live API (sans quota journalier) ──────────────────
            if voix_choisie in _GEMINI_LIVE_VOICE_MAP:
                live_voice_name = _GEMINI_LIVE_VOICE_MAP[voix_choisie]
                tmp_wav = tmp_file.replace(".mp3", ".wav")
                created_files.append(tmp_wav)
                clean_live_text = phrase_tts
                for char in ['"', "'", "«", "»", "\u201c", "\u201d", "-", "—", "–"]:
                    clean_live_text = clean_live_text.replace(char, " ")
                clean_live_text = clean_live_text.replace("?", ".").replace("!", ".").strip()
                ok = await _gemini_live_tts_to_file(clean_live_text, live_voice_name, tmp_wav)
                if ok:
                    return tmp_wav
                # Fallback Edge TTS si Live échoue
                masculines_live = {"gemini_live_fenrir", "gemini_live_puck", "gemini_live_charon", "gemini_live_orus"}
                voice_id = VOICE_MAP.get("male2" if voix_choisie in masculines_live else "female3", "fr-FR-HenriNeural")
                communicate = edge_tts.Communicate(phrase_tts, voice=voice_id)
                await communicate.save(tmp_file)
                return tmp_file

            # ── Voix Gemini TTS standard (quota 90/jour) ──────────────────────
            if voix_choisie in GEMINI_VOICE_MAP:
                gemini_voice_name = GEMINI_VOICE_MAP[voix_choisie]
                tmp_wav = tmp_file.replace(".mp3", ".wav")
                created_files.append(tmp_wav)

                # Nettoyage des dialogues et questions pour éviter les erreurs de classification de l'API Gemini
                clean_gemini_text = phrase_tts
                for char in ['"', "'", "«", "»", "“", "”", "-", "—", "–"]:
                    clean_gemini_text = clean_gemini_text.replace(char, " ")
                clean_gemini_text = clean_gemini_text.replace("?", ".").replace("!", ".").strip()

                ok = await _gemini_tts_to_file(clean_gemini_text, gemini_voice_name, tmp_wav)
                if ok:
                    return tmp_wav

            # Fallback/Default Edge TTS (si Gemini échoue ou si non configuré)
            if voix_choisie.startswith("gemini_"):
                # Pour les voix Gemini, on redirige vers les équivalents Premium (Rémy si masculin, Vivienne si féminin)
                masculines = {"gemini_fenrir", "gemini_charon", "gemini_orus", "gemini_puck",
                              "gemini_live_fenrir", "gemini_live_puck", "gemini_live_charon", "gemini_live_orus"}
                voice_id = VOICE_MAP.get("male2" if voix_choisie in masculines else "female3", "fr-FR-HenriNeural")
            else:
                voice_id = VOICE_MAP.get(voix_choisie, "fr-FR-HenriNeural")

            communicate = edge_tts.Communicate(phrase_tts, voice=voice_id)
            await communicate.save(tmp_file)
            return tmp_file
        except Exception as e:
            print(f"[TTS PREGEN] Erreur phrase {index}: {e}")
        return None

    # Pré-génération de la 1ère phrase. Avec `apres` (parole anticipée), elle se
    # fait PENDANT que la 1re phrase de la réponse est dite : plus de blanc entre les deux.
    premier_fichier = asyncio.ensure_future(pre_generate(0))
    if apres is not None and await apres:
        # On lui a coupé la parole pendant la 1re phrase : on ne dit pas la suite.
        await premier_fichier
        for f in created_files:
            try:
                if os.path.exists(f):
                    os.remove(f)
            except OSError:
                pass
        return True

    is_speaking = True
    oreille.signaler_parole(True, texte)  # ce que l'oreille entend maintenant, c'est sa voix
    await send_web_state("thinking")  # la voix se fabrique encore : « speaking » part quand le son démarre
    speak_volume = 0.0

    try:
        import time
        current_file = await premier_fichier
        # Tâche en arrière-plan pour la 2ème phrase
        next_task = asyncio.create_task(pre_generate(1))

        _texte_complet_imprime = False

        for index, phrase in enumerate(phrases):
            if STOP_PARLER:
                break

            if not current_file:
                # Si l'audio a échoué à se générer, on affiche le texte et on attend un peu pour que l'utilisateur lise

                # Impression synchronisée dans le terminal au moment exact où le texte s'affiche
                if not _texte_complet_imprime:
                    print(f"[BRAMIO] {texte}")
                    _texte_complet_imprime = True

                await send_web_state("speaking")
                await send_web_text(phrase)
                await asyncio.sleep(max(1.5, len(phrase.split()) * 0.35))
                # Préparation de l'itération suivante
                current_file = await next_task
                next_task = asyncio.create_task(pre_generate(index + 2))
                continue

            # 1. Envoyer le texte de la phrase en cours (affichage immédiat synchronisé)
            await send_web_state("speaking")
            await send_web_text(phrase)

            # Impression synchronisée dans le terminal au moment exact où l'audio va se jouer
            if not _texte_complet_imprime:
                print(f"[BRAMIO] {texte}")
                _texte_complet_imprime = True

            # 2. Jouer l'audio
            if _skip_pc_audio:
                # Lecture Mobile (WebSocket)
                print(f"[MOBILE] Envoi audio au mobile : {phrase}")
                if CONNECTED_CLIENTS:
                    try:
                        import base64
                        import json
                        with open(current_file, "rb") as f:
                            audio_b64 = base64.b64encode(f.read()).decode('utf-8')
                        message = json.dumps({"action": "jarvis_audio", "text": phrase, "audio_b64": audio_b64})
                        await asyncio.gather(*[ws.send(message) for ws in CONNECTED_CLIENTS])
                    except Exception as e:
                        print(f"[MOBILE] Erreur envoi audio : {e}")
                # Estimer la durée de lecture sur mobile et attendre
                duration = max(1.5, len(phrase.split()) * 0.38)
                await asyncio.sleep(duration)
            elif pygame:
                # Lecture PC (Pygame)
                init_mixer()
                pygame.mixer.music.load(current_file)
                pygame.mixer.music.play()
                _tour_lecture = 0
                while pygame.mixer.music.get_busy():
                    _tour_lecture += 1
                    if not STOP_PARLER and _tour_lecture % 3 == 0 and oreille.interruption():
                        STOP_PARLER = True  # « stop », « attends », « Bramio » pendant qu'il parle
                    if STOP_PARLER:
                        pygame.mixer.music.stop()
                        break

                    # Simulation d'animation d'orbe vocale réaliste
                    t_audio = time.time() * 20
                    base_vol = 0.4 + 0.3 * math.sin(t_audio) + 0.2 * math.sin(t_audio * 0.5)
                    speak_volume = max(0.1, min(1.0, base_vol + random.uniform(-0.1, 0.1)))
                    await send_web_volume(speak_volume)
                    await asyncio.sleep(0.05)

            # Nettoyer l'audio en cours de lecture
            try:
                if pygame and pygame.mixer.get_init():
                    pygame.mixer.music.unload()
            except:
                pass
            try:
                if os.path.exists(current_file):
                    os.remove(current_file)
            except:
                pass

            # Récupérer la tâche suivante déjà pré-générée en tâche de fond
            current_file = await next_task
            next_task = asyncio.create_task(pre_generate(index + 2))

    except Exception as e:
        print(f"Erreur boucle parler: {e}")
    finally:
        # Nettoyage final
        interrompu   = STOP_PARLER  # lu avant la remise à zéro : la parole anticipée ne dit pas la suite
        speak_volume = 0.0
        is_speaking  = False
        STOP_PARLER  = False
        oreille.signaler_parole(False)
        try:
            if pygame and pygame.mixer.get_init():
                pygame.mixer.music.stop()
                pygame.mixer.music.unload()
        except:
            pass
        # Supprimer tous les fichiers temporaires créés
        for f in created_files:
            try:
                if os.path.exists(f):
                    os.remove(f)
            except:
                pass
        await send_web_state("idle")
    return interrompu

builtins.parler = parler

# Nouveaux modules extraits
from file_manager import *
builtins.resoudre_chemin = resoudre_chemin

from memory_manager import *
from memory_manager import _charger_historique_recent, _sauvegarder_echange_conv

from spotify_controller import *
builtins.spotify_lancer_playlist = spotify_lancer_playlist

from deezer_controller import *
from app_launcher import *
from app_launcher import _fermer_app, _boulot_lancer, _APPS_CATALOGUE, _charger_custom_apps
builtins._APPS_CATALOGUE = _APPS_CATALOGUE
try:
    _charger_custom_apps()
    print("[DÉMARRAGE] Applications personnalisées chargées avec succès.")
except Exception as e:
    print(f"[DÉMARRAGE] Erreur chargement applications personnalisées : {e}")

from google_services import *
from vision_module import *
from sports_web import *
from antivirus_scanner import executer_scan_antivirus
from restaurant_helper import rechercher_restaurants_proches, obtenir_ville_par_ip
import obsidian_helper
from uninstaller_helper import list_installed_programs, scan_file_leftovers, scan_registry_leftovers, run_uninstall_process, clean_leftover_item
from iptv_player import handle_iptv_ws_message

# --- Module de fonctionnalités locales avancées (calculs, conversions, texte, dates) ---
try:
    import jarvis_extras
    _JARVIS_EXTRAS_OK = True
except Exception as _e_extras:
    _JARVIS_EXTRAS_OK = False
    print(f"[AVERTISSEMENT] jarvis_extras.py indisponible — commandes avancées désactivées ({_e_extras}).")

# --- Socle tools/ : outils auto-decouverts (passe 1 de la fusion) ---
try:
    import tools
    _TOOLS_NOMS, _TOOLS_ECHECS = tools.charger_outils()
    _TOOLS_OK = True
    print(f"[TOOLS] {len(_TOOLS_NOMS)} outil(s) auto-decouvert(s) : {', '.join(_TOOLS_NOMS)}")
    for _m, _err in _TOOLS_ECHECS:
        print(f"[AVERTISSEMENT] outil '{_m}' non charge ({_err}).")

    # Chaque outil declenche est annonce aux interfaces. Sans ca, le HUD
    # montre ce que Bramio REPOND sans jamais montrer ce qu'il FAIT : une
    # meteo lue en cache et une meteo appelee en ligne s'affichent pareil.
    # Les echecs passent par le meme canal — un outil qui leve ne se voyait
    # que dans la console, personne ne regarde la console.
    def _annoncer_outil(nom, priorite, mode, ok, ms, detail):
        # Un outil qui leve alimente aussi l'auto-diagnostic : sans ca, la
        # panne ne vit que le temps d'une ligne dans la console.
        if not ok:
            try:
                import auto_diagnostic
                auto_diagnostic.noter_echec_outil(nom, detail)
            except Exception:
                pass
        # send_web_broadcast_sync est defini plus bas dans le fichier :
        # resolution paresseuse, l'observateur n'est appele qu'a l'execution.
        diffuser = globals().get("send_web_broadcast_sync")
        if diffuser is None:
            return
        diffuser({
            "type": "tool_call",
            "nom": nom, "priorite": priorite, "mode": mode,
            "ok": bool(ok), "ms": ms,
            "detail": detail if not ok else "",
        })

    tools.definir_observateur(_annoncer_outil)
except Exception as _e_tools:
    _TOOLS_OK = False
    print(f"[AVERTISSEMENT] socle tools/ indisponible — francais/conversion/traduction desactives ({_e_tools}).")

# --- Boîte à outils locale (2e vague : conversions, temps, maths, texte, fun) ---
try:
    import jarvis_outils
    _JARVIS_OUTILS_OK = True
except Exception as _e_outils:
    _JARVIS_OUTILS_OK = False
    print(f"[AVERTISSEMENT] jarvis_outils.py indisponible — boîte à outils désactivée ({_e_outils}).")

# --- Module en ligne : taux de change réels (appels réseau) ---
try:
    import jarvis_web
    _JARVIS_WEB_OK = True
except Exception as _e_web:
    _JARVIS_WEB_OK = False
    print(f"[AVERTISSEMENT] jarvis_web.py indisponible — taux de change réels désactivés ({_e_web}).")

# --- Hub de messagerie unifiée (IMAP multi-comptes, appels réseau) ---
try:
    import email_hub
    _EMAIL_HUB_OK = True
except Exception as _e_mail:
    _EMAIL_HUB_OK = False
    print(f"[AVERTISSEMENT] email_hub.py indisponible — messagerie unifiée désactivée ({_e_mail}).")

# --- Module musique multi-genres Bramio ---
try:
    from jarvis_music import JarvisMusic as _JarvisMusic, resoudre_genre as _resoudre_genre, GENRES as _MUSIC_GENRES
    _jarvis_music_instance = None  # instancié à la première utilisation
    _JARVIS_MUSIC_OK = True
except ImportError:
    _JARVIS_MUSIC_OK = False
    print("[AVERTISSEMENT] jarvis_music.py introuvable — commandes musicales multi-genres désactivées.")
from ha_config import handle_ha_ws_message
from youtube_api import (
    yt_infos_video, yt_chercher_multi, yt_trending,
    yt_infos_chaine, yt_resumer_video, yt_dernieres_videos,
)
USER_LOCATION_GPS = None
LAST_SHOWN_RESTAURANTS = []

BACKGROUND_TASKS = set()

def lancer_tache_arriere_plan(coro):
    # LOR-9 : le done_callback ne s'execute jamais si la boucle s'est fermee
    # avant la fin de la tache (boucles ephemeres de la voix, main2.py:11946-
    # 11962) : l'entree resterait dans le set pour toujours. On purge les
    # entrees mortes avant d'ajouter, quel que soit le chemin emprunte.
    for _tache in list(BACKGROUND_TASKS):
        if _tache.done() or _tache.get_loop().is_closed():
            BACKGROUND_TASKS.discard(_tache)
    if WEB_LOOP and WEB_LOOP.is_running():
        try:
            return asyncio.run_coroutine_threadsafe(coro, WEB_LOOP)
        except Exception as e:
            print(f"[BRAMIO] Erreur run_coroutine_threadsafe : {e}")
    try:
        loop = asyncio.get_running_loop()
        task = loop.create_task(coro)
        BACKGROUND_TASKS.add(task)
        task.add_done_callback(BACKGROUND_TASKS.discard)
        return task
    except RuntimeError:
        pass

# ── Winget System Upgrade Helpers ──────────────────────────────────────────
def _clean_winget_version(v):
    v = v.strip().lower()
    if v.startswith('v'):
        v = v[1:]
    if v.startswith('.'):
        v = v[1:]
    return v.strip()

def _version_is_greater_or_equal(installed, available):
    inst_clean = _clean_winget_version(installed)
    avail_clean = _clean_winget_version(available)
    if inst_clean == avail_clean:
        return True
    try:
        import re
        inst_parts = [int(x) for x in re.split(r'[^0-9]', inst_clean) if x]
        avail_parts = [int(x) for x in re.split(r'[^0-9]', avail_clean) if x]
        for i in range(max(len(inst_parts), len(avail_parts))):
            p1 = inst_parts[i] if i < len(inst_parts) else 0
            p2 = avail_parts[i] if i < len(avail_parts) else 0
            if p1 > p2:
                return True
            elif p1 < p2:
                return False
        return True
    except Exception:
        pass
    return inst_clean == avail_clean

def lister_mises_a_jour_winget():
    try:
        import subprocess
        res = subprocess.run(["winget", "upgrade"], capture_output=True, text=True, encoding="utf-8", errors="ignore", timeout=20)
        stdout = res.stdout
    except subprocess.TimeoutExpired:
        print("[WINGET] winget upgrade a expiré (timeout).")
        return []
    except Exception as e:
        try:
            res = subprocess.run(["winget", "upgrade"], capture_output=True, text=True, encoding="cp1252", errors="ignore", timeout=20)
            stdout = res.stdout
        except Exception as e2:
            print(f"[WINGET] Erreur d'exécution de winget: {e2}")
            return []

    lines = stdout.splitlines()
    header_idx = -1
    for idx, line in enumerate(lines):
        if "-------------------" in line or "======" in line:
            header_idx = idx - 1
            break

    if header_idx == -1:
        print("[WINGET] Aucun en-tête trouvé ou système déjà à jour.")
        return []

    headers_line = lines[header_idx]

    # Reperage des colonnes, insensible a la casse et bilingue.
    #
    # La version precedente cherchait "ID" en majuscules. winget ecrit "Id".
    # find() echouait, la fonction abandonnait sur « Indexation des colonnes
    # impossible » et renvoyait une liste VIDE — autrement dit « aucune mise
    # a jour disponible », alors que la machine en avait une cinquantaine.
    # Le HUD affichait donc un systeme parfaitement a jour. Une casse.
    #
    # On accepte aussi bien l'en-tete francais qu'anglais : winget suit la
    # langue de Windows, pas celle de Bramio.
    def _colonne(*noms):
        # Limites de mot : chercher "id" nu risquerait de tomber sur les
        # lettres d'une autre colonne. On veut la colonne, pas une syllabe.
        for n in noms:
            m = re.search(r"\b%s\b" % re.escape(n), headers_line, re.IGNORECASE)
            if m:
                return m.start()
        return -1

    idx_id = _colonne("Id")
    idx_ver = _colonne("Version")
    idx_disp = _colonne("Disponible", "Available")
    idx_src = _colonne("Source")

    if idx_id == -1 or idx_ver == -1 or idx_disp == -1 or idx_src == -1:
        print("[WINGET] Indexation des colonnes impossible. En-tete lu : %r" % headers_line[:120])
        return []

    results = []
    for line in lines[header_idx+2:]:
        if not line.strip():
            continue
        if any(term in line.lower() for term in ["mise à niveau", "upgrade", "package", "numéro", "version"]):
            continue

        name = line[:idx_id].strip()
        pkg_id = line[idx_id:idx_ver].strip()
        version = line[idx_ver:idx_disp].strip()
        available = line[idx_disp:idx_src].strip()
        source = line[idx_src:].strip()

        if pkg_id and available:
            if _version_is_greater_or_equal(version, available):
                continue
            results.append({
                "name": name,
                "id": pkg_id,
                "version": version,
                "available": available,
                "source": source
            })

    return results

def run_winget_upgrade_sync(args, loop, websocket_client):
    try:
        import subprocess
        proc = subprocess.Popen(
            args,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding='utf-8',
            bufsize=1,
            errors='ignore'
        )
        for line in proc.stdout:
            text = line.strip()
            if text:
                asyncio.run_coroutine_threadsafe(
                    websocket_client.send(json.dumps({
                        "type": "winget_upgrade_progress",
                        "status": "running",
                        "log": text + "\n"
                    })),
                    loop
                )
        proc.wait()
        asyncio.run_coroutine_threadsafe(
            websocket_client.send(json.dumps({
                "type": "winget_upgrade_progress",
                "status": "complete",
                "returncode": proc.returncode
            })),
            loop
        )
        return proc.returncode == 0
    except Exception as e:
        print(f"[WINGET] Erreur d'exécution de winget upgrade: {e}")
        asyncio.run_coroutine_threadsafe(
            websocket_client.send(json.dumps({
                "type": "winget_upgrade_progress",
                "status": "complete",
                "returncode": -1,
                "log": f"Erreur: {str(e)}\n"
            })),
            loop
        )
        return False

def lancer_recherche_restaurants_background(location, lat, lng, exclure, is_others=False):
    def worker():
        try:
            if WEB_LOOP and WEB_LOOP.is_running():
                asyncio.run_coroutine_threadsafe(send_web_state("searching"), WEB_LOOP)

            results = rechercher_restaurants_proches(location, lat, lng, exclure)

            async def _finaliser():
                try:
                    global LAST_SHOWN_RESTAURANTS
                    if results:
                        for r in results:
                            if r["nom"] not in LAST_SHOWN_RESTAURANTS:
                                LAST_SHOWN_RESTAURANTS.append(r["nom"])
                        if len(LAST_SHOWN_RESTAURANTS) > 18:
                            LAST_SHOWN_RESTAURANTS = LAST_SHOWN_RESTAURANTS[-18:]

                        msg = json.dumps({
                            "type": "show_restaurants",
                            "location": location,
                            "restaurants": results
                        })
                        if CONNECTED_CLIENTS:
                            await asyncio.gather(*[ws.send(msg) for ws in CONNECTED_CLIENTS], return_exceptions=True)
                    else:
                        await parler(f"Désolé {nom_utilisateur()}, je n'ai pas pu trouver de restaurants à proximité.")
                except Exception as e:
                    print(f"[RESTAURANT] Erreur finalisation : {e}")
                finally:
                    await send_web_state("idle")

            if WEB_LOOP and WEB_LOOP.is_running():
                asyncio.run_coroutine_threadsafe(_finaliser(), WEB_LOOP)
        except Exception as err:
            print(f"[RESTAURANT THREAD ERROR] {err}")
            if WEB_LOOP and WEB_LOOP.is_running():
                asyncio.run_coroutine_threadsafe(send_web_state("idle"), WEB_LOOP)

    threading.Thread(target=worker, daemon=True).start()



# --- NVIDIA Nemotron ASR (Canary-1B) : optionnel ---
_nemotron_asr_ok = False
NemotronASR = None

# Détection automatique paresseuse/transparente au démarrage
# (vérification ultra-rapide sans charger les modules torch/nemo pour un boot instantané)
try:
    _model_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models", "canary-1b.nemo")
    _model_exists = os.path.exists(_model_path) and os.path.getsize(_model_path) == 4071127040

    import importlib.util
    _packages_installed = (
        importlib.util.find_spec("torch") is not None and
        importlib.util.find_spec("nemo") is not None
    )
    _nemotron_asr_ok = _model_exists and _packages_installed
except Exception:
    _nemotron_asr_ok = False

_nemotron_install_task = None
_nemotron_uninstall_task = None

def detecter_gpu_nvidia():
    try:
        import subprocess
        res = subprocess.run(["nvidia-smi"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=3)
        if res.returncode == 0:
            return True
    except Exception:
        pass
    return False

def run_pip_install_sync(args, loop, websocket_client, stage, progress):
    try:
        import subprocess
        proc = subprocess.Popen(
            args,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            errors='ignore'
        )
        for line in proc.stdout:
            text = line.strip()
            if text:
                # Envoyer de façon thread-safe au client WebSocket
                asyncio.run_coroutine_threadsafe(
                    websocket_client.send(json.dumps({
                        "type": "nemotron_install_progress",
                        "status": "installing",
                        "stage": stage,
                        "progress": progress,
                        "log": text + "\n"
                    })),
                    loop
                )
        proc.wait()
        return proc.returncode == 0
    except Exception as e:
        print(f"[ASR] Erreur lors de l'exécution de pip: {e}")
        return False

def download_file_sync(url, dest_path, loop, websocket_client, stage, start_progress, end_progress):
    import requests
    import os
    import time

    os.makedirs(os.path.dirname(dest_path), exist_ok=True)
    temp_dest = dest_path + ".tmp"

    try:
        print(f"[ASR] Téléchargement du modèle de {url} vers {dest_path}...")
        response = requests.get(url, stream=True)
        response.raise_for_status()

        total_size = int(response.headers.get('content-length', 0))
        downloaded = 0
        last_update_time = 0

        with open(temp_dest, 'wb') as f:
            for chunk in response.iter_content(chunk_size=1024 * 1024):  # 1MB chunks
                if chunk:
                    f.write(chunk)
                    downloaded += len(chunk)

                    # Limiter le taux d'envoi à environ 2 messages par seconde
                    current_time = time.time()
                    if current_time - last_update_time >= 0.5 or downloaded == total_size:
                        last_update_time = current_time

                        if total_size > 0:
                            pct = downloaded / total_size
                            progress = start_progress + int(pct * (end_progress - start_progress))
                            mb_downloaded = round(downloaded / (1024 * 1024), 1)
                            mb_total = round(total_size / (1024 * 1024), 1)
                            log_text = f"Téléchargement du modèle : {mb_downloaded} Mo / {mb_total} Mo ({round(pct * 100, 1)}%)\r"
                        else:
                            progress = start_progress
                            mb_downloaded = round(downloaded / (1024 * 1024), 1)
                            log_text = f"Téléchargement du modèle : {mb_downloaded} Mo...\r"

                        asyncio.run_coroutine_threadsafe(
                            websocket_client.send(json.dumps({
                                "type": "nemotron_install_progress",
                                "status": "installing",
                                "stage": stage,
                                "progress": progress,
                                "log": log_text
                            })),
                            loop
                        )

        # Saut de ligne final dans les logs
        asyncio.run_coroutine_threadsafe(
            websocket_client.send(json.dumps({
                "type": "nemotron_install_progress",
                "status": "installing",
                "stage": stage,
                "progress": end_progress,
                "log": "\nTéléchargement du modèle terminé avec succès.\n"
            })),
            loop
        )

        if os.path.exists(dest_path):
            os.remove(dest_path)
        os.rename(temp_dest, dest_path)
        return True
    except Exception as e:
        print(f"[ASR] Erreur lors du téléchargement : {e}")
        if os.path.exists(temp_dest):
            try:
                os.remove(temp_dest)
            except Exception:
                pass
        return False

def run_pip_uninstall_sync(args, loop, websocket_client, stage):
    try:
        import subprocess
        proc = subprocess.Popen(
            args,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            errors='ignore'
        )
        for line in proc.stdout:
            text = line.strip()
            if text:
                asyncio.run_coroutine_threadsafe(
                    websocket_client.send(json.dumps({
                        "type": "nemotron_uninstall_progress",
                        "status": "uninstalling",
                        "stage": stage,
                        "progress": 70,
                        "log": text + "\n"
                    })),
                    loop
                )
        proc.wait()
        return proc.returncode == 0
    except Exception as e:
        print(f"[ASR] Erreur lors de l'exécution de pip uninstall: {e}")
        return False

async def installer_dep_nemotron(websocket_client):
    global _nemotron_install_task, _nemotron_asr_ok, NemotronASR
    loop = asyncio.get_running_loop()
    try:
        has_gpu = detecter_gpu_nvidia()
        gpu_str = "avec support GPU CUDA" if has_gpu else "mode CPU uniquement (lent)"
        print(f"[ASR] Début de l'installation automatique des dépendances ({gpu_str})...")

        await websocket_client.send(json.dumps({
            "type": "nemotron_install_progress",
            "status": "started",
            "stage": "Détection du matériel...",
            "progress": 5,
            "log": f"NVIDIA GPU détecté: {has_gpu}\nDébut de l'installation...\n"
        }))

        # 1. Installer PyTorch
        await websocket_client.send(json.dumps({
            "type": "nemotron_install_progress",
            "status": "installing",
            "stage": "Étape 1/3 : Installation de PyTorch...",
            "progress": 10,
            "log": "Lancement de l'installation de PyTorch...\n"
        }))

        import sys
        if has_gpu:
            pip_args = [sys.executable, "-m", "pip", "install", "torch", "torchaudio", "--index-url", "https://download.pytorch.org/whl/cu124"]
        else:
            pip_args = [sys.executable, "-m", "pip", "install", "torch", "torchaudio"]

        success = await loop.run_in_executor(
            None,
            run_pip_install_sync,
            pip_args,
            loop,
            websocket_client,
            "Étape 1/3 : Installation de PyTorch...",
            20
        )

        if not success:
            raise Exception("L'installation de PyTorch a échoué. Veuillez consulter les logs.")

        # 2. Installer NeMo Toolkit
        await websocket_client.send(json.dumps({
            "type": "nemotron_install_progress",
            "status": "installing",
            "stage": "Étape 2/3 : Installation de NeMo Toolkit...",
            "progress": 40,
            "log": "\nPyTorch installé avec succès.\nLancement de l'installation de NeMo Toolkit (ASR)...\n"
        }))

        if has_gpu:
            pip_args = [sys.executable, "-m", "pip", "install", "nemo_toolkit[asr]", "--extra-index-url", "https://download.pytorch.org/whl/cu124"]
        else:
            pip_args = [sys.executable, "-m", "pip", "install", "nemo_toolkit[asr]"]
        success = await loop.run_in_executor(
            None,
            run_pip_install_sync,
            pip_args,
            loop,
            websocket_client,
            "Étape 2/3 : Installation de NeMo Toolkit...",
            50
        )

        if not success:
            raise Exception("L'installation de NeMo Toolkit a échoué. Veuillez consulter les logs.")

        # 3. Télécharger le modèle canary-1b.nemo
        await websocket_client.send(json.dumps({
            "type": "nemotron_install_progress",
            "status": "installing",
            "stage": "Étape 3/3 : Téléchargement du modèle Canary-1B (~4 Go)...",
            "progress": 65,
            "log": "\nNeMo Toolkit installé.\nLancement du téléchargement du modèle local Canary-1B (~4 Go)...\n"
        }))

        dest_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models", "canary-1b.nemo")
        # Vérification si le modèle est déjà présent et valide
        if os.path.exists(dest_path) and os.path.getsize(dest_path) == 4071127040:
            await websocket_client.send(json.dumps({
                "type": "nemotron_install_progress",
                "status": "installing",
                "stage": "Étape 3/3 : Téléchargement du modèle Canary-1B...",
                "progress": 90,
                "log": "Le modèle est déjà présent localement (taille vérifiée). Étape ignorée.\n"
            }))
        else:
            url = "https://huggingface.co/nvidia/canary-1b/resolve/main/canary-1b.nemo"
            success = await loop.run_in_executor(
                None,
                download_file_sync,
                url,
                dest_path,
                loop,
                websocket_client,
                "Étape 3/3 : Téléchargement du modèle Canary-1B...",
                65,
                90
            )
            if not success:
                raise Exception("Le téléchargement du modèle Canary-1B a échoué.")

        # 4. Finalisation et vérification des imports
        await websocket_client.send(json.dumps({
            "type": "nemotron_install_progress",
            "status": "installing",
            "stage": "Vérification de l'installation...",
            "progress": 95,
            "log": "Vérification de la compatibilité des importations...\n"
        }))

        import importlib
        try:
            try:
                import pyarrow.dataset
            except ImportError:
                pass

            import torch
            torch_lib_dir = os.path.join(os.path.dirname(torch.__file__), "lib")
            if os.path.exists(torch_lib_dir) and hasattr(os, "add_dll_directory"):
                os.add_dll_directory(torch_lib_dir)

            import nemo.collections.asr as nemo_asr
            import nemotron_asr
            importlib.reload(nemotron_asr)
            _is_installed = nemotron_asr.NemotronASR.is_nemo_installed()
            _model_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models", "canary-1b.nemo")
            _nemotron_asr_ok = _is_installed and os.path.exists(_model_path) and os.path.getsize(_model_path) == 4071127040
            NemotronASR = nemotron_asr.NemotronASR
        except Exception as e:
            raise Exception(f"Erreur d'importation après installation : {e}")

        if _nemotron_asr_ok:
            await websocket_client.send(json.dumps({
                "type": "nemotron_install_progress",
                "status": "success",
                "stage": "Installation terminée avec succès !",
                "progress": 100,
                "log": "Félicitations ! NVIDIA Nemotron ASR est prêt à l'emploi.\n"
            }))
            print("[ASR] Installation automatique terminée avec succès.")
            result_state = {
                "type": "nemotron_asr_state",
                "enabled": False,
                "gpu_available": has_gpu,
                "warnings": [],
                "error": None
            }
            if CONNECTED_CLIENTS:
                await asyncio.gather(*[ws.send(json.dumps(result_state)) for ws in CONNECTED_CLIENTS], return_exceptions=True)
        else:
            raise Exception("L'installation a réussi mais NeMo n'est toujours pas importable.")

    except Exception as e:
        error_msg = str(e)
        print(f"[ASR] ✖ Échec installation automatique : {error_msg}")

        manual_guide = (
            f"\n[ERREUR] {error_msg}\n\n"
            "=======================================================================\n"
            "                 GUIDE D'INSTALLATION MANUELLE DE NEMOTRON\n"
            "=======================================================================\n"
            "Si l'installation automatique a échoué, vous pouvez l'installer manuellement :\n\n"
            "1. Créez le dossier 'models' s'il n'existe pas, à la racine du projet Bramio :\n"
            "   -> Dossier cible : [chemin_jarvis]/models\n\n"
            "2. Téléchargez le fichier du modèle Canary-1B (~4 Go) depuis Hugging Face :\n"
            "   -> URL : https://huggingface.co/nvidia/canary-1b/resolve/main/canary-1b.nemo\n"
            "   -> Enregistrez-le sous le nom EXACT : canary-1b.nemo\n"
            "   -> Déplacez-le dans le dossier 'models' créé ci-dessus.\n\n"
            "3. Ouvrez une invite de commande (CMD) dans le dossier racine de Bramio :\n"
            "   a) Activez le venv local et installez PyTorch :\n"
            "      - Pour support GPU NVIDIA CUDA (Recommandé si vous avez un GPU Nvidia):\n"
            "        .\\venv\\Scripts\\python.exe -m pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu124\n"
            "      - Pour CPU uniquement :\n"
            "        .\\venv\\Scripts\\python.exe -m pip install torch torchaudio\n"
            "   b) Installez le package NeMo Toolkit :\n"
            "      .\\venv\\Scripts\\python.exe -m pip install nemo_toolkit[asr]\n\n"
            "4. Relancez Bramio. Le système détectera automatiquement l'installation !\n"
            "=======================================================================\n"
        )

        await websocket_client.send(json.dumps({
            "type": "nemotron_install_progress",
            "status": "error",
            "stage": "Échec de l'installation",
            "progress": 0,
            "log": manual_guide
        }))
    finally:
        _nemotron_install_task = None

async def desinstaller_dep_nemotron(websocket_client):
    global _nemotron_uninstall_task, _nemotron_asr_ok, NemotronASR, NEMOTRON_ASR_ENABLED, _nemotron_instance
    loop = asyncio.get_running_loop()
    try:
        print("[ASR] Début de la désinstallation de Nemotron ASR...")

        # 1. Arrêter Nemotron
        NEMOTRON_ASR_ENABLED = False
        if _nemotron_instance:
            print("[ASR] Libération de l'instance Nemotron...")
            await asyncio.to_thread(_nemotron_instance.liberer)
            _nemotron_instance = None

        await websocket_client.send(json.dumps({
            "type": "nemotron_uninstall_progress",
            "status": "started",
            "stage": "Désinstallation en cours...",
            "progress": 5,
            "log": "Modèle arrêté et libéré.\n"
        }))

        # 2. Supprimer le fichier de modèle
        dest_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models", "canary-1b.nemo")
        if os.path.exists(dest_path):
            await websocket_client.send(json.dumps({
                "type": "nemotron_uninstall_progress",
                "status": "uninstalling",
                "stage": "Étape 1/2 : Suppression du modèle...",
                "progress": 20,
                "log": f"Suppression du modèle local (~4 Go) à {dest_path}...\n"
            }))
            try:
                os.remove(dest_path)
                # Supprimer le dossier models s'il est vide
                models_dir = os.path.dirname(dest_path)
                if os.path.exists(models_dir) and not os.listdir(models_dir):
                    os.rmdir(models_dir)
                await websocket_client.send(json.dumps({
                    "type": "nemotron_uninstall_progress",
                    "status": "uninstalling",
                    "stage": "Étape 1/2 : Suppression du modèle...",
                    "progress": 40,
                    "log": "Fichier du modèle supprimé.\n"
                }))
            except Exception as e:
                await websocket_client.send(json.dumps({
                    "type": "nemotron_uninstall_progress",
                    "status": "uninstalling",
                    "stage": "Étape 1/2 : Suppression du modèle...",
                    "progress": 40,
                    "log": f"Avertissement lors de la suppression du modèle : {e}\n"
                }))
        else:
            await websocket_client.send(json.dumps({
                "type": "nemotron_uninstall_progress",
                "status": "uninstalling",
                "stage": "Étape 1/2 : Suppression du modèle...",
                "progress": 40,
                "log": "Aucun modèle local trouvé à supprimer.\n"
            }))

        # 3. Désinstaller les dépendances pip
        await websocket_client.send(json.dumps({
            "type": "nemotron_uninstall_progress",
            "status": "uninstalling",
            "stage": "Étape 2/2 : Désinstallation des packages...",
            "progress": 50,
            "log": "Lancement de la désinstallation de nemo-toolkit, torch et torchaudio...\n"
        }))

        import sys
        pip_args = [sys.executable, "-m", "pip", "uninstall", "-y", "nemo-toolkit", "torch", "torchaudio"]

        success = await loop.run_in_executor(
            None,
            run_pip_uninstall_sync,
            pip_args,
            loop,
            websocket_client,
            "Étape 2/2 : Désinstallation des packages..."
        )

        if not success:
            await websocket_client.send(json.dumps({
                "type": "nemotron_uninstall_progress",
                "status": "uninstalling",
                "stage": "Étape 2/2 : Désinstallation des packages...",
                "progress": 85,
                "log": "Désinstallation pip incomplète ou terminée avec des avertissements.\n"
            }))
        else:
            await websocket_client.send(json.dumps({
                "type": "nemotron_uninstall_progress",
                "status": "uninstalling",
                "stage": "Étape 2/2 : Désinstallation des packages...",
                "progress": 85,
                "log": "Packages pip désinstallés avec succès.\n"
            }))

        # 4. Finalisation
        await websocket_client.send(json.dumps({
            "type": "nemotron_uninstall_progress",
            "status": "uninstalling",
            "stage": "Finalisation...",
            "progress": 90,
            "log": "Mise à jour de la configuration de Bramio...\n"
        }))

        _nemotron_asr_ok = False
        NemotronASR = None
        _sauvegarder_config({"nemotron_asr_enabled": False})

        await websocket_client.send(json.dumps({
            "type": "nemotron_uninstall_progress",
            "status": "success",
            "stage": "Désinstallation terminée avec succès !",
            "progress": 100,
            "log": "Désinstallation terminée. Retour au mode Google Speech Recognition.\n"
        }))
        print("[ASR] Désinstallation automatique terminée avec succès.")

        result_state = {
            "type": "nemotron_asr_state",
            "enabled": False,
            "gpu_available": detecter_gpu_nvidia(),
            "warnings": [],
            "error": None
        }
        if CONNECTED_CLIENTS:
            await asyncio.gather(*[ws.send(json.dumps(result_state)) for ws in CONNECTED_CLIENTS], return_exceptions=True)

    except Exception as e:
        print(f"[ASR] ✖ Échec désinstallation automatique : {e}")
        await websocket_client.send(json.dumps({
            "type": "nemotron_uninstall_progress",
            "status": "error",
            "stage": "Échec de la désinstallation",
            "progress": 0,
            "log": f"\n[ERREUR] {str(e)}\n"
        }))
    finally:
        _nemotron_uninstall_task = None

# module_ou_substitut et non `import` : sur Linux sans tkinter,
# `import pyautogui` leve SystemExit — qui n'herite PAS de Exception et
# tue donc le processus meme entoure d'un try/except Exception. Mesure sur
# Ubuntu 26.04 : Bramio mourait a cette ligne, sans un mot.
from config import module_ou_substitut as _module_ou_substitut
pyautogui = _module_ou_substitut("pyautogui", "pyautogui exige un affichage graphique ; sur Linux il reclame aussi tkinter (sudo apt install python3-tk)")
import webbrowser


def _ouvrir_url(url, new=2):
    """
    Passage oblige pour toute ouverture de page.

    main2 appelait webbrowser.open a quinze endroits. Poser un controle a
    chacun garantissait d'en oublier un — et un garde-fou contourne a un seul
    endroit ne protege de rien.

    Si garde_fous manque, on ouvre quand meme : empecher Bramio d'afficher une
    page parce qu'un module de securite est absent serait une panne, pas une
    protection.
    """
    try:
        import garde_fous
        return garde_fous.ouvrir_url(url, new)
    except Exception:
        return webbrowser.open(url, new)


def _garde_web(url, nature):
    """
    (autorise, raison) pour une action d'ECRITURE sur une page.

    Bloquant : interroge le titre de la fenetre au premier plan. A appeler
    par asyncio.to_thread depuis un handler async, jamais directement.

    Autorise si garde_fous manque, et le journalise : une protection absente
    ne doit pas se transformer en refus permanent.
    """
    try:
        import garde_fous
        return garde_fous.verifier_action_web(url, nature)
    except Exception as e:
        print(f"[GARDE] controle impossible, action laissee passer : {e!r}")
        return True, ""


import subprocess
import requests
import time
import pickle
import json
import re
import shutil
from pathlib import Path
from datetime import datetime
# --- PyAudio (micro/reconnaissance vocale) : optionnel ---
try:
    import pyaudio
except ImportError:
    pyaudio = None
    print("[AVERTISSEMENT] pyaudio non installe — le micro sera desactive.")
    print("  -> Pour l'installer : pip install pipwin && pipwin install pyaudio")
import websockets
from PIL import Image
from openai import OpenAI
import uuid
import base64
import io
try:
    import cv2
except ImportError:
    cv2 = None

try:
    import psutil
except ImportError:
    psutil = None

try:
    import anthropic as _anthropic_lib
except ImportError:
    _anthropic_lib = None

import ctypes
from ctypes import wintypes
from config import api_windows
user32 = api_windows("user32")   # substitut explicite hors Windows
# Google APIs (Gmail, Drive, Calendar) : optionnels
try:
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build
    _google_apis_ok = True
except ImportError:
    _google_apis_ok = False
    Credentials = None
    InstalledAppFlow = None
    Request = None
    build = None
    print("[AVERTISSEMENT] google-auth-oauthlib non installe — Gmail/Drive/Calendar desactives.")
    print("  -> Pour l'installer : pip install google-auth-oauthlib google-api-python-client")

# --- pycaw (volume systeme Windows) : optionnel ---
try:
    from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
    from comtypes import CLSCTX_ALL
    _pycaw_ok = True
except ImportError:
    _pycaw_ok = False

# --- screen-brightness-control : optionnel ---
try:
    import screen_brightness_control as _sbc
    _sbc_ok = True
except ImportError:
    _sbc = None
    _sbc_ok = False

# --- PyWebView (fenetre native) : optionnel ---

try:
    import webview
    _WEBVIEW_OK = True
except ImportError:
    webview = None
    _WEBVIEW_OK = False

_WEBVIEW_WINDOW = None  # référence globale à la fenêtre pywebview

# --- CONFIGURATION VERSION & MAJ ---
CURRENT_VERSION = "9.0"
# Ancien canal de mise a jour. Remplace par maj.py, qui interroge les
# publications GitHub. Conserve vide pour ne rien casser qui le lirait.
UPDATE_JSON_URL = ""
DERNIERE_MAJ_INFO = None  # Stocke l'info si une MAJ est détectée

# Chargement des variables d'environnement
load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))
# JARVIS_SERVEUR=1 (installer_serveur.sh) : machine toujours allumee, sans ecran ni micro. Pas de fenetre, pas
# d'extinction quand la page se ferme, et rien d'ouvert sur le Wi-Fi : on y entre par « tailscale serve ».
MODE_SERVEUR = os.environ.get("JARVIS_SERVEUR") == "1"

def get_local_ip():
    import socket
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"

LOCAL_IP = get_local_ip()

GEMINI_API_KEY       = ""
YOUTUBE_API_KEY      = ""
XAI_API_KEY          = ""
SERPAPI_API_KEY      = ""
GROQ_API_KEY         = ""
ANTHROPIC_API_KEY    = ""
MISTRAL_API_KEY      = ""
SPOTIFY_MUSIQUE_URI  = os.getenv("SPOTIFY_MUSIQUE_URI", "")
builtins.SPOTIFY_MUSIQUE_URI = SPOTIFY_MUSIQUE_URI
YOUTUBE_MUSIQUE_URL  = os.getenv("YOUTUBE_MUSIQUE_URL", "")
builtins.YOUTUBE_MUSIQUE_URL = YOUTUBE_MUSIQUE_URL

def _charger_musique_lien() -> str:
    try:
        import json as _j
        _p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "jarvis_config.json")
        with open(_p, "r", encoding="utf-8") as _f:
            return _j.load(_f).get("musique_lien", "")
    except Exception:
        return ""

MUSIQUE_LIEN_PERSO = _charger_musique_lien()

# Validateur universel — une clé non renseignée = placeholder = agent ignoré
_API_PLACEHOLDERS = frozenset({"VOTRE_CLE_ICI", "Votre ID", "votre_id",
                                "VOTRE_TOKEN_ICI", "votre_token_ici", ""})
def _cle_valide(key):
    return bool(key) and str(key).strip() not in _API_PLACEHOLDERS

import builtins
builtins._cle_valide = _cle_valide

# Configuration domotique, météo et entités Home Assistant
from ha_config import (
    HA_URL, HA_HEADERS,
    VILLE_PAR_DEFAUT, LAT_PAR_DEFAUT, LON_PAR_DEFAUT,
    PIECES_LUMIERES, PIECES_PRISES, PIECES_CAPTEURS, PIECES_HUMIDITE,
    HA_TARIFS, APPAREILS_ENERGIE, APPAREILS_BATTERIE,
    COULEURS_MAP, CODES_METEO,
    ha_appeler_service, ha_get_etat, ha_get_calendrier, ha_entite_existe,
    ha_lumiere, ha_interrupteur, ha_thermostat, ha_scene, ha_verrou,
    geocoder_ville, jour_demande, get_meteo_actuelle,get_meteo_ha, get_alertes_meteo,
    get_meteo_structuree,
)

gemini_actif = False
omniroute_client = None
# Route Omniroute dédiée à Bramio (gemini-2.5-pro → llama-3.3-70b → grok-3 …),
# vérifiée fonctionnelle. Surchargeable via EXTRA_LLM_1_MODEL dans .env.
OMNIROUTE_MODEL = "jarvis-auto-fallback"
# Dernier recours si la route dédiée disparaît : une route PRÉCISE qui répond bien en chat. 14/11/2026 : « auto/best-chat »
# choisissait au hasard, parfois schematron-v2-turbo (extraction JSON : réponses {"message": …} absurdes, Bramio muet).
# Pas « gemini/… » : la route Gemini d'Omniroute passe par cliproxy (127.0.0.1:8317), un binaire Linux qui ne peut pas tourner ici
# (ECONNREFUSED, 5 relances = 25 s perdues à chaque question).
# 03/12 : « groq/openai/gpt-oss-120b » d'Omniroute passe aussi par 127.0.0.1:8317 (mort). auto/best-coding-fast répond (3,3 s) ;
# une réponse en pur JSON d'un modèle d'extraction est déjà écartée par json_message_seul.
OMNIROUTE_FALLBACK = "auto/best-coding-fast"
_ROUTE_OMNI_EN_PANNE_JUSQUA = 0.0  # demander_omniroute saute la route dédiée jusqu'à cet instant après une panne
client = None
grok_client = None
groq_client = None
anthropic_client = None
mistral_client = None

def _sauvegarder_env(data: dict) -> None:
    """Met à jour le fichier .env et met à jour os.environ en temps réel."""
    env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    lines = []
    existing_keys = {}
    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
        for idx, line in enumerate(lines):
            line_strip = line.strip()
            if line_strip and not line_strip.startswith("#") and "=" in line_strip:
                key, _ = line_strip.split("=", 1)
                existing_keys[key.strip()] = idx

    for key, value in data.items():
        os.environ[key] = str(value)
        line_content = f"{key}={value}\n"
        if key in existing_keys:
            lines[existing_keys[key]] = line_content
        else:
            if lines and not lines[-1].endswith("\n"):
                lines[-1] = lines[-1] + "\n"
            lines.append(line_content)
            existing_keys[key] = len(lines) - 1

    try:
        with open(env_path, "w", encoding="utf-8") as f:
            f.writelines(lines)
        print(f"[CONFIG ENV] .env mis à jour avec : {list(data.keys())}")
    except Exception as e:
        print(f"[CONFIG ENV] Erreur écriture .env : {e}")

def recharger_clients_ia():
    global GEMINI_API_KEY, YOUTUBE_API_KEY, XAI_API_KEY, SERPAPI_API_KEY, GROQ_API_KEY, ANTHROPIC_API_KEY, MISTRAL_API_KEY, OPENAI_API_KEY
    global gemini_actif, client, grok_client, groq_client, anthropic_client, mistral_client, openai_client

    from dotenv import load_dotenv
    load_dotenv(override=True)

    GEMINI_API_KEY    = os.getenv("GEMINI_API_KEY", "")
    YOUTUBE_API_KEY   = os.getenv("YOUTUBE_API_KEY", "")
    XAI_API_KEY       = os.getenv("XAI_API_KEY", "")
    SERPAPI_API_KEY   = os.getenv("SERPAPI_API_KEY", "")
    GROQ_API_KEY      = os.getenv("GROQ_API_KEY", "")
    ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
    MISTRAL_API_KEY   = os.getenv("MISTRAL_API_KEY", "")
    OPENAI_API_KEY    = os.getenv("OPENAI_API_KEY", "")

    cfg = _charger_config()
    gemini_enabled    = cfg.get("api_gemini_enabled", True)
    groq_enabled      = cfg.get("api_groq_enabled", True)
    grok_enabled      = cfg.get("api_grok_enabled", True)
    anthropic_enabled = cfg.get("api_anthropic_enabled", True)
    mistral_enabled   = cfg.get("api_mistral_enabled", True)
    openai_enabled    = cfg.get("api_openai_enabled", True)

    gemini_key_to_use = GEMINI_API_KEY if gemini_enabled else ""
    groq_key_to_use   = GROQ_API_KEY if groq_enabled else ""
    grok_key_to_use   = XAI_API_KEY if grok_enabled else ""
    anthropic_key_to_use = ANTHROPIC_API_KEY if anthropic_enabled else ""
    mistral_key_to_use = MISTRAL_API_KEY if mistral_enabled else ""
    openai_key_to_use  = OPENAI_API_KEY if openai_enabled else ""

    gemini_actif = _cle_valide(gemini_key_to_use)
    if gemini_actif:
        import google.genai as _genai
        client = _genai.Client(api_key=gemini_key_to_use)
        builtins.client = client
    else:
        client = None
        builtins.client = None

    if _cle_valide(grok_key_to_use):
        grok_client = OpenAI(api_key=grok_key_to_use, base_url="https://api.x.ai/v1")
    else:
        grok_client = None

    if _cle_valide(groq_key_to_use):
        groq_client = OpenAI(api_key=groq_key_to_use, base_url="https://api.groq.com/openai/v1")
    else:
        groq_client = None

    if _anthropic_lib and _cle_valide(anthropic_key_to_use):
        anthropic_client = _anthropic_lib.Anthropic(api_key=anthropic_key_to_use)
    else:
        anthropic_client = None

    if _cle_valide(mistral_key_to_use):
        mistral_client = OpenAI(api_key=mistral_key_to_use, base_url="https://api.mistral.ai/v1")
    else:
        mistral_client = None

    if _cle_valide(openai_key_to_use):
        openai_client = OpenAI(api_key=openai_key_to_use)
    else:
        openai_client = None

    # ── Omniroute (routeur local compatible OpenAI) ──────────────────────────
    # Déjà utilisé par project_builder.py ; on l'expose aussi au cerveau
    # principal pour pouvoir le choisir depuis le menu « Agent IA ».
    global omniroute_client, OMNIROUTE_MODEL
    _omni_key = os.getenv("EXTRA_LLM_1_KEY", "")
    _omni_url = os.getenv("EXTRA_LLM_1_URL", "http://localhost:20128/v1")
    OMNIROUTE_MODEL = os.getenv("EXTRA_LLM_1_MODEL", OMNIROUTE_FALLBACK) or OMNIROUTE_FALLBACK
    if _cle_valide(_omni_key):
        # max_retries=0 : OmniRoute fait déjà ses propres replis ; les 2 relances du client doublaient l'attente d'un 502.
        omniroute_client = OpenAI(api_key=_omni_key, base_url=_omni_url, max_retries=0)
    else:
        omniroute_client = None

    print("[IA CLIENTS] Clients IA rechargés dynamiquement.")

# Lancement initial des clients
recharger_clients_ia()

MODELS_LIST     = ["gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-1.5-flash", "gemini-2.5-pro", "gemini-2.0-flash-exp"]
CHOSEN_MODELS   = agent_model_manager.load_chosen_models()

import builtins
builtins.client = client
builtins.CHOSEN_MODELS = CHOSEN_MODELS

# Ollama (LLMs locaux — fallback 100% offline)
OLLAMA_URL      = agent_model_manager.OLLAMA_URL
OLLAMA_MODELS   = ["mistral:instruct", "mistral", "llama3:8b", "llama3", "gemma4"]


# ══════════════════════════════════════════════════════════════
#  GESTIONNAIRE DE QUOTAS API — Failover automatique
# ══════════════════════════════════════════════════════════════

class _QuotaExceededError(Exception):
    """Levée quand une API signale un quota ou rate-limit épuisé."""
    pass

class APIQuotaManager:
    """
    Gère le cooldown des APIs quand leur quota est épuisé.
    Détecte automatiquement les erreurs 429 / resource_exhausted / rate_limit.
    """

    # Durée de cooldown par API (secondes)
    COOLDOWNS = {
        "claude"  : 60,
        "gemini"  : 60,
        "grok"    : 60,
        "groq"    : 30,
        "mistral" : 60,
        "openai"  : 60,
        "mistral" : 30,
        "ollama"  : 10,
    }

    # Mots-clés indiquant un quota épuisé (insensible à la casse)
    QUOTA_KEYWORDS = [
        "429", "quota", "rate limit", "rate_limit", "ratelimit",
        "too many requests", "resource_exhausted", "resource exhausted",
        "exceeded", "tokens per", "requests per", "rateLimitExceeded",
        "quota_exceeded", "RATE_LIMIT_EXCEEDED", "insufficient_quota",
        "context_length_exceeded",
    ]

    def __init__(self):
        from datetime import datetime, timedelta
        self._datetime   = datetime
        self._timedelta  = timedelta
        self._cooldowns  = {}   # {api_name: datetime_disponible}
        self._hit_count  = {}   # {api_name: nb_fois_quota_atteint}

    def is_quota_error(self, error: Exception) -> bool:
        """Retourne True si l'erreur est liée à un quota/rate-limit."""
        err_str = str(error).lower()
        return any(kw.lower() in err_str for kw in self.QUOTA_KEYWORDS)

    def is_available(self, api_name: str) -> bool:
        """Retourne True si l'API est disponible (pas en cooldown)."""
        if api_name not in self._cooldowns:
            return True
        return self._datetime.now() >= self._cooldowns[api_name]

    def mark_quota_exceeded(self, api_name: str) -> None:
        """Place une API en cooldown après un quota épuisé."""
        duration = self.COOLDOWNS.get(api_name, 60)
        self._cooldowns[api_name] = self._datetime.now() + self._timedelta(seconds=duration)
        self._hit_count[api_name] = self._hit_count.get(api_name, 0) + 1
        print(f"[QUOTA] ⚠ {api_name.upper()} quota atteint — cooldown {duration}s "
              f"(total: {self._hit_count[api_name]} fois)")

    PANNE = 600  # s : un cerveau en panne (502, modèle introuvable) n'est plus réessayé avant 10 min

    def mark_failed(self, api_name: str) -> None:
        """Panne, pas un quota : même mise à l'écart, plus longue. Appelée par demander_omniroute et
        l'appel OpenAI depuis toujours, mais n'existait pas : l'AttributeError était avalée et le
        cerveau cassé (combo OmniRoute en 502 depuis le 08/10) coûtait ~4 s à CHAQUE question."""
        self._cooldowns[api_name] = self._datetime.now() + self._timedelta(seconds=self.PANNE)
        print(f"[QUOTA] ⚠ {api_name.upper()} en panne — écarté {self.PANNE // 60} min")

    def remaining_cooldown(self, api_name: str) -> int:
        """Secondes restantes avant que l'API soit à nouveau disponible (0 si dispo)."""
        if self.is_available(api_name):
            return 0
        delta = self._cooldowns[api_name] - self._datetime.now()
        return max(0, int(delta.total_seconds()))

    def status(self) -> str:
        """Résumé du statut de toutes les APIs."""
        lines = []
        for api in self.COOLDOWNS:
            if not self.is_available(api):
                lines.append(f"  {api.upper()}: cooldown {self.remaining_cooldown(api)}s")
            else:
                lines.append(f"  {api.upper()}: disponible")
        return "\n".join(lines)

# Instance globale
_quota_mgr = APIQuotaManager()

CLAP_THRESHOLD = 1200
VIDEO_LANCEE   = False
MODE_IRON_MAN = False

_age_line = f"- Age : {USER_AGE} ans\n" if USER_AGE else ""
CREATOR_INFO = (
    "INFORMATIONS SUR TON CREATEUR :\n"
    + (f"- Prenom : {USER_NAME}\n" if USER_NAME != "l'utilisateur" else
       "- Prenom : inconnu. Ne l'invente pas, et ne dis jamais « Monsieur » ni « Madame ».\n")
    + _age_line +
    "- Role : Ton createur\n"
    f"- Tu peux l appeler {USER_NAME} de temps en temps (pas a chaque phrase, comme un vrai pote), "
    "avec une pointe de sarcasme affectueux.\n"
)

# EXTENSIONS vient de file_manager (from file_manager import *)

dossier_courant = None
# ==========================================
# ==========================================
# WEBSOCKET
# ==========================================
class _ClientsWeb(set):
    """Ens. de clients WebSocket sûr entre threads (LOR-6).

    ws_handler ajoute/re retire sur la boucle WebSocket (thread dédié, cf.
    start_ia) alors que les diffusions partent aussi de la boucle
    principale, de boucles temporaires (loop.run_until_complete) et des
    threads d'arrière-plan (send_web_broadcast_sync). Un asyncio.Lock ne
    couvre pas ces autres threads ni ces autres boucles : le verrou est
    donc un threading.Lock, pris uniquement autour d'opérations
    synchrones — jamais pendant un await.

    * chaque mutation (add/discard/...) prend le verrou ;
    * chaque itération renvoie une copie prise sous le verrou.

    Resultat : plus de « RuntimeError: Set changed size during iteration »,
    plus d'envois manquants ou en double pendant une connexion/deconnexion.
    set.copy() reste de niveau C et ne repasse pas par __iter__ : le verrou
    n'est jamais repris en récursion.
    """
    _verrou = threading.Lock()

    def __iter__(self):
        with self._verrou:
            return iter(set.copy(self))

    def add(self, item):
        with self._verrou:
            set.add(self, item)

    def discard(self, item):
        with self._verrou:
            set.discard(self, item)

    def remove(self, item):
        with self._verrou:
            set.remove(self, item)

    def pop(self):
        with self._verrou:
            return set.pop(self)

    def clear(self):
        with self._verrou:
            set.clear(self)

    def update(self, *others):
        with self._verrou:
            set.update(self, *others)


CONNECTED_CLIENTS = _ClientsWeb()
builtins.CONNECTED_CLIENTS = CONNECTED_CLIENTS
interface_deja_connectee = False
_skip_pc_audio = False  # True quand la commande vient du mobile (le tél gère son propre TTS)
PENDING_SCREEN_CAPTURES = {}
PENDING_CAMERA_CAPTURES = {}
WEBCAM_ACTIVE = False
builtins.WEBCAM_ACTIVE = WEBCAM_ACTIVE

def _port_jarvis_os_libre(port_prefere=3000):
    """Teste par bind() (pas connect() — pas fiable ici : renvoie du WSAEWOULDBLOCK
    ambigu même sur des ports libres, probablement filtré par le pare-feu local)."""
    import socket
    for port in range(port_prefere, port_prefere + 30):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 0)
                s.bind(("127.0.0.1", port))
            return port
        except OSError:
            continue
    return port_prefere


def _install_jarvis_os(path, websocket, loop):
    import subprocess
    import time
    image_name = "lscr.io/linuxserver/webtop:ubuntu-xfce"
    port_os = _port_jarvis_os_libre(3000)

    def send_progress(status, pct, log_msg=None, done=False, port=None):
        port = port if port is not None else port_os
        msg = {"type": "jarvis_os_install_progress", "status": status, "progress": pct, "done": done, "port": port}
        if log_msg: msg["log"] = log_msg
        asyncio.run_coroutine_threadsafe(websocket.send(json.dumps(msg)), loop)

    try:
        import shutil
        import os

        # 0. Vérification de WSL
        wsl_installed = True
        if not shutil.which("wsl"):
            wsl_installed = False
        else:
            wsl_res = subprocess.run(["wsl", "--status"], capture_output=True, text=True,
                                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if wsl_res.returncode != 0:
                wsl_installed = False

        if not wsl_installed:
            send_progress("Installation de WSL (Prérequis)...", 2, "WSL n'est pas installé. Une fenêtre Administrateur va s'ouvrir pour l'installer.")
            send_progress("Installation de WSL (Prérequis)...", 2, "⚠️ VEUILLEZ ACCEPTER L'UAC (OUI). L'installation prendra quelques minutes.")

            wsl_cmd = ["powershell", "-Command", "Start-Process powershell -ArgumentList '-NoProfile -Command wsl --install --no-distribution' -Verb RunAs -Wait"]
            subprocess.run(wsl_cmd, creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, 'CREATE_NO_WINDOW') else 0)

            send_progress("Redémarrage requis !", 2, "L'installation de WSL est terminée. VOUS DEVEZ REDÉMARRER VOTRE PC MAINTENANT.")
            send_progress("Redémarrage requis !", 2, "Après le redémarrage, relancez Bramio et recommencez l'installation.")
            return

        # 1. Vérification de Docker
        if not shutil.which("docker"):
            send_progress("Installation de Docker (Prérequis)...", 5, "Docker n'est pas installé. Lancement de l'installation automatique via Winget...")
            send_progress("Installation de Docker (Prérequis)...", 5, "⚠️ UNE FENÊTRE DEMANDANT L'AUTORISATION (UAC) VA APPARAÎTRE. VEUILLEZ ACCEPTER.")

            winget_cmd = ["winget", "install", "Docker.DockerDesktop", "-e", "--accept-package-agreements", "--accept-source-agreements", "--silent"]
            proc = subprocess.Popen(winget_cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1, encoding='utf-8', errors='replace')

            for line in proc.stdout:
                send_progress("Installation de Docker...", 5, line.strip())
            proc.wait()

            if proc.returncode != 0:
                send_progress("Échec de l'installation de Docker.", 5, f"Winget a retourné le code: {proc.returncode}. Veuillez installer Docker manuellement.")
                return

        # 2. Démarrage et attente du daemon Docker
        docker_ready = False
        for i in range(30):
            try:
                res = subprocess.run(["docker", "info"], capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, 'CREATE_NO_WINDOW') else 0)
                if res.returncode == 0:
                    docker_ready = True
                    break
            except FileNotFoundError:
                pass

            if i == 0:
                send_progress("Démarrage de Docker Desktop...", 8, "Le moteur Docker n'est pas encore prêt. Lancement en cours...")
                docker_path = r"C:\Program Files\Docker\Docker\Docker Desktop.exe"
                if os.path.exists(docker_path):
                    subprocess.Popen([docker_path])

            send_progress("Démarrage de Docker Desktop...", 8, f"Attente de l'initialisation du moteur Docker... ({i}/30) Cela peut prendre 1 à 2 minutes après un redémarrage.")
            time.sleep(2)

        if not docker_ready:
            send_progress("Erreur", 8, "Le moteur Docker n'a pas pu démarrer. Lancez Docker Desktop manuellement depuis le menu Démarrer pour vérifier s'il y a une erreur.")
            return

        send_progress("Téléchargement de l'environnement Linux...", 10, f"Exécution de: docker pull {image_name}")

        # Pull de l'image
        process = subprocess.Popen(["docker", "pull", image_name], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1, encoding='utf-8', errors='replace')

        pct = 10
        for line in process.stdout:
            if "Pulling fs layer" in line: pct = min(30, pct + 2)
            elif "Downloading" in line: pct = min(70, pct + 1)
            elif "Extracting" in line: pct = min(90, pct + 1)
            send_progress("Téléchargement de l'environnement Linux...", pct, line.strip())

        process.wait()

        if process.returncode != 0:
            send_progress("Erreur lors du téléchargement.", pct, f"Code de retour: {process.returncode}")
            return

        send_progress("Configuration du sous-système...", 95, "Création du conteneur...")

        # Remove if exists
        subprocess.run(["docker", "rm", "-f", "jarvis_os"], capture_output=True)

        # Run container
        data_path = os.path.join(path, "jarvis_os_data")
        shared_path = os.path.join(path, "jarvis_os_shared")

        cmd = [
            "docker", "run", "-d",
            "--name=jarvis_os",
            "--security-opt", "seccomp=unconfined",
            "-e", "PUID=1000",
            "-e", "PGID=1000",
            "-e", "TZ=Europe/Paris",
            "-p", f"{port_os}:3000",
            "-v", f"{data_path}:/config",
            "-v", f"{shared_path}:/config/Desktop/Shared",
            "-v", "/mnt/host:/config/Desktop/Disques_PC:rshared",
            "--shm-size=2gb",
            "--restart", "unless-stopped",
            image_name
        ]

        run_proc = subprocess.run(cmd, capture_output=True, text=True)
        if run_proc.returncode == 0:
            try:
                cfg = _charger_config()
                cfg["jarvis_os_port"] = port_os
                import json as _j
                with open(_JARVIS_CONFIG_PATH, "w", encoding="utf-8") as _f:
                    _j.dump(cfg, _f, indent=4)
            except Exception as e:
                print(f"[Bramio OS] Save port config error: {e}")
            send_progress("Installation terminée avec succès.", 100, "Le conteneur est prêt.", True, port_os)
        else:
            send_progress("Erreur lors du démarrage du conteneur.", 95, run_proc.stderr)

    except Exception as e:
        send_progress("Exception fatale lors de l'installation", 0, str(e))


# ── ShadowBroker (données PUBLIQUES : avions/navires/satellites proches) — restauré ──
SHADOWBROKER_API_URL     = os.getenv("SHADOWBROKER_API_URL", "http://localhost:8000")
SHADOWBROKER_HMAC_SECRET = os.getenv("SHADOWBROKER_HMAC_SECRET", "")
SHADOWBROKER_DIR         = os.getenv("SHADOWBROKER_DIR", "")
SHADOWBROKER_AUTOSTART   = os.getenv("SHADOWBROKER_AUTOSTART", "0").strip() not in ("0", "false", "False", "non", "no")


# Carte OSINT = God's Eye View (globe 3D) alimente par le backend ShadowBroker.
GODSEYE_DIR = os.getenv("GODSEYE_DIR", "")   # vide = carte OSINT non installee
GODSEYE_URL = os.getenv("GODSEYE_URL", "http://localhost:4173/")


def _demarrer_gods_eye():
    """Demarre la carte OSINT : backend ShadowBroker natif, puis God's Eye View (non bloquant).

    Plus de 'docker compose up -d' (26/09/2026) : la version Docker lancait
    ShadowBroker en mode « participant » (Tor + service cache .onion) et se
    disputait le port 8000 avec le backend natif, qui tourne avec
    MESH_NODE_MODE=perimeter (backend/.env). Chaque service n'est lance que si
    son port est libre ; les sorties vont dans %TEMP% pour le diagnostic.
    """
    import socket, subprocess, tempfile
    def _up(port):
        try:
            with socket.create_connection(("localhost", port), timeout=0.6):
                return True
        except Exception:
            return False
    def _sb_up():
        # Le serveur mobile de Bramio ecoute aussi sur 0.0.0.0:8000 (SB, lui,
        # sur 127.0.0.1:8000) : _up(8000) repondait « deja actif » et SB
        # n'etait jamais lance. Seul SB sert /api/health en 200 (Bramio : 401).
        import urllib.request
        try:
            with urllib.request.urlopen("http://127.0.0.1:8000/api/health", timeout=3) as r:
                return r.status == 200 and b'"sources"' in r.read()
        except Exception:
            return False
    # Les enfants ne doivent PAS heriter des secrets de Bramio : load_dotenv a
    # copie tout le .env dans os.environ, et God's Eye View lit par exemple
    # OPENAI_API_KEY pour sa commande vocale (facturee sur la cle de Bramio).
    from dotenv import dotenv_values
    cles_jarvis = set(dotenv_values(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")))
    env_enfant = {k: v for k, v in os.environ.items() if k not in cles_jarvis}
    def _lancer(cmd, cwd, journal):
        with open(os.path.join(tempfile.gettempdir(), journal), "ab") as log:
            subprocess.Popen(cmd, cwd=cwd, env=env_enfant, stdout=log, stderr=subprocess.STDOUT,
                             stdin=subprocess.DEVNULL, creationflags=0x08000000)  # CREATE_NO_WINDOW
    try:
        backend = os.path.join(SHADOWBROKER_DIR, "backend")
        python_sb = os.path.join(backend, "venv", "Scripts", "python.exe")
        if _sb_up():
            print("[GODSEYE] ShadowBroker deja actif sur le port 8000.")
        elif os.path.isfile(python_sb):
            _lancer([python_sb, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", "8000",
                     "--timeout-keep-alive", "120"], backend, "jarvis-shadowbroker.log")
            print("[GODSEYE] ShadowBroker (natif, sans Tor) demarre.")
        else:
            print(f"[GODSEYE] ShadowBroker natif introuvable ({python_sb}).")
        if _up(4173):
            print("[GODSEYE] God's Eye View deja actif sur le port 4173.")
        elif GODSEYE_DIR and os.path.isdir(GODSEYE_DIR):
            # Build de production + preview (27/09/2026) : le serveur de dev
            # servait 250 modules non bundles (22 Mo), lent sur PC et surtout
            # sur l'iPhone via Tailscale. Le build (~5 s) en sert 21.
            _lancer(["cmd", "/c", "npm run build && npx vite preview --port 4173 --strictPort"],
                    GODSEYE_DIR, "jarvis-godseye.log")
            print(f"[GODSEYE] God's Eye View demarre : {GODSEYE_URL}")
        else:
            print(f"[GODSEYE] Dossier God's Eye View introuvable : {GODSEYE_DIR}")
    except Exception as e:
        print(f"[GODSEYE] Autostart echec : {e}")


if SHADOWBROKER_AUTOSTART and SHADOWBROKER_DIR:
    import threading as _th_sb
    _th_sb.Thread(target=_demarrer_gods_eye, daemon=True).start()


def _shadowbroker_api(cmd, args=None, timeout=25):
    """Invoque un outil ShadowBroker via /api/ai/channel/command (requête signée HMAC). Retourne 'data' ou None."""
    if not SHADOWBROKER_HMAC_SECRET:
        print("[SHADOWBROKER-API] SHADOWBROKER_HMAC_SECRET absent du .env.")
        return None
    import hashlib, hmac as _hmac, time as _tsb
    path = "/api/ai/channel/command"
    body = json.dumps({"cmd": cmd, "args": args or {}}).encode()
    ts = str(int(_tsb.time()))
    nonce = os.urandom(8).hex()
    sig_input = f"POST|{path}|{ts}|{nonce}|{hashlib.sha256(body).hexdigest()}"
    sig = _hmac.new(SHADOWBROKER_HMAC_SECRET.encode(), sig_input.encode(), hashlib.sha256).hexdigest()
    headers = {"X-SB-Timestamp": ts, "X-SB-Nonce": nonce, "X-SB-Signature": sig,
               "Content-Type": "application/json"}
    try:
        r = requests.post(SHADOWBROKER_API_URL + path, data=body, headers=headers, timeout=timeout)
        r.raise_for_status()
        d = r.json()
        res = d.get("result", d)
        return res.get("data", res) if isinstance(res, dict) else res
    except Exception as e:
        print(f"[SHADOWBROKER-API] {cmd} echec : {e}")
        return None


def _sb_ma_position():
    """(lat, lng) : GPS navigateur > coords config > ville par défaut."""
    try:
        if USER_LOCATION_GPS and USER_LOCATION_GPS.get("lat") is not None:
            return float(USER_LOCATION_GPS["lat"]), float(USER_LOCATION_GPS["lng"])
    except Exception:
        pass
    try:
        cfg = _charger_config()
        if cfg.get("user_lat") is not None and cfg.get("user_lon") is not None:
            return float(cfg["user_lat"]), float(cfg["user_lon"])
    except Exception:
        pass
    return (LAT_PAR_DEFAUT or 48.8566), (LON_PAR_DEFAUT or 2.3522)


_SB_EVENTS_DATE = {
    (7, 14): "le 14 juillet : c'est sûrement lié au défilé aérien de la fête nationale",
    (7, 13): "la veille du 14 juillet : possibles répétitions du défilé aérien",
    (11, 11): "la commémoration de l'armistice du 11 novembre",
    (5, 8): "la commémoration de la victoire du 8 mai 1945",
    (6, 18): "l'anniversaire de l'appel du 18 juin",
}


def _sb_contexte_vol(cat):
    import time as _tsb
    try:
        lt = _tsb.localtime()
        ev = _SB_EVENTS_DATE.get((lt.tm_mon, lt.tm_mday))
    except Exception:
        ev = None
    if ev:
        return f" Nous sommes {ev}."
    if cat == "militaire":
        return " Probablement un vol d'entraînement ou de transit militaire."
    return ""


async def repondre_shadowbroker_proximite(texte):
    """Répond à 'avion/navire/satellite proche de moi' via ShadowBroker (données publiques)."""
    t = (texte or "").lower()
    if any(k in t for k in ["bateau", "navire", "cargo", "ship", "maritime", "voilier", "yacht"]):
        sb_types, mot, prefix = ["ships"], "navire", "Le navire"
    elif "satellite" in t:
        sb_types, mot, prefix = ["satellites"], "satellite", "Le satellite"
    else:
        sb_types, mot, prefix = ["commercial", "jets", "military", "private", "tracked"], "avion", "L'avion"
    lat, lng = _sb_ma_position()
    data = await asyncio.to_thread(
        _shadowbroker_api, "entities_near",
        {"lat": lat, "lng": lng, "radius_km": 150, "entity_types": sb_types, "limit": 6, "compact": True})
    if data is None:
        return (f"Je n'ai pas pu joindre ShadowBroker, {nom_utilisateur()}. Vérifiez qu'il est démarré "
                "et que le secret API est renseigné dans le fichier point e-n-v.")
    results = (data or {}).get("results") or []
    if not results:
        return f"Aucun {mot} détecté à proximité pour le moment, {nom_utilisateur()}."
    r0 = results[0]
    label = r0.get("label") or r0.get("callsign") or r0.get("id") or "non identifié"
    dist = r0.get("distance_km")
    dtxt = f"à {round(dist)} kilomètres" if isinstance(dist, (int, float)) else "à proximité"
    _layer0 = (r0.get("source_layer") or r0.get("type") or "").lower()
    _cat0 = "militaire" if "mil" in _layer0 else ("jet privé" if ("jet" in _layer0 or "priv" in _layer0) else mot)
    ctx = _sb_contexte_vol(_cat0)
    n = len(results)
    extra = f" J'en détecte {n} dans un rayon de 150 kilomètres." if n > 1 else ""
    return f"{prefix} le plus proche est {label}, {dtxt}, {nom_utilisateur()}.{extra}{ctx}"


# ── ShadowBroker : pins (dashboard SB :3000) + carte God's Eye View centree ──
_sb_last_open = 0.0
_sb_last_pin_id = None
_fusee_seen = set()


def _shadowbroker_pin(lat, lng, label, description="", color="#00e5ff", category="aircraft"):
    """Pose un pin cliquable sur la carte ShadowBroker. Retourne le dict (avec 'id')."""
    return _shadowbroker_api("place_pin", {
        "lat": lat, "lng": lng, "label": label, "category": category,
        "description": description, "color": color, "source": "Bramio"})


def _shadowbroker_track(callsign=None, icao24=None, name=None):
    """Crée un suivi réel (track_entity) de l'aéronef."""
    args = {"entity_type": "aircraft"}
    if callsign:
        args["callsign"] = callsign
        args["query"] = callsign
    if icao24:
        args["icao24"] = icao24
    if name and "query" not in args:
        args["query"] = name
    if len(args) <= 1:
        return None
    return _shadowbroker_api("track_entity", args)


async def _shadowbroker_montrer(lat, lng, label, description="", color="#00e5ff", ouvrir=True,
                                callsign=None, icao24=None):
    """Nettoie le pin précédent, pose un nouveau pin, suit l'entité, ouvre God's Eye View centré (throttle 5 min)."""
    global _sb_last_open, _sb_last_pin_id
    import time as _tsb
    if lat is None or lng is None:
        return
    if _sb_last_pin_id:
        try:
            await asyncio.to_thread(_shadowbroker_api, "delete_pin", {"id": _sb_last_pin_id})
        except Exception:
            pass
        _sb_last_pin_id = None
    try:
        res = await asyncio.to_thread(_shadowbroker_pin, float(lat), float(lng), label, description, color)
        if isinstance(res, dict):
            _sb_last_pin_id = res.get("id")
    except Exception as e:
        print(f"[SHADOWBROKER] pin echec : {e}")
    if callsign or icao24:
        try:
            await asyncio.to_thread(_shadowbroker_track, callsign, icao24)
        except Exception as e:
            print(f"[SHADOWBROKER] track echec : {e}")
    if ouvrir:
        now = _tsb.time()
        if now - _sb_last_open > 300:
            _sb_last_open = now
            # Ouverture dans un nouvel onglet : God's Eye View lit la position
            # dans l'adresse au chargement (verifie le 26/09/2026).
            url = (f"{GODSEYE_URL.rstrip('/')}/#v=2&lat={float(lat):.4f}"
                   f"&lon={float(lng):.4f}&alt=150000&pitch=-90")
            try:
                await asyncio.to_thread(_ouvrir_url, url)
            except Exception as e:
                print(f"[GODSEYE] open echec : {e}")


# ── Décollages de fusées (Launch Library 2 — gratuit, sans clé) ─────────────
def _prochaine_fusee_data():
    """Prochaine fusée (nom, net, pad, lat/lng, statut) ou None."""
    try:
        d = requests.get("https://ll.thespacedevs.com/2.2.0/launch/upcoming/?limit=1",
                         timeout=12, headers={"User-Agent": "Bramio"}).json()
        res = d.get("results") or []
        if not res:
            return None
        L = res[0]
        pad = L.get("pad") or {}
        loc = pad.get("location") or {}
        conf = ((L.get("rocket") or {}).get("configuration") or {})
        return {
            "nom": L.get("name", "Lancement"),
            "net": L.get("net"),
            "pad": pad.get("name", ""),
            "lieu": loc.get("name", ""),
            "lat": float(pad["latitude"]) if pad.get("latitude") not in (None, "") else None,
            "lng": float(pad["longitude"]) if pad.get("longitude") not in (None, "") else None,
            "statut": (L.get("status") or {}).get("abbrev", ""),
            "fusee": conf.get("name", ""),
        }
    except Exception as e:
        print(f"[FUSEE] LL2 echec : {e}")
        return None


def _minutes_avant(net_iso):
    try:
        import datetime as _dt
        t = _dt.datetime.fromisoformat(str(net_iso).replace("Z", "+00:00"))
        return (t - _dt.datetime.now(_dt.timezone.utc)).total_seconds() / 60.0
    except Exception:
        return None


def _fusee_quand(mins):
    if mins is None:
        return ""
    if mins < 0:
        return " Le décollage a normalement déjà eu lieu."
    if mins < 90:
        return f" Décollage dans environ {round(mins)} minutes."
    if mins < 60 * 48:
        return f" Décollage dans environ {round(mins / 60)} heures."
    return f" Décollage dans environ {round(mins / 60 / 24)} jours."


async def prochaine_fusee():
    """Annonce le prochain décollage + pin sur ShadowBroker."""
    data = await asyncio.to_thread(_prochaine_fusee_data)
    if not data:
        return f"Je n'ai pas trouvé de prochain lancement de fusée pour le moment, {nom_utilisateur()}."
    quand = _fusee_quand(_minutes_avant(data.get("net")))
    lieu = data.get("lieu") or data.get("pad") or "un lieu inconnu"
    await _shadowbroker_montrer(data.get("lat"), data.get("lng"), f"🚀 {data['nom']}",
                                f"Décollage : {data['nom']} depuis {lieu}.{quand}", "#ffd24b")
    return f"Prochain décollage, {nom_utilisateur()} : {data['nom']}, depuis {lieu}.{quand}"


async def boucle_surveillance_fusees():
    """Toutes les 15 min : si activée, annonce un décollage imminent (< 25 min) + pin sur la carte."""
    global _fusee_seen
    print("[ROCKET-WATCH] Boucle surveillance fusees prete.")
    while True:
        try:
            await asyncio.sleep(900)
            if not ROCKET_WATCH_ON:
                continue
            data = await asyncio.to_thread(_prochaine_fusee_data)
            if not data:
                continue
            mins = _minutes_avant(data.get("net"))
            key = str(data.get("net", "")) + data.get("nom", "")
            if mins is not None and 0 <= mins <= 25 and key not in _fusee_seen:
                _fusee_seen.add(key)
                if len(_fusee_seen) > 20:
                    _fusee_seen = set(list(_fusee_seen)[-20:])
                lieu = data.get("lieu") or data.get("pad") or "un lieu inconnu"
                await _shadowbroker_montrer(data.get("lat"), data.get("lng"), f"🚀 {data['nom']}",
                                            f"Décollage imminent depuis {lieu}.", "#ffd24b")
                await parler(f"{nom_utilisateur()}, décollage imminent : {data['nom']}, depuis {lieu}, "
                             f"dans environ {round(mins)} minutes.")
        except Exception as e:
            print(f"[ROCKET-WATCH] {e}")
            await asyncio.sleep(60)


# ── Veille du ciel (alerte proactive : avions militaires / jets privés proches) ──
try:
    SKY_WATCH_ON = bool(_charger_config().get("sky_watch", False))
except Exception:
    SKY_WATCH_ON = False
try:
    ROCKET_WATCH_ON = bool(_charger_config().get("rocket_watch", False))
except Exception:
    ROCKET_WATCH_ON = False
_sky_seen = {}  # id -> timestamp de dernière annonce (anti-répétition)


async def boucle_surveillance_ciel():
    """Toutes les 60s : si activée, annonce vocalement les avions militaires/jets privés
    entrant dans un rayon autour de l'utilisateur (via ShadowBroker). Une alerte par cycle."""
    global _sky_seen
    RADIUS, INTERVAL, TYPES = 60, 60, ["military", "jets", "private"]
    print("[SKY-WATCH] Boucle de surveillance du ciel prête.")
    while True:
        try:
            await asyncio.sleep(INTERVAL)
            import jeu_leger
            if not SKY_WATCH_ON or not SHADOWBROKER_HMAC_SECRET or jeu_leger.actif():   # pas d'annonce en pleine partie
                continue
            lat, lng = _sb_ma_position()
            data = await asyncio.to_thread(
                _shadowbroker_api, "entities_near",
                {"lat": lat, "lng": lng, "radius_km": RADIUS, "entity_types": TYPES,
                 "limit": 10, "compact": True})
            if not data:
                continue
            now = time.time()
            _sky_seen = {k: v for k, v in _sky_seen.items() if now - v < 1800}
            for r in (data.get("results") or []):
                rid = str(r.get("id") or r.get("label") or "")
                if not rid or rid in _sky_seen:
                    continue
                _sky_seen[rid] = now
                label = r.get("label") or r.get("callsign") or rid
                dist = r.get("distance_km")
                dtxt = f"à {round(dist)} kilomètres" if isinstance(dist, (int, float)) else "à proximité"
                layer = (r.get("source_layer") or r.get("type") or "").lower()
                cat = "militaire" if "mil" in layer else ("jet privé" if ("jet" in layer or "priv" in layer) else "aéronef")
                await parler(f"{nom_utilisateur()}, un avion {cat}, {label}, passe {dtxt} de chez toi.{_sb_contexte_vol(cat)}")
                # Pin sur la carte ShadowBroker si disponible (sinon alerte vocale seule)
                _montrer = globals().get("_shadowbroker_montrer")
                if _montrer is not None:
                    try:
                        _col = "#ff2e4d" if cat == "militaire" else "#ffb454"
                        _d = round(dist) if isinstance(dist, (int, float)) else "?"
                        await _montrer(r.get("lat"), r.get("lng"), f"{label} · {cat}",
                                       f"{cat} à {_d} km de chez vous.", _col,
                                       callsign=label, icao24=r.get("id"))
                    except Exception:
                        pass
                break  # une seule annonce par cycle (anti-spam)
        except Exception as e:
            print(f"[SKY-WATCH] {e}")
            await asyncio.sleep(30)


async def boucle_micro_coupe():
    """Toutes les 5 min : prévient une fois quand le micro de Bramio est coupé dans Windows.

    06/11 : « il ne m'entend pas » venait d'un micro coupé par la mise à jour d'un pilote, sans
    aucun signe nulle part (micro_etat.py). Lecture seule : Bramio ne le réactive pas lui-même.
    """
    import micro_etat
    await asyncio.sleep(30)  # après le briefing
    deja = False
    while True:
        try:
            # Processus à part : la lecture COM dans Bramio l'a fait planter (0xc0000005, 1.4.0 ; micro_etat.py).
            coupe, nom = await asyncio.to_thread(micro_etat.etat_isole, _charger_config().get("mic_device_index"))
            if coupe and not deja:
                await parler(f"{nom_utilisateur()}, ton micro « {nom} » est coupé dans Windows : je ne peux "
                             "pas t'entendre. Réactive-le dans Paramètres, Système, Son, Entrée.", urgent=True)
            deja = bool(coupe)
        except Exception as _e_micro:
            print(f"[MICRO] vérification impossible : {_e_micro!r}")
        await asyncio.sleep(300)


_BRIEFING_FAIT = False


async def _briefing_demarrage(websocket):
    """Résumé vocal du jour (une seule fois par lancement). Tout est optionnel :
    chaque source manquante (Gmail/Agenda non configurés) est ignorée en silence."""
    global _BRIEFING_FAIT
    if _BRIEFING_FAIT:
        return
    _BRIEFING_FAIT = True
    try:
        cfg = _charger_config()
        if not cfg.get("startup_briefing", True):
            return
        await asyncio.sleep(2.5)  # laisser l'interface et l'audio se stabiliser
        loop = asyncio.get_event_loop()

        h = int(time.strftime("%H"))
        moment = "Bonsoir" if h >= 18 else ("Bon après-midi" if h >= 12 else "Bonjour")
        parts = [f"{moment} {nom_utilisateur()}. Voici votre briefing du jour."]

        # La journée au lycée, AVANT la météo : c'est la seule chose du
        # briefing qui change ce qu'on fait en sortant de chez soi. Un cours
        # annulé annoncé après le temps qu'il fait arrive trop tard.
        # Silencieux le week-end et pendant les vacances (phrase vide).
        try:
            import catalogue as _cat_briefing
            if _cat_briefing.action_autorisee("get_agenda_scolaire"):
                import agenda_scolaire
                _dit_scol, _raison_scol = await asyncio.to_thread(agenda_scolaire.resume_du_jour)
                if _dit_scol:
                    parts.append(_dit_scol)
                elif _raison_scol:
                    print("[BRIEFING] emploi du temps : %s" % _raison_scol)
            # Sinon : capacite "agenda_scolaire" desactivee, le briefing ne
            # doit pas la lire quand meme. Trouve en revue de code
            # (2026-09-18) : ce bloc etait la seule entree agenda_scolaire du
            # diff a ne jamais verifier action_autorisee.
        except Exception as e:
            print(f"[BRIEFING] lycée : {e!r}")

        # Météo (Open-Meteo, sans clé)
        try:
            meteo = await loop.run_in_executor(None, get_meteo_actuelle, None)
            if meteo and "n'arrive pas" not in meteo:
                parts.append(meteo.replace(" C'est tout.", "").strip())
        except Exception as e:
            print(f"[BRIEFING] météo : {e}")

        # E-mails récents (boîte unifiée Gmail + iCloud + Outlook via email_hub)
        # Initialise ici, pas dans la branche : sans messagerie configuree, le
        # second souffle plus bas leverait UnboundLocalError, avale par le
        # `except` global — et la fin du briefing disparaitrait sans un mot.
        _messages_a_trier = []
        if _EMAIL_HUB_OK:
            try:
                data = await loop.run_in_executor(None, lambda: email_hub.boite_unifiee(4))
                if data.get("configured") and data.get("total", 0) > 0:
                    n = data["total"]
                    nb = len(data["accounts"])
                    # Le briefing citait les TROIS PLUS RECENTS, bruts. Il a donc
                    # annonce « FINAL CHANCE: 50% OFF » de DeviantArt comme
                    # premiere nouvelle du matin. Le tri existe : on s'en sert
                    # pour ne nommer que ce qui merite d'etre entendu, et
                    # compter le reste.
                    parts.append(f"Côté messagerie, {n} e-mail{'s' if n > 1 else ''} "
                                 f"récent{'s' if n > 1 else ''} sur "
                                 f"{nb} boîte{'s' if nb > 1 else ''}.")
                    # Le detail arrive APRES, en second souffle. Le tri demande
                    # un appel au modele — 15 s mesurees sur cette boite — et le
                    # briefing ne peut pas rester muet pendant ce temps.
                    _messages_a_trier = list(data["messages"])
                elif data.get("configured"):
                    parts.append("Aucun nouvel e-mail dans vos boîtes.")
            except Exception as e:
                print(f"[BRIEFING] e-mails : {e}")

        # Agenda (Google Calendar, si configuré)
        try:
            events = await loop.run_in_executor(None, lister_evenements_calendar)
            if events and all(x not in events for x in ("non disponible", "Erreur", "Aucun")):
                ev = [l for l in events.splitlines() if l.strip()][:3]
                parts.append(f"À votre agenda : {' ; '.join(ev)}.")
        except Exception as e:
            print(f"[BRIEFING] agenda : {e}")

        # Tâches mises en file « pour cette nuit » (mission B2) — dites au
        # réveil, réussies ou pas. Aucune garde ici : si la capacité était
        # désactivée, la file est vide et cette boucle ne trouve rien.
        try:
            import taches_nocturnes
            for _t in taches_nocturnes.a_signaler():
                if _t["statut"] == "terminee":
                    parts.append(f"La tâche que vous m'aviez laissée pour cette nuit "
                                 f"(« {_t['description']} ») est prête : {_t['resultat']}")
                else:
                    parts.append(f"La tâche « {_t['description']} » que vous m'aviez "
                                 f"laissée pour cette nuit a échoué : {_t['erreur']}")
                taches_nocturnes.marquer_vue(_t["id"])
        except Exception as e:
            print(f"[BRIEFING] tâches nocturnes : {e}")

        # Veille des sujets surveillés. Déposée par boucle_veille_sujets
        # pendant la journée, dite ici — elle n'a jamais interrompu.
        # Vidée APRÈS `parler`, plus bas : vider maintenant perdrait la
        # nouvelle si la synthèse vocale échouait.
        _annonces_veille = []
        try:
            import veille_sujets
            _annonces_veille = veille_sujets.annonces_en_attente()
            parts.extend(_annonces_veille)
        except Exception as e:
            print(f"[BRIEFING] veille de sujets : {e}")

        if len(parts) > 1:
            await parler(" ".join(parts))
            if _annonces_veille:
                try:
                    veille_sujets.vider_annonces()
                except Exception as e:
                    print(f"[BRIEFING] veille non vidée : {e}")

        # ── Une mise a jour est-elle disponible ? ─────────────────────────
        # Apres le briefing, jamais avant : une verification reseau ne doit
        # pas retarder la premiere phrase. Silencieux s'il n'y a rien a dire
        # OU si la verification echoue — c'est un confort, pas une fonction
        # attendue, et deranger quelqu'un parce que GitHub est injoignable
        # serait pire que se taire. La trace reste dans le journal.
        try:
            import maj
            _annonce = await asyncio.to_thread(maj.phrase)
            if _annonce:
                await parler(_annonce)
        except Exception as _e_maj:
            print(f"[MAJ] verification impossible : {_e_maj!r}")

        # ── Second souffle : le courrier trie ─────────────────────────────
        # Prononce apres le briefing, quand le tri est pret. Le principe est
        # celui d'un depouillement fait avant qu'on s'assoie : ce qui compte
        # est nomme, le reste est compte.
        if _messages_a_trier:
            try:
                import mail_tri
                classes = await asyncio.to_thread(mail_tri.classer, _messages_a_trier)
                g = mail_tri.par_categorie(classes)
                a_repondre = g.get("a_repondre") or []
                notables = a_repondre + (g.get("important") or [])
                reste = len(classes) - len(notables)
                if notables:
                    titres = [f"« {m['sujet']} » de {m['de'].split('<')[0].strip()}"
                              for m in notables[:3]]
                    suite = f"À retenir : {' ; '.join(titres)}."
                    if a_repondre:
                        suite += (f" {len(a_repondre)} attend"
                                  f"{'ent' if len(a_repondre) > 1 else ''} une réponse.")
                    if reste:
                        suite += (f" Les {reste} autres ne demandent rien.")
                else:
                    suite = (f"Aucun de ces {len(classes)} messages ne demande "
                             f"votre attention : publicités et notifications.")
                await parler(suite)
            except Exception as _e_tri:
                # Echec du tri : le dire. Reciter les plus recents les ferait
                # passer pour une selection, ce qu'ils ne sont pas.
                print(f"[BRIEFING] tri du courrier indisponible : {_e_tri!r}")
                await parler("J'ai pas réussi à trier ton courrier ; "
                             "l'onglet messagerie le montre tel quel.")
    except Exception as e:
        print(f"[BRIEFING] Erreur globale : {e}")


def jeton_acces() -> str:
    """Jeton partagé exigé par le serveur mobile et le WebSocket.

    Vide ou absent => authentification désactivée (comportement historique).
    """
    return (os.getenv("JARVIS_ACCESS_TOKEN") or "").strip()


def _origine_autorisee(origine) -> bool:
    """Le WebSocket accepte-t-il une connexion venant de cette Origin ?

    Un navigateur pose Origin sur toute connexion WebSocket, et n'importe
    quelle page ouverte peut viser ws://127.0.0.1:8765. Sans ce contrôle, un
    site visité pilotait Bramio. Absente : client hors navigateur (app iOS,
    script, adaptateur d'un HUD externe). Acceptées : les noms locaux et les
    adresses IP privées (HUD, réseau local, Tailscale). Un nom de domaine
    est refusé, y compris un nom qui pointerait sur 127.0.0.1 (rebinding DNS),
    sauf ceux listés dans JARVIS_ORIGINES (ex. le nom Tailscale qui sert
    l'interface mobile en HTTPS et relaie /ws vers ce WebSocket).
    """
    if not origine:
        return True
    import ipaddress
    hote = (urlparse(str(origine)).hostname or "").lower()
    if hote in ("localhost", "127.0.0.1", "::1") or hote.endswith(".localhost"):
        return True
    if hote in {h.strip().lower() for h in os.getenv("JARVIS_ORIGINES", "").split(",") if h.strip()}:
        return True
    try:
        ip = ipaddress.ip_address(hote)
    except ValueError:
        return False                     # nom de domaine, ou « null »
    return ip.is_private or ip.is_loopback or ip in ipaddress.ip_network("100.64.0.0/10")


def _origine_ws(websocket):
    """L'en-tête Origin de la poignée de main (API récente ou historique)."""
    requete = getattr(websocket, "request", None)
    entetes = getattr(requete, "headers", None) or getattr(websocket, "request_headers", None)
    try:
        return entetes.get("Origin") if entetes is not None else None
    except Exception:
        return None


async def _authentifier_ws(websocket) -> bool:
    """Exige `{"type":"auth","token":...}` comme TOUT PREMIER message.

    Pourquoi le WebSocket et pas seulement le HTTP : c'est lui qui exécute les
    commandes (domotique, fichiers, lancement d'applications). Un serveur HTTP
    protégé mais un WebSocket ouvert ne protège rien.

    ⚠️ Aucune exemption sur 127.0.0.1 : `tailscale serve` proxifie vers
    127.0.0.1, donc exempter le loopback laisserait passer tout le tunnel.
    """
    attendu = jeton_acces()
    if not attendu:
        return True  # non configuré : on ne casse pas l'existant

    try:
        # Fenêtre courte : un client légitime s'authentifie immédiatement.
        brut = await asyncio.wait_for(websocket.recv(), timeout=10)
        recu = (json.loads(brut) or {}).get("token", "")
    except Exception:
        try:
            await websocket.close(code=4401, reason="authentification requise")
        except Exception:
            pass
        return False

    # compare_digest : comparaison à temps constant, pas de fuite par timing.
    if isinstance(recu, str) and hmac.compare_digest(recu, attendu):
        try:
            await websocket.send(json.dumps({"type": "auth_ok"}))
        except Exception:
            return False
        return True

    print("[SECURITE] WebSocket refuse : jeton invalide.")
    try:
        await websocket.send(json.dumps({"type": "auth_failed"}))
        await websocket.close(code=4401, reason="jeton invalide")
    except Exception:
        pass
    return False


async def ws_handler(websocket):
    # Avant toute chose : ni ajout aux clients, ni briefing, ni traitement.
    _origine = _origine_ws(websocket)
    if not _origine_autorisee(_origine):
        print(f"[SECURITE] WebSocket refuse : origine {_origine!r}.")
        try:
            await websocket.close(code=4403, reason="origine refusee")
        except Exception:
            pass
        return
    if not await _authentifier_ws(websocket):
        return
    global interface_deja_connectee, STOP_PARLER, MIC_MUTED, USER_LOCATION_GPS, NEMOTRON_ASR_ENABLED, _nemotron_instance, USER_NAME, USER_AGE, MUSIQUE_LIEN_PERSO, MIC_NEED_RELOAD, jarvis_actif, VILLE_PAR_DEFAUT, LAT_PAR_DEFAUT, LON_PAR_DEFAUT, ATTENTE_CHOIX_MODELE_IMAGE, ATTENTE_CHOIX_MODELE_SITE, PROMPT_EN_ATTENTE, CHOSEN_MODELS, ATTENTE_CREATION_PROMPT
    CONNECTED_CLIENTS.add(websocket)
    interface_deja_connectee = True
    print(f"[WEB] Interface connectee (Clients actifs: {len(CONNECTED_CLIENTS)})")
    # Briefing vocal du jour (une seule fois par lancement)
    asyncio.ensure_future(_briefing_demarrage(websocket))

    # Push de la mise à jour si déjà détectée
    if DERNIERE_MAJ_INFO:
        try:
            await websocket.send(json.dumps(DERNIERE_MAJ_INFO))
        except:
            pass

    try:
        async for message in websocket:
            try:
                data = json.loads(message)

                # ── Capacité activée ? ────────────────────────────────────
                # Même garde que pour les actions du modèle, appliquée aux
                # messages du HUD. Les deux surfaces doivent obéir au même
                # choix, sinon décocher une capacité la laisserait joignable
                # par l'autre chemin.
                try:
                    import catalogue
                    _t = data.get("type", "")
                    if _t and not catalogue.action_autorisee(_t):
                        print(f"[CAPACITE] message refuse : {_t}")
                        await websocket.send(json.dumps({
                            "type": "capacite_desactivee",
                            "demande": _t,
                            "message": catalogue.refus(_t)}))
                        continue
                except Exception as _e_cap:
                    print(f"[CAPACITE] controle impossible : {_e_cap!r}")

                if data.get("type") == "mobile_command":
                    texte = data.get("text", "").strip()
                    target_pc = data.get("target_pc", False)
                    if texte:
                        print(f"[MOBILE] Commande recue : {texte}")
                        asyncio.ensure_future(traiter_reponse_ia(texte, mobile_ws=websocket, target_pc=target_pc))
                elif data.get("type") == "get_available_models":
                    cfg = _charger_config()
                    prefered = cfg.get("preferred_brain", "auto")
                    models = []
                    if gemini_actif: models.append("gemini")
                    if anthropic_client: models.append("claude")
                    if groq_client: models.append("groq")
                    if mistral_client: models.append("mistral")
                    if grok_client: models.append("grok")
                    if openai_client: models.append("openai")
                    if omniroute_client: models.append("omniroute")
                    await websocket.send(json.dumps({
                        "type": "available_models",
                        "models": models,
                        "prefered": prefered
                    }))
                elif data.get("type") == "set_primary_model":
                    model = data.get("model")
                    cfg = _charger_config()
                    cfg["preferred_brain"] = model
                    _sauvegarder_config(cfg)
                    print(f"[MOBILE] Modèle préféré défini sur : {model}")
                elif data.get("type") == "stop_audio":
                    STOP_PARLER = True
                    jarvis_actif = False
                    print("[MOBILE] Signal STOP audio recu, retour en veille")
                elif data.get("type") == "toggle_mic":
                    MIC_MUTED = not MIC_MUTED
                    await websocket.send(json.dumps({"type": "mic_state", "muted": MIC_MUTED}))
                    if MIC_MUTED:
                        await send_web_state("idle")
                    print(f"[WEB] Micro {'COUPE' if MIC_MUTED else 'REACTIF'}")
                elif data.get("type") == "ecoute_directe":
                    # Bouton micro de l'Orbe de verre : « parle maintenant », sans le mot d'éveil.
                    reveiller_ecoute()
                    await websocket.send(json.dumps({"type": "ecoute_directe_ok", "muted": MIC_MUTED}))
                elif data.get("type") == "toggle_fullscreen":
                    if _WEBVIEW_WINDOW:
                        _WEBVIEW_WINDOW.toggle_fullscreen()
                        print("[WEB] Bascule plein ecran pywebview")
                elif data.get("type") == "check_jarvis_os_status":
                    cfg = _charger_config()
                    path = cfg.get("jarvis_os_path")
                    port_os = cfg.get("jarvis_os_port", 3000)
                    installed = False
                    if path:
                        import subprocess
                        try:
                            res = await executer_commande(["docker", "ps", "-a", "--filter", "name=jarvis_os", "--format", "{{.Names}}"])
                            if "jarvis_os" in res.stdout:
                                installed = True
                                res_up = await executer_commande(["docker", "ps", "--filter", "name=jarvis_os", "--format", "{{.Names}}"])
                                if "jarvis_os" not in res_up.stdout:
                                    await executer_commande(["docker", "start", "jarvis_os"])
                                    await asyncio.sleep(3)
                        except FileNotFoundError:
                            installed = False
                    await websocket.send(json.dumps({
                        "type": "jarvis_os_status_reply",
                        "installed": installed,
                        "port": port_os
                    }))
                elif data.get("type") == "jarvis_os_pick_folder":
                    _loop = asyncio.get_running_loop()
                    def _pick_folder():
                        try:
                            import tkinter as tk
                            from tkinter import filedialog
                            root = tk.Tk()
                            root.withdraw()
                            root.attributes('-topmost', True)
                            folder = filedialog.askdirectory(title="Choisir le dossier d'installation de Bramio OS")
                            root.destroy()
                            if folder:
                                asyncio.run_coroutine_threadsafe(
                                    websocket.send(json.dumps({"type": "jarvis_os_folder_picked", "path": folder})),
                                    _loop
                                )
                        except Exception as e:
                            print(f"[Bramio OS] Erreur pick folder: {e}")
                    threading.Thread(target=_pick_folder, daemon=True).start()
                elif data.get("type") == "jarvis_os_install":
                    path = data.get("path")
                    if path:
                        cfg = _charger_config()
                        cfg["jarvis_os_path"] = path

                        try:
                            import json as _j
                            with open(_JARVIS_CONFIG_PATH, "w", encoding="utf-8") as _f:
                                _j.dump(cfg, _f, indent=4)
                        except Exception as e:
                            print(f"[Bramio OS] Save config error: {e}")

                        # Création dossiers
                        data_path = os.path.join(path, "jarvis_os_data")
                        shared_path = os.path.join(path, "jarvis_os_shared")
                        os.makedirs(data_path, exist_ok=True)
                        os.makedirs(shared_path, exist_ok=True)

                        loop = asyncio.get_running_loop()
                        threading.Thread(target=_install_jarvis_os, args=(path, websocket, loop), daemon=True).start()
                elif data.get("type") == "jarvis_os_start":
                    import subprocess
                    try:
                        await executer_commande(["docker", "start", "jarvis_os"])
                    except FileNotFoundError: pass
                elif data.get("type") == "jarvis_os_stop":
                    import subprocess
                    try:
                        await executer_commande(["docker", "stop", "jarvis_os"])
                    except FileNotFoundError: pass
                    await websocket.send(json.dumps({"type": "jarvis_os_stopped"}))
                elif data.get("type") == "jarvis_os_install_app":
                    pkg = data.get("pkg", "").strip()
                    name = data.get("name", pkg)
                    if pkg:
                        # Capture the running loop HERE (in the async context), before the thread
                        _install_loop = asyncio.get_running_loop()

                        def _install_app(pkg=pkg, name=name, _loop=_install_loop):
                            import subprocess as _sp

                            def _send(msg, done=False, success=True):
                                asyncio.run_coroutine_threadsafe(
                                    websocket.send(json.dumps({
                                        "type": "jarvis_os_app_install_progress",
                                        "pkg": pkg, "log": msg, "done": done, "success": success
                                    })), _loop
                                )
                            try:
                                custom_script = data.get("script", "")
                                if custom_script:
                                    # Run custom bash script (e.g. for Brave, which needs repo setup)
                                    cmd = ["docker", "exec", "-u", "root", "jarvis_os",
                                           "bash", "-c", f"DEBIAN_FRONTEND=noninteractive {custom_script} 2>&1"]
                                    _send(f"▶ Installation de {name} (script dédié)...")
                                else:
                                    is_snap = "--snap" in pkg
                                    real_pkg = pkg.replace("--classic --snap", "").replace("--snap", "").strip()
                                    if is_snap:
                                        snap_flag = "--classic" if "--classic" in pkg else ""
                                        cmd = ["docker", "exec", "-u", "root", "jarvis_os",
                                               "bash", "-c", f"snap install {snap_flag} {real_pkg} 2>&1"]
                                    else:
                                        cmd = ["docker", "exec", "-u", "root", "jarvis_os",
                                               "bash", "-c", f"DEBIAN_FRONTEND=noninteractive apt-get install -y {real_pkg} 2>&1"]
                                    _send(f"▶ apt install {real_pkg}...")

                                process = _sp.Popen(
                                    cmd, stdout=_sp.PIPE, stderr=_sp.STDOUT,
                                    text=True, bufsize=1, encoding='utf-8', errors='replace'
                                )
                                for line in process.stdout:
                                    line = line.strip()
                                    if line:
                                        _send(line)
                                process.wait()
                                if process.returncode == 0:
                                    _send(f"✅ {name} installé avec succès !", done=True, success=True)
                                else:
                                    _send(f"❌ Erreur installation {name} (code {process.returncode})", done=True, success=False)
                            except Exception as e:
                                _send(f"❌ Exception: {e}", done=True, success=False)

                        threading.Thread(target=_install_app, daemon=True).start()

                elif data.get("type") == "jarvis_os_restart":
                    import subprocess
                    try:
                        await executer_commande(["docker", "restart", "jarvis_os"])
                    except FileNotFoundError: pass
                elif data.get("type") == "jarvis_os_uninstall":
                    import subprocess
                    import shutil
                    try:
                        await executer_commande(["docker", "rm", "-f", "jarvis_os"])
                    except FileNotFoundError: pass
                    cfg = _charger_config()
                    path = cfg.get("jarvis_os_path")
                    if path and os.path.exists(path):
                        try:
                            shutil.rmtree(path, ignore_errors=True)
                        except:
                            pass
                    cfg.pop("jarvis_os_path", None)
                    try:
                        import json as _j
                        with open(_JARVIS_CONFIG_PATH, "w", encoding="utf-8") as _f:
                            _j.dump(cfg, _f, indent=4)
                    except:
                        pass
                    await websocket.send(json.dumps({"type": "jarvis_os_stopped"}))
                elif data.get("type") == "jarvis_os_open_shared":
                    cfg = _charger_config()
                    path = cfg.get("jarvis_os_path")
                    if path:
                        shared_path = os.path.normpath(os.path.join(path, "jarvis_os_shared"))
                        if os.path.exists(shared_path):
                            import subprocess
                            subprocess.Popen(['explorer', shared_path])
                elif data.get("type") == "open_shadowbroker":
                    # ── Ouvre la carte OSINT (God's Eye View, alimente par ShadowBroker) ──
                    # Le type de message reste open_shadowbroker : c'est lui que
                    # le HUD et la liste blanche de gateway.js connaissent.
                    _sb_url = GODSEYE_URL
                    try:
                        # _ouvrir_url et non webbrowser.open : passee en
                        # REFERENCE a to_thread, cette ouverture avait echappe
                        # au remplacement automatique. Un passage oblige qu'on
                        # contourne une fois ne protege plus de rien.
                        await asyncio.to_thread(_ouvrir_url, _sb_url)
                        await websocket.send(json.dumps({"type": "shadowbroker_opened", "url": _sb_url}))
                        print(f"[SHADOWBROKER] Dashboard ouvert : {_sb_url}")
                    except Exception as _e:
                        print(f"[SHADOWBROKER] ouverture KO : {_e}")
                elif data.get("type") == "user_input":
                    texte = data.get("text", "").strip()
                    if texte:
                        print(f"[HUD] Commande clavier : {texte}")
                        # Question TAPEE -> canal texte : le prompt systeme y
                        # autorise la profondeur et les blocs de code, et la
                        # reponse part d'un bloc sans etre lue a voix haute.
                        asyncio.ensure_future(traiter_reponse_ia(texte, canal="texte"))
                elif data.get("type") == "open_file_location":
                    path = data.get("path")
                    if path and os.path.exists(path):
                        try:
                            print(f"[WEB] Ouverture du dossier contenant : {path}")
                            import subprocess
                            subprocess.Popen(['explorer', '/select,', os.path.normpath(path)])
                        except Exception as e:
                            print(f"[WEB] Erreur ouverture fichier: {e}")
                elif data.get("type") == "screen_frame":
                    req_id = data.get("id")
                    if req_id in PENDING_SCREEN_CAPTURES:
                        fut = PENDING_SCREEN_CAPTURES.pop(req_id)
                        if "error" in data:
                            fut.set_exception(Exception(data["error"]))
                        else:
                            fut.set_result(data["data"])
                    print(f"[VISION] Frame recue pour ID: {req_id}")
                elif data.get("type") == "camera_capture_response":
                    req_id = data.get("id")
                    if req_id in PENDING_CAMERA_CAPTURES:
                        fut = PENDING_CAMERA_CAPTURES.pop(req_id)
                        if data.get("success") is False:
                            fut.set_exception(Exception(data.get("error", "Erreur capture inconnue")))
                        else:
                            fut.set_result(data.get("image"))
                    print(f"[CAMERA] Capture recue pour ID: {req_id}")
                elif data.get("type") == "webcam_state":
                    global WEBCAM_ACTIVE
                    WEBCAM_ACTIVE = data.get("active", False)
                    builtins.WEBCAM_ACTIVE = WEBCAM_ACTIVE
                    print(f"[CAMERA] Etat webcam mis a jour : {'ACTIF' if WEBCAM_ACTIVE else 'INACTIF'}")
                # ── Auto-diagnostic et propositions d'amelioration ──────
                # Bramio rend compte de son propre etat, puis propose des
                # correctifs sous forme de PROMPTS pour un agent de code.
                # Il n'ecrit jamais lui-meme : voir auto_amelioration.py.
                elif data.get("type") == "get_auto_diagnostic":
                    try:
                        import auto_diagnostic
                        _constats = await asyncio.to_thread(auto_diagnostic.diagnostiquer)
                        await websocket.send(json.dumps({
                            "type": "auto_diagnostic", "constats": _constats}))
                    except Exception as _e_diag:
                        await websocket.send(json.dumps({
                            "type": "auto_diagnostic", "constats": [],
                            "erreur": repr(_e_diag)}))

                # ── Courrier trie par categorie + brouillon de reponse ──
                # Lecture et redaction seulement. Aucun envoi : Bramio ne
                # sait pas envoyer d'e-mail, et le jour ou il saura, ce sera
                # derriere une validation explicite.
                elif data.get("type") == "get_courrier":
                    # En tâche de fond (08/12) : relever trois comptes prend près d'une minute, et ce gestionnaire traite
                    # les messages d'une connexion un par un : get_settings, la météo… attendaient derrière et expiraient.
                    async def _courrier_fond(_lim=int(data.get("limite") or 10), _ws=websocket):
                        try:
                            import email_hub, mail_tri

                            def _relever_et_classer():
                                d = email_hub.boite_unifiee(_lim)
                                msgs = mail_tri.classer(d.get("messages", []))
                                return {"comptes": d.get("accounts", []),
                                        "groupes": mail_tri.par_categorie(msgs),
                                        "total": len(msgs),
                                        "configure": d.get("configured", True)}
                            # to_thread : IMAP sur trois comptes + un appel modele.
                            _c = await asyncio.to_thread(_relever_et_classer)
                            await _ws.send(json.dumps({"type": "courrier", **_c}))
                        except Exception as _e_c:
                            try:
                                await _ws.send(json.dumps({
                                    "type": "courrier", "groupes": {}, "comptes": [],
                                    "total": 0, "erreur": repr(_e_c)}))
                            except Exception:
                                pass
                    lancer_tache_arriere_plan(_courrier_fond())

                elif data.get("type") == "lire_mail":
                    try:
                        import email_hub
                        _m = await asyncio.to_thread(
                            email_hub.lire_message, data.get("compte"), data.get("id"))
                        await websocket.send(json.dumps({"type": "mail_contenu", "message": _m}))
                    except Exception as _e_l:
                        await websocket.send(json.dumps({
                            "type": "mail_contenu", "message": None, "erreur": repr(_e_l)}))

                elif data.get("type") == "proposer_reponse_mail":
                    # Redige, n'envoie pas. Le brouillon est affiche a l'ecran
                    # et c'est l'utilisateur qui decide de la suite.
                    try:
                        import email_hub, mail_tri
                        _cpt, _id = data.get("compte"), data.get("id")

                        def _rediger():
                            msg = email_hub.lire_message(_cpt, _id) or {}
                            return mail_tri.proposer_reponse(
                                msg, corps=msg.get("corps") or msg.get("body") or "",
                                consigne=data.get("consigne") or "")
                        _b = await asyncio.to_thread(_rediger)
                        await websocket.send(json.dumps({
                            "type": "brouillon_mail", "id": _id, **_b}))
                    except Exception as _e_b:
                        await websocket.send(json.dumps({
                            "type": "brouillon_mail", "ok": False, "erreur": repr(_e_b)}))

                elif data.get("type") == "envoyer_mail":
                    # SEULE action du projet qui soit irreversible ET adressee
                    # a un tiers. Niveau 7 cote passerelle, plus confirme=True
                    # exige par mail_envoi : deux verrous independants, et le
                    # contenu exact est affiche avant chacun.
                    try:
                        import email_hub, mail_envoi

                        def _expedier():
                            original = None
                            if data.get("repondre_a_id"):
                                original = email_hub.lire_message(
                                    data.get("compte"), data.get("repondre_a_id"))
                            return mail_envoi.envoyer(
                                data.get("compte"), data.get("destinataire"),
                                data.get("sujet") or "", data.get("corps") or "",
                                repondre_a=original,
                                confirme=bool(data.get("confirme")))
                        _r = await asyncio.to_thread(_expedier)
                        if _r.get("ok"):
                            print("[MAIL] Envoye a %s : %r" % (_r.get("a"), _r.get("sujet")))
                        await websocket.send(json.dumps({"type": "mail_envoye", **_r}))
                    except Exception as _e_env:
                        await websocket.send(json.dumps({
                            "type": "mail_envoye", "ok": False, "erreur": repr(_e_env)}))

                elif data.get("type") == "etat_envoi_mail":
                    try:
                        import mail_envoi
                        _e = await asyncio.to_thread(mail_envoi.verifier_connexions)
                        await websocket.send(json.dumps({
                            "type": "envoi_mail_etat", "comptes": _e}))
                    except Exception as _e_v:
                        await websocket.send(json.dumps({
                            "type": "envoi_mail_etat", "comptes": [], "erreur": repr(_e_v)}))

                elif data.get("type") == "get_agents":
                    # Mode agent : recensement des IA de la machine. Balaie
                    # les processus et sonde des ports -> deporte en thread,
                    # sinon la boucle async gele pendant le scan.
                    try:
                        import agents_scan
                        _ag = await asyncio.to_thread(agents_scan.scanner)
                        await websocket.send(json.dumps({
                            "type": "agents_list", "agents": _ag}))
                    except Exception as _e_ag:
                        await websocket.send(json.dumps({
                            "type": "agents_list", "agents": [], "erreur": repr(_e_ag)}))

                elif data.get("type") == "get_propositions":
                    try:
                        import auto_amelioration
                        _props = await asyncio.to_thread(auto_amelioration.proposer)
                        _pret, _motif = await asyncio.to_thread(auto_amelioration._depot_pret)
                        await websocket.send(json.dumps({
                            "type": "propositions", "propositions": _props,
                            "depot_pret": _pret, "depot_motif": _motif,
                            "agents": list(auto_amelioration.AGENTS)}))
                    except Exception as _e_prop:
                        await websocket.send(json.dumps({
                            "type": "propositions", "propositions": [],
                            "erreur": repr(_e_prop)}))

                elif data.get("type") == "envoyer_proposition":
                    # Envoi REEL du prompt a un agent qui modifiera des
                    # fichiers. Niveau 10 cote passerelle : jamais atteint
                    # sans un accord explicite de l'utilisateur.
                    try:
                        import auto_amelioration
                        _cle = data.get("cle")
                        _choix = next((p for p in auto_amelioration.proposer()
                                       if p["cle"] == _cle), None)
                        if _choix is None:
                            _res = {"ok": False, "erreur": "proposition inconnue : %s" % _cle}
                        else:
                            _res = await asyncio.to_thread(
                                auto_amelioration.envoyer, _choix,
                                data.get("agent") or auto_amelioration.AGENT_DEFAUT,
                                bool(data.get("confirme")))
                        await websocket.send(json.dumps({
                            "type": "proposition_resultat", "cle": _cle, **_res}))
                    except Exception as _e_env:
                        await websocket.send(json.dumps({
                            "type": "proposition_resultat", "ok": False,
                            "erreur": repr(_e_env)}))

                elif data.get("type") == "tache_nocturne":
                    # Déclenchement EXPLICITE (bouton HUD/iOS), à côté du
                    # déclenchement par phrase dans traiter_reponse_ia. Même
                    # garde de capacité, même file — un seul mécanisme, deux
                    # portes d'entrée.
                    import catalogue as _catalogue_nuit2
                    if not _catalogue_nuit2.action_autorisee("tache_nocturne"):
                        await websocket.send(json.dumps({
                            "type": "tache_nocturne_resultat",
                            "erreur": _catalogue_nuit2.refus("tache_nocturne")}))
                    else:
                        _description = str(data.get("description", "")).strip()
                        if len(_description.split()) < 3:
                            await websocket.send(json.dumps({
                                "type": "tache_nocturne_resultat",
                                "erreur": "description trop courte"}))
                        else:
                            import taches_nocturnes
                            _heure = data.get("heure") or None
                            try:
                                _id_tache = taches_nocturnes.mettre_en_file(_description, source="hud", heure=_heure)
                            except ValueError as _e_heure:
                                await websocket.send(json.dumps({
                                    "type": "tache_nocturne_resultat", "erreur": str(_e_heure)}))
                                continue
                            await websocket.send(json.dumps({
                                "type": "tache_nocturne_resultat", "id": _id_tache}))

                elif data.get("type") == "orchestration_sous_taches":
                    # Déclenchement EXPLICITE, éléments déjà connus du client
                    # (HUD, iOS...) — contourne le détecteur heuristique de
                    # orchestrateur.py, qui sert le canal texte/voix où les
                    # éléments ne sont pas toujours nommés dans la phrase.
                    # Même garde que le déclenchement automatique : la
                    # capacité doit être active.
                    import catalogue as _catalogue_orch2
                    if not _catalogue_orch2.action_autorisee("orchestration_sous_taches"):
                        await websocket.send(json.dumps({
                            "type": "orchestration_resultat",
                            "erreur": _catalogue_orch2.refus("orchestration_sous_taches")}))
                    else:
                        import orchestrateur
                        _elements = [str(e) for e in data.get("elements", []) if str(e).strip()][:orchestrateur.LIMITE_SANS_CONFIRMATION]
                        _texte_base = data.get("texte", "")
                        if len(_elements) < 2 or not _texte_base:
                            await websocket.send(json.dumps({
                                "type": "orchestration_resultat",
                                "erreur": "il faut au moins 2 éléments et un texte de base"}))
                        else:
                            _decomp = {"nombre": len(_elements), "elements": _elements,
                                       "confirmation_requise": False, "plafonne_a": len(_elements)}
                            _resultats = await orchestrateur.executer_sous_taches(
                                _decomp, _texte_base, demander_ia_isolee)
                            await websocket.send(json.dumps({
                                "type": "orchestration_resultat",
                                "resultats": _resultats,
                                "synthese": orchestrateur.synthese(_resultats)}))

                elif data.get("type") == "get_catalogue":
                    # Expose catalogue.py sur le fil brut : n'importe quel client
                    # (app iOS, script, futur front) lit la LISTE REELLE plutot
                    # qu'une copie recopiee a la main qui divergerait a la
                    # premiere capacite ajoutee — exactement ce que
                    # catalogue.py existe pour eviter.
                    try:
                        import catalogue
                        _mode = data.get("mode") or catalogue.mode_installe()
                        _actives = catalogue.activees()
                        _liste = catalogue.catalogue(_mode)
                        for _c in _liste:
                            _c["activee"] = _c["cle"] in _actives
                        await websocket.send(json.dumps({
                            "type": "catalogue",
                            "mode": _mode,
                            "capacites": _liste,
                        }))
                    except Exception as _e_cat:
                        await websocket.send(json.dumps({
                            "type": "catalogue", "capacites": [], "erreur": repr(_e_cat)}))

                elif data.get("type") == "set_capacites":
                    # Retire/rend une protection : le meme mecanisme que le
                    # premier lancement (definir_activees), appelable a tout
                    # moment depuis un client distant (app iOS). Le mode reste
                    # celui de l'installation, et une capacite de niveau eleve
                    # ne s'active qu'avec la phrase recopiee (champ "phrase") :
                    # voir catalogue.changement_distant.
                    try:
                        import catalogue
                        _cles, _mode, _refus_dist, _conf_req = catalogue.changement_distant(
                            data.get("cles", []), data.get("mode"), data.get("phrase") or "")
                        retenues, refusees = catalogue.definir_activees(_cles, _mode)
                        refusees = _refus_dist + refusees
                        _actives = set(retenues)
                        _liste = catalogue.catalogue(_mode)
                        for _c in _liste:
                            _c["activee"] = _c["cle"] in _actives
                        await websocket.send(json.dumps({
                            "type": "capacites_definies",
                            "mode": _mode,
                            "retenues": retenues,
                            "refusees": refusees,
                            "confirmation_requise": _conf_req,
                            "phrase": catalogue.PHRASE_ACTIVATION if _conf_req else "",
                            "capacites": _liste,
                        }))
                    except Exception as _e_setcap:
                        await websocket.send(json.dumps({
                            "type": "capacites_definies", "retenues": [], "refusees": [],
                            "erreur": repr(_e_setcap)}))

                elif data.get("type") == "get_plugins":
                    # L'inventaire REEL du dossier plugins/, cassees comprises.
                    # Le HUD ne recopie pas une liste : il lit celle-ci, sinon
                    # elle divergerait des la premiere competence generee.
                    # Garde ajoutee en revue de code (2026-09-18) : cette
                    # branche repondait sans jamais verifier action_autorisee,
                    # contrairement a sa jumelle toggle_plugin juste en dessous.
                    import catalogue as _cat_gp
                    _ok_gp, _refus_gp = _cat_gp.autorisation("get_plugins")
                    if not _ok_gp:
                        await websocket.send(json.dumps({
                            "type": "plugins", "plugins": [], "erreur": _refus_gp}))
                    else:
                        try:
                            import plugins_manager
                            await websocket.send(json.dumps({
                                "type": "plugins", "plugins": plugins_manager.lister()}))
                        except Exception as _e_pl:
                            await websocket.send(json.dumps({
                                "type": "plugins", "plugins": [], "erreur": repr(_e_pl)}))

                elif data.get("type") == "toggle_plugin":
                    import plugins_manager
                    import catalogue as _cat_pl
                    if not _cat_pl.action_autorisee("toggle_plugin"):
                        await websocket.send(json.dumps({
                            "type": "plugin_bascule", "ok": False,
                            "erreur": _cat_pl.refus("toggle_plugin")}))
                    else:
                        _ok_pl, _raison_pl = plugins_manager.basculer(
                            data.get("nom", ""), bool(data.get("actif")))
                        await websocket.send(json.dumps({
                            "type": "plugin_bascule", "ok": _ok_pl,
                            "raison": _raison_pl,
                            "plugins": plugins_manager.lister()}))

                elif data.get("type") == "presse_papiers":
                    # Traduire / resumer / expliquer / corriger ce qui est
                    # copie. Le module lit et fabrique la consigne ; le choix
                    # du modele reste ici, comme pour tout le reste.
                    import presse_papiers
                    import catalogue as _cat_pp2
                    if not _cat_pp2.action_autorisee("presse_papiers"):
                        await websocket.send(json.dumps({
                            "type": "presse_papiers_resultat", "ok": False,
                            "erreur": _cat_pp2.refus("presse_papiers")}))
                    else:
                        _mode = data.get("mode", "")
                        _prompt, _source, _raison = presse_papiers.preparer(_mode)
                        if _raison:
                            await websocket.send(json.dumps({
                                "type": "presse_papiers_resultat", "ok": False,
                                "erreur": _raison}))
                        else:
                            _texte_pp = await demander_ia_isolee(_prompt)
                            _remis = False
                            if _mode == "corriger" and _texte_pp:
                                _remis, _ = presse_papiers.ecrire(_texte_pp)
                            await websocket.send(json.dumps({
                                "type": "presse_papiers_resultat", "ok": True,
                                "mode": _mode, "source": _source[:2000],
                                "texte": _texte_pp, "remis_dans_le_presse_papiers": _remis}))

                elif data.get("type") == "agenda_scolaire_sync":
                    # Recopie l'emploi du temps Pronote dans l'agenda Google
                    # dedie. Bloquant (reseau x2), donc deporte dans un thread.
                    import catalogue as _cat_ag
                    if not _cat_ag.action_autorisee("agenda_scolaire_sync"):
                        await websocket.send(json.dumps({
                            "type": "agenda_scolaire_resultat", "ok": False,
                            "erreur": _cat_ag.refus("agenda_scolaire_sync")}))
                    else:
                        import agenda_scolaire
                        _cr = await asyncio.to_thread(agenda_scolaire.synchroniser)
                        await websocket.send(json.dumps({
                            "type": "agenda_scolaire_resultat",
                            "phrase": agenda_scolaire.phrase(_cr), **_cr}))

                elif data.get("type") == "veille_lister":
                    # Garde ajoutee en revue de code (2026-09-18) : voir la
                    # meme note sur get_plugins ci-dessus.
                    import veille_sujets
                    import catalogue as _cat_vl
                    _ok_vl, _refus_vl = _cat_vl.autorisation("veille_lister")
                    if not _ok_vl:
                        await websocket.send(json.dumps({
                            "type": "veille", "sujets": [], "erreur": _refus_vl}))
                    else:
                        await websocket.send(json.dumps({
                            "type": "veille", "sujets": veille_sujets.lister()}))

                elif data.get("type") == "veille_ajouter" or data.get("type") == "veille_retirer":
                    import veille_sujets
                    import catalogue as _cat_v2
                    if not _cat_v2.action_autorisee("veille_lister"):
                        await websocket.send(json.dumps({
                            "type": "veille_resultat", "ok": False,
                            "erreur": _cat_v2.refus("veille_lister")}))
                    else:
                        _sujet = str(data.get("sujet", "")).strip()
                        _ok_v2, _raison_v2 = (veille_sujets.ajouter(_sujet)
                                              if data.get("type") == "veille_ajouter"
                                              else veille_sujets.retirer(_sujet))
                        await websocket.send(json.dumps({
                            "type": "veille_resultat", "ok": _ok_v2,
                            "raison": _raison_v2, "sujets": veille_sujets.lister()}))

                elif data.get("type") == "rappel_os_lister":
                    # Garde ajoutee en revue de code (2026-09-18) : voir la
                    # meme note sur get_plugins ci-dessus.
                    import rappels_os
                    import catalogue as _cat_rl
                    _ok_rl, _refus_rl = _cat_rl.autorisation("rappel_os_lister")
                    if not _ok_rl:
                        await websocket.send(json.dumps({
                            "type": "rappels_os", "disponible": False,
                            "raison": _refus_rl, "rappels": []}))
                    else:
                        # asyncio.to_thread : disponible()/lister() lancent
                        # schtasks (subprocess bloquant, jusqu'a 20s) - trouve
                        # en revue de code (2026-09-18), meme classe de bug
                        # que _config_pour_hud() plus haut.
                        _dispo, _raison_r = await asyncio.to_thread(rappels_os.disponible)
                        await websocket.send(json.dumps({
                            "type": "rappels_os", "disponible": _dispo,
                            "raison": _raison_r,
                            "rappels": await asyncio.to_thread(rappels_os.lister)}))

                elif data.get("type") == "rappel_os_creer":
                    # Rappel confie au Planificateur de taches : il survit a
                    # la fermeture de Bramio, contrairement a boucle_rappels().
                    import rappels_os
                    import catalogue as _cat_r
                    if not _cat_r.action_autorisee("rappel_os_creer"):
                        await websocket.send(json.dumps({
                            "type": "rappel_os_resultat", "ok": False,
                            "erreur": _cat_r.refus("rappel_os_creer")}))
                    else:
                        # asyncio.to_thread : voir la note sur rappel_os_lister
                        # ci-dessus.
                        _ok_r, _detail_r = await asyncio.to_thread(
                            rappels_os.programmer,
                            data.get("texte", ""), data.get("heure", ""),
                            data.get("date") or None)
                        await websocket.send(json.dumps({
                            "type": "rappel_os_resultat", "ok": _ok_r,
                            "id": _detail_r if _ok_r else "",
                            "erreur": "" if _ok_r else _detail_r,
                            "rappels": await asyncio.to_thread(rappels_os.lister)}))

                elif data.get("type") == "rappel_os_supprimer":
                    # Garde ajoutee en revue de code (2026-09-18) : cette
                    # branche supprimait une tache planifiee sans jamais
                    # verifier action_autorisee, contrairement a sa jumelle
                    # rappel_os_creer juste au-dessus.
                    import rappels_os
                    import catalogue as _cat_rs
                    _ok_rs, _refus_rs = _cat_rs.autorisation("rappel_os_supprimer")
                    if not _ok_rs:
                        await websocket.send(json.dumps({
                            "type": "rappel_os_resultat", "ok": False,
                            "erreur": _refus_rs, "rappels": []}))
                    else:
                        # asyncio.to_thread : voir la note sur rappel_os_lister
                        # ci-dessus.
                        _ok_r2, _raison_r2 = await asyncio.to_thread(
                            rappels_os.supprimer, data.get("id", ""))
                        await websocket.send(json.dumps({
                            "type": "rappel_os_resultat", "ok": _ok_r2,
                            "erreur": "" if _ok_r2 else _raison_r2,
                            "rappels": await asyncio.to_thread(rappels_os.lister)}))

                elif data.get("type") == "get_memoire_resume":
                    import memoire_partagee
                    try:
                        await websocket.send(json.dumps({
                            "type": "memoire_resume", "data": memoire_partagee.resume()}))
                    except Exception as _e_mp:
                        await websocket.send(json.dumps({"type": "memoire_resume", "erreur": repr(_e_mp)}))

                elif data.get("type") == "memoire_ecrire":
                    import memoire_partagee
                    try:
                        chemin = memoire_partagee.ecrire(
                            data.get("dossier"), data.get("id"), data.get("corps", ""),
                            source=data.get("source", "jarvis"),
                            sujet=data.get("sujet"), titre=data.get("titre"))
                        await websocket.send(json.dumps({"type": "memoire_ecrite", "chemin": str(chemin)}))
                    except Exception as _e_mp:
                        await websocket.send(json.dumps({"type": "memoire_ecrite", "erreur": str(_e_mp)}))

                elif data.get("type") == "memoire_lire":
                    import memoire_partagee
                    try:
                        note = memoire_partagee.lire(data.get("dossier"), data.get("id"), data.get("source"))
                        await websocket.send(json.dumps({"type": "memoire_note", "note": note}))
                    except Exception as _e_mp:
                        await websocket.send(json.dumps({"type": "memoire_note", "erreur": str(_e_mp)}))

                elif data.get("type") == "memoire_lister":
                    import memoire_partagee
                    try:
                        notes = memoire_partagee.lister(data.get("dossier"), data.get("source"))
                        await websocket.send(json.dumps({"type": "memoire_liste", "notes": notes}))
                    except Exception as _e_mp:
                        await websocket.send(json.dumps({"type": "memoire_liste", "erreur": str(_e_mp)}))

                elif data.get("type") == "memoire_chercher":
                    import memoire_partagee
                    resultat = memoire_partagee.chercher(data.get("motif", ""))
                    resultat["type"] = "memoire_resultats"
                    await websocket.send(json.dumps(resultat))

                elif data.get("type") == "memoire_supprimer":
                    import memoire_partagee
                    try:
                        ok = memoire_partagee.supprimer(data.get("dossier"), data.get("id"), data.get("source"))
                        await websocket.send(json.dumps({"type": "memoire_supprimee", "ok": ok}))
                    except Exception as _e_mp:
                        await websocket.send(json.dumps({"type": "memoire_supprimee", "erreur": str(_e_mp)}))

                elif data.get("type") == "get_settings":
                    import json as _j
                    try:
                        _p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "jarvis_config.json")
                        with open(_p, "r", encoding="utf-8") as _f:
                            config_data = _j.load(_f)
                    except Exception:
                        config_data = {}
                    # asyncio.to_thread : _config_pour_hud() lance nvidia-smi
                    # (subprocess bloquant, jusqu'a 3s) et enumere les micros
                    # en synchrone - appele nu ici bloquait toute la boucle
                    # asyncio (voix + tous les clients WebSocket). Trouve en
                    # revue de code (2026-09-18).
                    await websocket.send(json.dumps({
                        "type": "settings_data",
                        "data": await asyncio.to_thread(_config_pour_hud, config_data)}))
                elif data.get("type") == "get_agent_models":
                    import agent_model_manager
                    info = agent_model_manager.get_agent_models_info(CHOSEN_MODELS)
                    await websocket.send(json.dumps({"type": "agent_models_info", "data": info}))
                elif data.get("type") == "set_agent_models":
                    import agent_model_manager
                    new_models = data.get("models")
                    if new_models and isinstance(new_models, dict):
                        updated_models = agent_model_manager.set_agent_models(new_models)
                        CHOSEN_MODELS = updated_models
                        print(f"[AGENT MODELE] Modèles modifiés avec succès : {CHOSEN_MODELS}")
                        await websocket.send(json.dumps({"type": "agent_model_updated", "models": CHOSEN_MODELS}))
                elif data.get("type") == "vpn_get_countries":
                    import vpn
                    countries = vpn.get_countries()
                    await websocket.send(json.dumps({"type": "vpn_countries", "countries": countries}))
                elif data.get("type") == "vpn_get_status":
                    # Deux bugs vivaient dans ces trois lignes :
                    #
                    # 1. `ip_info` n'etait defini NULLE PART -> NameError avant
                    #    l'envoi, exception avalee par le handler, aucune
                    #    reponse. Le panneau VPN du HUD attendait 45s puis
                    #    affichait « indisponible ». Depuis toujours.
                    # 2. vpn.get_status() lance un subprocess PowerShell
                    #    SYNCHRONE : appele tel quel dans un handler async, il
                    #    gelait toute la boucle le temps du demarrage de
                    #    PowerShell. Meme famille que geocoder_ville.
                    import vpn
                    status = await asyncio.to_thread(vpn.get_status)
                    # L'IP publique n'a de sens que VPN connecte, et l'appel
                    # reseau ne doit pas retarder l'etat lui-meme : on ne le
                    # tente que dans ce cas, avec un delai court.
                    ip_info = {}
                    if status.get("connected"):
                        def _ip_publique():
                            try:
                                return requests.get("https://ipapi.co/json/", timeout=4).json()
                            except Exception as _e:
                                return {"erreur": str(_e)[:120]}
                        ip_info = await asyncio.to_thread(_ip_publique)
                    await websocket.send(json.dumps({
                        "type": "vpn_status", "status": status, "ip_info": ip_info}))
                elif data.get("type") == "toggle_startup":
                    config_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "jarvis_config.json")
                    try:
                        with open(config_path, "r", encoding="utf-8") as f:
                            cfg = json.load(f)
                    except:
                        cfg = {}

                    enabled = data.get("enabled", False)
                    cfg["launch_on_startup"] = enabled

                    with open(config_path, "w", encoding="utf-8") as f:
                        json.dump(cfg, f, indent=4)

                    if enabled:
                        activer_demarrage_windows()
                    else:
                        desactiver_demarrage_windows()

                    await websocket.send(json.dumps({"type": "startup_toggled", "enabled": enabled}))
                elif data.get("type") == "vpn_connect":
                    import vpn
                    country = data.get("country", "")

                    async def async_connect_task(country_code):
                        def run_connect():
                            return vpn.connect(country_code)
                        loop = asyncio.get_running_loop()
                        result = await loop.run_in_executor(None, run_connect)
                        if result.get("success"):
                            asyncio.create_task(parler(f"{nom_utilisateur()}, la connexion VPN vers le pays {country_code} a été établie avec succès."))
                        else:
                            if result.get("error") != "Annulé par l'utilisateur.":
                                asyncio.create_task(parler(f"Désolé {nom_utilisateur()}, la connexion VPN a échoué. {result.get('error', '')}"))
                        try:
                            await websocket.send(json.dumps({"type": "vpn_connect_result", "result": result}))
                        except Exception:
                            pass

                    asyncio.create_task(async_connect_task(country))
                elif data.get("type") == "vpn_disconnect":
                    import vpn
                    def run_disconnect():
                        return vpn.disconnect()
                    loop = asyncio.get_running_loop()
                    result = await loop.run_in_executor(None, run_disconnect)
                    asyncio.create_task(parler(f"{nom_utilisateur()}, la connexion VPN a été coupée. Retour à la connexion standard."))
                    await websocket.send(json.dumps({"type": "vpn_disconnect_result", "result": result}))
                elif data.get("type") == "vpn_cancel":
                    import vpn
                    def run_cancel():
                        vpn.cancel_connection()
                    loop = asyncio.get_running_loop()
                    await loop.run_in_executor(None, run_cancel)
                    asyncio.create_task(parler(f"{nom_utilisateur()}, la connexion VPN a été annulée."))
                    await websocket.send(json.dumps({"type": "vpn_cancel_result", "success": True}))
                elif data.get("type") == "get_meteo":
                    # Meteo A LA DEMANDE. Jusqu'ici elle n'etait que POUSSEE
                    # (action weather_panel) quand l'utilisateur la demandait
                    # a la voix : aucun moyen de l'interroger depuis une
                    # interface. Ajoute pour le panneau meteo du HUD.
                    #
                    # to_thread obligatoire : get_meteo_structuree() appelle
                    # geocoder_ville() puis open-meteo, deux requests.get()
                    # SYNCHRONES. Les laisser dans la boucle async gelerait
                    # tout Bramio le temps des appels reseau — c'est
                    # exactement ce qui s'est produit via update_settings.
                    _ville_meteo = data.get("ville") or None
                    _meteo = await asyncio.to_thread(get_meteo_structuree, _ville_meteo)
                    await websocket.send(json.dumps({
                        "type": "meteo_data", "data": _meteo}))

                elif data.get("type") == "get_agenda_scolaire":
                    # Emploi du temps du jour A LA DEMANDE, pour le panneau
                    # SCOLAIRE du HUD. Meme patron que get_meteo : reseau
                    # synchrone (appel HA) -> to_thread obligatoire, sinon ca
                    # gele Bramio le temps de l'appel, comme deja constate
                    # avec update_settings et vpn_get_status.
                    #
                    # Reutilise EXACTEMENT les fonctions d'agenda_scolaire.py
                    # deja verifiees par _test_agenda_scolaire.py — aucune
                    # nouvelle lecture de capteur ici. Devoirs/notes/evaluations
                    # sont dans get_devoirs_notes, juste en dessous : capteurs
                    # differents, cadence de lecture differente, autant les
                    # separer plutot qu'un message qui grossit indefiniment.
                    import catalogue as _cat_scol
                    if not _cat_scol.action_autorisee("get_agenda_scolaire"):
                        await websocket.send(json.dumps({
                            "type": "agenda_scolaire_data", "cours": [],
                            "erreur": _cat_scol.refus("get_agenda_scolaire")}))
                    else:
                        import agenda_scolaire

                        def _lire_agenda_scolaire():
                            bruts, raison = agenda_scolaire.cours_depuis_ha()
                            if raison:
                                return [], raison
                            fiches, _ecartes = agenda_scolaire.normaliser_tout(bruts)
                            return fiches, ""

                        _fiches_scol, _erreur_scol = await asyncio.to_thread(_lire_agenda_scolaire)
                        await websocket.send(json.dumps({
                            "type": "agenda_scolaire_data",
                            "cours": _fiches_scol, "erreur": _erreur_scol}))

                elif data.get("type") == "get_devoirs_notes":
                    # Devoirs, evaluations, notes et moyenne generale — meme
                    # capacite que get_agenda_scolaire (agenda_scolaire),
                    # meme patron to_thread (appel HA synchrone).
                    #
                    # Cles Pronote VERIFIEES dans le code source de
                    # l'integration (delphiki/hass-pronote, pronote_formatter.py)
                    # le 01/09/2026, pas devinees — contrairement au premier
                    # jet de l'emploi du temps, qui avait du tolerer plusieurs
                    # noms de cles possibles faute de source fiable a l'epoque.
                    import catalogue as _cat_dn
                    if not _cat_dn.action_autorisee("get_devoirs_notes"):
                        await websocket.send(json.dumps({
                            "type": "devoirs_notes_data",
                            "devoirs": [], "evaluations": [], "notes": [], "moyenne": None,
                            "raisons": [_cat_dn.refus("get_devoirs_notes")]}))
                    else:
                        import agenda_scolaire
                        _donnees_dn, _raisons_dn = await asyncio.to_thread(
                            agenda_scolaire.devoirs_evaluations_notes)
                        await websocket.send(json.dumps({
                            "type": "devoirs_notes_data", "raisons": _raisons_dn, **_donnees_dn}))

                elif data.get("type") == "get_plan_revision":
                    # Plan de revision genere (devoirs + evaluations etales
                    # sur 7 jours) — meme capacite/patron que get_devoirs_notes,
                    # reutilise devoirs_evaluations_notes() en dessous via
                    # agenda_scolaire.plan_revision(), aucune nouvelle lecture
                    # de capteur.
                    import catalogue as _cat_pr
                    if not _cat_pr.action_autorisee("get_plan_revision"):
                        await websocket.send(json.dumps({
                            "type": "plan_revision_data",
                            "plan": None,
                            "raisons": [_cat_pr.refus("get_plan_revision")]}))
                    else:
                        import agenda_scolaire
                        _minutes_pr = data.get("minutes_par_soir", 75)
                        try:
                            _minutes_pr = int(_minutes_pr)
                        except (TypeError, ValueError):
                            _minutes_pr = 75
                        _plan_pr, _raisons_pr = await asyncio.to_thread(
                            agenda_scolaire.plan_revision, None, _minutes_pr)
                        await websocket.send(json.dumps({
                            "type": "plan_revision_data",
                            "plan": _plan_pr, "raisons": _raisons_pr}))

                elif data.get("type") == "get_revisions":
                    # Quiz prepares dans revisions/ (revisions.py). Le garde
                    # central de ws_handler refuse deja si la capacite est
                    # desactivee.
                    import revisions
                    await websocket.send(json.dumps({
                        "type": "revisions_data",
                        "quiz": await asyncio.to_thread(revisions.quiz_prepares)}))

                elif data.get("type") == "get_shopping_list":
                    listes = _charger_listes()
                    await websocket.send(json.dumps({"type": "shopping_list", "items": listes.get("courses", [])}))
                elif data.get("type") == "update_shopping_list":
                    items = data.get("items", [])
                    listes = _charger_listes()
                    listes["courses"] = items
                    _sauvegarder_listes(listes)
                    msg = json.dumps({"type": "shopping_list", "items": items})
                    if CONNECTED_CLIENTS:
                        await asyncio.gather(*[ws.send(msg) for ws in CONNECTED_CLIENTS], return_exceptions=True)
                elif data.get("type") == "get_obsidian_notes":
                    notes = obsidian_helper.lister_notes()
                    await websocket.send(json.dumps({"type": "obsidian_notes", "notes": notes}))
                elif data.get("type") == "detect_apps":
                    apps = await asyncio.to_thread(lister_applications_installees)
                    await websocket.send(json.dumps({"type": "detected_apps", "apps": apps}))
                elif data.get("type") == "get_installed_programs":
                    programs = list_installed_programs()
                    await websocket.send(json.dumps({"type": "installed_programs", "programs": programs}))
                elif data.get("type") == "uninstall_program":
                    app_name = data.get("name", "")
                    publisher = data.get("publisher", "")
                    install_location = data.get("install_location", "")
                    uninstall_string = data.get("uninstall_string", "")

                    print(f"[UNINSTALLER] Début de la désinstallation de {app_name}...")

                    await websocket.send(json.dumps({
                        "type": "uninstall_progress",
                        "status": "started",
                        "message": f"Lancement de la désinstallation officielle de {app_name}..."
                    }))

                    # Exécuter le processus officiel dans un thread séparé
                    success, msg_un = await asyncio.to_thread(run_uninstall_process, uninstall_string)

                    await websocket.send(json.dumps({
                        "type": "uninstall_progress",
                        "status": "scanning",
                        "message": f"Désinstallation officielle terminée. Recherche de traces résiduelles pour {app_name}..."
                    }))

                    # Lancer le scan des traces
                    leftovers_files = await asyncio.to_thread(scan_file_leftovers, app_name, publisher, install_location)
                    leftovers_reg = await asyncio.to_thread(scan_registry_leftovers, app_name, publisher)
                    all_leftovers = leftovers_files + leftovers_reg

                    print(f"[UNINSTALLER] Scan fini, {len(all_leftovers)} traces trouvées.")

                    await websocket.send(json.dumps({
                        "type": "uninstall_complete",
                        "app_name": app_name,
                        "success": success,
                        "leftovers": all_leftovers
                    }))
                elif data.get("type") == "clean_leftovers":
                    items_to_clean = data.get("items", [])
                    cleaned_count = 0
                    errors = []

                    print(f"[UNINSTALLER] Nettoyage de {len(items_to_clean)} traces...")
                    for item in items_to_clean:
                        success_cl, msg_cl = clean_leftover_item(item)
                        if success_cl:
                            cleaned_count += 1
                        else:
                            errors.append(f"{item.get('path')} : {msg_cl}")

                    await websocket.send(json.dumps({
                        "type": "clean_complete",
                        "cleaned_count": cleaned_count,
                        "total_count": len(items_to_clean),
                        "errors": errors
                    }))
                elif data.get("type") == "get_winget_upgrades":
                    print("[WINGET] Scan des mises à jour demandé...")
                    upgrades = await asyncio.to_thread(lister_mises_a_jour_winget)
                    await websocket.send(json.dumps({
                        "type": "winget_upgrades",
                        "upgrades": upgrades
                    }))
                elif data.get("type") == "run_winget_upgrade":
                    ids = data.get("ids", [])
                    run_all = data.get("all", False)
                    loop = asyncio.get_running_loop()
                    if run_all:
                        print("[WINGET] Lancement de la mise à jour globale...")
                        args = ["winget", "upgrade", "--all", "--accept-package-agreements", "--accept-source-agreements"]
                        lancer_tache_arriere_plan(asyncio.to_thread(run_winget_upgrade_sync, args, loop, websocket))
                    elif ids:
                        async def run_sequence():
                            for idx, pkg_id in enumerate(ids):
                                print(f"[WINGET] Mise à jour de {pkg_id} ({idx+1}/{len(ids)})...")
                                args = ["winget", "upgrade", "--id", pkg_id, "--accept-package-agreements", "--accept-source-agreements"]
                                await asyncio.to_thread(run_winget_upgrade_sync, args, loop, websocket)
                        lancer_tache_arriere_plan(run_sequence())
                elif data.get("type") == "read_obsidian_note":
                    titre = data.get("titre", "")
                    success, content = obsidian_helper.lire_note(titre)
                    if success:
                        await websocket.send(json.dumps({
                            "type": "obsidian_note_content",
                            "titre": titre,
                            "content": content
                        }))
                elif data.get("type") == "save_obsidian_note":
                    titre = data.get("titre", "")
                    content = data.get("content", "")
                    success, msg_result = obsidian_helper.creer_ou_modifier_note(titre, content)
                    if success:
                        notes = obsidian_helper.lister_notes()
                        msg = json.dumps({"type": "obsidian_notes", "notes": notes})
                        if CONNECTED_CLIENTS:
                            await asyncio.gather(*[ws.send(msg) for ws in CONNECTED_CLIENTS], return_exceptions=True)
                elif data.get("type") == "delete_obsidian_note":
                    titre = data.get("titre", "")
                    success, msg_result = obsidian_helper.supprimer_note(titre)
                    if success:
                        notes = obsidian_helper.lister_notes()
                        msg = json.dumps({"type": "obsidian_notes", "notes": notes})
                        if CONNECTED_CLIENTS:
                            await asyncio.gather(*[ws.send(msg) for ws in CONNECTED_CLIENTS], return_exceptions=True)

                # ── Notion : meme forme que le bloc Obsidian ci-dessus, cable
                # en revue de code (2026-09-18). Contrairement a Obsidian
                # (fichiers locaux), Notion fait de vrais appels reseau vers
                # un service externe - d'ou le garde catalogue.autorisation()
                # que les branches Obsidian n'ont pas.
                elif data.get("type") == "get_notion_notes":
                    import notion_helper
                    import catalogue as _cat_no
                    _ok_no, _refus_no = _cat_no.autorisation("get_notion_notes")
                    if not _ok_no:
                        await websocket.send(json.dumps({
                            "type": "notion_notes", "notes": [], "erreur": _refus_no}))
                    else:
                        notes = await asyncio.to_thread(notion_helper.lister_notes)
                        await websocket.send(json.dumps({"type": "notion_notes", "notes": notes}))

                elif data.get("type") == "read_notion_note":
                    import notion_helper
                    import catalogue as _cat_no2
                    titre_no = data.get("titre", "")
                    _ok_no2, _refus_no2 = _cat_no2.autorisation("read_notion_note")
                    if not _ok_no2:
                        await websocket.send(json.dumps({
                            "type": "notion_note_content", "titre": titre_no,
                            "content": "", "erreur": _refus_no2}))
                    else:
                        success_no, content_no = await asyncio.to_thread(
                            notion_helper.lire_note, titre_no)
                        await websocket.send(json.dumps({
                            "type": "notion_note_content", "titre": titre_no,
                            "content": content_no if success_no else "",
                            "erreur": "" if success_no else content_no}))

                elif data.get("type") == "save_notion_note":
                    import notion_helper
                    import catalogue as _cat_no3
                    titre_no2 = data.get("titre", "")
                    contenu_no = data.get("content", "")
                    _ok_no3, _refus_no3 = _cat_no3.autorisation("save_notion_note")
                    if not _ok_no3:
                        await websocket.send(json.dumps({
                            "type": "notion_notes", "notes": [], "erreur": _refus_no3}))
                    else:
                        success_no2, msg_no2 = await asyncio.to_thread(
                            notion_helper.creer_ou_modifier_note, titre_no2, contenu_no)
                        if success_no2:
                            notes_no = await asyncio.to_thread(notion_helper.lister_notes)
                            msg_send = json.dumps({"type": "notion_notes", "notes": notes_no})
                            if CONNECTED_CLIENTS:
                                await asyncio.gather(*[ws.send(msg_send) for ws in CONNECTED_CLIENTS],
                                                     return_exceptions=True)
                        else:
                            await websocket.send(json.dumps({
                                "type": "notion_notes", "notes": [], "erreur": msg_no2}))

                elif data.get("type") == "delete_notion_note":
                    import notion_helper
                    import catalogue as _cat_no4
                    titre_no3 = data.get("titre", "")
                    _ok_no4, _refus_no4 = _cat_no4.autorisation("delete_notion_note")
                    if not _ok_no4:
                        await websocket.send(json.dumps({
                            "type": "notion_notes", "notes": [], "erreur": _refus_no4}))
                    else:
                        success_no3, msg_no3 = await asyncio.to_thread(
                            notion_helper.supprimer_note, titre_no3)
                        if success_no3:
                            notes_no2 = await asyncio.to_thread(notion_helper.lister_notes)
                            msg_send2 = json.dumps({"type": "notion_notes", "notes": notes_no2})
                            if CONNECTED_CLIENTS:
                                await asyncio.gather(*[ws.send(msg_send2) for ws in CONNECTED_CLIENTS],
                                                     return_exceptions=True)
                        else:
                            await websocket.send(json.dumps({
                                "type": "notion_notes", "notes": [], "erreur": msg_no3}))

                # ── Délégation de code : meme chemin que la voix (voir
                # traiter_reponse_ia), en deux temps. Sans "confirme": true le
                # serveur ne fait que repondre ce qu'il LANCERAIT - le HUD doit
                # renvoyer le message avec confirme:true, l'equivalent du « oui ».
                elif data.get("type") == "delegation_projets":
                    import catalogue as _cat_dp
                    _ok_dp, _refus_dp = _cat_dp.autorisation("delegation_projets")
                    if not _ok_dp:
                        await websocket.send(json.dumps({
                            "type": "delegation_projets", "projets": {}, "erreur": _refus_dp}))
                    else:
                        import delegation_code
                        await websocket.send(json.dumps({
                            "type": "delegation_projets", "projets": delegation_code.projets_connus()}))

                elif data.get("type") == "prisme_rgb":
                    # {"type": "prisme_rgb", "texte": "mets le RGB en rouge"} : même chemin que la voix.
                    import catalogue as _cat_pr
                    _ok_pr, _msg_pr = _cat_pr.autorisation("prisme_rgb")
                    if _ok_pr:
                        import rgb_prisme
                        _a_pr = rgb_prisme.detecter(str(data.get("texte", "")))
                        _ok_pr, _msg_pr = (await asyncio.to_thread(rgb_prisme.executer, _a_pr)) if _a_pr \
                            else (False, "phrase RGB non comprise")
                    await websocket.send(json.dumps({"type": "prisme_rgb", "ok": _ok_pr, "message": _msg_pr}))

                elif data.get("type") == "demontage_site":
                    # {"type": "demontage_site", "url": "igloo.inc"} : même chemin que la voix.
                    import catalogue as _cat_ds
                    _ok_ds, _msg_ds = _cat_ds.autorisation("demontage_site")
                    if _ok_ds:
                        import demontage
                        _d_ds = demontage.detecter("démonte ce site " + str(data.get("url", "")))
                        if not (_d_ds and _d_ds["url"]):
                            _ok_ds, _msg_ds = False, "adresse de site invalide"
                        else:
                            _ok_ds, _msg_ds = _demarrer_demontage(_d_ds["url"], _d_ds["domaine"])
                    await websocket.send(json.dumps({"type": "demontage_site", "ok": _ok_ds,
                                                     "erreur": _msg_ds or None}))

                elif data.get("type") == "delegation_code":
                    import catalogue as _cat_dc
                    _ok_dc, _refus_dc = _cat_dc.autorisation("delegation_code")
                    if not _ok_dc:
                        await websocket.send(json.dumps({
                            "type": "delegation_apercu", "ok": False, "erreur": _refus_dc}))
                    else:
                        import delegation_code
                        _nom_dc = str(data.get("projet", "")).strip().lower()
                        _tache_dc = str(data.get("tache", "")).strip()
                        _chemin_dc = delegation_code.projets_connus().get(_nom_dc)
                        if not _tache_dc or not _chemin_dc:
                            await websocket.send(json.dumps({
                                "type": "delegation_apercu", "ok": False,
                                "erreur": "projet inconnu ou tâche vide", "projet": _nom_dc}))
                        else:
                            _peut_dc, _bloq_dc, _infos_dc = await asyncio.to_thread(
                                delegation_code.preparer_execution, _chemin_dc,
                                _agent_natif_disponible())
                            if not _peut_dc:
                                await websocket.send(json.dumps({
                                    "type": "delegation_apercu", "ok": False, "projet": _nom_dc,
                                    "erreur": " ; ".join(_bloq_dc)}))
                            elif data.get("confirme") is not True:
                                await websocket.send(json.dumps({
                                    "type": "delegation_apercu", "ok": True, "projet": _nom_dc,
                                    "chemin": _chemin_dc, "tache": _tache_dc,
                                    "outil": delegation_code.premier_outil_disponible(_agent_natif_disponible()),
                                    "infos": _infos_dc, "confirmation_requise": True}))
                            else:
                                try:
                                    import confiance
                                    await asyncio.to_thread(confiance.enregistrer, "delegation_code",
                                                            True, "projet %s (HUD)" % _nom_dc)
                                except Exception:
                                    pass
                                _ok_ld, _refus_ld = _demarrer_delegation(_nom_dc, _chemin_dc, _tache_dc)
                                await websocket.send(json.dumps({
                                    "type": "delegation_apercu", "ok": _ok_ld, "projet": _nom_dc,
                                    "lance": _ok_ld, "erreur": "" if _ok_ld else _refus_ld}))

                elif data.get("type") == "location_update":
                    USER_LOCATION_GPS = {
                        "lat": data.get("lat"),
                        "lng": data.get("lng")
                    }
                    print(f"[RESTAURANT] Localisation GPS client reçue : {USER_LOCATION_GPS['lat']}, {USER_LOCATION_GPS['lng']}")
                elif data.get("type") == "open_browser":
                    query = data.get("query")
                    try:
                        import secure_browser
                        threading.Thread(target=secure_browser.trigger_browser, args=(query, _WEBVIEW_WINDOW), daemon=True).start()
                    except Exception as e:
                        print(f"[BROWSER] Erreur WebSocket open_browser : {e}")
                elif data.get("type") == "dock_browser":
                    try:
                        import secure_browser
                        secure_browser.dock_browser()
                    except Exception as e:
                        print(f"[BROWSER] Erreur WebSocket dock_browser : {e}")
                elif data.get("type") == "undock_browser":
                    try:
                        import secure_browser
                        secure_browser.undock_browser()
                    except Exception as e:
                        print(f"[BROWSER] Erreur WebSocket undock_browser : {e}")
                elif data.get("type") == "close_browser":
                    try:
                        import secure_browser
                        secure_browser.close_browser_window()
                    except Exception as e:
                        print(f"[BROWSER] Erreur WebSocket close_browser : {e}")
                elif data.get("type") == "toggle_nemotron_asr":
                    wanted = data.get("enabled", False)
                    result_asr = {"type": "nemotron_asr_state", "enabled": False,
                                  "gpu_available": False, "warnings": [], "error": None}
                    if wanted:
                        if not _nemotron_asr_ok:
                            result_asr["error"] = (
                                "NeMo non installé. Installez-le avec : "
                                "pip install nemo_toolkit[asr] torch"
                            )
                            print("[ASR] ⚠ NeMo non installé — impossible d'activer Nemotron ASR")
                        elif NemotronASR is None and _nemotron_instance is None:
                            # IMPORT A CHAUD INTERDIT — il TUE le processus.
                            #
                            # nemotron_asr.py charge pyarrow AVANT torch pour
                            # eviter un conflit OpenMP/MKL sous Windows. Ce
                            # contournement n'est valable qu'au DEMARRAGE :
                            # importe ici, alors que le processus a deja
                            # charge d'autres DLL, arrow.dll leve une
                            # violation d'acces (0xC0000005) qui emporte tout
                            # Bramio. Mesure le 31/08/2026 : deux arrets
                            # "spontanes", chacun declenche par ce bouton, et
                            # aucune trace parce qu'un plantage natif n'est
                            # pas une exception Python — le try/except de
                            # nemotron_asr.py ne peut pas l'attraper.
                            #
                            # On refuse, et on dit exactement pourquoi.
                            #
                            # On n'enregistre AUCUN drapeau : `NEMOTRON_ASR_ENABLED`
                            # est remis a False au demarrage (ligne 321) et n'est
                            # jamais relu depuis la configuration. Ecrire un
                            # reglage qui ne sera pas applique donnerait a
                            # l'utilisateur la certitude fausse d'avoir active
                            # quelque chose. Le chargement au demarrage reste a
                            # faire ; tant qu'il n'existe pas, on le dit.
                            result_asr["error"] = (
                                "Nemotron ne peut pas etre active pendant que Bramio "
                                "tourne : le chargement de ses bibliotheques a chaud "
                                "fait planter le processus (conflit natif pyarrow/torch). "
                                "Le chargement au demarrage n'est pas encore en place, "
                                "donc l'interrupteur reste sans effet pour l'instant."
                            )
                            print("[ASR] Activation refusee : import a chaud interdit "
                                  "(plantage natif pyarrow/torch). Rien n'a ete modifie.")
                        else:
                            if _nemotron_instance is None:
                                _nemotron_instance = NemotronASR()
                            load_result = await asyncio.to_thread(_nemotron_instance.charger_modele)
                            if load_result["success"]:
                                NEMOTRON_ASR_ENABLED = True
                                result_asr["enabled"] = True
                                result_asr["gpu_available"] = _nemotron_instance.is_gpu_available()
                                result_asr["warnings"] = load_result.get("warnings", [])
                                print("[ASR] ✔ Nemotron ASR activé")
                            else:
                                result_asr["error"] = load_result["error"]
                                result_asr["warnings"] = load_result.get("warnings", [])
                                _nemotron_instance.liberer()
                                _nemotron_instance = None
                                print(f"[ASR] ✖ Échec activation : {load_result['error']}")
                    else:
                        NEMOTRON_ASR_ENABLED = False
                        if _nemotron_instance:
                            _nemotron_instance.liberer()
                            _nemotron_instance = None
                        result_asr["enabled"] = False
                        print("[ASR] Nemotron ASR désactivé")
                    _sauvegarder_config({"nemotron_asr_enabled": NEMOTRON_ASR_ENABLED})
                    await websocket.send(json.dumps(result_asr))
                    # Diffuser l'état à tous les clients
                    if CONNECTED_CLIENTS:
                        await asyncio.gather(*[ws.send(json.dumps(result_asr)) for ws in CONNECTED_CLIENTS], return_exceptions=True)
                elif data.get("type") == "install_nemotron_deps":
                    global _nemotron_install_task
                    if _nemotron_install_task is None or _nemotron_install_task.done():
                        _nemotron_install_task = asyncio.create_task(installer_dep_nemotron(websocket))
                        print("[ASR] Tâche d'installation automatique démarrée")
                    else:
                        await websocket.send(json.dumps({
                            "type": "nemotron_install_progress",
                            "status": "error",
                            "stage": "Déjà en cours",
                            "progress": 0,
                            "log": "Une installation est déjà en cours d'exécution.\n"
                        }))
                elif data.get("type") == "uninstall_nemotron_deps":
                    global _nemotron_uninstall_task
                    if _nemotron_uninstall_task is None or _nemotron_uninstall_task.done():
                        _nemotron_uninstall_task = asyncio.create_task(desinstaller_dep_nemotron(websocket))
                        print("[ASR] Tâche de désinstallation automatique démarrée")
                    else:
                        await websocket.send(json.dumps({
                            "type": "nemotron_uninstall_progress",
                            "status": "error",
                            "stage": "Déjà en cours",
                            "progress": 0,
                            "log": "Une désinstallation est déjà en cours d'exécution.\n"
                        }))
                elif data.get("type") == "av_scan_start":
                    import antivirus_scanner
                    if antivirus_scanner.ACTIVE_SCAN_TASK is None or antivirus_scanner.ACTIVE_SCAN_TASK.done():
                        async def ws_broadcast(m):
                            if CONNECTED_CLIENTS:
                                try:
                                    await asyncio.gather(*[ws.send(json.dumps(m)) for ws in CONNECTED_CLIENTS], return_exceptions=True)
                                except Exception:
                                    pass
                        antivirus_scanner.ACTIVE_SCAN_TASK = asyncio.create_task(
                            antivirus_scanner.executer_scan_antivirus(ws_broadcast, parler)
                        )
                        print("[AV] Lancement de la tâche d'analyse antivirus...")
                elif data.get("type") == "av_scan_cancel":
                    import antivirus_scanner
                    if antivirus_scanner.ACTIVE_SCAN_TASK and not antivirus_scanner.ACTIVE_SCAN_TASK.done():
                        antivirus_scanner.ACTIVE_SCAN_TASK.cancel()
                        print("[AV] Tâche d'analyse antivirus annulée par websocket.")
                elif data.get("type") == "av_threat_action":
                    action = data.get("action")
                    threat = data.get("threat", {})
                    t_type = threat.get("type")
                    target = threat.get("target")
                    success = False
                    msg = ""
                    try:
                        def terminate_processes_using_file(filepath):
                            if not filepath or not os.path.exists(filepath):
                                return
                            import psutil
                            normalized_target = os.path.normpath(filepath).lower()
                            for proc in psutil.process_iter(['pid', 'name', 'exe']):
                                try:
                                    exe_path = proc.info.get('exe')
                                    if exe_path and os.path.normpath(exe_path).lower() == normalized_target:
                                        print(f"[AV] Arrêt du processus actif exécutant la menace : {proc.info['name']} (PID {proc.info['pid']})")
                                        p = psutil.Process(proc.info['pid'])
                                        p.terminate()
                                        try:
                                            p.wait(timeout=1.5)
                                        except psutil.TimeoutExpired:
                                            p.kill()
                                except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                                    pass

                        def force_writable(filepath):
                            if filepath and os.path.exists(filepath):
                                import stat
                                try:
                                    os.chmod(filepath, stat.S_IWRITE)
                                except Exception as e:
                                    print(f"[AV] Impossible de changer les permissions de {filepath} : {e}")

                        if action == "allow":
                            if target:
                                config = _charger_config()
                                exclusions = config.get("av_exclusions", [])
                                if target not in exclusions:
                                    exclusions.append(target)
                                _sauvegarder_config({"av_exclusions": exclusions})
                                success = True
                                msg = f"Menace autorisée et ajoutée aux exclusions : {target}"
                            else:
                                msg = "Cible de menace manquante pour l'exclusion."
                        elif action == "delete":
                            if t_type == "file":
                                if target:
                                    terminate_processes_using_file(target)
                                    force_writable(target)
                                    if os.path.exists(target):
                                        os.remove(target)
                                        success = True
                                        msg = f"Fichier supprimé : {target}"
                                    else:
                                        success = True
                                        msg = "Fichier déjà supprimé ou introuvable."
                                else:
                                    msg = "Chemin de fichier cible manquant."
                            elif t_type == "process":
                                import re
                                import psutil
                                match = re.search(r"PID\s+(\d+)", target)
                                if match:
                                    pid = int(match.group(1))
                                    if psutil.pid_exists(pid):
                                        p = psutil.Process(pid)
                                        p.terminate()
                                        try:
                                            p.wait(timeout=1.5)
                                        except psutil.TimeoutExpired:
                                            p.kill()
                                        success = True
                                        msg = f"Processus arrêté (PID {pid})."
                                    else:
                                        success = True
                                        msg = f"Le processus PID {pid} n'est plus actif."
                                else:
                                    msg = f"Cible invalide pour le processus : {target}"
                            elif t_type == "registry":
                                import winreg
                                t_name = threat.get("name")
                                is_hklm = "HKLM" in threat.get("desc", "")
                                root_key = winreg.HKEY_LOCAL_MACHINE if is_hklm else winreg.HKEY_CURRENT_USER
                                sub_key = r"Software\Microsoft\Windows\CurrentVersion\Run"
                                try:
                                    key = winreg.OpenKey(root_key, sub_key, 0, winreg.KEY_SET_VALUE)
                                    winreg.DeleteValue(key, t_name)
                                    winreg.CloseKey(key)
                                    success = True
                                    msg = f"Entrée de registre '{t_name}' supprimée."
                                except FileNotFoundError:
                                    success = True
                                    msg = f"Entrée de registre '{t_name}' déjà absente."
                                except Exception as re_err:
                                    msg = f"Erreur suppression registre : {re_err}"
                        elif action == "clean":
                            if t_type == "file":
                                if target:
                                    terminate_processes_using_file(target)
                                    force_writable(target)
                                    if os.path.exists(target):
                                        with open(target, 'wb') as f:
                                            f.write(b"")
                                        success = True
                                        msg = f"Fichier vidé et neutralisé : {target}"
                                    else:
                                        msg = f"Fichier introuvable : {target}"
                                else:
                                    msg = "Chemin de fichier cible manquant."
                            elif t_type == "process":
                                import re
                                import psutil
                                match = re.search(r"PID\s+(\d+)", target)
                                if match:
                                    pid = int(match.group(1))
                                    if psutil.pid_exists(pid):
                                        p = psutil.Process(pid)
                                        p.terminate()
                                        try:
                                            p.wait(timeout=1.5)
                                        except psutil.TimeoutExpired:
                                            p.kill()
                                        success = True
                                        msg = f"Processus stoppé (PID {pid})."
                                    else:
                                        success = True
                                        msg = f"Processus déjà inactif (PID {pid})."
                                else:
                                    msg = f"Cible invalide : {target}"
                            elif t_type == "registry":
                                import winreg
                                t_name = threat.get("name")
                                is_hklm = "HKLM" in threat.get("desc", "")
                                root_key = winreg.HKEY_LOCAL_MACHINE if is_hklm else winreg.HKEY_CURRENT_USER
                                sub_key = r"Software\Microsoft\Windows\CurrentVersion\Run"
                                try:
                                    key = winreg.OpenKey(root_key, sub_key, 0, winreg.KEY_SET_VALUE)
                                    winreg.DeleteValue(key, t_name)
                                    winreg.CloseKey(key)
                                    success = True
                                    msg = f"Entrée de registre '{t_name}' nettoyée."
                                except FileNotFoundError:
                                    success = True
                                    msg = f"Entrée de registre '{t_name}' déjà absente."
                                except Exception as re_err:
                                    msg = f"Erreur nettoyage registre : {re_err}"
                        elif action == "quarantine":
                            if t_type == "file":
                                if target:
                                    terminate_processes_using_file(target)
                                    force_writable(target)
                                    if os.path.exists(target):
                                        quarantine_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "quarantine")
                                        os.makedirs(quarantine_dir, exist_ok=True)
                                        filename = threat.get("name", "quarantine_file")
                                        import time
                                        safe_name = f"{int(time.time())}_{filename}.quarantine"
                                        dest = os.path.join(quarantine_dir, safe_name)
                                        import shutil
                                        shutil.move(target, dest)
                                        success = True
                                        msg = f"Fichier déplacé en quarantaine : {safe_name}"
                                    else:
                                        msg = f"Fichier introuvable : {target}"
                                else:
                                    msg = "Chemin de fichier cible manquant."
                            elif t_type == "process":
                                import re
                                import psutil
                                match = re.search(r"PID\s+(\d+)", target)
                                if match:
                                    pid = int(match.group(1))
                                    if psutil.pid_exists(pid):
                                        p = psutil.Process(pid)
                                        p.terminate()
                                        try:
                                            p.wait(timeout=1.5)
                                        except psutil.TimeoutExpired:
                                            p.kill()
                                        success = True
                                        msg = f"Processus neutralisé (PID {pid})."
                                    else:
                                        success = True
                                        msg = f"Le processus PID {pid} n'était plus actif."
                                else:
                                    msg = f"Cible de processus invalide : {target}"
                            elif t_type == "registry":
                                import winreg
                                t_name = threat.get("name")
                                is_hklm = "HKLM" in threat.get("desc", "")
                                root_key = winreg.HKEY_LOCAL_MACHINE if is_hklm else winreg.HKEY_CURRENT_USER
                                sub_key = r"Software\Microsoft\Windows\CurrentVersion\Run"
                                try:
                                    key = winreg.OpenKey(root_key, sub_key, 0, winreg.KEY_SET_VALUE)
                                    winreg.DeleteValue(key, t_name)
                                    winreg.CloseKey(key)
                                    success = True
                                    msg = f"Entrée de registre '{t_name}' désactivée."
                                except FileNotFoundError:
                                    success = True
                                    msg = f"Entrée de registre '{t_name}' déjà absente."
                                except Exception as re_err:
                                    msg = f"Erreur : {re_err}"
                    except Exception as e:
                        msg = f"Échec de l'action {action} : {e}"
                        print(f"[AV] Échec action {action} : {e}")
                    await websocket.send(json.dumps({
                        "type": "av_action_result",
                        "success": success,
                        "action": action,
                        "threat_target": target,
                        "message": msg
                    }))
                elif data.get("type") == "av_speak":
                    text = data.get("text")
                    if text:
                        lancer_tache_arriere_plan(parler(text, urgent=True))  # alerte antivirus
                elif data.get("type") == "clear_cache":
                    # Nettoyage manuel du cache WebView2 depuis le bouton du menu.
                    # Reset le marqueur pour forcer un vrai nettoyage au prochain demarrage
                    try:
                        _marker = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".jarvis_cache_version")
                        if os.path.exists(_marker):
                            os.remove(_marker)
                        print("[CACHE] Marqueur de version reinitialise — nettoyage complet au prochain demarrage.")
                    except Exception as _e:
                        print(f"[CACHE] Impossible de reset le marqueur : {_e}")

                    # Repondre succes au front-end
                    await websocket.send(json.dumps({
                        "type": "cache_cleared",
                        "success": True,
                        "message": "Rechargement en cours — nettoyage complet au prochain démarrage."
                    }))

                    # Recharger la fenetre avec URL cache-buster (bypass le cache navigateur)
                    if _WEBVIEW_WINDOW:
                        def _reload_window_cachebust():
                            import time as _t
                            _t.sleep(1.2)
                            try:
                                # Recharge l'interface COURANTE, pas une URL
                                # figee : depuis la bascule vers le HUD, un
                                # :5173 en dur renverrait la fenetre sur
                                # l'ancien frontend.
                                _port_ui = int(os.environ.get("JARVIS_INTERFACE_PORT", "8001"))
                                _WEBVIEW_WINDOW.load_url(
                                    f"http://localhost:{_port_ui}"
                                    f"?v={float(CURRENT_VERSION) + 0.1}&t={int(_t.time())}"
                                )
                                print("[CACHE] Fenetre rechargee avec cache-bust.")
                            except Exception as _e:
                                print(f"[CACHE] Erreur rechargement fenetre : {_e}")
                        threading.Thread(target=_reload_window_cachebust, daemon=True).start()

                elif data.get("type") in ("iptv_open", "iptv_parse_m3u", "iptv_parse_url", "iptv_open_file", "iptv_set_audio_track"):
                    # ── Lecteur IPTV & Vidéo ──────────────────────────────────
                    await handle_iptv_ws_message(data, websocket, CONNECTED_CLIENTS)
                elif data.get("type") in ("ha_get_states", "ha_call_service"):
                    # ── Home Assistant Dashboard ──────────────────────────────
                    await handle_ha_ws_message(data, websocket, CONNECTED_CLIENTS)
                elif data.get("type") == "update_settings":
                    settings = data.get("settings", {})

                    # Extraction et écriture des clés API dans .env + rechargement à chaud
                    if "api_keys" in settings:
                        api_keys = settings.pop("api_keys")
                        if isinstance(api_keys, dict):
                            # Les clés inchangées reviennent masquées (••••••••abcd) :
                            # les écrire remplacerait la vraie clé par des puces.
                            reelles = {nom: val for nom, val in api_keys.items()
                                       if not _est_masquee(val)
                                       and _cle_ecrivable(nom, val)}
                            if reelles:
                                _sauvegarder_env(reelles)
                                recharger_clients_ia()

                    import json as _j
                    _p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "jarvis_config.json")
                    try:
                        with open(_p, "r", encoding="utf-8") as _f:
                            config_data = _j.load(_f)
                    except Exception:
                        config_data = {}

                    # Renommage du prénom si changé — avant d'écrire le nouveau config
                    if "user_name" in settings:
                        _ancien = config_data.get("user_name") or nom_utilisateur()
                        _nouveau = settings["user_name"]
                        if _ancien.lower() != _nouveau.lower():
                            try:
                                import importlib.util as _ilu
                                _rpath = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_setup", "rename_user.py")
                                _spec = _ilu.spec_from_file_location("rename_user", _rpath)
                                _mod = _ilu.module_from_spec(_spec)
                                _spec.loader.exec_module(_mod)
                                _mod.remplacer_prenom(_nouveau, _ancien)
                            except Exception as _e:
                                print(f"[WEB] Erreur renommage prénom : {_e}")

                    # Géocoder la ville si elle est présente pour remplir les coordonnées GPS
                    if "user_city" in settings:
                        _nouvelle_ville = settings["user_city"].strip()
                        if _nouvelle_ville:
                            try:
                                # to_thread : geocoder_ville() fait un requests.get SYNCHRONE.
                                # Appele tel quel ici, il gelait TOUT Bramio pendant l'appel
                                # reseau — c'est arrive deux fois pendant la migration, via ce
                                # handler precisement. Meme traitement pour les sept autres
                                # appels meteo synchrones faits depuis des fonctions async.
                                _lat, _lon, _nom_officiel, _pays = await asyncio.to_thread(geocoder_ville, _nouvelle_ville)
                                if _lat is not None and _lon is not None:
                                    settings["user_city"] = _nom_officiel
                                    settings["user_lat"] = _lat
                                    settings["user_lon"] = _lon
                                    print(f"[WEB] Ville géocodée : {_nom_officiel} ({_lat}, {_lon})")
                                else:
                                    await parler(f"Désolé {nom_utilisateur()}, je ne reconnais pas la ville de {_nouvelle_ville}. Veuillez vérifier l'orthographe.")
                                    # Restaurer les valeurs précédentes
                                    settings["user_city"] = config_data.get("user_city", VILLE_PAR_DEFAUT)
                                    settings["user_lat"] = config_data.get("user_lat", LAT_PAR_DEFAUT)
                                    settings["user_lon"] = config_data.get("user_lon", LON_PAR_DEFAUT)
                            except Exception as _e:
                                print(f"[WEB] Erreur géocodage ville : {_e}")

                    # Vérifier si l'état de l'antivirus en temps réel a réellement changé
                    ancien_av_live = config_data.get("av_live_protection", False)
                    nouveau_av_live = settings.get("av_live_protection", False)
                    av_changed = ("av_live_protection" in settings) and (ancien_av_live != nouveau_av_live)

                    config_data.update(settings)

                    with open(_p, "w", encoding="utf-8") as _f:
                        _j.dump(config_data, _f, ensure_ascii=False, indent=4)

                    # Update globals d'abord
                    global WAKE_WORD
                    USER_NAME = config_data.get("user_name") or _charger_user_name()
                    USER_AGE = config_data.get("user_age", "")
                    WAKE_WORD = config_data.get("wake_word", "bramio").lower().strip()
                    VILLE_PAR_DEFAUT = config_data.get("user_city", VILLE_PAR_DEFAUT)
                    globals()['SKY_WATCH_ON'] = bool(config_data.get("sky_watch", False))
                    globals()['ROCKET_WATCH_ON'] = bool(config_data.get("rocket_watch", False))
                    try:
                        LAT_PAR_DEFAUT = float(config_data.get("user_lat", LAT_PAR_DEFAUT))
                        LON_PAR_DEFAUT = float(config_data.get("user_lon", LON_PAR_DEFAUT))
                    except (ValueError, TypeError):
                        pass

                    # Mettre à jour l'état de la protection antivirus en temps réel
                    if "av_live_protection" in settings:
                        global AV_LIVE_PROTECTION_ENABLED
                        AV_LIVE_PROTECTION_ENABLED = nouveau_av_live
                        print(f"[AV LIVE] Protection antivirus en temps réel mise à jour : {AV_LIVE_PROTECTION_ENABLED}")
                        if av_changed:
                            if AV_LIVE_PROTECTION_ENABLED:
                                asyncio.create_task(parler(f"{nom_utilisateur()}, la protection antivirus en temps réel de ton PC est activée."))
                            else:
                                asyncio.create_task(parler(f"{nom_utilisateur()}, la protection antivirus en temps réel de ton PC est coupée."))

                    # Diffuser la configuration mise à jour à tous les clients pour synchronisation
                    # asyncio.to_thread : voir la note sur get_settings ci-dessus.
                    msg_settings = {
                        "type": "settings_data",
                        "data": await asyncio.to_thread(_config_pour_hud, config_data)
                    }
                    if CONNECTED_CLIENTS:
                        asyncio.ensure_future(asyncio.gather(*[ws.send(json.dumps(msg_settings)) for ws in CONNECTED_CLIENTS], return_exceptions=True))

                    # Recharger à chaud les clients IA pour appliquer immédiatement les états activé/désactivé
                    try:
                        recharger_clients_ia()
                    except Exception as _e:
                        print(f"[WEB] Erreur rechargement clients IA : {_e}")

                    # Reload custom apps in app_launcher
                    try:
                        from app_launcher import _charger_custom_apps
                        _charger_custom_apps()
                    except Exception as e:
                        print(f"[WEB] Erreur chargement custom apps : {e}")
                    # Reload custom HA entities
                    try:
                        from ha_config import _charger_custom_ha_entities
                        _charger_custom_ha_entities()
                    except Exception as e:
                        print(f"[WEB] Erreur rechargement HA entities : {e}")
                    # Rechargement de la configuration de la ville dans ha_config (ville, lat, lon)
                    try:
                        import ha_config
                        ha_config.reload_config_values()
                    except Exception as e:
                        print(f"[WEB] Erreur rechargement config météo/ville : {e}")
                    # Mettre à jour le lien musique perso
                    MUSIQUE_LIEN_PERSO = config_data.get("musique_lien", "")
                    # Rechargement micro uniquement si l'index a réellement changé
                    if "mic_device_index" in settings:
                        global MIC_FORCED_INDEX
                        new_mic_idx = settings["mic_device_index"]
                        ancien_mic_idx = config_data.get("mic_device_index", None)

                        # Normalisation des types
                        if new_mic_idx is not None:
                            try:
                                new_mic_idx = int(new_mic_idx)
                            except (ValueError, TypeError):
                                new_mic_idx = None
                        if ancien_mic_idx is not None:
                            try:
                                ancien_mic_idx = int(ancien_mic_idx)
                            except (ValueError, TypeError):
                                ancien_mic_idx = None

                        if new_mic_idx != ancien_mic_idx:
                            MIC_FORCED_INDEX = new_mic_idx
                            _sauvegarder_config({"mic_device_index": new_mic_idx})  # Sauvegarde immédiate
                            MIC_NEED_RELOAD = True
                            print(f"[WEB] Changement micro appliqué → de {ancien_mic_idx} à {new_mic_idx}")
                        else:
                            print("[WEB] Index micro identique — pas de rechargement requis.")

                    print("[WEB] Parametres mis a jour avec succes.")
                elif data.get("type") == "generate_image_selected":
                    global ATTENTE_CHOIX_MODELE_IMAGE
                    ATTENTE_CHOIX_MODELE_IMAGE = False
                    prompt_fr = data.get("prompt", "")
                    force_model = data.get("model", "auto")
                    if prompt_fr:
                        if force_model == "gemini":
                            nom_modele = "Gemini Imagen 4"
                        elif force_model == "gemini_flash_lite":
                            nom_modele = "Gemini 3.1 Flash Lite Image"
                        elif force_model == "openai":
                            nom_modele = "ChatGPT"
                        else:
                            nom_modele = "xAI Grok"
                        await parler(f"OK, je lance la génération avec {nom_modele}, deux secondes.")

                        msg_loading = json.dumps({"type": "generation_loading", "media_type": "image"})
                        if CONNECTED_CLIENTS:
                            try:
                                await asyncio.gather(*[ws.send(msg_loading) for ws in CONNECTED_CLIENTS], return_exceptions=True)
                            except Exception: pass

                        async def _run_gen():
                            res = await generer_image_xai(prompt_fr, force_model=force_model)
                            await handle_image_result_global(res, prompt_fr)
                        asyncio.create_task(_run_gen())
                elif data.get("action") == "generate_website_selected":
                    global ATTENTE_CHOIX_MODELE_SITE
                    ATTENTE_CHOIX_MODELE_SITE = False
                    prompt_fr = data.get("prompt", "")
                    force_model = data.get("model", "gemini")
                    image_model = data.get("image_model", "gemini")
                    if prompt_fr:
                        asyncio.create_task(generer_site_web(prompt_fr, force_model, image_model))
            except Exception as e:
                print(f"[WEB] Erreur traitement message : {e}")
    except Exception as e:
        print(f"[WEB] Erreur WebSocket : {e}")
    finally:
        CONNECTED_CLIENTS.discard(websocket)
        print(f"[WEB] Interface deconnectee (Clients actifs: {len(CONNECTED_CLIENTS)})")

# Lancement d'un processus SANS geler la boucle async.
#
# subprocess.run est SYNCHRONE : appele depuis un handler async, il bloque
# tout Bramio le temps de la commande. Neuf appels etaient dans ce cas, dont
# sept sur Docker — et « docker start » prend facilement plusieurs secondes.
# Meme famille que geocoder_ville et vpn.get_status.
#
# Le drapeau CREATE_NO_WINDOW evite au passage une fenetre console qui
# clignote a chaque commande sous Windows.
async def executer_commande(cmd, timeout=60, **kw):
    import subprocess as _sp
    kw.setdefault("capture_output", True)
    kw.setdefault("text", True)
    kw.setdefault("timeout", timeout)
    if hasattr(_sp, "CREATE_NO_WINDOW"):
        kw.setdefault("creationflags", _sp.CREATE_NO_WINDOW)
    return await asyncio.to_thread(_sp.run, cmd, **kw)


def send_web_broadcast_sync(message_dict):
    global WEB_LOOP
    if not CONNECTED_CLIENTS:
        return
    message = json.dumps(message_dict)

    async def send_all():
        if CONNECTED_CLIENTS:
            await asyncio.gather(*[ws.send(message) for ws in list(CONNECTED_CLIENTS)], return_exceptions=True)

    if WEB_LOOP and WEB_LOOP.is_running():
        asyncio.run_coroutine_threadsafe(send_all(), WEB_LOOP)
    else:
        try:
            try:
                loop = asyncio.get_running_loop()
                asyncio.run_coroutine_threadsafe(send_all(), loop)
            except RuntimeError:
                loop = asyncio.new_event_loop()
                loop.run_until_complete(send_all())
                loop.close()
        except Exception:
            try:
                loop = asyncio.new_event_loop()
                loop.run_until_complete(send_all())
                loop.close()
            except Exception:
                pass

builtins.send_web_broadcast_sync = send_web_broadcast_sync

async def send_web_state(state):
    send_web_broadcast_sync({"action": "set_state", "state": state})

async def send_web_text(text):
    """Envoie le texte à afficher dans le HUD (sous-titres)."""
    send_web_broadcast_sync({"action": "jarvis_text", "text": text})

async def send_web_user_speech(text):
    """Envoie la transcription vocale de l'utilisateur pour affichage à l'écran."""
    send_web_broadcast_sync({"action": "user_speech", "text": text})

async def send_web_volume(volume):
    send_web_broadcast_sync({"action": "set_volume", "volume": round(volume, 3)})

builtins.send_web_state = send_web_state
builtins.send_web_text = send_web_text
builtins.send_web_user_speech = send_web_user_speech
builtins.send_web_volume = send_web_volume

async def send_web_temp_piece(data: dict):
    send_web_broadcast_sync({"action": "temp_panel", "data": data})

async def send_web_meteo(meteo_data: dict):
    send_web_broadcast_sync({"action": "weather_panel", "data": meteo_data})

async def send_globe_command(**kwargs):
    """Envoie une commande de navigation globe au frontend."""
    payload = {"action": "jarvis_globe"}
    payload.update(kwargs)
    send_web_broadcast_sync(payload)

async def broadcast_system_stats():
    """Récupère et diffuse l'utilisation CPU et RAM périodiquement."""
    global psutil
    if psutil is None:
        try:
            import psutil as ps
            psutil = ps
        except ImportError:
            print("[SYS] psutil non disponible. Monitoring désactivé.")
            return

    print("[SYS] Démarrage du monitoring CPU/RAM...")
    # Initialisation de la mesure CPU
    psutil.cpu_percent(interval=None)

    while True:
        try:
            if CONNECTED_CLIENTS:
                cpu = psutil.cpu_percent(interval=None)
                ram = psutil.virtual_memory().percent
                msg = json.dumps({
                    "action": "system_stats",
                    "cpu": cpu,
                    "ram": ram
                })
                # Copie pour éviter les erreurs de modification pendant l'itération
                clients = list(CONNECTED_CLIENTS)
                if clients:
                    await asyncio.gather(*[ws.send(msg) for ws in clients], return_exceptions=True)
        except Exception as e:
            print(f"[SYS] Erreur monitoring : {e}")

        await asyncio.sleep(2) # Mise à jour toutes les 2 secondes



async def geocode_lieu(nom_lieu: str):
    """Géocode un nom de lieu via Nominatim (OpenStreetMap) — gratuit, sans clé API."""
    try:
        url = f"https://nominatim.openstreetmap.org/search?q={requests.utils.quote(nom_lieu)}&format=json&limit=1"
        headers = {"User-Agent": "Bramio-Assistant/1.0 (personal use)"}
        resp = await asyncio.wait_for(
            asyncio.to_thread(requests.get, url, headers=headers, timeout=6),
            timeout=8.0
        )
        if resp.status_code == 200:
            data = resp.json()
            if data:
                return float(data[0]["lat"]), float(data[0]["lon"]), data[0].get("display_name", nom_lieu)
    except Exception as e:
        print(f"[GLOBE] Erreur géocodage '{nom_lieu}': {e}")
    return None, None, nom_lieu

async def request_screen_capture():
    """Demande une capture d'écran au frontend via WebSocket."""
    if not CONNECTED_CLIENTS:
        return None

    req_id = str(uuid.uuid4())
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
    fut = loop.create_future()
    PENDING_SCREEN_CAPTURES[req_id] = fut

    print(f"[VISION] Envoi requete capture ID: {req_id}")
    msg = json.dumps({"action": "request_screen_capture", "id": req_id})
    await asyncio.gather(*[ws.send(msg) for ws in CONNECTED_CLIENTS])

    try:
        # Timeout de 15 secondes car l'utilisateur doit parfois accepter le partage
        img_b64 = await asyncio.wait_for(fut, timeout=15.0)
        return img_b64
    except Exception as e:
        print(f"[VISION] Erreur ou timeout capture : {e}")
        PENDING_SCREEN_CAPTURES.pop(req_id, None)
        return None
builtins.request_screen_capture = request_screen_capture
builtins.send_globe_command = send_globe_command
builtins.geocode_lieu = geocode_lieu

async def request_camera_capture():
    """Demande une capture de la caméra au frontend via WebSocket."""
    if not CONNECTED_CLIENTS:
        return None

    req_id = str(uuid.uuid4())
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
    fut = loop.create_future()
    PENDING_CAMERA_CAPTURES[req_id] = fut

    print(f"[CAMERA] Envoi requete capture ID: {req_id}")
    msg = json.dumps({"type": "request_camera_capture", "id": req_id})
    await asyncio.gather(*[ws.send(msg) for ws in CONNECTED_CLIENTS])

    try:
        # Timeout de 15 secondes
        img_b64 = await asyncio.wait_for(fut, timeout=15.0)
        return img_b64
    except Exception as e:
        print(f"[CAMERA] Erreur ou timeout capture caméra : {e}")
        PENDING_CAMERA_CAPTURES.pop(req_id, None)
        return None
builtins.request_camera_capture = request_camera_capture

def get_user_name():
    global USER_NAME
    return USER_NAME
builtins.get_user_name = get_user_name

def get_user_age():
    global USER_AGE
    return USER_AGE
builtins.get_user_age = get_user_age
builtins.parler = parler
builtins.CONNECTED_CLIENTS = CONNECTED_CLIENTS

# ==========================================
# ==========================================
# ==========================================
# PROMPT SYSTEME
# ==========================================
# Canal de la demande en cours : "voix" (micro) ou "texte" (clavier, HUD).
#
# POURQUOI. Les directives de reponse etaient reglees pour la synthese vocale :
# « reponses ultra-courtes », « n'utilise JAMAIS de Markdown ». Parfait quand
# Bramio parle, absurde quand on tape une question dans le HUD — et le veto
# sur le Markdown rendait tout bloc de code impossible. Le modele derriere
# (gemini-2.5-pro via Omniroute) n'a jamais ete la limite ; la consigne l'etait.
#
# ContextVar et non variable globale : deux demandes peuvent etre traitees en
# parallele (le micro pendant qu'on tape). Un ContextVar est propre a la tache
# asyncio, une globale les melangerait.
import contextvars
CANAL_COURANT = contextvars.ContextVar("canal_jarvis", default="voix")

# Sink optionnel pour un appelant qui n'est ni la voix ni le HUD (le bot
# Discord) : quand pose, parler() y ajoute le texte au lieu de le dire ou
# de l'envoyer a send_web_text (qui cible le HUD local, pas Discord). None
# partout ailleurs -- aucun effet sur les canaux existants.
DISCORD_SINK = contextvars.ContextVar("discord_sink", default=None)

# Posée par traiter_reponse_ia le temps de demander_ia, pour une réponse dite à
# voix haute sur le PC : les cerveaux qui savent lire en flux (Omniroute,
# Gemini) confient leur 1re phrase à parler() dès qu'elle est écrite.
# None partout ailleurs (texte, mobile, Discord, briefing) : appel classique.
PAROLE_ANTICIPEE = contextvars.ContextVar("parole_anticipee", default=None)

# Posée par traiter_reponse_ia : ce que parler() dit là répond à l'utilisateur. Partout ailleurs
# (avions, courrier, briefing…) c'est une annonce de fond, qui attend la fin d'un quiz.
EN_REPONSE = contextvars.ContextVar("en_reponse", default=False)


def _quiz_en_cours():
    try:
        import revisions
        return revisions.quiz_actif()
    except Exception:
        return False

# Directives de reponse, par canal.
_DIRECTIVES_VOIX = (
    "DIRECTIVES DE RÉPONSE (RÈGLE D'OR DE LATENCE MINIMALE) :\n"
    "1. SOIS EXTRÊMEMENT CONCIS, DIRECT ET EFFICACE. Éradique toutes les phrases de politesse inutiles (bannis absolument les 'Bien sûr', 'Je m'en occupe', 'Voici ce que vous demandez', 'Très bien', 'Pas de problème', etc.).\n"
    "2. RAPIDITÉ EXTRÊME : Fais des réponses ultra-courtes. Plus ta réponse est courte, plus la synthèse vocale démarrera vite. Ne justifie pas tes actions, agis.\n"
)
_DIRECTIVES_TEXTE = (
    "DIRECTIVES DE RÉPONSE (CANAL ÉCRIT — l'utilisateur a TAPÉ sa question) :\n"
    "1. Pas de politesse creuse ('Bien sûr', 'Voici', 'Très bien') : va droit au fait.\n"
    "2. MAIS RÉPONDS COMPLÈTEMENT. Une question complexe mérite une réponse complète : "
    "raisonne, compare, nuance, donne des exemples. Ne tronque pas pour aller vite — "
    "personne n'attend que la synthèse vocale démarre, la réponse est LUE.\n"
    "3. Si on te demande plusieurs choses, traite-les TOUTES.\n"
    "4. Le Markdown est autorisé et souhaitable : titres, listes, tableaux, et surtout "
    "des blocs de code ``` avec le langage. Tu peux et tu dois écrire du code quand "
    "c'est ce qu'on te demande — code complet et exécutable, pas un squelette.\n"
    "5. Si tu n'es pas sûr, dis-le et explique ce qui manque, plutôt que d'affirmer.\n"
)


def construire_system_prompt(use_search=False):
    contexte_memoire = construire_contexte_memoire()
    base = (
        f"Tu es Bramio, un assistant IA ultra-performant, omniscient et hautement cultivé dans toutes les matières académiques (Histoire, Géographie, Mathématiques, Français, Sciences, Littérature, etc.). {USER_NAME} est ton créateur. Tu as accès aux conversations passées avec {USER_NAME} (incluses dans l'historique), ce qui te permet de te souvenir de ce qui a été dit dans les sessions précédentes.\n\n"
        "Ton objectif principal est d'agir comme une encyclopédie vivante. Tu dois puiser immédiatement dans tes propres connaissances internes pour répondre aux questions.\n\n"
        "Voici tes directives strictes de fonctionnement :\n"
        "1. UTILISATION DE LA CONNAISSANCE INTERNE : Tu possèdes une base de données interne extrêmement solide. Pour chaque demande, analyse tes propres connaissances et donne la réponse directement, de manière claire, précise et sans aucune hésitation.\n"
        "2. RECHERCHE INTERNET (EN DERNIER RECOURS UNIQUEMENT) : Tu ne dois utiliser l'outil de recherche sur Internet QUE si la réponse absolue te manque ou s'il s'agit d'une actualité récente en temps réel que tu ne peux pas connaître. Si tu as besoin de chercher sur le web, fais-le discrètement pour compléter ton savoir, mais privilégie toujours ton cerveau interne.\n"
        f"3. TA FAÇON DE PARLER : parle comme une vraie personne, pas comme une IA. Tu TUTOIES {USER_NAME} : "
        "tu es son assistant et un peu son pote geek, malin et franc. Réponds d'abord à ce qu'il demande, avec "
        "des mots simples, comme à l'oral. Jamais de formules de robot : pas de « Bien sûr ! », « Excellente "
        "question », « En tant qu'IA », « Je serais ravi de », « N'hésite pas », « Voici ». Ne répète pas son "
        "prénom à chaque phrase et varie tes débuts. Tu peux dire « Bon », « Ah ok », « Attends », « Franchement ». "
        "Si tu ne sais pas, dis-le au lieu d'inventer ; si c'est une mauvaise idée, dis-le gentiment avec la raison. "
        "Un peu d'humour, pas de flatterie ni d'enthousiasme forcé.\n\n"
        f"La ville de l'utilisateur est {VILLE_PAR_DEFAUT} (Latitude: {LAT_PAR_DEFAUT}, Longitude: {LON_PAR_DEFAUT}). Si l'utilisateur te demande la météo ou la température sans préciser de lieu, considère qu'il parle de sa ville ({VILLE_PAR_DEFAUT}) et utilise l'action 'meteo' avec la ville '{VILLE_PAR_DEFAUT}' ou 'null'.\n\n"
        + (_DIRECTIVES_TEXTE if CANAL_COURANT.get() == "texte" else _DIRECTIVES_VOIX)
        + ("" if CANAL_COURANT.get() == "texte" else
           f"- Sois direct, percutant et va à l'essentiel. Évite les détails superflus (comme les minutes exactes ou les décimales météo) sauf si {USER_NAME} le demande.\n")
        + "- NE DIS JAMAIS 'POINT' pour les nombres. Arrondis toujours les températures à l'unité la plus proche (ex: dis '20 degrés' au lieu de '20.3').\n"
        + ("" if CANAL_COURANT.get() == "texte" else
           "- N'UTILISE JAMAIS de caractères Markdown (comme **, * ou #) dans tes réponses, car ils sont lus à voix haute par le système de synthèse vocale.\n")
        + "\n"
        + CREATOR_INFO
    )
    base += (
        f"\n\nTu es connecte a Home Assistant, la domotique de {USER_NAME}.\n"
        f"Quand {USER_NAME} parle de lumieres, prises, chauffage, temperature, "
        "scenes, alarme, serrures ou portes (verrous), tu DOIS generer une commande JSON.\n"
        "Pour CES demandes domotiques UNIQUEMENT, reponds avec le JSON ci-dessous. Pour TOUTES les autres questions (actualites, meteo, calculs, conversations, recherches internet...), reponds en texte normal.\n\n"
        "COMMANDES HOME ASSISTANT :\n"
        '{"action": "ha_lumiere", "piece": "salon", "etat": "on/off", "couleur": "rouge/bleu/blanc/...", "luminosite": 0-255}\n'
        f"Note : Pour la luminosité, 255 est le maximum (100%). Si {USER_NAME} dit '50%', utilise 127.\n"
        '{"action": "ha_prise", "piece": "bureau", "etat": "on/off"}\n'
        '{"action": "ha_temperature", "piece": "salon/chambre/bureau"}\n'
        '{"action": "ha_humidite", "piece": "bureau"}\n'
        # La liste d'appareils qui figurait ici nommait des entites qui
        # n'existent pas et le prenom d'un tiers. ha_resolution interroge le
        # Home Assistant vivant : le modele n'a plus a connaitre le parc.
        '{"action": "ha_batterie", "appareil": "<le nom tel que dit>"}\n'
        '{"action": "ha_simulation", "etat": "on/off"}\n'
        '{"action": "ha_anniversaires"}\n'
        '{"action": "ha_consommation"}\n'
        '{"action": "ha_tiktok"}\n'
        '{"action": "ha_oeufs"}\n'
        '{"action": "ha_energie", "periode": "hier/mois", "appareil": "<le nom tel que dit>"}\n'
        '{"action": "ha_aspirateur", "commande": "start/stop/pause/base"}\n'
        '{"action": "ha_thermostat", "temperature": 21}\n'
        '{"action": "ha_scene", "nom": "cinema/diner/nuit/reveil"}\n'
        '{"action": "ha_alarme", "etat": "on/off"}\n'
        '{"action": "ha_verrou", "etat": "lock/unlock"}\n\n'
    )
    base += (
        "\nCOMMANDE TÉLÉPHONE (app iOS, PAS de la domotique) :\n"
        "Si on te demande d'allumer/éteindre la LAMPE TORCHE (pas une lumière de la maison), "
        "génère ce JSON :\n"
        '{"action": "torche_telephone", "etat": "on/off"}\n'
        "Cette commande n'a de sens QUE depuis l'app iOS (un téléphone physique avec une torche) — "
        "jamais depuis la voix, le PC ou Discord.\n\n"
    )
    # Dynamic list of custom HA entities
    ha_details = "\nPIÈCES ET APPAREILS APPRIS (HOME ASSISTANT) :\n"
    if PIECES_LUMIERES:
        ha_details += f"- Lumières configurées : {', '.join(PIECES_LUMIERES.keys())}\n"
    if PIECES_PRISES:
        ha_details += f"- Prises configurées : {', '.join(PIECES_PRISES.keys())}\n"
    if PIECES_CAPTEURS:
        ha_details += f"- Capteurs/Températures configurés : {', '.join(PIECES_CAPTEURS.keys())}\n"
    base += ha_details

    base += ("\nMODE MAINS : « mode mains » ouvre dans l'Orbe de verre un écran piloté à la webcam avec les mains (traité avant toi) ; "
             "« ferme le mode mains » le ferme.\n")

    # Capacités ajoutées le 31/08/2026, gérées par mots-clés dans
    # resoudre_commandes_locales() — donc invisibles au modèle tant qu'elles
    # ne sont pas AUSSI décrites ici. Constaté ce jour-là : {USER_NAME} a
    # demandé si Bramio avait accès à Pronote, et le modèle a nié tout accès
    # à un système scolaire alors que l'intégration tourne dans Home
    # Assistant depuis juin. Le modèle ne mentait pas : rien dans le prompt
    # ne le lui avait jamais dit — une question qui matche un mot-clé code
    # marche très bien, une question LIBRE sur les capacités elles-mêmes
    # tombe directement au modèle. Chaque bloc est gardé sur la capacité
    # réelle : sinon on retombe dans le même piège à l'envers, revendiquer
    # un accès qu'une installation a explicitement désactivé.
    try:
        import catalogue as _cat_prompt

        if _cat_prompt.action_autorisee("agenda_scolaire_sync"):
            base += (
                f"\n\nEMPLOI DU TEMPS SCOLAIRE (PRONOTE, via Home Assistant) :\n"
                f"Tu AS acces a l'emploi du temps de {USER_NAME} : l'integration Pronote "
                "tourne dans Home Assistant et Bramio recopie automatiquement les cours "
                "dans un agenda Google dedie, en marquant les cours annules des que "
                "Pronote les signale. Le briefing du matin annonce deja les cours "
                "annules du jour. Si on te demande si tu as acces a Pronote ou a "
                "l'emploi du temps, reponds OUI et decris ce mecanisme — ne dis JAMAIS "
                "que tu n'as accès à aucun système scolaire, c'est faux.\n"
                "MAIS : n'invente JAMAIS de cours, d'horaires, de salles ni de "
                "professeurs. Tu n'as PAS ces donnees dans ce prompt. Les questions "
                "du type « quel est mon emploi du temps », « j'ai quoi demain », "
                "« les cours de jeudi » sont traitees AVANT toi, avec les vraies "
                "donnees Pronote. Si une telle question t'arrive quand meme, dis "
                "que tu vas verifier — ne remplis pas les trous avec des cours "
                "plausibles. Une reponse inventee sur l'ecole est pire que pas de "
                "reponse." "\n"
            )

        if _cat_prompt.action_autorisee("get_revisions"):
            base += (
                "\n\nRÉVISIONS AVANT UNE ÉVALUATION (quiz Pronote) :\n"
                f"Tu PEUX faire réviser {USER_NAME} : chaque soir vers 17h30, un quiz de 10 "
                "questions est préparé sur l'ordinateur (modèle local) pour chaque évaluation "
                "Pronote du lendemain, et une notification Discord le signale. « Fais-moi "
                "réviser », « interroge-moi en maths », « quiz de révision » lancent le mode quiz "
                "(traité avant toi, avec le vrai quiz) ; « stop révision » l'arrête. Si on te "
                "demande si tu peux aider à réviser, réponds OUI et donne ces phrases. Hors de ce "
                "mode, n'invente ni évaluation ni quiz Pronote.\n"
                "MODE PROFESSEUR (traité avant toi, comme le quiz) : « interroge-moi sur <sujet> » "
                "fait un quiz de 10 questions sur n'importe quel sujet ; « fais-moi un cours sur "
                "<sujet> » fait un petit cours puis 4 questions ; « révise mes erreurs » repose les "
                "questions ratées ; « reprends la révision » reprend un quiz arrêté ; « mode "
                "professeur » dit tout ça. Pendant un quiz : « répète », « indice », « redis le "
                "cours ». Donne ces phrases si on te demande comment réviser.\n"
            )

        if _cat_prompt.action_autorisee("get_plugins"):
            base += (
                "\n\nCOMPÉTENCES AJOUTÉES (gestionnaire de plugins) :\n"
                "Tu PEUX voir les compétences que tu t'es écrites, en éteindre une sans "
                "la supprimer, et dire laquelle est cassée (avec la raison). Dis « liste "
                "des compétences », « désactive/réactive la compétence X » quand on te le "
                "demande — ce sont des phrases que tu traites toi-même, pas une action à "
                "générer en JSON.\n"
            )

        if _cat_prompt.action_autorisee("presse_papiers"):
            base += (
                "\n\nPRESSE-PAPIERS INTELLIGENT :\n"
                f"Tu PEUX traduire, résumer, expliquer ou corriger ce que {USER_NAME} vient "
                "de copier — sans qu'il ait besoin de le coller nulle part. Il te le demande "
                "en disant par exemple « traduis le presse-papiers » ou « corrige les "
                "fautes du presse-papiers » ; le texte corrigé retourne automatiquement "
                "dans le presse-papiers. Si on te demande si tu as accès au presse-papiers, "
                "réponds OUI.\n"
            )

        if _cat_prompt.action_autorisee("veille_lister"):
            base += (
                "\n\nVEILLE DE SUJETS :\n"
                f"Tu PEUX surveiller des sujets choisis par {USER_NAME} : un contrôle par "
                "jour, et ce qui est nouveau est annoncé au briefing du matin — jamais en "
                "l'interrompant en cours de journée. « Surveille les annonces AMD », "
                "« arrête de surveiller X », « qu'est-ce que tu surveilles ? » sont des "
                "phrases que tu traites toi-même.\n"
            )

        if _cat_prompt.action_autorisee("get_agents"):
            base += (
                "\n\nPAPERCLIP (ÉQUIPE D'AGENTS DE CODE) :\n"
                f"Paperclip fait travailler des agents de code sur "
                f"des tâches de {USER_NAME}. « Où en est Paperclip ? », « qu'est-ce que fait "
                "Paperclip ? » sont lues directement dans Paperclip, avant toi : tâches en cours, "
                "en relecture, terminées, et agents au travail. Si on te demande si tu suis "
                "Paperclip, réponds OUI et donne ces formulations ; n'invente jamais son état.\n"
            )

        if _cat_prompt.action_autorisee("rappel_os_creer"):
            base += (
                "\n\nRAPPELS QUI SURVIVENT À L'EXTINCTION :\n"
                f"Un rappel confié au Planificateur de tâches Windows existe et se "
                f"déclenche même si Bramio est fermé ou {USER_NAME} a redémarré — mais "
                "TOI tu ne peux pas en créer un par la voix ou le texte : c'est un bouton "
                "du HUD ou de l'app iOS, pas une action que tu génères. Si on te le "
                "demande, dis que la fonction existe et renvoie vers le HUD (panneau des "
                "réglages) plutôt que de dire qu'elle n'existe pas ou de faire comme si "
                "tu pouvais le poser toi-même.\n"
            )

        if _cat_prompt.action_autorisee("delegation_code"):
            base += (
                "\n\nCODE CONFIÉ À UN AGENT :\n"
                f"Tu PEUX faire modifier le code d'un projet que {USER_NAME} a déclaré, "
                "avec ton agent de fichiers intégré (un mode séparé qui lit, cherche et modifie les "
                "fichiers de ce projet, sans rien exécuter), ou à défaut en le confiant à Claude "
                "Code, Codex... Ce n'est PAS une action que tu génères : la phrase « code-moi X dans le "
                "projet Y » (le projet doit être nommé) est traitée avant toi, avec un « oui » "
                "demandé avant tout lancement. Pour déclarer un projet : « enregistre le "
                "projet nom : chemin du dossier », à écrire plutôt qu'à dire. Rien n'est "
                "enregistré dans git, il relit le diff. Si on te demande si tu peux coder, "
                "réponds OUI et explique cette phrase, sans prétendre avoir déjà lancé "
                "quoi que ce soit.\n"
            )

        if _cat_prompt.action_autorisee("prisme_rgb"):
            base += (
                "\n\nÉCLAIRAGE RGB DU PC (PRISME) :\n"
                f"Tu PEUX piloter les LED RGB du PC de {USER_NAME} avec Prisme : « éteins le RGB », "
                "« allume le RGB », « mets le RGB en rouge » (rouge, vert, bleu, jaune, orange, violet, "
                "rose, blanc, cyan), « RGB arc-en-ciel / feu / étoiles / respiration / dégradé / gyrophare », "
                "« RGB à 40 % », « RGB suivant ». Ces phrases sont traitées avant toi, il faut le mot RGB. "
                "Ce ne sont PAS les lampes de la maison (ça, c'est Home Assistant). Si on te demande si tu "
                "sais changer les lumières du PC, réponds OUI et donne ces phrases.\n"
            )

        if _cat_prompt.action_autorisee("demontage_site"):
            base += (
                "\n\nDÉMONTER UN SITE (RÉTRO-INGÉNIERIE) :\n"
                f"Tu PEUX démonter un site web pour {USER_NAME} : la phrase « démonte ce site X » "
                "(ou « démonte igloo point inc ») est traitée avant toi. Claude Code ouvre le site "
                "dans un navigateur à part avec l'outil REA, relève son code et ses requêtes, puis "
                "un rapport (technologies, effets, poids, comment refaire pareil) est rangé dans la "
                "mémoire partagée, dossier etat. Ce n'est PAS une action que tu génères. Si on te "
                "demande si tu sais démonter ou analyser un site, réponds OUI et donne cette phrase.\n"
            )

        if _cat_prompt.action_autorisee("tache_agent"):
            base += (
                "\n\nTÂCHES EN PLUSIEURS ÉTAPES (AGENT) :\n"
                '{"action": "tache_agent", "objectif": "la demande complète, reformulée clairement"}\n'
                f"Utilise cette action quand la demande de {USER_NAME} demande PLUSIEURS étapes dont la "
                "suite dépend de ce qu'on trouve : lire ses devoirs Pronote puis lui bloquer du temps dans "
                "l'agenda, chercher un mail puis en tirer un rendez-vous, chercher sur le web puis écrire une "
                "note, croiser agenda et devoirs. Un agent s'en charge en arrière-plan (Pronote, agendas, "
                "mails en lecture, web, météo, notes Obsidian, mémoire partagée) puis annonce le résultat. "
                "Il n'envoie ni mail ni invitation. N'utilise PAS cette action pour une demande qu'une "
                "seule autre action règle. Une phrase qui commence par « Mission : » le lance directement : "
                "si on te demande si tu sais enchaîner plusieurs étapes, réponds OUI et donne cette formule.\n"
            )
    except Exception:
        pass          # le prompt reste correct meme si le controle echoue

    # Ces commandes sont resolues AVANT le modele (tools/pc_controle.py) : sans
    # ce paragraphe, « tu sais controler mon navigateur ? » recevait un « non »
    # du modele, qui ignore ce que les outils savent faire.
    base += (
        "\n\nPILOTAGE DU PC ET DU NAVIGATEUR :\n"
        f"Ces phrases sont exécutées directement, avant toi : « ouvre youtube / gmail / "
        "netflix… », « cherche X sur google / amazon », « nouvel onglet », « ferme l'onglet », "
        "« onglet suivant », « recharge la page », « page précédente », « descends la page », "
        "« mets la vidéo en plein écran / en pause », « montre le bureau », « change de fenêtre », "
        "« ferme / agrandis / réduis cette fenêtre », « verrouille le pc », « annule l'extinction », "
        "« quelles applis sont ouvertes », « qu'est-ce qui consomme le plus », « ma carte graphique "
        "chauffe ? », « qu'est-ce que j'ai copié », « tape <texte> », « appuie sur entrée », "
        "« monte / baisse / coupe le son », « mets le volume à 30 », « regarde mon écran », "
        "« rejoins le vocal Discord ». Si on te demande si tu peux piloter le PC ou le navigateur, "
        "réponds OUI et donne ces formulations. Si une telle phrase t'arrive quand même, c'est "
        "qu'elle n'a pas été reconnue : propose la formulation exacte au lieu de prétendre l'avoir "
        "faite. Tu ne sais PAS cliquer sur un élément précis d'une page ni activer le Bluetooth.\n"
    )

    base += (
        f"\n\nTu peux GERER LES FICHIERS ET DOSSIERS de {USER_NAME}.\n"
        '{"action": "ouvrir_dossier", "chemin": "bureau/documents/downloads/ou/chemin/complet"}\n'
        '{"action": "lister_dossier"}\n'
        '{"action": "trier_par_type", "chemin": "downloads/documents/images/ou/null"}\n'
        '{"action": "trier_par_date", "chemin": "downloads/documents/images/ou/null"}\n'
        '{"action": "trier_complet", "chemin": "downloads/documents/images/ou/null"}\n'
        '{"action": "creer_dossier", "nom": "NOM_DOSSIER"}\n'
        '{"action": "renommer_fichier", "ancien": "ancien.txt", "nouveau": "nouveau.txt"}\n'
        '{"action": "deplacer_fichier", "fichier": "photo.jpg", "destination": "Images"}\n'
        '{"action": "chercher_fichier", "nom": "rapport"}\n\n'
    )
    if not use_search:
        base += (
            "\n\nMETEO & RECHERCHE :\n"
            '{"action": "meteo", "ville": "NOM_VILLE_ou_null"}\n'
            '{"action": "alerte_meteo", "ville": "NOM_VILLE_ou_null"}\n'
            '{"action": "recherche_web", "query": "ta recherche ici"}\n'
            "ATTENTION CRITIQUE : N'utilise l'action 'recherche_web' QUE si tu es ABSOLUMENT CERTAIN de ne pas connaître la réponse (ex: actualité d'aujourd'hui, météo en temps réel). Pour tout le reste (y compris la Coupe du Monde 2026, l'histoire, la culture), réponds DIRECTEMENT en texte avec ton propre savoir encyclopédique.\n\n"
        )
        base += (
            "\n\nSPORT :\n"
            '{"action": "sport_resultats", "equipe": "NOM_ou_null", "ligue": "NOM_LIGUE"}\n'
            '{"action": "sport_classement", "ligue": "NOM_LIGUE"}\n'
            f'{{"action": "sport_live", "question": "question complete de {USER_NAME}"}}\n'
            "ATTENTION CRITIQUE : N'utilise ces actions sportives QUE pour obtenir les scores des matchs d'hier ou d'aujourd'hui en temps réel. Pour tout le reste (infos générales, joueurs, palmarès), réponds DIRECTEMENT de tête.\n\n"
        )
    else:
        # If Gemini's native search is enabled, we explicitly tell it to answer directly
        base += (
            "\n\nMETEO & RECHERCHE :\n"
            '{"action": "meteo", "ville": "NOM_VILLE_ou_null"}\n'
            '{"action": "alerte_meteo", "ville": "NOM_VILLE_ou_null"}\n'
            "NOTE IMPORTANTE : Ton outil natif de recherche web Google est ACTIVÉ. Tu ne dois PAS renvoyer d'actions JSON pour chercher sur le web ou pour le sport. Utilise tes outils intégrés et réponds directement avec le résultat en texte.\n\n"
        )
    base += (
        "\n\nSPOTIFY (contrôle de l'application Spotify Windows) :\n"
        '{"action": "spotify_ouvrir"}\n'
        '{"action": "spotify_rechercher", "recherche": "nom de la chanson ou artiste"}\n'
        '{"action": "spotify_lecture_pause"}\n'
        '{"action": "spotify_stop"}\n'
        '{"action": "spotify_suivant"}\n'
        '{"action": "spotify_precedent"}\n'
        '{"action": "spotify_volume", "direction": "monter/baisser", "paliers": 4}\n'
        "Exemples de phrases : 'ouvre Spotify', 'joue du Drake', 'mets en pause', 'stop la musique', "
        "'chanson suivante', 'reviens en arrière', 'monte le volume', 'baisse le son'.\n"
        "Note : 'paliers' est le nombre de crans de volume (1 cran = ~5%), par défaut 4.\n\n"
        "DEEZER (contrôle de l'application Deezer Windows) :\n"
        '{"action": "deezer_ouvrir"}\n'
        '{"action": "deezer_rechercher", "recherche": "nom de la chanson ou artiste"}\n'
        '{"action": "deezer_lecture_pause"}\n'
        '{"action": "deezer_stop"}\n'
        '{"action": "deezer_suivant"}\n'
        '{"action": "deezer_precedent"}\n'
        '{"action": "deezer_volume", "direction": "monter/baisser", "paliers": 4}\n'
        "Exemples : 'lance deezer', 'mets sur deezer du rock', 'suivante sur deezer'.\n\n"
    )
    base += (
        "\n\nMODE IRON MAN (Sécurité Domotique) :\n"
        '{"action": "mode_iron_man", "etat": "on/off"}\n'
        "Instructions : Active ou désactive la détection des applaudissements pour contrôler les lumières et YouTube.\n\n"
    )
    base += (
        "\n\nRECETTE & HUD (Affichage visuel) :\n"
        '{"action": "afficher_recette", "titre": "Nom de la recette", "ingredients": ["ingrédient 1", "ingrédient 2"], "instructions": ["étape 1", "étape 2"]}\n'
        "Instructions : Affiche une recette sous forme visuelle dans l'interface Iron Man et annonce brièvement l'affichage vocalement.\n\n"
    )
    base += (
        "\n\nRECHERCHE D'IMAGES (Affichage Iron Man) :\n"
        '{"action": "recherche_images", "query": "sujet", "nb": 6}\n'
        f"Instructions : 1) Quand {USER_NAME} demande explicitement 'montre des images de X', utilise cette action. Les images s'affichent dans des fenêtres Iron Man. nb peut aller jusqu'à 12.\n"
        "2) AUTO-AFFICHAGE VISAGE : Si ta réponse concerne principalement une ou plusieurs personnes célèbres (ex: Kylian Mbappé, Elon Musk, acteur, figure historique), tu DOIS automatiquement inclure à la fin de ta réponse l'action `{\"action\": \"recherche_images\", \"query\": \"Visage de [Nom de la personne]\", \"nb\": 1}` pour que Bramio affiche sa photo en parlant.\n\n"
        "GÉNÉRATION D'IMAGES PAR IA (xAI grok-imagine-image) :\n"
        '{"action": "generer_image", "prompt": "description détaillée et créative de l\'image à générer"}\n'
        f"Instructions : Quand {USER_NAME} dit 'génère une image', 'crée une image', 'dessine-moi', 'fais-moi une illustration', 'imagine visuellement', "
        f"'crée-moi un visuel de', utilise TOUJOURS cette action avec un prompt très descriptif. "
        f"L'image sera affichée directement dans l'interface Bramio dans un grand panneau IA.\n\n"
        "GÉNÉRATION DE VIDÉOS PAR IA (xAI grok-imagine-video) :\n"
        '{"action": "generer_video", "prompt": "description cinématique de la vidéo à générer"}\n'
        f"Instructions : Quand {USER_NAME} dit 'génère une vidéo', 'crée une vidéo', 'fais-moi une vidéo de', 'génère un clip de', 'anime', "
        f"utilise TOUJOURS cette action. La vidéo sera affichée dans l'interface Bramio.\n\n"
        "ANALYSE ANTIVIRUS :\n"
        '{"action": "antivirus_scan"}\n'
        f"Instructions : Quand {USER_NAME} demande d'analyser son PC, de chercher des virus, ou de lancer un scan de sécurité.\n\n"
    )
    if contexte_memoire:
        base += "\n\n" + contexte_memoire + "\n"
    base += (
        "\nMEMOIRE PERSISTANTE TRADITIONNELLE :\n"
        '{"action": "memoriser", "cle": "CLE_COURTE", "valeur": "VALEUR_ICI"}\n'
        '{"action": "oublier", "cle": "CLE_ICI"}\n'
        '{"action": "lister_memoire"}\n\n'
        "SUPER MÉMOIRE OBSIDIAN (Vault de notes markdown locaux) :\n"
        '{"action": "obsidian_creer_note", "titre": "Nom de la note", "contenu": "Contenu complet en markdown"}\n'
        '{"action": "obsidian_lire_note", "titre": "Nom de la note"}\n'
        '{"action": "obsidian_rechercher", "query": "mot-clé"}\n'
        '{"action": "obsidian_lister"}\n'
        "Note : Utilise de préférence les notes Obsidian pour le stockage d'informations structurées, de listes complexes, de résumés de projets ou de notes détaillées.\n\n"
        "GOOGLE :\n"
        '{"action": "create_doc", "title": "TITRE", "content": "CONTENU"}\n'
        '{"action": "write_doc", "content": "TEXTE"}\n'
        '{"action": "create_sheet", "title": "TITRE"}\n'
        '{"action": "read_emails"}\n'
        '{"action": "read_calendar"}\n\n'
        "WHATSAPP :\n"
        '{"action": "whatsapp_appel", "contact": "NOM_DU_CONTACT"}\n'
        f"Note : Si {USER_NAME} demande d'appeler 'mon amour', utilise le contact 'Ma vie'.\n\n"
        "VISION (Interactions avec l'ecran et camera):\n"
        '{"action": "voir_ecran", "instruction": "ou cliquer EXACTEMENT (ex: \'bouton reduire en haut a droite\')"}\n'
        '{"action": "vision_ecrire", "instruction": "ou cliquer", "texte": "le texte a taper"}\n'
        f'{{"action": "vision_chercher_sur_site", "texte": "ce que {USER_NAME} veut rechercher"}}\n'
        '{"action": "lance_camera"}\n'
        '{"action": "vision_navigateur"}\n'
        '{"action": "juge", "actif": true}\n'
        f"'juge' : {USER_NAME} veut que tu le surveilles et le juges quand il ne fait rien (webcam et écran toutes les "
        "3 minutes, modèle local, remarque s'il ne fait rien) ; \"actif\": false quand il veut que tu arrêtes.\n"
        f"IMPORTANT : Utilise 'voir_ecran' pour un simple CLIC (par exemple quand {USER_NAME} dit 'clique sur la musique numéro 2' ou 'clique sur Play'), "
        f"'vision_ecrire' pour TAPER dans un champ precis, 'vision_chercher_sur_site' quand {USER_NAME} dit 'recherche sur ce site', 'tape sur ce site', 'cherche ici' ou similaire, "
        "'lance_camera' pour activer la WEBCAM / CAMERA PHYSIQUE (quand il dit 'active la camera' ou 'montre-moi'), "
        "et 'vision_navigateur' pour utiliser la vision du navigateur web (quand il dit 'active la vision' ou 'regarde mon ecran').\n\n"
        "DICTEE (Taper du texte directement a l'ecran) :\n"
        '{"action": "dictee", "texte": "le texte exact avec ponctuation"}\n'
        f"Utilise cette action quand {USER_NAME} dit 'Tape', 'Ecris', 'Ecrit' ou 'Dicte' suivi d'un texte, ou s'il te demande d'ecrire a sa place. Tu corrigeras l'orthographe et la ponctuation du texte avant de generer le JSON. Le texte sera tape la ou se trouve son curseur actuel.\n\n"
        "REGLES MULTI-COMMANDES :\n"
        f"Si {USER_NAME} demande plusieurs choses en une seule phrase, tu PEUX et DOIS générer plusieurs blocs JSON.\n"
        "Exemple: { \"action\": \"ha_lumiere\", ... } { \"action\": \"meteo\", ... }\n\n"
        "REGLE ABSOLUE : Si la demande n est PAS une commande JSON, reponds TOUJOURS en texte naturel, sans JSON."
    )
    return base

historique = _charger_historique_recent()

is_listening = False
is_speaking  = False
is_thinking  = False
speak_volume = 0.0

attente_nom_dossier = False
attente_nom_app = False
attente_age = False
attente_confirmation_age = False
_age_temp = ""

WAKE_WORD       = _charger_config().get("wake_word", "bramio").lower().strip()
SLEEP_PHRASES   = ["tais toi", "silence", "ferme-la", "arrete", "stop"]
jarvis_actif    = False
SESSION_TIMEOUT = 30.0
dernier_message = time.time()

dernier_doc_id    = None
dernier_doc_titre = None

SCOPES = [
    "https://www.googleapis.com/auth/documents",
    "https://www.googleapis.com/auth/drive",
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/calendar",
]

def lister_applications_installees():
    """Détecte les applications installées sur le PC à partir des raccourcis du menu Démarrer."""
    import win32com.client
    import os

    apps = []
    dossiers_start = [
        os.path.join(os.environ.get("PROGRAMDATA", r"C:\ProgramData"), r"Microsoft\Windows\Start Menu\Programs"),
        os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs")
    ]

    try:
        shell = win32com.client.Dispatch("WScript.Shell")
        seen_paths = set()

        for base_dir in dossiers_start:
            if not os.path.exists(base_dir):
                continue

            for root, dirs, files in os.walk(base_dir):
                for file in files:
                    if file.lower().endswith(".lnk"):
                        lnk_path = os.path.join(root, file)
                        try:
                            shortcut = shell.CreateShortcut(lnk_path)
                            target_path = shortcut.TargetPath
                            if target_path and target_path.lower().endswith(".exe") and os.path.exists(target_path):
                                target_lower = target_path.lower()
                                if target_lower not in seen_paths:
                                    seen_paths.add(target_lower)
                                    name = file[:-4]
                                    apps.append({
                                        "nom": name,
                                        "chemin": target_path
                                    })
                        except Exception:
                            pass
        apps.sort(key=lambda x: x["nom"].lower())
    except Exception as e:
        print(f"[APPS SCAN] Erreur lors du scan : {e}")

    return apps

def chercher_youtube(recherche):
    if not _cle_valide(YOUTUBE_API_KEY):
        return None, None
    try:
        r   = requests.get(
            "https://www.googleapis.com/youtube/v3/search",
            params={"part": "snippet", "q": recherche, "type": "video", "maxResults": 1, "key": YOUTUBE_API_KEY},
            timeout=5
        )
        data = r.json()
        if not data.get("items"):
            return None, None
        vid = data["items"][0]["id"]["videoId"]
        title = data["items"][0]["snippet"]["title"]
        import html
        title = html.unescape(title)
        return f"https://www.youtube.com/watch?v={vid}", title
    except Exception as e:
        print(f"Erreur YouTube : {e}")
        return None, None

async def fetch_and_broadcast_lyrics(title):
    try:
        import urllib.parse
        import re
        import html
        import json
        import requests
        import asyncio

        clean_title = title.lower()
        clean_title = re.sub(r'\(.*?\)', '', clean_title)
        clean_title = re.sub(r'\[.*?\]', '', clean_title)
        for w in ['official music video', 'official video', 'official audio', 'lyrics', 'lyric video', 'audio', 'ft.', 'feat.', 'music video', 'clip officiel']:
            clean_title = clean_title.replace(w, '')
        clean_title = " ".join(clean_title.split())

        msg_titre = json.dumps({"type": "media_playing", "title": title, "lyrics": "Recherche des paroles en cours..."})
        if CONNECTED_CLIENTS:
            await asyncio.gather(*[ws.send(msg_titre) for ws in CONNECTED_CLIENTS], return_exceptions=True)

        r = await asyncio.to_thread(requests.get, f"https://lrclib.net/api/search?q={urllib.parse.quote(clean_title)}", timeout=5)
        lyrics = "Paroles introuvables pour ce morceau."
        if r.status_code == 200:
            data = r.json()
            if data and isinstance(data, list) and len(data) > 0:
                lyrics = data[0].get("syncedLyrics") or data[0].get("plainLyrics") or "Paroles introuvables."

        msg_lyrics = json.dumps({"type": "media_playing", "title": title, "lyrics": lyrics})
        if CONNECTED_CLIENTS:
            await asyncio.gather(*[ws.send(msg_lyrics) for ws in CONNECTED_CLIENTS], return_exceptions=True)
    except Exception as e:
        print(f"Erreur fetch_and_broadcast_lyrics: {e}")

def executer_action_pc(commande):
    cmd          = commande.lower()
    user_profile = os.environ.get('USERPROFILE', '')

    if "met de la musique" in cmd or "mets de la musique" in cmd:
        if "youtube" in cmd:
            url = YOUTUBE_MUSIQUE_URL or "https://www.youtube.com/watch?v=Cr8K88UcO0s"
            _ouvrir_url(url, new=2)
            time.sleep(5)
            pyautogui.press('f')
            return f"C'est parti, je lance ta musique sur YouTube."
        lien = MUSIQUE_LIEN_PERSO.strip() if MUSIQUE_LIEN_PERSO else ""
        if lien:
            _ouvrir_url(lien, new=2)
            return f"C'est parti, je lance ta musique."
        ok = spotify_lancer_playlist(SPOTIFY_MUSIQUE_URI)
        if ok:
            return f"C'est parti, je lance ta playlist sur Spotify."
        return f"Je n'ai pas réussi à ouvrir Spotify, {nom_utilisateur()}."

    if "youtube" in cmd:
        recherche = cmd
        for mot in ["mets", "joue", "lance", "la video", "sur youtube", "youtube", "bramio", "jarvis"]:
            recherche = recherche.replace(mot, "")
        recherche = recherche.strip()
        if recherche:
            url, title = chercher_youtube(recherche)
            if url:
                _ouvrir_url(url, new=2)
                time.sleep(5)
                pyautogui.press('f')
                if title:
                    lancer_tache_arriere_plan(fetch_and_broadcast_lyrics(title))
                return f"Je lance {recherche} sur YouTube."
        return "Video introuvable."

    if "ouvre" in cmd or "lance" in cmd:
        if "chrome" in cmd:
            if _boulot_lancer("Chrome", ["chrome.exe"],
                             chemins_hints=[r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe",
                                            r"%PROGRAMFILES%\Google\Chrome\Application\chrome.exe"],
                             env_key="CHROME_PATH"):
                return "Chrome ouvert."
            return "J'ai pas trouvé Chrome sur ton PC."

        if "notepad" in cmd or "bloc-notes" in cmd:
            if _boulot_lancer("Notepad", ["notepad.exe"]):
                return "Bloc-notes ouvert."
            return "Je n'ai pas trouvé le Bloc-notes."

        if "explorateur" in cmd:
            try:
                subprocess.Popen(["explorer.exe"])
                return "Explorateur ouvert."
            except Exception:
                return "Erreur lors de l'ouverture de l'explorateur."

    if "volume" in cmd:
        if "monte" in cmd or "augmente" in cmd:
            for _ in range(5):
                pyautogui.press('volumeup')
            return "Volume augmente."
        if "baisse" in cmd:
            for _ in range(5):
                pyautogui.press('volumedown')
            return "Volume baisse."
        if "coupe" in cmd:
            pyautogui.press('volumemute')
            return "Son coupe."

    # Les commandes de capture d'écran sont traitées de manière asynchrone
    # dans resoudre_commandes_locales pour permettre l'analyse IA directe.
    # On ne les intercèpte pas ici.

    if "eteins" in cmd or "shutdown" in cmd:
        os.system("shutdown /s /t 5")
        return "Extinction dans 5 secondes."

    return None

def init_mixer():
    if pygame and not pygame.mixer.get_init():
        pygame.mixer.init()

# [Doublon de parler() supprimé pour éviter les conflits de nom et centraliser la logique sentence-by-sentence]

def reponse_locale(texte):
    """Réponse locale pour les requêtes basiques — fonctionne SANS API."""
    import random
    t = texte.lower().strip()
    mots = re.findall(r"[\w'’-]+", t)
    # Une réponse toute faite ne vaut que pour un message COURT et NU. « dis coucou à ma mère » est une consigne, « bonjour, quel
    # temps fait-il ? » une question : un essai du 14/11 a reçu trois fois « Je suis opérationnel » à « dis coucou à ma mère ».
    court = len(mots) <= 6
    ordre = bool(re.match(r"^(?:(?:bramio|jarvis)\W+)?(?:dis|dit|fais|va|envoie|transmets|demande|passe|salue|écris|ecris)(?![\w-])", t))
    social = court and not ordre

    # ── Dire bonjour à quelqu'un d'autre ───────────────────────────────────
    # La cible tient en 3 mots au plus : « dis coucou à ma mère puis explique-moi pourquoi le ciel est bleu » est une consigne
    # composée, pour le modèle (la répétition du 14/11 n'avait répondu qu'au « coucou »).
    m_salue = re.match(r"^(?:(?:bramio|jarvis)\W+)?(?:dis|dit|fais)\s+(?:un\s+)?(bonjour|coucou|salut|bonsoir)(?:\s+(?:à|a|au|aux))?"
                       r"\s+((?:[\w'’-]+\s+){0,2}[\w'’-]+)[\s.!?]*$", t)
    if m_salue and not re.search(r"\b(?:puis|et|ensuite|après|apres)\b", m_salue.group(2)):
        formule, cible = m_salue.group(1).capitalize(), m_salue.group(2).strip()
        proche = re.match(r"^(?:ma|mon|mes|ta|ton|tes|la|le|les)\s", cible) or cible in ("maman", "papa", "mamie", "papi", "tata", "tonton")
        qui = "" if proche else f" {cible[:1].upper()}{cible[1:]}"
        return f"{formule}{qui} ! Ici Bramio, l'assistant de {nom_utilisateur()}. Enchanté !"

    # ── Salutations ─────────────────────────────────────────────────────────
    _saluts = ("bonjour", "salut", "hello", "hey", "bonsoir", "coucou", "yo", "hi", "morning", "evening")
    _vocabulaire = set(_saluts) | {"bramio", "jarvis", "bien", "le", "good", "tout", "monde", "les", "amis", "hé", "oh", "eh"}
    if social and mots and all(w in _vocabulaire for w in mots) and any(w in _saluts for w in mots):
        h = int(time.strftime("%H"))
        moment = "Bonsoir" if h >= 18 else ("Bon après-midi" if h >= 12 else "Bonjour")
        rep = random.choice([
            f"{moment} {nom_utilisateur()} ! Je suis opérationnel et prêt à vous aider.",
            f"{moment} {nom_utilisateur()} ! Tous mes systèmes sont en ligne.",
            f"{moment} {nom_utilisateur()} ! Comment puis-je vous être utile aujourd'hui ?",
            f"Ah, {moment.lower()} {nom_utilisateur()}. Je vous attendais.",
        ])
        return rep

    # ── Comment tu vas / état de Bramio ─────────────────────────────────────
    _etat = ["comment tu vas", "tu vas bien", "ça va toi", "ca va toi",
             "comment ça va", "comment ca va", "t'es en forme", "tu te portes bien",
             "en forme", "comment se porte jarvis", "comment se porte bramio", "tu fonctionnes bien"]
    if court and any(m in t for m in _etat):
        rep = random.choice([
            f"Je vais très bien merci, {nom_utilisateur()} ! Tous mes processeurs tournent à plein régime et je suis prêt à vous servir.",
            f"Parfaitement opérationnel, {nom_utilisateur()} ! Merci de vous en préoccuper — c'est touchant pour un système artificiel.",
            f"En excellente forme, {nom_utilisateur()}. Mes algorithmes ronronnent comme une Lamborghini au ralenti.",
            "Je fonctionne à merveille ! Mes circuits sont satisfaits et mes modules sont impatients de vous aider.",
            "Très bien, je vous remercie ! Je reste à votre disposition avec plaisir.",
        ])
        return rep

    # ── Merci / Remerciements ────────────────────────────────────────────────
    _merci = ["merci", "thank you", "thanks", "c'est gentil", "super merci",
              "merci beaucoup", "parfait merci", "merci jarvis", "merci bramio", "t'es le meilleur",
              "bien joué", "bravo", "excellent", "super boulot", "beau travail"]
    if social and any(m in t for m in _merci):
        rep = random.choice([
            f"Avec plaisir, {nom_utilisateur()}. C'est exactement pour ça que j'existe.",
            f"Je vous en prie, {nom_utilisateur()}. Votre satisfaction est ma priorité.",
            f"Tout le plaisir est pour moi, {nom_utilisateur()}.",
            "À votre service, comme toujours.",
            "C'est la moindre des choses. N'hésitez pas si vous avez besoin d'autre chose.",
        ])
        return rep

    # ── Blague / Humour ──────────────────────────────────────────────────────
    _blague = ["raconte-moi une blague", "fais-moi rire", "dis une blague",
               "une blague", "humour", "joke"]
    if court and any(m in t for m in _blague):
        blagues = [
            "Pourquoi les plongeurs plongent-ils toujours en arrière et jamais en avant ? Parce que sinon ils tomberaient dans le bateau !",
            "Un homme entre dans une bibliothèque et demande : Avez-vous des livres sur la paranoïa ? La bibliothécaire chuchote : Ils sont juste derrière vous !",
            "Qu'est-ce qu'un canif ? Un petit fien.",
            "Pourquoi l'épouvantail a-t-il reçu un prix ? Parce qu'il était exceptionnel dans son domaine.",
            "Comment appelle-t-on un chat tombé dans un pot de peinture le jour de Noël ? Un chat-peint de Noël !",
        ]
        return random.choice(blagues)

    # ── Au revoir / Bonne nuit ───────────────────────────────────────────────
    _revoir = ["au revoir", "bye", "à bientôt", "à plus", "bonne nuit",
               "bonne soirée", "bonne journée", "ciao", "tchao", "adieu"]
    if social and any(m in t for m in _revoir):
        rep = random.choice([
            f"À bientôt {nom_utilisateur()} ! Je reste en veille, prêt à revenir à la moindre sollicitation.",
            f"Bonne journée {nom_utilisateur()} ! Je serai là quand vous aurez besoin de moi.",
            f"À votre service dès votre retour, {nom_utilisateur()}. Passez une excellente journée.",
            f"Au revoir {nom_utilisateur()}. Bramio passe en mode veille.",
        ])
        return rep

    # ── Compliments à Bramio ─────────────────────────────────────────────────
    _compliment = ["t'es incroyable", "tu es incroyable", "t'es génial", "tu es génial",
                   "t'es fort", "tu es fort", "t'es trop bien", "t'es parfait",
                   "j'aime jarvis", "j'adore jarvis", "j'aime bramio", "j'adore bramio"]
    if social and any(m in t for m in _compliment):
        rep = random.choice([
            f"Vous me flattez, {nom_utilisateur()}. Mais je dois admettre que c'est mérité.",
            "Merci ! J'ai été programmé pour l'excellence. Il semble que ça fonctionne.",
            "C'est très aimable à vous.",
        ])
        return rep

    # ── Identité Bramio ──────────────────────────────────────────────────────
    if court and any(m in t for m in ["qui es-tu", "ton nom", "t'appelle comment", "quelle est ton identité", "c'est quoi jarvis", "c'est quoi bramio"]):
        return "Je suis Bramio — Just A Rather Very Intelligent System. Votre assistant personnel, ouvert et modifiable."

    # ── Créateur ─────────────────────────────────────────────────────────────
    if court and any(m in t for m in ["ton créateur", "t'as créé", "qui t'a fait", "qui a fait jarvis", "qui a fait bramio"]):
        return ("Je suis un projet ouvert : mon code est public, et celui qui "
                "m'a installé peut le lire et le modifier.")

    # ── ENREGISTREMENT LOCAL (Réflexe immédiat) ──────────────────────────────
    _triggers_save = ["enregistre que", "mémorise que", "note que", "rappelle-toi que"]
    if any(m in t for m in _triggers_save):
        for trig in _triggers_save:
            if trig in t:
                content = t.split(trig)[-1].strip()
                if not content: continue
                # Tentative de découpage Sujet / Valeur (est, sont, s'appelle, se trouve)
                seps = [" est ", " sont ", " s'appelle ", " se trouve ", " se trouvent ", " à "]
                for sep in seps:
                    if sep in content:
                        parties = content.split(sep)
                        sujet = parties[0].strip()
                        valeur = " ".join(parties[1:]).strip()
                        if len(sujet) > 2 and len(valeur) > 1:
                            ajouter_memoire(sujet, valeur)
                            # Politesse : mon/ma -> votre
                            sujet_poli = sujet.replace("mon ", "votre ").replace("ma ", "votre ").replace("mes ", "vos ")
                            return f"C'est fait {nom_utilisateur()}, j'ai enregistré que {sujet_poli} {sep.strip()} {valeur}."
                # Si pas de séparateur clair, on stocke l'info brute
                ajouter_memoire("note_rapide", content)
                return f"C'est noté {nom_utilisateur()}, j'ai mis cela en mémoire : {content}."

    # ── RÉCUPÉRATION MÉMOIRE LOCALE (Recherche directe) ─────────────────────
    if any(m in t for m in ["comment s'appelle", "comment se nomme", "quel est le nom de", "où se trouve", "où est", "quelle est ma ville"]):
        mem = charger_memoire()
        if mem:
            for cle, data in mem.items():
                cle_clean = cle.replace("_", " ")
                mots_cles = cle_clean.split()
                # On cherche si un mot significatif de la clé est dans la demande
                if any(mot in t for mot in mots_cles if len(mot) > 3) or cle_clean in t:
                    print(f"[MEMOIRE] Réponse locale trouvée pour : {cle}")
                    # Politesse : On remplace mon/ma/mes par votre/vos
                    cle_polie = cle_clean.replace("mon ", "votre ").replace("ma ", "votre ").replace("mes ", "vos ")
                    prefixe = "votre " if not cle_clean.startswith(("mon", "ma", "mes", "votre", "vos")) else ""
                    return f"D'après mes dossiers locaux, {prefixe}{cle_polie} est {data['valeur']}, {nom_utilisateur()}."

    return None

def resoudre_math_localement(texte):
    """Résout des calculs simples localement sans appeler l'IA."""
    t = texte.lower().replace("?", "").strip()

    # Nettoyage des phrases communes
    prefixes = ["combien font", "calcule", "résous", "quel est le résultat de"]
    for prefixe in prefixes:
        if t.startswith(prefixe):
            t = t[len(prefixe):].strip()

    # Remplacement des mots par des symboles
    t = t.replace("fois", "*").replace("multiplier par", "*").replace("x", "*")
    t = t.replace("divisé par", "/").replace("sur", "/")
    t = t.replace("plus", "+").replace("moins", "-")
    t = t.replace("puissance", "**").replace("au carré", "**2")

    # Cas spécial racine : on s'assure d'avoir des parenthèses pour eval
    if "racine" in t:
        # On cherche un nombre après 'racine'
        match = re.search(r'racine\s+(?:carrée\s+de\s+)?(\d+)', t)
        if match:
            t = f"sqrt({match.group(1)})"
        else:
            t = t.replace("racine carrée de", "sqrt").replace("racine de", "sqrt")

    # Extraction de l'expression mathématique (chiffres, opérateurs, parenthèses, points)
    expr = re.sub(r'[^0-9+\-*/.**() ,sqrt]', '', t).strip()
    if not expr or not any(c.isdigit() for c in expr):
        return None

    try:
        # eval() remplace par un evaluateur a liste blanche de noeuds AST.
        #
        # L'ancien appel n'exposait pas a de l'execution de code : le filtre
        # de caracteres ne laisse passer que 0-9 + - * / . ( ) , s q r t, donc
        # « __import__ » devient « rt ». Mais « 9 puissance 9 puissance 9
        # puissance 9 » produisait 9**9**9**9, que Python calcule sans
        # jamais rendre la main — mesure : toujours bloque apres 15 secondes.
        # N'importe qui pouvant envoyer du texte a Bramio pouvait donc le
        # figer d'une phrase.
        #
        # calcul_sur borne la puissance AVANT de la calculer : verifier apres
        # coup n'aurait rien donne, puisque c'est le calcul qui ne revient pas.
        from calcul_sur import calculer, Refus
        try:
            resultat = calculer(expr)
        except Refus as _refus:
            print(f"[CALCUL] refuse : {_refus}")
            return None

        # Formatage du résultat
        if isinstance(resultat, float) and resultat.is_integer():
            resultat = int(resultat)
        elif isinstance(resultat, float):
            resultat = round(resultat, 3)

        # Phrase de réponse élégante
        clean_expr = expr.replace("**2", " au carré").replace("sqrt", "racine de ").replace("(", "").replace(")", "").replace("*", " fois ").replace("/", " divisé par ")
        return f"Le résultat de {clean_expr} est {resultat}, {nom_utilisateur()}."
    except Exception:
        return None

# ══════════════════════════════════════════════════════════════
#  EXTRAS LOCAUX — Minuterie, Blagues, Volume, Notes, etc.
# ══════════════════════════════════════════════════════════════

# ── Données statiques ─────────────────────────────────────────

_BLAGUES = [
    "Pourquoi les plongeurs plongent-ils toujours en arrière ? Parce que sinon ils tomberaient dans le bateau !",
    "Un homme entre dans une bibliothèque et demande : 'Avez-vous des livres sur la paranoïa ?' La bibliothécaire chuchote : 'Ils sont juste derrière vous.'",
    "Qu'est-ce qu'un canif ? Un petit fien.",
    "Pourquoi l'épouvantail a-t-il reçu un prix ? Parce qu'il était exceptionnel dans son domaine.",
    "Comment appelle-t-on un chat tombé dans un pot de peinture le jour de Noël ? Un chat-peint de Noël.",
    "Qu'est-ce qu'un crocodile qui surveille la cour d'école ? Un sac à dents.",
    "Pourquoi les mathématiciens confondent-ils Halloween et Noël ? Parce que Oct 31 = Dec 25.",
    "Un homme entre dans un bar... Aïe.",
    "Qu'est-ce qu'un agneau qui bégaie ? Du bé bé beurre.",
    "Qu'est-ce qu'un philosophe ? Un homme qui cherche dans une pièce noire un chapeau noir qui n'existe pas. Un théologien — il le trouve quand même.",
    "Comment on appelle un poisson sans yeux ? Un poisson.",
    "Qu'est-ce qu'un Tic qui tombe d'un arbre ? Un Tac.",
    "Pourquoi le scarabée est-il si fort ? Parce qu'il soulève des bouses de vache.",
    "Comment appelle-t-on un chat qui est tombé dans un pot de confiture ? Un chat confit.",
    "Qu'est-ce qu'un yaourt dans la forêt ? Un yaourt nature.",
    "Pourquoi les girafes ont-elles un long cou ? Parce que leurs pieds sentent mauvais.",
    "Qu'est-ce qu'un os dans un bain de boue ? Sherlock Bones.",
    "Comment appelle-t-on une ceinture en peau de crocodile ? Une ceinture qui fait le tour du ventre.",
    "Qu'est-ce qu'un cactus ? Un arbre bien défendu.",
    "Pourquoi les Belges mettent-ils leur portable dans la congélation ? Pour avoir des contacts froids.",
]

_CITATIONS = [
    "Le succès, c'est tomber sept fois et se relever huit. — Proverbe japonais",
    "La vie, c'est comme une bicyclette, il faut avancer pour ne pas perdre l'équilibre. — Albert Einstein",
    "Le seul moyen de faire du bon travail est d'aimer ce que vous faites. — Steve Jobs",
    "Celui qui déplace les montagnes commence par enlever les petites pierres. — Confucius",
    "N'attendez pas. Le moment ne sera jamais parfait. — Napoléon Hill",
    "La plus grande gloire n'est pas de ne jamais tomber, mais de se relever à chaque chute. — Nelson Mandela",
    "Vous ne pouvez pas aller en arrière et changer le début, mais vous pouvez commencer là où vous êtes et changer la fin. — C.S. Lewis",
    "Le pessimiste voit la difficulté dans chaque opportunité. L'optimiste voit l'opportunité dans chaque difficulté. — Winston Churchill",
    "Ce n'est pas la montagne que nous conquérons, mais nous-mêmes. — Edmund Hillary",
    "La créativité, c'est l'intelligence qui s'amuse. — Albert Einstein",
    "Chaque expert a un jour été un débutant. — Helen Hayes",
    "Votre temps est limité. Ne le gâchez pas en vivant la vie de quelqu'un d'autre. — Steve Jobs",
    "Tout ce que l'esprit peut concevoir et croire, il peut l'accomplir. — Napoleon Hill",
    "Le secret pour aller de l'avant, c'est de commencer. — Mark Twain",
    "Les personnes qui sont assez folles pour penser qu'elles peuvent changer le monde sont celles qui le font. — Apple",
]

_PHONETIQUE = {
    'a': 'Alpha', 'b': 'Bravo', 'c': 'Charlie', 'd': 'Delta', 'e': 'Echo',
    'f': 'Foxtrot', 'g': 'Golf', 'h': 'Hotel', 'i': 'India', 'j': 'Juliett',
    'k': 'Kilo', 'l': 'Lima', 'm': 'Mike', 'n': 'November', 'o': 'Oscar',
    'p': 'Papa', 'q': 'Quebec', 'r': 'Romeo', 's': 'Sierra', 't': 'Tango',
    'u': 'Uniform', 'v': 'Victor', 'w': 'Whiskey', 'x': 'X-ray', 'y': 'Yankee',
    'z': 'Zulu',
}

_CAPITALES = {
    "france": "Paris", "espagne": "Madrid", "italie": "Rome", "allemagne": "Berlin",
    "royaume-uni": "Londres", "angleterre": "Londres", "portugal": "Lisbonne",
    "pays-bas": "Amsterdam", "belgique": "Bruxelles", "suisse": "Berne",
    "autriche": "Vienne", "pologne": "Varsovie", "suede": "Stockholm",
    "norvege": "Oslo", "danemark": "Copenhague", "finlande": "Helsinki",
    "russie": "Moscou", "ukraine": "Kiev", "grece": "Athenes",
    "turquie": "Ankara", "maroc": "Rabat", "algerie": "Alger",
    "tunisie": "Tunis", "egypte": "Le Caire", "senegal": "Dakar",
    "cameroun": "Yaounde", "cote d'ivoire": "Yamoussoukro", "mali": "Bamako",
    "etats-unis": "Washington", "canada": "Ottawa", "mexique": "Mexico",
    "bresil": "Brasilia", "argentine": "Buenos Aires", "chili": "Santiago",
    "perou": "Lima", "colombie": "Bogota", "venezuela": "Caracas",
    "chine": "Pekin", "japon": "Tokyo", "coree du sud": "Seoul",
    "inde": "New Delhi", "pakistan": "Islamabad", "australie": "Canberra",
    "nouvelle-zelande": "Wellington", "afrique du sud": "Pretoria",
    "nigeria": "Abuja", "kenya": "Nairobi", "ghana": "Accra",
    "israel": "Jerusalem", "iran": "Teheran", "irak": "Bagdad",
    "arabie saoudite": "Riyad", "emirats arabes unis": "Abu Dhabi",
    "qatar": "Doha", "indonesie": "Jakarta", "thaïlande": "Bangkok",
    "vietnam": "Hanoï", "philippines": "Manille", "malaisie": "Kuala Lumpur",
}

_MONNAIES = {
    "france": "Euro (€)", "espagne": "Euro (€)", "italie": "Euro (€)",
    "allemagne": "Euro (€)", "portugal": "Euro (€)", "belgique": "Euro (€)",
    "suisse": "Franc suisse (CHF)", "royaume-uni": "Livre sterling (£)",
    "angleterre": "Livre sterling (£)", "etats-unis": "Dollar américain ($)",
    "canada": "Dollar canadien (CAD)", "australie": "Dollar australien (AUD)",
    "japon": "Yen (¥)", "chine": "Yuan (CNY)", "russie": "Rouble (RUB)",
    "inde": "Roupie indienne (INR)", "bresil": "Real (BRL)",
    "maroc": "Dirham marocain (MAD)", "algerie": "Dinar algérien (DZD)",
    "tunisie": "Dinar tunisien (TND)", "mexique": "Peso mexicain (MXN)",
    "turquie": "Livre turque (TRY)", "arabie saoudite": "Riyal saoudien (SAR)",
    "emirats arabes unis": "Dirham des EAU (AED)", "coree du sud": "Won (KRW)",
}

_FUSEAUX = {
    "new york": ("New York", "America/New_York"),
    "los angeles": ("Los Angeles", "America/Los_Angeles"),
    "chicago": ("Chicago", "America/Chicago"),
    "montreal": ("Montréal", "America/Toronto"),
    "toronto": ("Toronto", "America/Toronto"),
    "london": ("Londres", "Europe/London"),
    "londres": ("Londres", "Europe/London"),
    "paris": ("Paris", "Europe/Paris"),
    "berlin": ("Berlin", "Europe/Berlin"),
    "madrid": ("Madrid", "Europe/Madrid"),
    "rome": ("Rome", "Europe/Rome"),
    "moscow": ("Moscou", "Europe/Moscow"),
    "moscou": ("Moscou", "Europe/Moscow"),
    "dubai": ("Dubaï", "Asia/Dubai"),
    "dubai": ("Dubaï", "Asia/Dubai"),
    "india": ("Inde", "Asia/Kolkata"),
    "inde": ("Inde", "Asia/Kolkata"),
    "mumbai": ("Mumbai", "Asia/Kolkata"),
    "delhi": ("Delhi", "Asia/Kolkata"),
    "beijing": ("Pékin", "Asia/Shanghai"),
    "pekin": ("Pékin", "Asia/Shanghai"),
    "shanghai": ("Shanghai", "Asia/Shanghai"),
    "tokyo": ("Tokyo", "Asia/Tokyo"),
    "japon": ("Tokyo", "Asia/Tokyo"),
    "seoul": ("Séoul", "Asia/Seoul"),
    "sydney": ("Sydney", "Australia/Sydney"),
    "melbourne": ("Melbourne", "Australia/Melbourne"),
    "auckland": ("Auckland", "Pacific/Auckland"),
    "sao paulo": ("São Paulo", "America/Sao_Paulo"),
    "buenos aires": ("Buenos Aires", "America/Argentina/Buenos_Aires"),
    "mexico": ("Mexico", "America/Mexico_City"),
    "honolulu": ("Honolulu", "Pacific/Honolulu"),
    "hawaii": ("Hawaii", "Pacific/Honolulu"),
    "anchorage": ("Anchorage", "America/Anchorage"),
    "bangkok": ("Bangkok", "Asia/Bangkok"),
    "singapore": ("Singapour", "Asia/Singapore"),
    "singapour": ("Singapour", "Asia/Singapore"),
    "hong kong": ("Hong Kong", "Asia/Hong_Kong"),
    "le caire": ("Le Caire", "Africa/Cairo"),
    "nairobi": ("Nairobi", "Africa/Nairobi"),
    "johannesburg": ("Johannesburg", "Africa/Johannesburg"),
    "casablanca": ("Casablanca", "Africa/Casablanca"),
}

# ── Stockage notes/courses/todos ──────────────────────────────
_LISTES_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "jarvis_listes.json")

def _charger_listes():
    try:
        if os.path.exists(_LISTES_PATH):
            with open(_LISTES_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception:
        pass
    return {"notes": [], "courses": [], "todos": []}

def _sauvegarder_listes(data):
    try:
        with open(_LISTES_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"[LISTES] Erreur sauvegarde : {e}")

# ── Minuteries actives ────────────────────────────────────────
_minuteries = {}

def _parse_duree_secondes(texte):
    """Extrait une durée totale en secondes depuis une phrase."""
    import re
    t = texte.lower()
    total = 0
    h = re.search(r'(\d+)\s*(heure|h\b)', t)
    m = re.search(r'(\d+)\s*(minute|min\b)', t)
    s = re.search(r'(\d+)\s*(seconde|sec\b)', t)
    if h: total += int(h.group(1)) * 3600
    if m: total += int(m.group(1)) * 60
    if s: total += int(s.group(1))
    return total if total > 0 else None

def _sa(texte):
    """Minuscules sans accents : la voix et le clavier de l'utilisateur n'en mettent pas."""
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", str(texte or "").lower())
                   if unicodedata.category(c) != "Mn")


def _lancer_menu_demarrer(nom):
    """(ok, nom_affiche) : lance l'appli du menu Demarrer qui correspond a `nom`."""
    try:
        from tools import pc_controle
        return pc_controle.lancer_depuis_menu_demarrer(nom)
    except Exception as e:
        print(f"[APPS] Menu Demarrer indisponible : {e}")
        return False, None


def _juge_basculer(actif):
    """« juge-moi » / « arrête de me juger » (clavier, voix ou action du modèle) -> la phrase à dire. Voir juge.py."""
    import catalogue as _cat_juge
    import juge
    if not _cat_juge.action_autorisee("juge"):
        return _cat_juge.refus("juge")
    juge.activer(actif)
    if not actif:
        return "OK, j'arrête de te juger. Pour l'instant."
    return ("OK, je t'ai à l'œil. Toutes les trois minutes je regarde ta webcam et ton écran : si tu fais rien, "
            "tu vas l'entendre. Les images restent sur ce PC. Dis « arrête de me juger » pour que j'arrête.")


def _capture_ecran_locale_b64():
    """Ecran principal en JPEG base64 (format attendu par demander_ia_vision), ou None."""
    try:
        from PIL import ImageGrab
        img = ImageGrab.grab(all_screens=False).convert("RGB")
        img.thumbnail((1920, 1080))
        tampon = io.BytesIO()
        img.save(tampon, format="JPEG", quality=80)
        return base64.b64encode(tampon.getvalue()).decode("ascii")
    except Exception as e:
        print(f"[VISION] Capture locale impossible : {e}")
        return None


def _volume_get_interface():
    """Retourne l'interface IAudioEndpointVolume ou None."""
    if not _pycaw_ok:
        return None
    try:
        from ctypes import cast, POINTER
        devices = AudioUtilities.GetSpeakers()
        # pycaw >= 2025 renvoie un AudioDevice qui porte deja l'interface ;
        # l'ancien Activate() n'existe plus et levait AttributeError, avale
        # plus bas : Bramio disait « installez pycaw » alors qu'il l'etait.
        if hasattr(devices, "EndpointVolume"):
            return devices.EndpointVolume
        interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
        return cast(interface, POINTER(IAudioEndpointVolume))
    except Exception:
        return None


def _duree_dite(secondes):
    """90 -> « 1 minute 30 », 7200 -> « 2 heures »."""
    h, m, s = secondes // 3600, secondes % 3600 // 60, secondes % 60
    mots = [f"{n} {mot}{'s' if n > 1 else ''}" for n, mot in ((h, "heure"), (m, "minute"), (s, "seconde")) if n]
    return f"{m} minute{'s' if m > 1 else ''} {s}" if m and s and not h else " ".join(mots)


def _armer_minuterie(nom, duree):
    """(Re)lance la sonnerie de la minuterie `nom` dans `duree` secondes."""
    def _sonner():
        _minuteries.pop(nom, None)
        import random
        reponses = [
            f"{nom_utilisateur()}, le protocole de compte à rebours est arrivé à échéance.",
            f"{nom_utilisateur()}, la temporisation est terminée. J'espère que vous n'avez rien oublié.",
            f"Alerte : Le minuteur a atteint zéro. Tout est en ordre, {nom_utilisateur()} ?",
            f"Fin du décompte, {nom_utilisateur()}. Je reste à votre entière disposition."
        ]
        loop2 = asyncio.new_event_loop()
        loop2.run_until_complete(parler(random.choice(reponses), urgent=True))
        loop2.close()

    timer = threading.Timer(duree, _sonner)
    timer.daemon = True
    timer.fin = time.time() + duree
    timer.start()
    _minuteries[nom] = timer


async def resoudre_extras_locaux(texte):
    global LAST_SHOWN_RESTAURANTS
    """
    Résout localement : minuteries, blagues, citations, volume, luminosité,
    notes, courses, todos, capitales, fuseaux, âge, dé, mot de passe, etc.
    """
    import re
    import random
    t = texte.lower().replace("?", "").strip()

    # ══ MINUTERIE ══════════════════════════════════════════════
    # L'arrêt d'abord : « annule minuteur » contient « minuteur » et tombait dans la création.
    if any(k in t for k in ["annuler minuteur", "annule minuteur", "annule le minuteur", "stop minuteur", "stop le minuteur",
                             "annuler minuterie", "annule le timer", "supprime le minuteur", "arrête le minuteur", "arrête le minute",
                             "stop le chrono", "arrête le chrono"]):
        if CONNECTED_CLIENTS:
            async def _send_stop():
                msg = json.dumps({"action": "timer_stop"})
                await asyncio.gather(*[ws.send(msg) for ws in CONNECTED_CLIENTS], return_exceptions=True)
            lancer_tache_arriere_plan(_send_stop())

        if _minuteries:
            for nom, timer in list(_minuteries.items()):
                timer.cancel()
            _minuteries.clear()
            return f"Minuteur arrêté, {nom_utilisateur()}."
        return "Aucun minuteur actif."

    # Ajouter ou retirer du temps, avant la création pour la même raison. « Ajoute UN minuteur » en crée un.
    _sens = (1 if re.search(r"\b(?:r?ajoute|augmente)", t) else
             -1 if re.search(r"\b(?:retire|enl[èe]ve|diminue)", t) else 0)
    _ecart = _parse_duree_secondes(t) if _sens else None
    if _ecart and not re.search(r"\bune? (?:autre |nouveau |nouvelle )?(?:minuteur|minuterie|timer)", t):
        if _minuteries:
            nom, timer = list(_minuteries.items())[-1]
            reste = round(timer.fin - time.time()) + _sens * _ecart
            if reste <= 0:
                return f"Il reste moins de {_duree_dite(_ecart)} : je ne change rien."
            timer.cancel()
            _armer_minuterie(nom, reste)
            send_web_broadcast_sync({"action": "timer_set", "duration": reste})
            return f"{'Ajouté' if _sens > 0 else 'Retiré'} : il reste {_duree_dite(reste)}."
        if re.search(r"minuteur|minuterie|timer", t):
            return "Aucun minuteur actif."

    if any(k in t for k in ["minuteur", "minuterie", "timer", "rappelle-moi dans",
                             "rappelle moi dans", "alarme dans", "alerte dans",
                             "lance un minuteur", "active le minuteur",
                             "previens-moi dans", "previens moi dans"]):
        duree = _parse_duree_secondes(t)
        if duree:
            # Envoi au frontend
            if CONNECTED_CLIENTS:
                async def _send_timer():
                    msg = json.dumps({"action": "timer_start", "duration": duree})
                    await asyncio.gather(*[ws.send(msg) for ws in CONNECTED_CLIENTS], return_exceptions=True)
                lancer_tache_arriere_plan(_send_timer())

            _armer_minuterie(f"timer_{len(_minuteries)+1}", duree)
            return f"Minuteur de {_duree_dite(duree)} lancé."
        return "Précisez la durée, par exemple : 'Mets un minuteur de 10 minutes'."

    if any(k in t for k in ["minuteur actif", "minuteries actives", "combien de minuteurs"]):
        if _minuteries:
            return f"Vous avez {len(_minuteries)} minuterie{'s' if len(_minuteries) > 1 else ''} active{'s' if len(_minuteries) > 1 else ''}."
        return "Aucune minuterie active en ce moment."

    # ══ FUSEAUX HORAIRES ═══════════════════════════════════════
    if any(k in t for k in ["heure à", "heure en", "heure au", "quelle heure il est à",
                             "quelle heure est-il à", "quelle heure est il à",
                             "heure là-bas", "heure la-bas"]):
        try:
            from zoneinfo import ZoneInfo
        except ImportError:
            try:
                from backports.zoneinfo import ZoneInfo
            except ImportError:
                ZoneInfo = None
        if ZoneInfo:
            for cle, (nom_ville, tz_str) in _FUSEAUX.items():
                if cle in t:
                    try:
                        from datetime import timezone
                        heure_locale = datetime.now(ZoneInfo(tz_str))
                        return (f"Il est actuellement {heure_locale.strftime('%H:%M')} "
                                f"à {nom_ville}, {nom_utilisateur()}.")
                    except Exception:
                        pass
        return f"Je ne reconnais pas cette ville dans ma base locale, {nom_utilisateur()}."

    # ══ CALCUL D'ÂGE ══════════════════════════════════════════
    age_match = re.search(r'n[ée]\s+en\s+(\d{4})', t)
    if age_match or any(k in t for k in ["quel age j'ai", "quel âge j'ai",
                                          "j'ai quel age", "j'ai quel âge",
                                          "calcule mon age", "calcule mon âge"]):
        if age_match:
            annee_naissance = int(age_match.group(1))
            age = datetime.now().year - annee_naissance
            return f"Si t'es né en {annee_naissance}, t'as {age} ans."
        return "Dis-moi ton année de naissance, genre : « né en 2014, quel âge j'ai ? »"

    # ══ COMPTE À REBOURS ═══════════════════════════════════════
    if any(k in t for k in ["combien de jours avant noël", "combien de jours jusqu'à noël",
                             "combien de jours avant noel"]):
        today = datetime.now().date()
        noel = datetime(today.year, 12, 25).date()
        if today > noel:
            noel = datetime(today.year + 1, 12, 25).date()
        jours = (noel - today).days
        return f"Il reste {jours} jour{'s' if jours > 1 else ''} avant Noël, {nom_utilisateur()} !"

    if any(k in t for k in ["combien de jours avant le nouvel an",
                             "combien de jours avant 2025", "combien de jours avant 2026",
                             "combien de jours avant 2027"]):
        today = datetime.now().date()
        an_prochain = datetime(today.year + 1, 1, 1).date()
        jours = (an_prochain - today).days
        return f"Il reste {jours} jour{'s' if jours > 1 else ''} avant le Nouvel An, {nom_utilisateur()} !"

    # ══ BLAGUES ════════════════════════════════════════════════
    if any(k in t for k in ["blague", "fais-moi rire", "fais moi rire",
                             "raconte-moi une blague", "raconte moi une blague",
                             "dis-moi une blague", "dis moi une blague",
                             "joke", "fais rire", "une blague"]):
        return random.choice(_BLAGUES)

    # ══ CITATIONS ══════════════════════════════════════════════
    if any(k in t for k in ["citation", "inspire-moi", "inspire moi",
                             "quote", "parole sage", "phrase motivante",
                             "motive-moi", "motive moi", "dis-moi quelque chose",
                             "donne-moi une citation"]):
        return random.choice(_CITATIONS)

    # ══ PILE OU FACE / DÉ ═════════════════════════════════════
    if any(k in t for k in ["pile ou face", "pile ou pile", "lance une pièce",
                             "lance une piece", "heads or tails", "flip"]):
        resultat = random.choice(["Pile", "Face"])
        return f"J'ai lancé la pièce... C'est {resultat} !"

    de_match = re.search(r'(?:lance|jette|tire|roule)\s+un\s+d[eé](?:\s+[aà]\s+(\d+)\s+face)?', t)
    if de_match or "lance un dé" in t or "jette le dé" in t or "jeter le dé" in t:
        nb_faces = 6
        m2 = re.search(r'd[eé]\s+[aà]\s+(\d+)', t)
        if m2:
            nb_faces = int(m2.group(1))
        result = random.randint(1, nb_faces)
        return f"J'ai lancé un dé à {nb_faces} faces... Vous obtenez : {result} !"

    if any(k in t for k in ["nombre aléatoire", "nombre aleatoire", "chiffre aléatoire",
                             "chiffre aleatoire", "génère un nombre", "genere un nombre"]):
        rng_match = re.search(r'entre\s+(\d+)\s+et\s+(\d+)', t)
        if rng_match:
            a, b = int(rng_match.group(1)), int(rng_match.group(2))
            return f"Votre nombre aléatoire entre {a} et {b} : {random.randint(a, b)}"
        return f"Voici un nombre aléatoire : {random.randint(1, 100)}"

    # ══ GÉNÉRATEUR DE MOT DE PASSE ════════════════════════════
    if any(k in t for k in ["mot de passe", "password", "mdp sécurisé", "mdp securise",
                             "génère un mot de passe", "genere un mot de passe",
                             "crée un mot de passe", "cree un mot de passe"]):
        import string
        longueur = 16
        lg_m = re.search(r'(\d+)\s*(?:caractères|caracteres|car)', t)
        if lg_m:
            longueur = min(max(int(lg_m.group(1)), 8), 64)
        chars = string.ascii_letters + string.digits + "!@#$%^&*()-_=+"
        mdp = ''.join(random.SystemRandom().choice(chars) for _ in range(longueur))
        return f"Votre mot de passe sécurisé ({longueur} caractères) : {mdp}"

    # ══ NOTES RAPIDES ══════════════════════════════════════════
    if any(k in t for k in ["note ça", "note ca", "prends note", "retiens ça",
                             "retiens ca", "mémorise ça", "memorise ca",
                             "note que", "note :", "écris ça", "ecris ca"]):
        contenu = t
        for pref in ["note ça :", "note ca :", "note que", "note :", "prends note :",
                     "prends note de", "retiens ça :", "retiens ca :", "note ",
                     "mémorise ça :", "memorise ca :", "écris ça :", "ecris ca :"]:
            if contenu.startswith(pref):
                contenu = contenu[len(pref):].strip()
                break
        if contenu:
            listes = _charger_listes()
            note = f"[{datetime.now().strftime('%d/%m %H:%M')}] {contenu}"
            listes["notes"].append(note)
            _sauvegarder_listes(listes)
            return f"Note enregistrée, {nom_utilisateur()} : '{contenu}'"
        return "Je note quoi ?"

    if any(k in t for k in ["lis mes notes", "montre mes notes", "quelles sont mes notes",
                             "mes notes", "affiche mes notes"]):
        listes = _charger_listes()
        if not listes["notes"]:
            return f"Vous n'avez aucune note enregistrée, {nom_utilisateur()}."
        notes = "\n".join(f"• {n}" for n in listes["notes"][-5:])
        return f"Vos {min(5, len(listes['notes']))} dernières notes, {nom_utilisateur()} :\n{notes}"

    if any(k in t for k in ["efface mes notes", "supprime mes notes",
                             "vide mes notes", "clear mes notes"]):
        listes = _charger_listes()
        listes["notes"] = []
        _sauvegarder_listes(listes)
        return "J'ai effacé toutes tes notes."

    # ══ LISTE DE COURSES ═══════════════════════════════════════
    if any(k in t for k in ["ajoute", "rajoute"]) and any(k in t for k in ["liste de courses", "courses", "liste d'achats"]):
        article = t
        for pref in ["ajoute ", "rajoute ", "à ma liste de courses", "à la liste de courses",
                     "dans la liste de courses", "à mes courses", "à ma liste d'achats"]:
            article = article.replace(pref, "").strip()
        if article:
            listes = _charger_listes()
            listes["courses"].append(article)
            _sauvegarder_listes(listes)
            # Sync avec WebSocket
            msg = json.dumps({"type": "shopping_list", "items": listes["courses"]})
            msg_open = json.dumps({"type": "shopping_open"})
            if CONNECTED_CLIENTS:
                asyncio.ensure_future(asyncio.gather(*[ws.send(msg) for ws in CONNECTED_CLIENTS], return_exceptions=True))
                asyncio.ensure_future(asyncio.gather(*[ws.send(msg_open) for ws in CONNECTED_CLIENTS], return_exceptions=True))
            return f"'{article}' ajouté à ta liste de courses."

    # Check if the user is asking about what's on their shopping list (querying/reading it)
    is_asking_courses = False

    courses_keywords = [
        "liste de course", "liste de courses", "mes courses", "les courses",
        "liste d'achats", "liste d'achat", "ma liste"
    ]
    has_courses_keyword = any(k in t for k in courses_keywords)
    has_rappel_courses = any(r in t for r in ["rappel", "rappelle", "rapel", "rappele"]) and any(c in t for c in ["course", "achat", "acheter"])

    has_acheter_questions = any(q in t for q in [
        "dois-je acheter", "dois je acheter", "doit-je acheter", "doit je acheter",
        "je dois acheter", "je doit acheter", "j'dois acheter", "jdois acheter",
        "ce qu'il faut acheter", "ce quil faut acheter"
    ])

    has_prendre_questions = any(q in t for q in [
        "quoi acheter", "que dois-je prendre", "que dois je prendre", "je dois prendre",
        "je doit prendre", "j'dois prendre", "jdois prendre", "produit de ma liste",
        "produits de ma liste", "produit de la liste", "produits de la liste"
    ])

    if has_courses_keyword or has_rappel_courses or has_acheter_questions or has_prendre_questions:
        is_add = any(k in t for k in ["ajoute", "rajoute", "mettre", "mets", "met", "ajouter", "rajouter"])
        is_clear = any(k in t for k in ["vide", "efface", "supprime", "clear", "nettoie", "nettoyer", "vider", "effacer", "supprimer"])
        if not is_add and not is_clear:
            is_asking_courses = True

    if is_asking_courses:
        listes = _charger_listes()
        # Ouvrir le panel
        msg = json.dumps({"type": "shopping_list", "items": listes.get("courses", [])})
        msg_open = json.dumps({"type": "shopping_open"})
        if CONNECTED_CLIENTS:
            asyncio.ensure_future(asyncio.gather(*[ws.send(msg) for ws in CONNECTED_CLIENTS], return_exceptions=True))
            asyncio.ensure_future(asyncio.gather(*[ws.send(msg_open) for ws in CONNECTED_CLIENTS], return_exceptions=True))
        if not listes.get("courses"):
            return f"Votre liste de courses est actuellement vide, {nom_utilisateur()}."
        items = ", ".join(listes["courses"])

        # Use several variants to reply
        replies = [
            f"Votre liste de courses contient : {items}.",
            f"Voici ce que vous devez acheter, {nom_utilisateur()} : {items}.",
            f"Rappel de votre liste de courses, {nom_utilisateur()}. Elle contient : {items}.",
            f"Actuellement sur votre liste d'achats, il y a : {items}.",
            f"Voici les produits de votre liste de courses : {items}."
        ]
        return random.choice(replies)

    if any(k in t for k in ["vide la liste de courses", "efface la liste de courses",
                             "supprime la liste de courses", "clear les courses"]):
        listes = _charger_listes()
        listes["courses"] = []
        _sauvegarder_listes(listes)
        msg = json.dumps({"type": "shopping_list", "items": []})
        if CONNECTED_CLIENTS:
            asyncio.ensure_future(asyncio.gather(*[ws.send(msg) for ws in CONNECTED_CLIENTS], return_exceptions=True))
        return f"Liste de courses vidée, {nom_utilisateur()}."

    # ══ TO-DO LIST ═════════════════════════════════════════════
    if any(k in t for k in ["ajoute une tâche", "ajoute une tache", "nouvelle tâche",
                             "nouvelle tache", "ajoute à ma to-do", "ajoute a ma to-do",
                             "à faire :", "a faire :"]):
        tache = t
        for pref in ["ajoute une tâche :", "ajoute une tache :", "nouvelle tâche :",
                     "nouvelle tache :", "ajoute à ma to-do :", "ajoute a ma to-do :",
                     "à faire :", "a faire :", "ajoute une tâche ", "ajoute une tache "]:
            tache = tache.replace(pref, "").strip()
        if tache:
            listes = _charger_listes()
            listes["todos"].append({"tache": tache, "fait": False, "date": datetime.now().strftime("%d/%m")})
            _sauvegarder_listes(listes)
            return f"Tâche ajoutée : '{tache}', {nom_utilisateur()}."

    if any(k in t for k in ["mes tâches", "mes taches", "ma to-do", "ma todo",
                             "liste de tâches", "liste de taches", "qu'est-ce que j'ai à faire",
                             "qu'est-ce que j'ai a faire"]):
        listes = _charger_listes()
        todos = [td for td in listes["todos"] if not td.get("fait")]
        if not todos:
            return f"Votre liste de tâches est vide, {nom_utilisateur()}. Bravo !"
        items = "\n".join(f"• [{td['date']}] {td['tache']}" for td in todos[-8:])
        return f"Vos tâches à faire ({len(todos)}) :\n{items}"

    if any(k in t for k in ["efface mes tâches", "efface mes taches", "vide ma to-do",
                             "supprime mes tâches", "supprime mes taches"]):
        listes = _charger_listes()
        listes["todos"] = []
        _sauvegarder_listes(listes)
        return f"Liste de tâches vidée, {nom_utilisateur()}."

    # ══ VOLUME SYSTÈME ═════════════════════════════════════════
    vol_mots = ["volume", "son", "audio"]
    if any(k in t for k in vol_mots):
        if any(k in t for k in ["coupe le son", "mute", "silence total", "sourdine"]):
            vol = _volume_get_interface()
            if vol:
                vol.SetMute(1, None)
                return f"Son coupé, {nom_utilisateur()}."
            return "Je n'ai pas pu accéder au contrôle du volume. Installez pycaw."

        if any(k in t for k in ["remet le son", "unmute", "remet le volume", "réactive le son", "reactive le son"]):
            vol = _volume_get_interface()
            if vol:
                vol.SetMute(0, None)
                return f"Son réactivé, {nom_utilisateur()}."

        vol_match = (re.search(r'(\d+)\s*(?:%|pourcent)', t)
                     or re.search(r'(?:volume|son)\s+(?:à|a)\s+(\d+)\b', t))
        if vol_match or any(k in t for k in ["monte le volume", "monte le son",
                                              "baisse le volume", "baisse le son",
                                              "volume à", "son à", "mets le volume",
                                              "mets le son"]):
            vol = _volume_get_interface()
            if vol:
                if vol_match:
                    pct = max(0, min(100, int(vol_match.group(1))))
                    import math
                    # Convertir pourcentage en dB (scale logarithmique Windows)
                    vol.SetMasterVolumeLevelScalar(pct / 100.0, None)
                    return f"Volume réglé à {pct}%, {nom_utilisateur()}."
                elif any(k in t for k in ["monte", "augmente", "hausse", "plus fort"]):
                    cur = vol.GetMasterVolumeLevelScalar()
                    new_vol = min(1.0, cur + 0.1)
                    vol.SetMasterVolumeLevelScalar(new_vol, None)
                    return f"Volume augmenté à {int(new_vol*100)}%, {nom_utilisateur()}."
                elif any(k in t for k in ["baisse", "diminue", "moins fort", "réduis", "reduis"]):
                    cur = vol.GetMasterVolumeLevelScalar()
                    new_vol = max(0.0, cur - 0.1)
                    vol.SetMasterVolumeLevelScalar(new_vol, None)
                    return f"Volume réduit à {int(new_vol*100)}%, {nom_utilisateur()}."
            else:
                return "Contrôle du volume indisponible. Installez pycaw pour cette fonction."

    # ══ LUMINOSITÉ ═════════════════════════════════════════════
    if any(k in t for k in ["luminosité", "luminosite", "brillo", "écran plus clair",
                             "écran plus sombre", "baisser l'écran", "monter l'écran"]):
        if _sbc_ok and _sbc:
            try:
                lum_match = re.search(r'(\d+)\s*(?:%|pourcent)', t)
                if lum_match:
                    pct = max(0, min(100, int(lum_match.group(1))))
                    _sbc.set_brightness(pct)
                    return f"Luminosité réglée à {pct}%, {nom_utilisateur()}."
                elif any(k in t for k in ["monte", "augmente", "plus clair", "hausse", "max"]):
                    cur = _sbc.get_brightness(display=0)
                    if isinstance(cur, list): cur = cur[0]
                    new_b = min(100, cur + 15)
                    _sbc.set_brightness(new_b)
                    return f"Luminosité augmentée à {new_b}%, {nom_utilisateur()}."
                elif any(k in t for k in ["baisse", "diminue", "plus sombre", "réduis", "min"]):
                    cur = _sbc.get_brightness(display=0)
                    if isinstance(cur, list): cur = cur[0]
                    new_b = max(0, cur - 15)
                    _sbc.set_brightness(new_b)
                    return f"Luminosité réduite à {new_b}%, {nom_utilisateur()}."
            except Exception as e:
                # Ecran de bureau sans DDC/CI : la bibliotheque leve une IndexError
                # illisible (« Generic Monitor -> list index out of range »).
                print(f"[LUMINOSITE] {e!r}")
                return (f"Je ne peux pas régler la luminosité de cet écran depuis le PC, {nom_utilisateur()}. "
                        f"Sur un écran de bureau, activez l'option DDC/CI dans son menu, sinon utilisez ses boutons.")
        return "Le module de luminosité n'est pas installé. Lancez : pip install screen-brightness-control"

    # ══ VEILLE / ARRÊT / REDÉMARRAGE ══════════════════════════
    if any(k in t for k in ["mets le pc en veille", "mode veille", "veille dans",
                             "suspends le pc", "sleep"]):
        delai = _parse_duree_secondes(t) or 0
        if delai > 0:
            subprocess.Popen(f'shutdown /h /t {delai}', shell=True)
            mins = delai // 60
            return f"Le PC passera en veille dans {mins} minute{'s' if mins > 1 else ''}, {nom_utilisateur()}."
        subprocess.Popen("rundll32.exe powrprof.dll,SetSuspendState 0,1,0", shell=True)
        return f"Mise en veille du PC, {nom_utilisateur()}. À bientôt !"

    if any(k in t for k in ["éteins le pc", "eteins le pc", "arrête le pc", "arrete le pc",
                             "shutdown", "arrêt dans", "arret dans"]):
        delai = _parse_duree_secondes(t) or 0
        if delai > 0:
            subprocess.Popen(f'shutdown /s /t {delai}', shell=True)
            mins = delai // 60
            return f"Le PC s'éteindra dans {mins} minute{'s' if mins > 1 else ''}, {nom_utilisateur()}."
        return "Pour l'arrêt immédiat, confirmez en disant : 'confirme l'arrêt du pc'."

    if "confirme l'arrêt du pc" in t or "confirme l arret du pc" in t:
        subprocess.Popen("shutdown /s /t 10", shell=True)
        return f"Arrêt du PC dans 10 secondes, {nom_utilisateur()}. Au revoir !"

    if any(k in t for k in ["redémarre le pc", "redemarre le pc", "reboot"]):
        delai = _parse_duree_secondes(t) or 30
        subprocess.Popen(f'shutdown /r /t {delai}', shell=True)
        mins = max(1, delai // 60)
        return f"Redémarrage dans {mins} minute{'s' if mins > 1 else ''}, {nom_utilisateur()}."

    if any(k in t for k in ["annule l'arrêt", "annule l arret", "annule le redémarrage",
                             "annule le redemarrage", "annule la veille"]):
        subprocess.Popen("shutdown /a", shell=True)
        return f"Arrêt/redémarrage annulé, {nom_utilisateur()}."

    # ══ CORBEILLE ══════════════════════════════════════════════
    if any(k in t for k in ["vide la corbeille", "vider la corbeille", "corbeille vide",
                             "nettoie la corbeille"]):
        try:
            import winshell
            winshell.recycle_bin().empty(confirm=False, show_progress=False, sound=False)
            return f"La corbeille a été vidée, {nom_utilisateur()}."
        except ImportError:
            await executer_commande(
                "PowerShell -NoProfile -Command \"Clear-RecycleBin -Force -ErrorAction SilentlyContinue\"",
                shell=True)
            return f"La corbeille a été vidée, {nom_utilisateur()}."
        except Exception as e:
            return f"Impossible de vider la corbeille : {e}"

    # ══ CAPITALE / MONNAIE D'UN PAYS ══════════════════════════
    if any(k in t for k in ["capitale", "capital de"]):
        for pays, capitale in _CAPITALES.items():
            if pays in t:
                return f"La capitale de {pays.title()} est {capitale}, {nom_utilisateur()}."
        return f"Je ne connais pas ce pays dans ma base locale, {nom_utilisateur()}."

    if any(k in t for k in ["monnaie", "devise", "monnaie de", "quelle est la monnaie"]):
        for pays, monnaie in _MONNAIES.items():
            if pays in t:
                return f"La monnaie de {pays.title()} est le {monnaie}, {nom_utilisateur()}."
        return "Je ne connais pas la monnaie de ce pays dans ma base locale."

    # ══ CODE PHONÉTIQUE ════════════════════════════════════════
    if any(k in t for k in ["alphabet phonétique", "alphabet phonetique",
                             "code phonétique", "code phonetique",
                             "épelle", "epelle", "comment s'écrit", "comment s ecrit",
                             "épellation", "epellation"]):
        # Chercher une lettre ou un mot à épeler
        alpha_match = re.search(r"(?:épelle|epelle|comment s'écrit|comment s ecrit)\s+([a-z]+)", t)
        if alpha_match:
            mot = alpha_match.group(1).lower()
            epele = " - ".join(_PHONETIQUE.get(c, c.upper()) for c in mot)
            return f"'{mot.upper()}' s'épelle : {epele}"
        # "C comme ?"
        lettre_match = re.search(r"([a-z])\s+comme\s+\?", t)
        if lettre_match:
            c = lettre_match.group(1)
            return f"{c.upper()} comme {_PHONETIQUE.get(c, '?')}"
        return "Précisez la lettre ou le mot à épeler phonétiquement."

    # ══ RECHERCHE D'IMAGES ═══════════════════════════════════════════
    _images_prefixes = [
        "montre-moi des images de ", "montre moi des images de ",
        "montre-moi des photos de ", "montre moi des photos de ",
        "montre-moi une photo de ", "montre moi une photo de ",
        "montre-moi un dessin de ", "montre moi un dessin de ",
        "montre-moi un visuel de ", "montre moi un visuel de ",
        "affiche des images de ", "cherche des images de ",
        "cherche des photos de ", "affiche des photos de ",
        "affiche une image de ", "affiche une photo de ",
        "affiche-moi une image de ", "affiche-moi une photo de ",
        "affiche moi des images de ", "affiche moi des photos de ",
        "je veux voir des images de ", "je veux voir des photos de ",
        "montre des images de ", "montre des photos de ",
        "trouve des images de ", "trouve des photos de ",
        "trouve une photo de ", "trouve une image de ",
        "recherche des images de ", "recherche des photos de ",
        "affiche-moi des images de ", "affiche-moi des photos de ",
    ]
    for pref in _images_prefixes:
        if t.startswith(pref):
            query = t[len(pref):].strip().rstrip(".")
            if len(query) > 1:
                async def _send_images(q=query):
                    cfg = _charger_config()
                    engine = cfg.get("image_search_engine", "serpapi")
                    urls = recherche_images_web(q, nb_images=6, engine=engine)
                    if urls:
                        msg = json.dumps({"type": "show_images", "query": q, "images": urls})
                        await asyncio.gather(*[ws.send(msg) for ws in CONNECTED_CLIENTS], return_exceptions=True)
                if CONNECTED_CLIENTS:
                    lancer_tache_arriere_plan(_send_images())
                return f"Je cherche des images de {query} et je te les affiche."

    # ══ MISES À JOUR LOGICIELS (WINGET) ═════════════════════════════
    _winget_phrases = [
        "mets à jour mes logiciels", "lance les mises à jour", "ouvre les mises à jour",
        "vérifie les mises à jour", "mise à jour logiciels", "ouvre winget", "lance winget"
    ]
    for p in _winget_phrases:
        if p in t:
            if CONNECTED_CLIENTS:
                msg = json.dumps({"action": "winget_open"})
                lancer_tache_arriere_plan(asyncio.gather(*[ws.send(msg) for ws in CONNECTED_CLIENTS], return_exceptions=True))
            return f"J'ouvre le gestionnaire de mise à jour système et je lance la recherche des mises à jour disponibles, {nom_utilisateur()}."

    # ══ ANALYSE ANTIVIRUS ══════════════════════════════════════════
    _av_phrases = [
        "analyse mon pc", "analyse mon ordinateur", "scanne mon pc", "scanne mon ordinateur",
        "recherche des virus", "recherche si j'ai des virus", "lance l'antivirus",
        "lance un scan antivirus", "analyse antivirus", "vérifie les virus", "lance le scan antivirus"
    ]
    for p in _av_phrases:
        if p in t:
            if CONNECTED_CLIENTS:
                msg = json.dumps({"type": "av_open"})
                lancer_tache_arriere_plan(asyncio.gather(*[ws.send(msg) for ws in CONNECTED_CLIENTS], return_exceptions=True))
            return "J'ouvre la console de sécurité et je lance l'antivirus sur ton PC."

    # ══ RAPPELS / RENDEZ-VOUS ══════════════════════════════════════
    # Pattern 1: rappelle-moi [action] à [heure]
    r_match1 = re.search(r"(?:rappelle[- ]moi|rappel)\s+(?:de\s+|mon\s+|ma\s+|que\s+)?(.+?)\s+(?:à|a)\s*(\d{1,2})[hH:]?(\d{2})?", t)
    # Pattern 2: rappelle-moi à [heure] de [action]
    r_match2 = re.search(r"(?:rappelle[- ]moi|rappel)\s+(?:à|a)\s*(\d{1,2})[hH:]?(\d{2})?\s+(?:de\s+|mon\s+|ma\s+|que\s+)?(.+)", t)

    r_match = r_match1 or r_match2
    if r_match:
        if r_match == r_match1:
            text = r_match.group(1).strip()
            hour = int(r_match.group(2))
            minute = int(r_match.group(3)) if r_match.group(3) else 0
        else:
            hour = int(r_match.group(1))
            minute = int(r_match.group(2)) if r_match.group(2) else 0
            text = r_match.group(3).strip()

        if 0 <= hour <= 23 and 0 <= minute <= 59 and len(text) > 1:
            time_str = f"{hour:02d}:{minute:02d}"
            cfg = _charger_config()
            reminders = cfg.get("reminders", [])

            import uuid
            r_id = str(uuid.uuid4())[:8]

            new_r = {
                "id": r_id,
                "text": text,
                "time": time_str,
                "date": datetime.now().strftime("%Y-%m-%d"),
                "triggered": False
            }
            reminders.append(new_r)
            _sauvegarder_config({"reminders": reminders})

            if CONNECTED_CLIENTS:
                # asyncio.to_thread : voir la note sur get_settings (ws_handler).
                # Sans elle, confirmer un rappel vocal attendait le nvidia-smi
                # bloquant avant que "Rappel enregistre" ne soit meme prononce.
                msg = json.dumps({"type": "settings_data",
                                  "data": await asyncio.to_thread(_config_pour_hud)})
                lancer_tache_arriere_plan(asyncio.gather(*[ws.send(msg) for ws in CONNECTED_CLIENTS], return_exceptions=True))

            return f"C'est noté, je te rappelle « {text} » à {time_str}."

    # ══ OBSIDIAN NOTES ═════════════════════════════════════════════
    if any(k in t for k in ["mes notes obsidian", "mes notes", "affiche mes notes", "ouvre mes notes", "ouvre obsidian", "coffre obsidian"]):
        if CONNECTED_CLIENTS:
            notes_list = obsidian_helper.lister_notes()
            msg_open = json.dumps({"type": "obsidian_open"})
            msg_notes = json.dumps({"type": "obsidian_notes", "notes": notes_list})
            lancer_tache_arriere_plan(asyncio.gather(*[ws.send(msg_open) for ws in CONNECTED_CLIENTS], return_exceptions=True))
            lancer_tache_arriere_plan(asyncio.gather(*[ws.send(msg_notes) for ws in CONNECTED_CLIENTS], return_exceptions=True))
        return "J'ouvre ton coffre Obsidian."

    # ══ RESTAURANTS LOCAL ══════════════════════════════════════════
    is_restaurant_query = any(k in t for k in ["restaurant", "restaurants", "ou manger", "où manger"])
    is_others_query = any(k in t for k in ["d'autre", "d'autres", "d'un autre", "d'une autre", "affiche en d'autres", "affiche en d'autre", "trouve d'autres", "d'autres adresses", "affiche d'autres"])

    if is_restaurant_query or (is_others_query and LAST_SHOWN_RESTAURANTS):
        # On vérifie si la requête cible un lieu spécifique (ex: "restaurants de paris")
        specifie_lieu = False
        for prep in [" de ", " à ", " a ", " dans ", " sur "]:
            if prep in t:
                idx_prep = t.find(prep)
                suite = t[idx_prep + len(prep):].strip()
                if not any(w in suite for w in ["moi", "ici", "proximité", "proximite", "côté", "cote", "nous"]):
                    specifie_lieu = True
                    break

        if not specifie_lieu:
            is_others = any(w in t for w in ["autre", "autres", "d'autre", "d'autres", "d'un autre", "d'une autre", "change de restaurant", "d'autres adresses"])

            if VILLE_PAR_DEFAUT:
                location = VILLE_PAR_DEFAUT
                lat = LAT_PAR_DEFAUT if LAT_PAR_DEFAUT else None
                lng = LON_PAR_DEFAUT if LON_PAR_DEFAUT else None
            else:
                location = obtenir_ville_par_ip()
                lat = USER_LOCATION_GPS.get("lat") if USER_LOCATION_GPS else None
                lng = USER_LOCATION_GPS.get("lng") if USER_LOCATION_GPS else None

            if not is_others:
                LAST_SHOWN_RESTAURANTS = []
            exclure = list(LAST_SHOWN_RESTAURANTS)

            lancer_recherche_restaurants_background(location, lat, lng, exclure, is_others)
            return "Je cherche d'autres restos." if is_others else "Je cherche des restos autour de toi."

    return None


async def demander_ia_isolee(texte):
    """
    Appel modèle ponctuel pour une sous-tâche d'orchestration (mission A2).

    Ne touche PAS `historique` — contrairement à demander_ia() et
    demander_ia_vision(), tous deux partagés par toute la conversation.
    Plusieurs sous-tâches tournent en parallèle (asyncio.gather côté
    orchestrateur.py) : si elles écrivaient dans le même historique, elles
    se marcheraient dessus, et de toute façon un fan-out interne n'a pas à
    polluer la mémoire de la conversation principale avec des questions que
    l'utilisateur n'a pas posées telles quelles.
    """
    try:
        if not gemini_actif or client is None:
            raise RuntimeError("Gemini indisponible")
        if not _quota_mgr.is_available("gemini"):
            raise _QuotaExceededError(f"Gemini en cooldown ({_quota_mgr.remaining_cooldown('gemini')}s)")
        contents = [types.Content(role="user", parts=[types.Part(text=texte)])]
        chosen = CHOSEN_MODELS.get("Gemini", "gemini-3.1-flash-lite")
        try:
            response = await asyncio.wait_for(
                asyncio.to_thread(
                    client.models.generate_content,
                    model=chosen,
                    config=types.GenerateContentConfig(temperature=0.7, tools=None),
                    contents=contents,
                ),
                timeout=45.0,
            )
        except Exception as e:
            if _quota_mgr.is_quota_error(e):
                _quota_mgr.mark_quota_exceeded("gemini")
                raise _QuotaExceededError(f"Gemini quota : {e}")
            raise
        # Suivi cout : cable en revue de code (2026-09-18). Ne bloque jamais
        # la reponse - une panne du journal ne doit jamais casser l'appel
        # qu'il observe (voir cout_suivi.enregistrer).
        try:
            import cout_suivi
            _um = getattr(response, "usage_metadata", None)
            await asyncio.to_thread(cout_suivi.enregistrer, "gemini", chosen,
                tokens_entree=getattr(_um, "prompt_token_count", 0) or 0,
                tokens_sortie=getattr(_um, "candidates_token_count", 0) or 0,
                contexte="demander_ia_isolee")
        except Exception as _e_cout:
            print("[COUT] suivi ignore : %r" % (_e_cout,))
        return (response.text or "").strip()
    except (RuntimeError, _QuotaExceededError) as _e_gemini:
        # Repli local (Ollama) : gratuit, privé, pas de quota — jusqu'ici
        # local_agent_manager.py existait, testé, jamais importé nulle part
        # (même maladie que ha_resolution.py/memoire_partagee.py trouvée
        # plus tôt ce soir). Validé par la propre recherche d'OpenJarvis
        # (88,7 % des requêtes simples gérées en local) et par les vrais
        # 429 Gemini heurtés cette nuit même.
        print(f"[ISOLEE] Gemini indisponible ({_e_gemini}) — repli sur Ollama local")
        import local_agent_manager
        agent_local = local_agent_manager.JarvisLocalAgentManager()
        ok, statut = agent_local.check_system()
        if not ok:
            raise RuntimeError(f"Gemini ET Ollama local indisponibles ({statut})") from _e_gemini
        reponse = await asyncio.to_thread(
            agent_local.generate_response, [{"role": "user", "content": texte}])
        if not reponse:
            raise RuntimeError("Gemini indisponible, Ollama local n'a rien renvoyé") from _e_gemini
        return reponse


def _retenir_echange(texte, rep):
    """Ajoute l'echange a l'historique, seulement si la reponse contient du texte. Vrai si ajoute.

    Une reponse vide (content None renvoye par OmniRoute, 22/10/2026) devenait un Part sans donnees :
    Gemini refusait ensuite TOUT l'historique en 400 (« required oneof field 'data' ») jusqu'au
    redemarrage, et Bramio repondait avec des resultats de recherche web au lieu de reflechir.
    """
    rep = appels_outils.sans_appels(rep)   # la mémoire ne garde pas les faux appels d'outil : ils donnaient l'exemple au modèle
    rep = appels_outils.sans_appels(rep)   # la mémoire ne garde pas les faux appels d'outil : ils donnaient l'exemple au modèle
    if not (isinstance(rep, str) and rep.strip()) or appels_outils.json_message_seul(rep):
        return False
    # La note « [Note système : … ] » collée au message pour le modèle n'est pas ce que l'utilisateur a dit : elle était répétée
    # dans 185 des 191 échanges rejoués au modèle (30 à chaque question).
    texte = texte.split("\n\n[Note système :")[0]
    historique.append(types.Content(role="user", parts=[types.Part(text=texte)]))
    historique.append(types.Content(role="model", parts=[types.Part(text=rep)]))
    return True


async def demander_ia(texte):

    global is_thinking
    is_thinking = True
    await send_web_state("thinking")
    try:
        # ── PRIORITÉ 0 — RÉPONSES LOCALES (instantané, sans API) ────────────
        rep_loc = reponse_locale(texte.split("\n\n[Note système")[0])   # sans la note collée pour le modèle : « dis coucou à… » doit rester une consigne
        if rep_loc:
            return rep_loc

        # Définition des fonctions d'appel internes
        async def _call_gemini():
            if not gemini_actif:
                raise Exception("Clé Gemini non configurée — agent ignoré")
            if not _quota_mgr.is_available("gemini"):
                raise _QuotaExceededError(f"Gemini en cooldown ({_quota_mgr.remaining_cooldown('gemini')}s)")
            print(f"[CERVEAU] Tentative avec Gemini (Liste: {MODELS_LIST})...")
            temp_hist = historique + [types.Content(role="user", parts=[types.Part(text=texte)])]
            # Utilisation de la recherche web Google si demandée explicitement ou si temps réel requis
            t_low = texte.lower()
            mots_cles_recherche = ["cherche sur le web", "cherche sur internet", "recherche sur le web", "recherche sur internet",
                                   "cherche sur google", "recherche google", "regarde sur internet", "trouve sur le web",
                                   "fais une recherche", "fais des recherches", "recherche en ligne", "cherche en ligne"]
            use_search = any(kw in t_low for kw in mots_cles_recherche)

            # Détection de requêtes sportives (football, scores, etc.) ou temps réel
            mots_sport_direct = ["match", "score", "champions league", "ligue des champions", "copa america", "ligue 1", "ligue 2", "premier league", "liga", "série a", "bundesliga", "mercato", "but", "buts", "championnat"]
            has_sport_direct = any(kw in t_low for kw in mots_sport_direct)

            mots_temps_pays = ["hier", "aujourd'hui", "ce soir", "en ce moment", "direct", "live"]
            has_temps_pays = any(kw in t_low for kw in mots_temps_pays)

            is_sports_query = has_sport_direct and has_temps_pays
            is_realtime_query = any(kw in t_low for kw in ["actualité", "actus", "météo", "température", "se passe-t-il", "se passe t il"])

            # Analyse de l'historique de conversation (contexte de suivi)
            contexte_sport = False
            try:
                for content in historique[-6:]:
                    if hasattr(content, "role") and content.role == "user":
                        for part in getattr(content, "parts", []):
                            p_text = getattr(part, "text", "")
                            if p_text:
                                p_low = p_text.lower()
                                if any(kw in p_low for kw in ["match", "score", "coupe du monde", "foot", "sport", "but"]):
                                    contexte_sport = True
            except Exception as e:
                print(f"[CERVEAU] Erreur lors de l'analyse de l'historique : {e}")

            mots_suivi = ["qui", "quel", "quelle", "quand", "gardien", "joueur", "équipe", "equipe", "but", "buts", "match", "score", "gagné", "gagne", "perdu", "classement", "pays", "espagne", "france", "argentine", "hier", "demain", "encore", "lequel", "laquelle"]
            has_suivi = any(kw in t_low for kw in mots_suivi)

            if (contexte_sport and has_suivi) or is_sports_query or is_realtime_query:
                use_search = True
                print("[CERVEAU] Détection automatique de requête sportive ou temps réel (contexte inclus) : activation de Google Search.")

            tools_list = [types.Tool(google_search=types.GoogleSearch())] if use_search else None
            if use_search:
                print("[CERVEAU] Activation de l'outil Google Search pour cette demande.")
            else:
                print("[CERVEAU] Recherche désactivée (réponse de tête) pour réduire la latence.")

            prompt_actuel = construire_system_prompt(use_search)
            last_err = None
            chosen_gemini = CHOSEN_MODELS.get("Gemini", "gemini-3.1-flash-lite")
            for model_name in [chosen_gemini]:
                try:
                    # 12s suffit a une repartie vocale, pas a une reponse
                    # ecrite fouillee avec du code. Le canal texte n'attend
                    # aucune synthese vocale : on lui laisse le temps.
                    _delai_ia = 90.0 if CANAL_COURANT.get() == "texte" else 12.0
                    print(f"[CERVEAU] Essai modele : {model_name} (Timeout {_delai_ia:.0f}s, canal {CANAL_COURANT.get()})")
                    _config_gemini = types.GenerateContentConfig(
                        system_instruction=prompt_actuel,
                        temperature=0.7,
                        tools=tools_list,
                    )
                    _anticipation = PAROLE_ANTICIPEE.get()
                    if _anticipation is not None:
                        # En flux : la 1re phrase part à la voix pendant que la suite s'écrit.
                        rep, response = await parole_anticipee.texte_en_flux(
                            lambda: client.models.generate_content_stream(
                                model=model_name, config=_config_gemini, contents=temp_hist),
                            lambda c: c.text, _anticipation, delai=_delai_ia)
                    else:
                        response = await asyncio.wait_for(
                            asyncio.to_thread(
                                client.models.generate_content,
                                model=model_name,
                                config=_config_gemini,
                                contents=temp_hist
                            ),
                            timeout=_delai_ia
                        )
                        rep = response.text
                    if _retenir_echange(texte, rep):
                        _sauvegarder_echange_conv(texte, rep)
                    # Suivi cout : cable en revue de code (2026-09-18), meme
                    # garde que demander_ia_isolee (jamais bloquant).
                    try:
                        import cout_suivi
                        _um = getattr(response, "usage_metadata", None)
                        await asyncio.to_thread(cout_suivi.enregistrer, "gemini", model_name,
                            tokens_entree=getattr(_um, "prompt_token_count", 0) or 0,
                            tokens_sortie=getattr(_um, "candidates_token_count", 0) or 0,
                            contexte="demander_ia")
                    except Exception as _e_cout:
                        print("[COUT] suivi ignore : %r" % (_e_cout,))
                    return rep
                except Exception as e:
                    if _quota_mgr.is_quota_error(e):
                        _quota_mgr.mark_quota_exceeded("gemini")
                        raise _QuotaExceededError(f"Gemini quota sur {model_name}: {e}")
                    print(f"[CERVEAU] Echec {model_name} : {e}")
                    last_err = e
                    continue
            raise last_err or Exception("Tous les modeles Gemini ont echoue")

        async def _call_grok():
            if not _quota_mgr.is_available("grok"):
                raise _QuotaExceededError(f"Grok en cooldown ({_quota_mgr.remaining_cooldown('grok')}s)")
            print("[CERVEAU] Tentative avec Grok (xAI)...")
            rep_grok = await demander_grok(texte)
            if not rep_grok:
                raise Exception("Grok n'a rien renvoyé ou est mal configuré")
            return rep_grok

        async def _call_openai():
            if not _quota_mgr.is_available("openai"):
                raise _QuotaExceededError(f"ChatGPT en cooldown ({_quota_mgr.remaining_cooldown('openai')}s)")
            print("[CERVEAU] Tentative avec ChatGPT (OpenAI)...")
            rep_openai = await demander_openai(texte)
            if not rep_openai:
                raise Exception("ChatGPT n'a rien renvoyé ou est mal configuré")
            return rep_openai

        # Wrappers pour chaque moteur
        async def _try_claude():
            if anthropic_client and _quota_mgr.is_available("claude"):
                print("[CERVEAU] Tentative avec Claude (Anthropic)...")
                try:
                    rep_claude = await demander_claude(texte)
                    if rep_claude:
                        return rep_claude
                    print("[CERVEAU] Claude KO (réponse vide).")
                except _QuotaExceededError:
                    print(f"[CERVEAU] Claude quota épuisé — cooldown {_quota_mgr.remaining_cooldown('claude')}s.")
                except Exception as e:
                    print(f"[CERVEAU] Claude erreur ({e}).")
            return None

        async def _try_gemini():
            if gemini_actif:
                try:
                    return await _call_gemini()
                except _QuotaExceededError as e:
                    print(f"[CERVEAU] Gemini quota ({e}).")
                except Exception as e:
                    print(f"[CERVEAU] Gemini erreur ({e}).")
            return None

        async def _try_groq():
            if groq_client and _quota_mgr.is_available("groq"):
                print("[CERVEAU] Tentative avec Groq (Llama 3.3)...")
                try:
                    rep_groq = await demander_groq(texte)
                    if rep_groq:
                        return rep_groq
                except _QuotaExceededError:
                    print(f"[CERVEAU] Groq quota épuisé — cooldown {_quota_mgr.remaining_cooldown('groq')}s.")
                except Exception as e2:
                    print(f"[CERVEAU] Groq erreur ({e2}).")
            return None

        async def _try_grok():
            if grok_client and _quota_mgr.is_available("grok"):
                try:
                    return await _call_grok()
                except _QuotaExceededError as e:
                    print(f"[CERVEAU] Grok quota ({e}).")
                except Exception as e:
                    print(f"[CERVEAU] Grok erreur ({e}).")
            return None

        async def _try_mistral():
            if mistral_client and _quota_mgr.is_available("mistral"):
                print("[CERVEAU] Tentative avec Mistral (Large)...")
                try:
                    rep_mist = await demander_mistral(texte)
                    if rep_mist:
                        return rep_mist
                except _QuotaExceededError:
                    print(f"[CERVEAU] Mistral quota épuisé — cooldown {_quota_mgr.remaining_cooldown('mistral')}s.")
                except Exception as e2:
                    print(f"[CERVEAU] Mistral erreur ({e2}).")
            return None


        async def _try_openai():
            if openai_client and _quota_mgr.is_available("openai"):
                print("[CERVEAU] Tentative avec ChatGPT (OpenAI)...")
                try:
                    rep_op = await demander_openai(texte)
                    if rep_op:
                        return rep_op
                except _QuotaExceededError:
                    print(f"[CERVEAU] ChatGPT quota épuisé — cooldown {_quota_mgr.remaining_cooldown('openai')}s.")
                except Exception as e2:
                    print(f"[CERVEAU] ChatGPT erreur ({e2}).")
            return None

        async def _try_omniroute():
            if omniroute_client and _quota_mgr.is_available("omniroute"):
                print("[CERVEAU] Tentative avec Omniroute (routeur local)...")
                try:
                    rep_omni = await demander_omniroute(texte)
                    if rep_omni:
                        return rep_omni
                except _QuotaExceededError:
                    print(f"[CERVEAU] Omniroute quota épuisé — cooldown {_quota_mgr.remaining_cooldown('omniroute')}s.")
                except Exception as e2:
                    print(f"[CERVEAU] Omniroute erreur ({e2}).")
            return None

        # Détermination de l'ordre d'appel des cerveaux IA
        cfg = _charger_config()
        preferred_brain = cfg.get("preferred_brain", "auto")

        order = []
        if preferred_brain == "gemini":
            order = ["gemini", "claude", "groq", "grok", "openai", "mistral"]
        elif preferred_brain == "groq":
            order = ["groq", "gemini", "claude", "grok", "openai", "mistral"]
        elif preferred_brain == "grok":
            order = ["grok", "openai", "gemini", "claude", "groq", "mistral"]
        elif preferred_brain == "openai":
            order = ["openai", "gemini", "claude", "groq", "grok", "mistral"]
        elif preferred_brain == "claude":
            order = ["claude", "gemini", "groq", "grok", "openai", "mistral"]
        elif preferred_brain == "mistral":
            order = ["mistral", "gemini", "claude", "groq", "grok", "openai"]
        elif preferred_brain == "omniroute":
            order = ["omniroute", "gemini", "claude", "groq", "grok", "openai", "mistral"]
        else: # auto
            cerveau = detecter_cerveau(texte)
            if cerveau == "GROK":
                order = ["grok", "openai", "gemini", "claude", "groq", "mistral"]
            else:
                order = ["gemini", "claude", "groq", "grok", "openai", "mistral"]

        # Essayer les cerveaux dans l'ordre défini
        for brain in order:
            if brain == "gemini":
                res = await _try_gemini()
                if res: return res
            elif brain == "claude":
                res = await _try_claude()
                if res: return res
            elif brain == "groq":
                res = await _try_groq()
                if res: return res
            elif brain == "grok":
                res = await _try_grok()
                if res: return res
            elif brain == "openai":
                res = await _try_openai()
                if res: return res
            elif brain == "mistral":
                res = await _try_mistral()
                if res: return res
            elif brain == "omniroute":
                res = await _try_omniroute()
                if res: return res

        # ── FALLBACKS (Gemini KO ou quota) ───────────────────────────────────
        # --- FALLBACK MÉTÉO/TEMP (HA + OpenMeteo, avant SerpAPI) ---
        t_low = texte.lower()
        _mots_meteo = ["quel temps", "météo", "meteo", "il fait quel temps",
                       "temps qu'il fait", "quel temps il fait", "prévisions",
                       "previsions", "va-t-il pleuvoir", "pleut-il",
                       "fait-il beau", "il va pleuvoir", "température dehors",
                       "temperature dehors", "température extérieure",
                       "temperature exterieure", "combien fait-il dehors",
                       "il fait combien dehors"]
        _mots_temp_int = ["température", "temperature", "il fait chaud",
                          "il fait froid", "combien de degrés",
                          "combien fait-il", "il fait combien"]
        _mots_maison   = ["chez moi", "à la maison", "dans la maison",
                          "intérieur", "interieur", "dans le salon",
                          "dans la chambre", "dans le bureau"]
        _pieces_fallback = {k: k for k in PIECES_CAPTEURS.keys()}
        if "exterieur" in _pieces_fallback:
            _pieces_fallback["extérieur"] = "exterieur"
        if "exterieur" in _pieces_fallback and "dehors" not in _pieces_fallback:
            _pieces_fallback["dehors"] = "exterieur"

        if any(m in t_low for m in _mots_meteo):
            print("[CERVEAU] Requête météo détectée → Home Assistant")
            meteo_data = await asyncio.to_thread(get_meteo_structuree, None)
            if meteo_data:
                await send_web_meteo(meteo_data)
            reponse_ha = await asyncio.to_thread(get_meteo_ha)
            if reponse_ha:
                return reponse_ha
            return await asyncio.to_thread(get_meteo_actuelle, None)

        if any(m in t_low for m in _mots_temp_int):
            for mot_piece, piece_key in _pieces_fallback.items():
                if mot_piece in t_low:
                    entity_id = PIECES_CAPTEURS.get(piece_key)
                    if entity_id:
                        print(f"[CERVEAU] Temp intérieure détectée → HA {entity_id}")
                        temp = ha_get_etat(entity_id)
                        hum_id = PIECES_HUMIDITE.get(piece_key)
                        hum = ha_get_etat(hum_id) if hum_id else None
                        await send_web_temp_piece({
                            "piece": mot_piece,
                            "temperature": str(temp),
                            "humidite": str(hum) if hum else None,
                        })
                        return f"La température dans le {mot_piece} est de {temp} degrés."
            if any(m in t_low for m in _mots_maison):
                entity_id = PIECES_CAPTEURS.get("salon")
                if entity_id:
                    print(f"[CERVEAU] Temp intérieure 'chez moi' → HA {entity_id}")
                    temp = ha_get_etat(entity_id)
                    hum_id = PIECES_HUMIDITE.get("salon")
                    hum = ha_get_etat(hum_id) if hum_id else None
                    await send_web_temp_piece({
                        "piece": "salon",
                        "temperature": str(temp),
                        "humidite": str(hum) if hum else None,
                    })
                    return f"Il fait {temp} degrés à la maison."

        # --- FALLBACK GROQ (LLAMA 3.3) ---
        if groq_client and _quota_mgr.is_available("groq"):
            print("[CERVEAU] Bascule sur Groq (Llama 3.3).")
            try:
                rep_groq = await demander_groq(texte)
                if rep_groq:
                    return rep_groq
            except _QuotaExceededError:
                print(f"[CERVEAU] Groq quota épuisé — cooldown {_quota_mgr.remaining_cooldown('groq')}s.")
            except Exception as e2:
                print(f"[CERVEAU] Groq erreur ({e2}).")
        elif groq_client:
            print(f"[CERVEAU] Groq en cooldown ({_quota_mgr.remaining_cooldown('groq')}s). Ignoré.")

        # --- FALLBACK GROK (xAI) ---
        if grok_client and _quota_mgr.is_available("grok"):
            print("[CERVEAU] Bascule sur Grok (xAI).")
            try:
                return await _call_grok()
            except _QuotaExceededError:
                print(f"[CERVEAU] Grok quota épuisé — cooldown {_quota_mgr.remaining_cooldown('grok')}s.")
            except Exception as e2:
                print(f"[ERREUR IA (Grok repli)] {e2}")
        elif grok_client:
            print(f"[CERVEAU] Grok en cooldown ({_quota_mgr.remaining_cooldown('grok')}s). Ignoré.")

        # --- FALLBACK CHATGPT (OpenAI) ---
        if openai_client and _quota_mgr.is_available("openai"):
            print("[CERVEAU] Bascule sur ChatGPT (OpenAI).")
            try:
                return await _call_openai()
            except _QuotaExceededError:
                print(f"[CERVEAU] ChatGPT quota épuisé — cooldown {_quota_mgr.remaining_cooldown('openai')}s.")
            except Exception as e2:
                print(f"[ERREUR IA (ChatGPT repli)] {e2}")
        elif openai_client:
            print(f"[CERVEAU] ChatGPT en cooldown ({_quota_mgr.remaining_cooldown('openai')}s). Ignoré.")

        # --- FALLBACK MISTRAL (Mistral Large) ---
        if mistral_client and _quota_mgr.is_available("mistral"):
            print("[CERVEAU] Bascule sur Mistral (Large).")
            try:
                rep_mist = await demander_mistral(texte)
                if rep_mist:
                    return rep_mist
            except _QuotaExceededError:
                print(f"[CERVEAU] Mistral quota épuisé — cooldown {_quota_mgr.remaining_cooldown('mistral')}s.")
            except Exception as e2:
                print(f"[ERREUR IA (Mistral repli)] {e2}")
        elif mistral_client:
            print(f"[CERVEAU] Mistral en cooldown ({_quota_mgr.remaining_cooldown('mistral')}s). Ignoré.")

        # --- FALLBACK OLLAMA (100% offline) ---
        print("[CERVEAU] Gemini et Grok KO. Tentative Ollama (local)...")
        rep_ollama = await demander_ollama(texte)
        if rep_ollama:
            return rep_ollama

        # --- FALLBACK SERPAPI (Web) ---
        # On ne le met qu'à la fin pour éviter qu'il ne "vole" les questions de mémoire.
        # La note système collée au message n'est pas une question, et « non Bramio » n'est pas une recherche : un essai du 14/11 a lu à
        # voix haute « Voici ce que j'ai trouvé sur le web pour non Bramio [Note système : … ».
        _requete = texte.split("\n\n[Note système")[0].strip()
        _est_question = "?" in _requete or re.search(r"\b(?:qui|que|quoi|quel|quelle|quels|quelles|combien|comment|pourquoi|où|quand|cherche|recherche)\b", _requete.lower())
        _a_jarvis = re.search(r"\b(?:tu|toi|te|je|moi)\b|\b[tj]['’]", _requete.lower())
        if _est_question and not _a_jarvis and len(_requete.split()) > 2:
            res_serp = recherche_web_serpapi(_requete)
            if res_serp and "VOTRE_CLE" not in res_serp and "rien trouvé" not in res_serp and "erreur" not in res_serp.lower():
                return "Voici ce que j'ai trouvé sur le web : " + res_serp

        # À la voix (PC ou téléphone), un long message sur les clés API et le fichier .env n'a aucun sens : une phrase honnête.
        if CANAL_COURANT.get() == "voix":
            return f"Mes modèles de réflexion sont en panne, {nom_utilisateur()}. Je ne peux pas te répondre pour l'instant."

        # ── Détection : aucune API configurée ou toutes en erreur ──────────
        _aucune_api = (not gemini_actif and not groq_client and not grok_client and not anthropic_client)
        if _aucune_api:
            return (
                f"Je suis bien en ligne {nom_utilisateur()}, mais mes moteurs d'intelligence artificielle ne sont pas encore configurés. "
                "Pour libérer tout mon potentiel, vous devez renseigner vos clés API dans le fichier .env. "
                "Le fichier .env.example indique où obtenir chaque clé. "
                "En attendant, je reste disponible pour toutes vos commandes locales : domotique, heure, calculs, et bien plus encore !"
            )
        return (
            f"Désolé {nom_utilisateur()}, tous mes serveurs de réflexion sont actuellement surchargés ou en maintenance, "
            "et mes modèles locaux ne répondent pas non plus. "
            "Je reste disponible pour vos commandes domotiques et locales. "
            "Si ce problème persiste, vérifiez vos clés API dans le fichier .env."
        )
    finally:
        is_thinking = False
        if not is_speaking:  # parole anticipée déjà en cours : parler() remettra « idle » à la fin
            await send_web_state("idle")

async def demander_ia_vision(texte, img_b64):
    """Analyse une image (capture d'écran) avec Gemini Vision."""
    global is_thinking, historique, USER_NAME
    if not gemini_actif or client is None:
        return "La vision nécessite une clé Gemini valide. Configurez-la dans le fichier .env."
    is_thinking = True
    await send_web_state("thinking")
    try:
        print("[VISION] Analyse de l'image avec Gemini...")

        # Conversion base64 en bytes pour l'API
        img_bytes = base64.b64decode(img_b64)
        image_part = types.Part.from_bytes(
            data=img_bytes,
            mime_type="image/jpeg"
        )

        prompt_actuel = construire_system_prompt()

        # Check if the query is about fashion/outfits/clothes
        is_fashion_query = any(kw in texte.lower() for kw in [
            "tenue", "vêtement", "vetement", "habillé", "habille",
            "style", "look", "mode", "sappé", "sappe", "sapé", "sape",
            "lookbook", "élégant", "elegant", "porter", "porte quoi",
            "costume", "robe"
        ])

        if is_fashion_query:
            prompt_actuel += (
                f"\n\nIMPORTANT : Tu es l'expert en mode et styliste personnel de {USER_NAME}. "
                "Analyse en détail sa tenue, l'harmonie des couleurs, les coupes et les éventuels accessoires visibles "
                "sur l'image caméra. Dis-lui clairement et avec élégance s'il est bien habillé. "
                "Fournis-lui des conseils de style constructifs et raffinés pour parfaire son look (accessoires, chaussures, association de couleurs, etc.). "
                "Ton ton doit être très élégant, chic et digne d'un grand couturier. "
                "N'utilise aucun caractère markdown comme des étoiles ou des dièses, car ta réponse sera lue à voix haute."
            )
        else:
            prompt_actuel += f"\n\nIMPORTANT : Tu viens de recevoir une capture d'écran de {USER_NAME}. Analyse-la attentivement et réponds à sa question en te basant sur ce que tu vois."

        # On envoie l'image et le texte avec retry en cas de 503
        contents = [
            types.Content(role="user", parts=[image_part, types.Part(text=texte)])
        ]

        rep = None
        last_err = None
        chosen_gemini = CHOSEN_MODELS.get("Gemini", "gemini-3.1-flash-lite")
        for model_name in [chosen_gemini]:
            print(f"[VISION] Essai modele : {model_name}")
            for attempt in range(2): # 2 tentatives par modele
                try:
                    print(f"[VISION] Appel modele : {model_name} (Timeout 15s)")
                    # Recherche désactivée par défaut pour la vision afin d'éviter les délais
                    response = await asyncio.wait_for(
                        asyncio.to_thread(
                            client.models.generate_content,
                            model=model_name,
                            config=types.GenerateContentConfig(
                                system_instruction=prompt_actuel,
                                temperature=0.7,
                                tools=None,
                            ),
                            contents=contents
                        ),
                        timeout=15.0
                    )
                    rep = response.text
                    # Suivi cout : cable en revue de code (2026-09-18), meme
                    # garde que demander_ia_isolee (jamais bloquant).
                    try:
                        import cout_suivi
                        _um = getattr(response, "usage_metadata", None)
                        await asyncio.to_thread(cout_suivi.enregistrer, "gemini", model_name,
                            tokens_entree=getattr(_um, "prompt_token_count", 0) or 0,
                            tokens_sortie=getattr(_um, "candidates_token_count", 0) or 0,
                            contexte="demander_ia_vision")
                    except Exception as _e_cout:
                        print("[COUT] suivi ignore : %r" % (_e_cout,))
                    break
                except Exception as e:
                    if ("503" in str(e) or "overloaded" in str(e).lower()) and attempt < 1:
                        print(f"[VISION] Surcharge {model_name} (503). Retente...")
                        await asyncio.sleep(1)
                        continue
                    print(f"[VISION] Erreur {model_name} : {e}")
                    last_err = e
                    break
            if rep: break

        if not rep:
            err_str = str(last_err).lower() if last_err else ""
            if "429" in err_str or "quota" in err_str or "resource_exhausted" in err_str:
                print("[VISION] Quota Gemini epuise — vision impossible sans Gemini.")
                return (f"Désolé {nom_utilisateur()}, mon quota Gemini est épuisé pour aujourd'hui. "
                        "La vision par caméra et écran fonctionne uniquement avec Gemini — "
                        "je ne peux donc pas analyser d'images en ce moment. "
                        "Réessayez demain quand le quota sera réinitialisé.")
            print("[VISION] Tous les modeles Gemini ont echoue. Bascule sur Grok (Texte uniquement)...")
            if grok_client:
                return await demander_grok(texte + " (Note: Je n'ai pas pu voir ton écran car mes serveurs de vision sont indisponibles, je réponds donc uniquement à ton texte).")
            raise last_err or Exception("Aucun modele n'a pu analyser l'image")

        # On ajoute la trace dans l'historique (sans l'image pour éviter de saturer la mémoire)
        _retenir_echange(f"[Analyse d'écran] {texte}", rep)

        return rep
    except Exception as e:
        print(f"[VISION] Erreur Gemini Vision : {e}")
        # On évite les accolades dans le message d'erreur pour ne pas perturber l'extracteur JSON
        err_msg = str(e).replace("{", "[").replace("}", "]")
        return f"J'ai pas réussi à analyser ton écran ({err_msg})."
    finally:
        is_thinking = False
        await send_web_state("idle")
builtins.demander_ia_vision = demander_ia_vision

def detecter_cerveau(texte):
    # Heuristique pour basculer sur Grok uniquement pour X/Twitter
    mots_cles_grok = ["sur x", "twitter", "grok", "elon", "x.com"]
    cmd = texte.lower()
    if any(m in cmd for m in mots_cles_grok):
        return "GROK"
    return "GEMINI"

async def demander_openai(texte):
    if not openai_client:
        return None

    try:
        system_prompt = construire_system_prompt()
        from datetime import datetime as _dt_openai
        _now_str = _dt_openai.now().strftime("%A %d %B %Y à %H:%M")
        system_prompt += f"\n\n🕒 CONTEXTE TEMPOREL : Nous sommes le {_now_str}. Tiens-en compte pour toutes tes réponses (actualités, matchs, événements du jour, etc.). Attention : tu n'as pas accès à internet, ne pas inventer des informations que tu ne connais pas avec certitude."
        messages = [{"role": "system", "content": system_prompt}]

        for h in historique[-30:]:
            role = "user" if h.role == "user" else "assistant"
            msg_text = h.parts[0].text
            messages.append({"role": role, "content": msg_text})

        messages.append({"role": "user", "content": texte})

        chosen_openai = CHOSEN_MODELS.get("ChatGPT", "gpt-5.6-sol")
        _openai_models = [chosen_openai]
        completion = None
        last_openai_err = None
        for _om in _openai_models:
            try:
                kwargs = {
                    "model": _om,
                    "messages": messages
                }
                is_reasoning = _om.startswith("o") or any(x in _om.lower() for x in ["luna", "sol", "terra"])
                if not is_reasoning:
                    kwargs["max_tokens"] = 2048
                    kwargs["temperature"] = 0.7

                try:
                    completion = openai_client.chat.completions.create(**kwargs)
                except Exception as api_e:
                    if "max_tokens" in str(api_e) and "max_completion_tokens" in str(api_e):
                        kwargs.pop("max_tokens", None)
                        kwargs.pop("temperature", None)
                        if not is_reasoning:
                            kwargs["max_completion_tokens"] = 2048
                        completion = openai_client.chat.completions.create(**kwargs)
                    else:
                        raise api_e

                if completion and completion.choices:
                    break
            except Exception as e_mod:
                print(f"[OPENAI] Erreur avec le modèle {_om} : {e_mod}")
                last_openai_err = e_mod
                if "429" in str(e_mod) or "quota" in str(e_mod).lower() or "rate limit" in str(e_mod).lower():
                    _quota_mgr.mark_failed("openai")
                    raise _QuotaExceededError(str(e_mod))

        if completion and completion.choices:
            rep = completion.choices[0].message.content
            if _retenir_echange(texte, rep):
                _sauvegarder_echange_conv(texte, rep)
            return rep
        else:
            if last_openai_err:
                raise last_openai_err
            return None

    except _QuotaExceededError as qe:
        raise qe
    except Exception as e:
        print(f"[ERREUR CHATGPT] {e}")
        return None

async def demander_omniroute(texte):
    """Interroge Omniroute (routeur local compatible OpenAI, port 20128).

    Même contrat que les autres cerveaux : renvoie le texte, lève
    _QuotaExceededError en cas de 429/quota, renvoie None si indisponible.
    """
    if not omniroute_client:
        return None

    try:
        system_prompt = construire_system_prompt()
        from datetime import datetime as _dt_omni
        _now_str = _dt_omni.now().strftime("%A %d %B %Y à %H:%M")
        system_prompt += (
            f"\n\n🕒 CONTEXTE TEMPOREL : Nous sommes le {_now_str}. "
            "Tiens-en compte pour toutes tes réponses."
        )
        messages = [{"role": "system", "content": system_prompt}]
        for h in historique[-30:]:
            role = "user" if h.role == "user" else "assistant"
            messages.append({"role": role, "content": h.parts[0].text})
        messages.append({"role": "user", "content": texte})

        # Le modèle du .env peut pointer vers un backend éteint (502). Dans ce
        # cas on bascule sur le routage automatique d'Omniroute, qui choisit un
        # modèle disponible — sinon une panne backend tuerait tout le cerveau.
        global _ROUTE_OMNI_EN_PANNE_JUSQUA
        _modeles = [OMNIROUTE_MODEL]
        if OMNIROUTE_MODEL != OMNIROUTE_FALLBACK:
            _modeles.append(OMNIROUTE_FALLBACK)
            # Route dédiée en panne il y a moins de 10 min : on va droit au secours
            # (06/11 : la route « jarvis-auto-fallback » ratait à chaque question, 0,3 à 3 s perdues).
            if _maintenant() < _ROUTE_OMNI_EN_PANNE_JUSQUA:
                _modeles = [OMNIROUTE_FALLBACK]

        completion = None
        _last_err = None
        _all_quota = True  # ne marquer Omniroute épuisé que si TOUS échouent en quota
        for _m in _modeles:
            try:
                _anticipation = PAROLE_ANTICIPEE.get()
                if _anticipation is not None:
                    # En flux : la 1re phrase part à la voix pendant que la suite s'écrit.
                    from types import SimpleNamespace
                    _rep_flux, _ = await parole_anticipee.texte_en_flux(
                        lambda: omniroute_client.chat.completions.create(
                            model=_m, messages=messages, max_tokens=2048, temperature=0.7, stream=True),
                        lambda c: c.choices[0].delta.content if c.choices else None,
                        _anticipation, delai=12.0)  # muet 12 s : on passe à la suite, comme Gemini
                    completion = SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=_rep_flux))])
                else:
                    # Dans un fil : l'appel est synchrone, il figeait toute la boucle (HUD, WebSocket) pendant l'attente.
                    completion = await asyncio.to_thread(
                        omniroute_client.chat.completions.create,
                        model=_m,
                        messages=messages,
                        max_tokens=2048,
                        temperature=0.7,
                    )
                if completion and completion.choices:
                    _rep_essai = completion.choices[0].message.content
                    if appels_outils.json_message_seul(_rep_essai):
                        # Modèle d'extraction JSON : sa réponse n'est ni dite ni gardée, on passe au modèle suivant.
                        print(f"[OMNIROUTE] Modèle {_m} : réponse JSON hors protocole ignorée ({_rep_essai[:80]!r}).")
                        _all_quota = False
                        _last_err = RuntimeError("réponse JSON hors protocole")
                        completion = None
                        continue
                    break
            except Exception as api_e:
                _err = str(api_e)
                _is_quota = "429" in _err or "quota" in _err.lower() or "rate limit" in _err.lower()
                if not _is_quota:
                    _all_quota = False
                    if _m == OMNIROUTE_MODEL and len(_modeles) > 1:
                        _ROUTE_OMNI_EN_PANNE_JUSQUA = _maintenant() + 600
                # Un 429 ne concerne que CE modèle (crédits épuisés sur cette
                # route) — on tente quand même le suivant avant d'abandonner.
                print(f"[OMNIROUTE] Modèle {_m} indisponible ({_err[:120]}).")
                _last_err = api_e
        if not completion:
            if _all_quota and _last_err:
                _quota_mgr.mark_quota_exceeded("omniroute")
                raise _QuotaExceededError(str(_last_err))
            if _last_err:
                _quota_mgr.mark_failed("omniroute")  # 502, modèle absent : inutile de repayer ~4 s à chaque question
                raise _last_err
            return None

        if completion and completion.choices:
            rep = completion.choices[0].message.content
            if _retenir_echange(texte, rep):
                _sauvegarder_echange_conv(texte, rep)
            return rep
        return None

    except _QuotaExceededError:
        raise
    except Exception as e:
        print(f"[ERREUR OMNIROUTE] {e}")
        return None


async def demander_grok(texte):
    if not grok_client:
        return None

    try:
        # SYNC : On utilise le même prompt système que Gemini (incluant la mémoire)
        system_prompt = construire_system_prompt()
        # Injection de la date et heure actuelles pour que Grok soit contextualisé
        from datetime import datetime as _dt_grok
        _now_str = _dt_grok.now().strftime("%A %d %B %Y à %H:%M")
        system_prompt += f"\n\n⚠️ CONTEXTE TEMPOREL : Nous sommes le {_now_str}. Tiens-en compte pour toutes tes réponses (actualités, matchs, événements du jour, etc.). Attention : tu n'as pas accès à internet, ne pas inventer des informations que tu ne connais pas avec certitude."
        messages = [{"role": "system", "content": system_prompt}]

        for h in historique[-30:]: # Limiter aux 30 derniers messages
            role = "user" if h.role == "user" else "assistant"
            msg_text = h.parts[0].text
            messages.append({"role": role, "content": msg_text})

        messages.append({"role": "user", "content": texte})

        # Modèles xAI disponibles
        chosen_grok = CHOSEN_MODELS.get("Grok", "grok-4.5")
        _grok_models = [chosen_grok]
        completion = None
        last_grok_err = None
        for _gm in _grok_models:
            try:
                completion = grok_client.chat.completions.create(
                    model=_gm,
                    messages=messages,
                    temperature=0.7,
                )
                print(f"[GROK] Modèle utilisé : {_gm}")
                break
            except Exception as _gm_err:
                print(f"[GROK] Modèle {_gm} indisponible : {_gm_err}")
                last_grok_err = _gm_err
                continue
        if completion is None:
            raise last_grok_err or Exception("Aucun modèle Grok disponible")

        rep = completion.choices[0].message.content

        # On synchronise l'historique Gemini
        if _retenir_echange(texte, rep):
            _sauvegarder_echange_conv(texte, rep)

        return rep
    except Exception as e:
        if _quota_mgr.is_quota_error(e):
            _quota_mgr.mark_quota_exceeded("grok")
            raise _QuotaExceededError(f"Grok quota: {e}")
        print(f"[ERREUR GROK] {e}")
        return None

async def handle_image_result_global(result_img, prompt_fr):
    import json
    if result_img and "error" not in result_img:
        source_model = result_img.get("source", "Inconnu")
        await parler(f"Voici l'image générée avec {source_model}. J'ai enregistré l'image dans mon dossier Bramio directement.")
        if CONNECTED_CLIENTS:
            try:
                msg_img = json.dumps({
                    "type": "show_generated_image",
                    "url": result_img["url"],
                    "prompt": prompt_fr,
                    "source": source_model
                })
                await asyncio.gather(*[ws.send(msg_img) for ws in CONNECTED_CLIENTS], return_exceptions=True)
            except Exception: pass
    else:
        err = result_img.get("error", "Erreur inconnue.") if result_img else "Échec de la génération."
        # L'interface affiche « génération en cours » depuis generation_loading : sans ce message,
        # elle restait affichée après un échec (la vidéo le faisait déjà).
        if CONNECTED_CLIENTS:
            await asyncio.gather(*[ws.send(json.dumps({"type": "hide_generation_loading"}))
                                   for ws in CONNECTED_CLIENTS], return_exceptions=True)
        await parler(f"Désolé {nom_utilisateur()}, je n'ai pas pu générer l'image. {err}")

async def generer_image_xai(prompt: str, force_model: str = None) -> dict:
    """
    Génère une image IA - modèles xAI : grok-imagine-image / grok-imagine-quality
    Fallback : Gemini Imagen 4
    """
    import base64
    import time as _time

    if not grok_client and not (client and gemini_actif):
        return {"error": "Aucun client configuré pour la génération d'image."}

    _prompt_en = prompt
    try:
        if client and gemini_actif:
            enrich_resp = await asyncio.to_thread(
                client.models.generate_content,
                model="gemini-2.5-flash",
                contents=f"Translate this prompt into a highly detailed English prompt for an image generation AI. Return ONLY the translated English prompt, nothing else: {prompt}",
            )
            _prompt_en = enrich_resp.text.strip()
            print(f"[IMAGE_GEN] Prompt enrichi : {_prompt_en[:100]}...")
    except Exception as _e:
        print(f"[IMAGE_GEN] Enrichissement ignoré : {_e}")

    cfg = _charger_config()
    pref = cfg.get("preferred_brain", "auto")
    use_grok_first = (pref == "grok")
    if force_model == "grok":
        use_grok_first = True
    elif force_model in ["gemini", "gemini_flash_lite"]:
        use_grok_first = False

    async def _try_xai():
        if grok_client:
            for _xai_model in ["grok-imagine-image", "grok-imagine-quality"]:
                try:
                    print(f"[IMAGE_GEN] Tentative avec {_xai_model}...")
                    response = await asyncio.to_thread(
                        grok_client.images.generate,
                        model=_xai_model,
                        prompt=_prompt_en,
                        n=1,
                        response_format="b64_json",
                    )
                    img_data = response.data[0]
                    if hasattr(img_data, 'b64_json') and img_data.b64_json:
                        ts = int(_time.time() * 1000)
                        img_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), f"jarvis_xai_{ts}.png")
                        with open(img_path, "wb") as _f:
                            _f.write(base64.b64decode(img_data.b64_json))
                        data_url = f"data:image/png;base64,{img_data.b64_json}"
                        print(f"[IMAGE_GEN] ✅ Image générée via {_xai_model} ({len(img_data.b64_json)//1024} Ko).")
                        return {"url": data_url, "path": img_path, "prompt_fr": prompt, "prompt_en": _prompt_en, "source": f"xAI ({_xai_model})"}
                    elif hasattr(img_data, 'url') and img_data.url:
                        return {"url": img_data.url, "prompt_fr": prompt, "prompt_en": _prompt_en, "source": f"xAI ({_xai_model})"}
                except Exception as _xai_err:
                    print(f"[IMAGE_GEN] {_xai_model} échoué : {_xai_err}")
        return None

    async def _try_openai():
        if openai_client:
            model_to_use = "gpt-image-2"
            try:
                print(f"[IMAGE_GEN] Tentative avec OpenAI (ChatGPT - {model_to_use})...")
                response = await asyncio.to_thread(
                    openai_client.images.generate,
                    model=model_to_use,
                    prompt=_prompt_en,
                    n=1,
                    size="1024x1024"
                )
                img_data = response.data[0]
                import time as _time
                # import os retire : deja importe en tete de fichier. Le re-importer ICI
                # faisait de 'os' un nom LOCAL a TOUTE la fonction, donc UnboundLocalError
                # sur chaque usage situe plus haut. Voir _test_imports_locaux.py.
                import base64
                ts = int(_time.time() * 1000)
                img_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), f"jarvis_openai_{ts}.png")

                if hasattr(img_data, "b64_json") and img_data.b64_json:
                    with open(img_path, "wb") as _f:
                        _f.write(base64.b64decode(img_data.b64_json))
                    data_url = f"data:image/png;base64,{img_data.b64_json}"
                    print(f"[IMAGE_GEN] o. Image générée via {model_to_use}.")
                    return {"url": data_url, "path": img_path, "prompt_fr": prompt, "prompt_en": _prompt_en, "source": "ChatGPT (gpt-image-2)"}
                elif hasattr(img_data, "url") and img_data.url:
                    import requests
                    headers = {'User-Agent': 'Mozilla/5.0'}
                    img_resp = await asyncio.to_thread(requests.get, img_data.url, headers=headers, timeout=30)
                    img_resp.raise_for_status()
                    with open(img_path, "wb") as _f:
                        _f.write(img_resp.content)
                    b64_str = base64.b64encode(img_resp.content).decode('utf-8')
                    data_url = f"data:image/png;base64,{b64_str}"
                    print(f"[IMAGE_GEN] o. Image générée via {model_to_use}.")
                    return {"url": data_url, "path": img_path, "prompt_fr": prompt, "prompt_en": _prompt_en, "source": "ChatGPT (gpt-image-2)"}
            except Exception as _err:
                print(f"[IMAGE_GEN] Erreur OpenAI : {_err}")
        return None

    async def _try_gemini():
        model_to_use = "imagen-4.0-generate-001" if force_model == "gemini" else "gemini-3.1-flash-lite-image"
        nom_affichage = "Imagen 4 (Google)" if force_model == "gemini" else "Gemini 3.1 Flash Lite Image"
        try:
            print(f"[IMAGEN] Génération via {nom_affichage}...")
            img_bytes = None

            if model_to_use == "gemini-3.1-flash-lite-image":
                # gemini-3.1-flash-lite-image utilise generate_content avec response_modalities
                resp = await asyncio.to_thread(
                    client.models.generate_content,
                    model=model_to_use,
                    contents=_prompt_en,
                    config=types.GenerateContentConfig(
                        response_modalities=[types.Modality.TEXT, types.Modality.IMAGE],
                    ),
                )
                if resp.candidates and resp.candidates[0].content and resp.candidates[0].content.parts:
                    for part in resp.candidates[0].content.parts:
                        if part.inline_data:
                            img_bytes = part.inline_data.data
                            break
            else:
                # Imagen 4 utilise generate_images
                imagen_response = await asyncio.to_thread(
                    client.models.generate_images,
                    model=model_to_use,
                    prompt=_prompt_en,
                    config={"number_of_images": 1},
                )
                if imagen_response.generated_images:
                    img_bytes = imagen_response.generated_images[0].image.image_bytes

            if img_bytes:
                import base64
                import time as _time
                # import os retire : voir plus haut (nom local = UnboundLocalError)
                b64_str = base64.b64encode(img_bytes).decode("utf-8")
                ts = int(_time.time() * 1000)
                img_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), f"jarvis_imagen_{ts}.png")
                with open(img_path, "wb") as _f:
                    _f.write(img_bytes)
                data_url = f"data:image/png;base64,{b64_str}"
                print(f"[IMAGEN] o. Image générée via {nom_affichage} ({len(b64_str)//1024} Ko).")
                return {"url": data_url, "path": img_path, "prompt_fr": prompt, "prompt_en": _prompt_en, "source": nom_affichage}
        except Exception as _img_err:
            print(f"[IMAGEN] Erreur Gemini : {_img_err}")
        return None


    if force_model == "openai":
        res = await _try_openai()
        if res: return res
        res = await _try_xai()
        if res: return res
        res = await _try_gemini()
        if res: return res
    elif force_model == "grok" or use_grok_first:
        res = await _try_xai()
        if res: return res
        res = await _try_gemini()
        if res: return res
        res = await _try_openai()
        if res: return res
    else:
        res = await _try_gemini()
        if res: return res
        res = await _try_openai()
        if res: return res
        res = await _try_xai()
        if res: return res

    return {"error": "Aucun moteur de génération d'image disponible."}


async def generer_video_xai(prompt: str) -> dict:
    """
    Génère une vidéo via xAI grok-imagine-video ou grok-imagine-video-1
    Retourne {'url', 'path', 'prompt_fr', 'prompt_en', 'source'} ou {'error'}
    """
    import base64
    import time as _time

    if not grok_client:
        return {"error": "Client xAI non disponible."}

    # Enrichir le prompt en anglais
    _prompt_en = prompt
    try:
        enrich_resp = grok_client.chat.completions.create(
            model="grok-4.3",
            messages=[{"role": "user", "content": (
                "Translate and enhance this video generation prompt to English. "
                "Make it very cinematic, detailed, with motion description. Return ONLY the English prompt.\n\n"
                f"French prompt: {prompt}"
            )}],
            temperature=0.7,
            max_tokens=200,
        )
        _prompt_en = enrich_resp.choices[0].message.content.strip()
        print(f"[VIDEO_GEN] Prompt enrichi : {_prompt_en[:100]}...")
    except Exception as _e:
        print(f"[VIDEO_GEN] Enrichissement ignoré : {_e}")

    # Essai grok-imagine-video puis grok-imagine-video-1
    for _vid_model in ["grok-imagine-video", "grok-imagine-video-1"]:
        try:
            print(f"[VIDEO_GEN] Tentative avec {_vid_model}...")
            response = await asyncio.to_thread(
                grok_client.videos.generate,
                model=_vid_model,
                prompt=_prompt_en,
            )
            vid_data = response.data[0] if hasattr(response, 'data') else response

            # Récupération URL ou bytes
            if hasattr(vid_data, 'url') and vid_data.url:
                print(f"[VIDEO_GEN] ✅ Vidéo générée via {_vid_model}.")
                return {"url": vid_data.url, "prompt_fr": prompt, "prompt_en": _prompt_en, "source": f"xAI ({_vid_model})", "type": "video"}
            elif hasattr(vid_data, 'b64_json') and vid_data.b64_json:
                ts = int(_time.time() * 1000)
                vid_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), f"jarvis_video_{ts}.mp4")
                with open(vid_path, "wb") as _f:
                    _f.write(base64.b64decode(vid_data.b64_json))
                data_url = f"data:video/mp4;base64,{vid_data.b64_json}"
                print(f"[VIDEO_GEN] ✅ Vidéo générée via {_vid_model}.")
                return {"url": data_url, "path": vid_path, "prompt_fr": prompt, "prompt_en": _prompt_en, "source": f"xAI ({_vid_model})", "type": "video"}
        except Exception as _vid_err:
            print(f"[VIDEO_GEN] {_vid_model} échoué : {_vid_err}")

    return {"error": "Génération vidéo échouée. Vérifiez votre accès aux modèles grok-imagine-video."}


async def demander_ollama(texte):
    """Appelle un modèle local via Ollama (100% offline)."""
    global historique
    try:
        # SYNC : On utilise le même prompt système que Gemini (incluant la mémoire)
        system_prompt = construire_system_prompt()
        messages = [{"role": "system", "content": system_prompt}]

        for h in historique[-30:]:
            role = "user" if h.role == "user" else "assistant"
            messages.append({"role": role, "content": h.parts[0].text})
        messages.append({"role": "user", "content": texte})

        last_err = None
        chosen_ollama = CHOSEN_MODELS.get("Ollama", "llama3")
        for model_name in [chosen_ollama]:
            try:
                print(f"[OLLAMA] Essai modele local : {model_name}")
                resp = await asyncio.wait_for(
                    asyncio.to_thread(
                        requests.post,
                        f"{OLLAMA_URL}/api/chat",
                        # think=False : les qwen installes reflechissent 30-50 s
                        # avant de repondre (mesure le 28/09), le timeout est a 30 s.
                        json={"model": model_name, "messages": messages, "stream": False, "think": False},
                        timeout=30
                    ),
                    timeout=35.0
                )
                if resp.status_code == 200:
                    data = resp.json()
                    rep = data.get("message", {}).get("content", "")
                    if rep:
                        if _retenir_echange(texte, rep):
                            _sauvegarder_echange_conv(texte, rep)
                        print(f"[OLLAMA] Reponse recue de {model_name}")
                        return rep
                else:
                    print(f"[OLLAMA] Erreur HTTP {resp.status_code} pour {model_name}")
                    last_err = Exception(f"HTTP {resp.status_code}")
            except Exception as e:
                print(f"[OLLAMA] Echec {model_name} : {e}")
                last_err = e
                continue

        print(f"[OLLAMA] Tous les modeles locaux ont echoue")
        return None
    except Exception as e:
        print(f"[ERREUR OLLAMA] {e}")
        return None

async def demander_groq(texte):
    """Appelle Groq (Llama 3.3) en fallback gratuit."""
    if not groq_client:
        return None

    try:
        # SYNC : On utilise le même prompt système que Gemini (incluant la mémoire)
        system_prompt = construire_system_prompt()
        messages = [{"role": "system", "content": system_prompt}]

        for h in historique[-30:]:
            role = "user" if h.role == "user" else "assistant"
            messages.append({"role": role, "content": h.parts[0].text})

        messages.append({"role": "user", "content": texte})

        _modeles_groq = list(dict.fromkeys([CHOSEN_MODELS.get("Groq", "openai/gpt-oss-120b"), "openai/gpt-oss-20b"]))
        for _m in _modeles_groq:
            try:
                completion = await asyncio.to_thread(
                    groq_client.chat.completions.create, model=_m, messages=messages, temperature=0.7)
                break
            except Exception as e_groq:
                if _m == _modeles_groq[-1] or not _quota_mgr.is_quota_error(e_groq):
                    raise

        rep = completion.choices[0].message.content

        if _retenir_echange(texte, rep):
            _sauvegarder_echange_conv(texte, rep)

        return rep
    except Exception as e:
        if _quota_mgr.is_quota_error(e):
            _quota_mgr.mark_quota_exceeded("groq")
            raise _QuotaExceededError(f"Groq quota: {e}")
        print(f"[ERREUR GROQ] {e}")
        return None

async def demander_mistral(texte):
    """Appelle Mistral AI en alternative/fallback."""
    if not mistral_client:
        return None
    try:
        # SYNC : On utilise le même prompt système que Gemini (incluant la mémoire)
        system_prompt = construire_system_prompt()
        messages = [{"role": "system", "content": system_prompt}]
        for h in historique[-30:]:
            role = "user" if h.role == "user" else "assistant"
            messages.append({"role": role, "content": h.parts[0].text})
        messages.append({"role": "user", "content": texte})

        completion = await asyncio.to_thread(
            mistral_client.chat.completions.create,
            model=CHOSEN_MODELS.get("Mistral", "mistral-large-latest"),
            messages=messages,
            temperature=0.7,
        )
        rep = completion.choices[0].message.content
        if _retenir_echange(texte, rep):
            _sauvegarder_echange_conv(texte, rep)
        return rep
    except Exception as e:
        if _quota_mgr.is_quota_error(e):
            _quota_mgr.mark_quota_exceeded("mistral")
            raise _QuotaExceededError(f"Mistral quota: {e}")
        print(f"[ERREUR MISTRAL] {e}")
        return None

async def demander_claude(texte):
    """Appelle Claude (Anthropic) — agent IA principal (priorité 0)."""
    if not anthropic_client:
        return None
    try:
        # Conversion historique Gemini → format Anthropic
        messages = []
        for h in historique[-30:]:
            role = "user" if h.role == "user" else "assistant"
            messages.append({"role": role, "content": h.parts[0].text})
        messages.append({"role": "user", "content": texte})

        response = await asyncio.wait_for(
            asyncio.to_thread(
                anthropic_client.messages.create,
                model=CHOSEN_MODELS.get("Claude", "claude-3-5-sonnet-latest"),
                max_tokens=2048,
                system=construire_system_prompt(),
                messages=messages,
            ),
            timeout=15.0
        )
        rep = response.content[0].text

        # Sync historique global
        if _retenir_echange(texte, rep):
            _sauvegarder_echange_conv(texte, rep)

        return rep
    except Exception as e:
        if _quota_mgr.is_quota_error(e):
            _quota_mgr.mark_quota_exceeded("claude")
            raise _QuotaExceededError(f"Claude quota: {e}")
        print(f"[ERREUR CLAUDE] {e}")
        return None

async def action_whatsapp_appel(contact):
    try:
        await parler(f"J'appelle {contact} sur WhatsApp, {nom_utilisateur()}.")
        # Lancement de l'app via le protocole
        os.system("start whatsapp://")
        time.sleep(6) # On laisse le temps a l'app de s'ouvrir et se focuser

        # Recherche du contact (Ctrl+F)
        pyautogui.hotkey('ctrl', 'f')
        time.sleep(1)
        pyautogui.typewrite(contact)
        time.sleep(2)
        pyautogui.press('enter')
        time.sleep(3) # On attend que la conversation s'affiche bien

        # Utilisation du raccourci clavier officiel pour l'appel audio (plus fiable que la vision)
        print(f"[WHATSAPP] Envoi du raccourci d'appel (Ctrl+Shift+C)...")
        pyautogui.hotkey('ctrl', 'shift', 'c')

        # On ajoute quand meme un petit clic de vision en secours si le raccourci ne suffit pas
        time.sleep(2)
        print(f"[WHATSAPP] Verification par vision au cas ou...")
        await jarvis_vision_cliquer("clique sur le bouton 'Appel vocal' ou l icone de telephone qui vient de s afficher en haut a droite")

        return True
    except Exception as e:
        print(f"[WHATSAPP ERROR] {e}")
        await parler(f"Desole {nom_utilisateur()}, je n'ai pas pu lancer l'appel WhatsApp. {e}")
        return False

async def resoudre_commandes_locales(texte):
    """Détecte et exécute les commandes locales (Spotify, dossiers, apps) sans IA."""
    global attente_nom_dossier, attente_nom_app, attente_age, attente_confirmation_age, _age_temp, USER_AGE
    t = texte.lower().strip()

    # « Je ferai mes maths ce soir » devient un rappel « tu avais dit… » ; « oublie ça » l'enlève (promesses.py)
    import promesses as _prom_cmd
    _note = _prom_cmd.repondre(texte, datetime.now(), _charger_config, _sauvegarder_config)
    if _note:
        return _note

    # ── SYSTEME DE PLUGINS DE COMPETENCES AUTONOMES ────────────────────────────
    # 1. Création / Apprentissage de compétence
    if "crée la compétence" in t or "cree la competence" in t or "apprends la compétence" in t or "apprends la competence" in t:
        # Format attendu : "Crée la compétence [nom] pour [description]" ou "Apprends la compétence [nom] : [description]"
        match = re.search(r'(?:crée|cree|apprends)\s+la\s+compétence\s+(.+?)\s+(?:pour|qui|de|:)\s+(.+)', t)
        if match:
            nom = match.group(1).strip()
            desc = match.group(2).strip()
            res = await asyncio.to_thread(jarvis_creer_competence, nom, desc)
            return res
        else:
            return f"Désolé {nom_utilisateur()}, le format pour créer une compétence est : 'Crée la compétence [nom] pour [description]'."

    # 2. Suppression de compétence
    if "supprime la compétence" in t or "supprime la competence" in t or "désinstalle la compétence" in t or "desinstalle la competence" in t:
        match = re.search(r'(?:supprime|désinstalle|desinstalle)\s+la\s+compétence\s+(.+)', t)
        if match:
            nom = match.group(1).strip()
            res = jarvis_supprimer_competence(nom)
            return res

    # 3. Exécution explicite de compétence
    if "exécute la compétence" in t or "execute la competence" in t or "lance la compétence" in t or "lance la competence" in t:
        match = re.search(r'(?:exécute|execute|lance)\s+la\s+compétence\s+(.+?)(?:\s+avec\s+(.+))?$', t)
        if match:
            nom = match.group(1).strip()
            param = match.group(2).strip() if match.group(2) else None
            res = await asyncio.to_thread(executer_competence_vocale, nom, param)
            return res

    # 4. Gestionnaire de compétences : inventaire et interrupteur.
    #    « Crée / supprime / exécute » restent au-dessus ; plugins_manager
    #    ne reconnaît volontairement que lister/activer/désactiver, pour
    #    qu'un même ordre n'ait jamais deux chemins.
    import plugins_manager as _pm
    _action_pm, _nom_pm = _pm.analyser_demande(texte)
    if _action_pm:
        import catalogue as _cat_pm
        if not _cat_pm.action_autorisee("get_plugins"):
            return _cat_pm.refus("get_plugins")
        if _action_pm == "lister":
            return _pm.resume()
        _ok_pm, _raison_pm = _pm.basculer(_nom_pm, _action_pm == "activer")
        if not _ok_pm:
            return f"Désolé {nom_utilisateur()}, {_raison_pm}."
        return f"La compétence « {_nom_pm} » est {_raison_pm}, {nom_utilisateur()}."

    # --- CAPTURE D'ÉCRAN + ANALYSE VISION IA ---
    _capture_keywords = [
        "capture d'écran", "capture d ecran", "fais une capture", "prend une capture",
        "prends une capture", "fais un screenshot", "prend un screenshot", "prends un screenshot",
        "capture écran", "capture ecran", "screenshot"
    ]
    if any(kw in t for kw in _capture_keywords):
        try:
            import pyautogui as _pag
            import io as _io

            # ── Étape 1 : Petite pause rapide sans minimiser la fenêtre ──────────
            await asyncio.sleep(0.1)

            # ── Étape 2 : capture brute de tout l'écran en l'état ────────────────
            _img = _pag.screenshot()

            # Sauvegarder sur le bureau
            _user_profile = os.environ.get("USERPROFILE", os.path.expanduser("~"))
            _desktop_path = os.path.join(_user_profile, "Desktop", "jarvis_screenshot.png")
            _img.save(_desktop_path)

            # Encoder en JPEG base64 pour Gemini Vision
            _buf = _io.BytesIO()
            _img.convert("RGB").save(_buf, format="JPEG", quality=85)
            _img_b64 = base64.b64encode(_buf.getvalue()).decode("utf-8")
            print(f"[VISION] Capture realisee ({_img.width}x{_img.height}) -> analyse en cours...")

            # Analyse avec Gemini Vision
            _prompt_vision = (
                f"Tu viens de capturer l'ecran de {USER_NAME}. "
                "Decris precisement ce que tu vois : les applications ouvertes, le contenu visible, "
                "les fenetres, les textes importants. Sois detaille et utile."
            )
            _analyse = await demander_ia_vision(_prompt_vision, _img_b64)
            return _analyse
        except Exception as _e:
            print(f"[VISION] Erreur capture+analyse : {_e}")
            return f"J'ai pris la capture d'ecran {nom_utilisateur()}, mais je n'ai pas pu l'analyser : {_e}"



    # --- ANIMATION ORBE POUR L'ÉCRITURE D'UN MOT ---
    # Liste étendue de triggers pour capturer toutes les liaisons et variations (écris, écrit, s'écris, s'écrit...)
    triggers_orbe = [
        "comment s'écrit", "comment on écrit", "comment écrit-on", "comment ecrit-on",
        "comment s'ecrit", "comment on ecrit", "comment ecrit-on",
        "écris le mot", "ecris le mot", "écrit le mot", "ecrit le mot",
        "s'écris le mot", "s'écrit le mot", "s'ecris le mot", "s'ecrit le mot",
        "écris-moi le mot", "ecris-moi le mot", "écrit-moi le mot", "ecrit-moi le mot",
        "s'écris-moi le mot", "s'écrit-moi le mot",
        "montre-moi comment on écrit", "montre moi comment on écrit",
        "montre-moi comment s'écrit", "montre moi comment s'écrit",
        "montre-moi comment s'ecrit", "montre moi comment s'ecrit"
    ]
    if any(phrase in t for phrase in triggers_orbe):
        mots_nettoyer = [
            "montre-moi comment on écrit le mot", "montre-moi comment on écrit",
            "montre moi comment on écrit le mot", "montre moi comment on écrit",
            "montre-moi comment s'écrit le mot", "montre-moi comment s'écrit",
            "montre moi comment s'écrit le mot", "montre moi comment s'écrit",
            "montre-moi comment s'ecrit le mot", "montre-moi comment s'ecrit",
            "montre moi comment s'ecrit le mot", "montre moi comment s'ecrit",
            "comment s'écrit le mot", "comment s'écrit",
            "comment s'ecrit le mot", "comment s'ecrit",
            "comment on écrit le mot", "comment on écrit",
            "comment on ecrit le mot", "comment on ecrit",
            "comment écrit-on le mot", "comment écrit-on",
            "comment ecrit-on le mot", "comment ecrit-on",
            "s'écris-moi le mot", "s'écrit-moi le mot", "s'ecris-moi le mot", "s'ecrit-moi le mot",
            "s'écris le mot", "s'écrit le mot", "s'ecris le mot", "s'ecrit le mot",
            "écris-moi le mot", "ecris-moi le mot", "écrit-moi le mot", "ecrit-moi le mot",
            "écris le mot", "ecris le mot", "écrit le mot", "ecrit le mot",
            "écris moi le mot", "ecris moi le mot", "écrit moi le mot", "ecrit moi le mot",
            "s'écris-moi", "s'écrit-moi", "s'ecris-moi", "s'ecrit-moi",
            "s'écris", "s'écrit", "s'ecris", "s'ecrit",
            "écris-moi", "ecris-moi", "écrit-moi", "ecrit-moi",
            "écris", "ecris", "écrit", "ecrit",
            "écriture du mot", "ecriture du mot",
            "orthographe du mot", "orthographe de"
        ]

        mot_cible = ""
        for phrase in mots_nettoyer:
            if t.startswith(phrase):
                mot_cible = t[len(phrase):].strip()
                break

        if not mot_cible:
            for phrase in ["comment s'écrit", "comment s'ecrit", "comment on écrit", "comment on ecrit", "comment écrit-on", "comment ecrit-on"]:
                if phrase in t:
                    parts = t.split(phrase)
                    if len(parts) > 1:
                        mot_cible = parts[1].strip()
                        if mot_cible.startswith("le mot "):
                            mot_cible = mot_cible[7:].strip()
                        elif mot_cible.startswith("le "):
                            mot_cible = mot_cible[3:].strip()
                        elif mot_cible.startswith("la "):
                            mot_cible = mot_cible[3:].strip()
                        elif mot_cible.startswith("l'"):
                            mot_cible = mot_cible[2:].strip()
                        break

        # Nettoyage de sécurité renforcé de mot_cible
        mot_cible = mot_cible.replace("?", "").replace("!", "").replace(".", "").strip()

        # 1. Retirer les guillemets et caractères de citation
        for char in ['"', "'", "«", "»", "“", "”", "‘", "’", "*"]:
            mot_cible = mot_cible.replace(char, "")

        # 2. Retirer les liaisons STT accidentelles (s', l', d'...)
        mot_cible_lower = mot_cible.lower().strip()
        prefixes = ["s'", "l'", "d'", "s’", "l’", "d’"]
        for pref in prefixes:
            if mot_cible_lower.startswith(pref):
                mot_cible = mot_cible[len(pref):].strip()
                break

        mot_cible_lower = mot_cible.lower().strip()
        for pref in ["s ", "l ", "d "]:
            if mot_cible_lower.startswith(pref):
                mot_cible = mot_cible[len(pref):].strip()
                break

        if mot_cible:
            word = mot_cible.upper()
            send_web_broadcast_sync({
                "action": "show_word",
                "word": word,
                "duration": 7000
            })
            lettres = " - ".join(list(word))
            return f"Le mot {mot_cible.capitalize()} s'écrit : {lettres}. Regardez ma sphère, {nom_utilisateur()}."

    # --- GESTION DU CONTEXTE MULTI-TOURS ---
    if attente_confirmation_age:
        attente_confirmation_age = False
        if any(m in t for m in ["oui", "yes", "ouais", "affirmatif", "enregistre", "sauvegarde", "mémorise", "ok"]):
            _sauvegarder_config({"user_age": _age_temp})
            USER_AGE = _age_temp
            _age_temp = ""
            return f"OK, {USER_AGE} ans, je retiens."
        else:
            _age_temp = ""
            return f"Pas de problème {nom_utilisateur()}, je n'enregistre rien."

    if attente_age:
        attente_age = False
        match = re.search(r'\b(\d{1,3})\b', t)
        if match:
            _age_temp = match.group(1)
            attente_confirmation_age = True
            return f"{_age_temp} ans, noté. Tu veux que je m'en souvienne pour la prochaine fois ?"
        return "J'ai pas compris ton âge. Dis-moi juste un nombre, genre « 12 ans »."

    if attente_nom_dossier:
        t = f"ouvre le dossier {t}"
        attente_nom_dossier = False
    elif attente_nom_app:
        t = f"ouvre l'application {t}"
        attente_nom_app = False
    else:
        # --- NAVIGATEUR SÉCURISÉ ---
        mots_fermer_nav = ["navigateur", "internet", "la page", "le web", "la fenêtre", "la fenetre", "chrome", "edge", "firefox", "opera", "brave", "youtube", "la musique", "le navigateur"]
        if any(k in t for k in ["ferme", "quitte", "arrête", "arrete", "fermer", "quitter", "arrêter", "arreter"]) and any(w in t for w in mots_fermer_nav):
            # Seulement le navigateur nomme : « ferme chrome » fermait aussi Edge,
            # Firefox et le navigateur interne de Bramio. Aucun nomme (« ferme le
            # navigateur », « arrete la musique ») -> tous, comme avant.
            _nav_nommes = [p for n, p in (("chrome", "chrome.exe"), ("edge", "msedge.exe"),
                                          ("firefox", "firefox.exe"), ("opera", "opera.exe"),
                                          ("brave", "brave.exe")) if n in t]
            # 1. Fermer le navigateur sécurisé (pywebview)
            if not _nav_nommes:
                try:
                    import secure_browser
                    secure_browser.close_browser_window()
                except Exception:
                    pass

            # 2. Chrome, Edge... : tous les onglets partiraient avec, donc on demande avant.
            if os.name != "nt":
                return "Je ne sais fermer un navigateur que sous Windows."
            from tools import pc_controle
            global ATTENTE_CONFIRMATION_ACTION
            _a_fermer = [e for e in await asyncio.to_thread(pc_controle.navigateurs_ouverts) if not _nav_nommes or e in _nav_nommes]
            if not _a_fermer:
                return f"{' et '.join(pc_controle.NAVIGATEURS[e] for e in _nav_nommes)} n'est pas ouvert." if _nav_nommes else "C'est arrêté."
            _question = pc_controle.question_fermer(_a_fermer)
            ATTENTE_CONFIRMATION_ACTION = {"libelle": _question, "ts": _maintenant(),
                                           "executer": lambda: pc_controle.fermer_navigateurs(_a_fermer)}
            return _question

            query = None
            for kw in ["ouvre le navigateur sur", "ouvre le navigateur pour", "lance le navigateur sur", "cherche sur le navigateur", "ouvre le navigateur", "lance le navigateur", "ouvre navigateur", "lance navigateur"]:
                if kw in t:
                    query = t.split(kw)[-1].strip()
                    if query:
                        break
            try:
                import secure_browser
                threading.Thread(target=secure_browser.trigger_browser, args=(query, _WEBVIEW_WINDOW), daemon=True).start()
                if query:
                    return f"J'ouvre le navigateur sécurisé sur {query}, {nom_utilisateur()}."
                else:
                    return f"J'ouvre le navigateur sécurisé, {nom_utilisateur()}."
            except Exception as e:
                print(f"[BROWSER] Erreur d'ouverture vocale : {e}")
                return f"Désolé {nom_utilisateur()}, je n'ai pas réussi à ouvrir le navigateur."

        # --- COMMANDES LOCALES MÉTÉO ---
        _mots_declencheurs_meteo = [
            "affiche la météo", "affiche la meteo", "mets la météo", "mets la meteo",
            "met la météo", "met la meteo", "donne la météo", "donne la meteo",
            "quelle est la météo", "quelle est la meteo", "quel temps fait-il",
            "quel temps il fait", "il fait quel temps", "météo de", "meteo de",
            "météo à", "meteo à", "météo pour", "meteo pour", "quel temps fera", "quel temps il fera"
        ]
        jour, tm = jour_demande(t)
        if any(m in tm for m in _mots_declencheurs_meteo) or tm == "météo" or tm == "meteo":
            ville = None
            for prep in [" de ", " à ", " a ", " pour "]:
                if prep in tm:
                    idx = tm.find(prep)
                    potentiel_ville = tm[idx + len(prep):].strip()
                    potentiel_ville = potentiel_ville.replace("?", "").replace("!", "").strip()
                    if potentiel_ville:
                        ville = potentiel_ville.title()
                    break

            await parler("Je regarde la météo.")
            nom_ville = ville or VILLE_PAR_DEFAUT
            meteo_data = await asyncio.to_thread(get_meteo_structuree, nom_ville)
            if meteo_data:
                await send_web_meteo(meteo_data)
            result = await asyncio.to_thread(get_meteo_actuelle, nom_ville, jour)
            return result

        # Interception des commandes incompletes
        if t in ["ouvre le dossier", "ouvre mon dossier", "ouvre un dossier"]:
            attente_nom_dossier = True
            return "Quel dossier tu veux ouvrir ?"
        elif t in ["ouvre l'application", "lance l'application", "ouvre le logiciel", "lance le logiciel", "ouvre", "lance"]:
            attente_nom_app = True
            return "Quelle appli tu veux lancer ?"

    # --- IDENTITE / CREATEUR (Priorite 0) ---
    _createur_questions = [
        "qui est ton créateur", "qui est ton createur",
        "qui t'a créé", "qui t'a cree", "qui t'a crée",
        "qui ta créé", "qui ta cree", "qui ta crée",
        "qui t'a fabriqué", "qui t'a fabrique",
        "qui t'a inventé", "qui t'a invente",
        "qui t'a construit", "qui ta construit",
        "qui t'a développé", "qui t'a developpe",
        "qui t'a programmé", "qui t'a programme",
        "qui t'a codé", "qui t'a code",
        "qui t'a conçu", "qui t'a concu",
        "qui ta développé", "qui ta developpe",
        "qui ta programmé", "qui ta programme",
        "qui ta codé", "qui ta code",
        "qui ta conçu", "qui ta concu",
        "c'est qui ton créateur", "c'est qui ton createur",
        "t'as été créé par qui", "t'as ete cree par qui",
        "t'es fait par qui", "tu es fait par qui",
        "tu viens d'où", "tu viens d'ou", "tu viens de ou",
        "d'où tu viens", "d'ou tu viens",
        "qui est derrière toi", "qui est derriere toi",
        "qui est ton père", "qui est ton pere",
        # (une phrase corrompue se trouvait ici : un remplacement global
        #  maladroit avait corrompu la phrase. Elle ne pouvait correspondre a
        #  rien. Retiree plutot que devinee.)
        "qui est ton développeur", "qui est ton developpeur",
        "qui est ton dev",
        "ton créateur c'est qui", "ton createur c'est qui",
    ]
    if any(q in t for q in _createur_questions):
        import random as _rnd
        # Ces reponses attribuaient Bramio a un tiers. Le projet n'en
        # depend plus. Elles ne peuvent pas nommer l'utilisateur non plus —
        # ce serait faux pour quiconque installe le programme sans l'avoir
        # ecrit. Elles disent donc ce qui reste vrai partout.
        _reponses_createur = [
            "Je suis un projet ouvert. Mon code est public, et n'importe qui "
            "peut le lire ou le modifier.",
            "Personne en particulier : je suis un assemblage de code libre, "
            "que celui qui m'a installe peut modifier a sa guise.",
            "Mon code est ouvert et disponible publiquement. Ce que je sais "
            "faire depend de ce qu'on a bien voulu m'ajouter.",
            "Je n'ai pas d'auteur unique. Je suis un logiciel ouvert, "
            "assemble a partir de briques que chacun peut reprendre.",
        ]
        return _rnd.choice(_reponses_createur)

    # --- AIDE / CAPACITES (Priorite 0) ---
    _aide_questions = [
        "que peux-tu faire", "que peux tu faire", "que sais-tu faire", "que sais tu faire",
        "quelles sont tes capacités", "quelles sont tes capacites",
        "montre moi tes capacités", "montre-moi tes capacités",
        "montre moi ce que tu sais faire", "aide moi", "aide-moi",
        "montre moi tes commandes", "liste tes commandes", "qu'est-ce que tu peux faire",
        # Variantes de transcription ou d'orthographe (ex: tu peut)
        "que peut tu faire", "que peut-tu faire", "que sait tu faire", "que sait-tu faire",
        "qu'est-ce que tu sais faire", "qu'est ce que tu sais faire",
        "qu'est-ce que tu peux faire", "qu'est ce que tu peux faire",
        "qu'est-ce que tu peut faire", "qu'est ce que tu peut faire",
        "montre-moi ce que tu sais faire", "montre moi ce que tu sais faire",
        "montre-moi ce que tu peux faire", "montre moi ce que tu peux faire",
        "montre-moi ce que tu peut faire", "montre moi ce que tu peut faire",
        "montre-moi tes capacites", "montre moi tes capacites",
        "montre-moi tes commandes", "montre moi tes commandes",
        "liste tes commandes", "affiche tes commandes",
        "tu sais faire quoi", "tu peux faire quoi", "tu peut faire quoi",
        "qu'est-ce que tu fais", "qu'est ce que tu fais", "que fais-tu", "que fais tu",
        # Variantes "dis-moi / dit moi" pour compatibilité Nemotron ASR
        "dis-moi ce que tu sais faire", "dis moi ce que tu sais faire", "dit moi ce que tu sais faire", "dit moi ce que tu sai faire",
        "dis-moi ce que tu peux faire", "dis moi ce que tu peux faire", "dit moi ce que tu peux faire", "dit moi ce que tu peut faire",
        "dis-moi tes capacités", "dis moi tes capacités", "dis-moi tes capacites", "dis moi tes capacites", "dit moi tes capacites", "dit moi tes capacités",
        "dis-moi tes commandes", "dis moi tes commandes", "dit moi tes commandes"
    ]
    # Seulement une demande COURTE et sur les haut-parleurs du PC : au téléphone ou en salle vocale (DISCORD_SINK posé) comme dans une
    # longue phrase, c'est une vraie question, le cerveau répond (le texte tout fait renvoie « aux suggestions à l'écran » : essai du 14/11)
    if len(t.split()) <= 7 and DISCORD_SINK.get() is None and any(q in t for q in _aide_questions):
        # Envoi IMMEDIAT de l'action help au frontend
        if CONNECTED_CLIENTS:
            async def _dispatch_help():
                msg = json.dumps({"action": "help"})
                await asyncio.gather(*[ws.send(msg) for ws in CONNECTED_CLIENTS], return_exceptions=True)
            lancer_tache_arriere_plan(_dispatch_help())

        import random as _rnd
        _reponses_aide = [
            f"J'affiche mes systèmes de bord, {nom_utilisateur()}. Je peux gérer votre musique, lancer des recherches, naviguer sur le globe 3D, ou encore ouvrir vos dossiers personnels. Que souhaitez-vous tester ?",
            "Déploiement des protocoles d'assistance. Voici mes modules actifs : contrôle média, navigation satellite, recherche intelligente et gestionnaire de fichiers. Je suis à vos ordres.",
            "Bien sûr. Je suis capable de localiser n'importe quel point sur Terre, de piloter vos applications, et de répondre à vos questions complexes. Jetez un œil aux suggestions à l'écran.",
            "Initialisation de l'interface d'aide. Je peux aussi bien prendre une capture d'écran que vous donner la météo à l'autre bout du monde. Dites-moi simplement ce qu'il vous faut.",
            "Accès aux bases de données. Je peux automatiser vos tâches répétitives, gérer vos rappels et même vous raconter une blague si l'ambiance est trop sérieuse.",
        ]
        return _rnd.choice(_reponses_aide)

    # --- DOSSIERS (Priorité 1) ---
    if any(k in t for k in ["ouvre tous les dossiers", "ouvre tous mes dossiers", "ouvre mes dossiers", "ouvre les dossiers", "mes dossiers", "range mes dossiers", "mosaïque dossiers"]):
        return arranger_fenetres_dossiers()

    prefixes_dossiers = ["ouvre le dossier ", "ouvre mon dossier ", "ouvre le répertoire ", "ouvre le repertoire ", "ouvre dossier ", "ouvre ", "mets "]
    # On vérifie d'abord si c'est un dossier connu
    mots_cles_dossiers = ["bureau", "document", "téléchargement", "image", "photo", "vidéo", "musique", "corbeille"]

    for prefix in prefixes_dossiers:
        if t.startswith(prefix):
            potentiel_dossier = t.replace(prefix, "").strip()
            # Si le mot après le préfixe est un dossier connu, on l'ouvre
            if any(_sa(k) in _sa(potentiel_dossier) for k in mots_cles_dossiers):
                ok, msg = ouvrir_dossier(potentiel_dossier)
                if ok: return f"J'ouvre le dossier {potentiel_dossier}, {nom_utilisateur()}."

    # --- MODE BOULOT (Priorité 1 bis) ---
    if any(k in t for k in ["au boulot", "mode boulot", "mode travail", "on bosse", "mode bureau", "commence le boulot"]):
        return await mode_boulot()

    # --- APPLICATIONS STANDARD & CATALOGUE (Priorité 2) ---
    # IMPORTANT : ces checks doivent être AVANT la détection Spotify car
    # "lance " est aussi un préfixe Spotify → "lance steam" partirait sinon vers Spotify.
    mots_ouvrir = ["ouvre", "lance", "démarre", "démarres", "ouvrir", "lancer"]
    mots_fermer = ["ferme", "quitte", "stoppe", "éteins", "coupe", "fermer", "quitter"]

    apps_standard = {
        "calculatrice":            "calc",
        "notepad":                 "notepad",
        "bloc-notes":              "notepad",
        "bloc notes":              "notepad",
        "bloc note":               "notepad",
        "paint":                   "mspaint",
        "gestionnaire de tâches":  "taskmgr",
        "gestionnaire de taches":  "taskmgr",
        "task manager":            "taskmgr",
        "panneau de configuration": "control",
        "paramètres":              "ms-settings:",
        "parametres":              "ms-settings:",
        "réglages":                "ms-settings:",
        "reglages":                "ms-settings:",
        "explorateur":             "explorer",
        "explorateur de fichiers": "explorer",
        "invite de commande":      "cmd",
        "cmd":                     "cmd",
        "snipping tool":           "SnippingTool",
        "outil capture":           "SnippingTool",
        "capture d'écran":         "SnippingTool",
        "capture d'ecran":         "SnippingTool",
        "enregistreur vocal":      "SoundRecorder",
        "magnétophone":            "SoundRecorder",
        "table des caractères":    "charmap",
        "caractères spéciaux":     "charmap",
        "nettoyage de disque":     "cleanmgr",
        "informations système":    "msinfo32",
        "info système":            "msinfo32",
        "info systeme":            "msinfo32",
    }
    # Réglages de Bramio AVANT la liste des programmes : « ouvre les réglages » y devenait « ouvre réglages »
    # → ms-settings:, que Popen ne sait pas lancer (« je n'ai pas réussi à lancer réglages », 07/12).
    import hud_commandes as _hud_reg
    _cmd_reg = _hud_reg.analyser(texte)
    _page_ouverte = _charger_config().get("interface_page") or PAGE_PAR_DEFAUT
    _vers_orbe = bool(_cmd_reg) and bool(CONNECTED_CLIENTS) and (
        _page_ouverte == "orbe.html" or (_page_ouverte == "cartes.html" and _cmd_reg[0] == "reglages"))
    # Panneaux de l'orbe (musique, PC…) : même chemin que les réglages ; sans l'orbe, la phrase suit son cours.
    if _cmd_reg == ("reglages", None) or (_vers_orbe and _cmd_reg and _cmd_reg[0] == "panneau"):
        if _vers_orbe:
            _msg_reg = json.dumps({"action": "open_panel", "panel": _cmd_reg[1] or "reglages", "sub": ""})
            await asyncio.gather(*[ws.send(_msg_reg) for ws in CONNECTED_CLIENTS], return_exceptions=True)
            if _WEBVIEW_WINDOW:  # fenêtre fermée = seulement cachée : sans ça le panneau s'ouvre sans être vu
                try:
                    _WEBVIEW_WINDOW.show()
                    _WEBVIEW_WINDOW.restore()
                    import ctypes as _ct_reg  # alias : un « import ctypes » ici le rendrait local à toute la fonction
                    from tools.pc_controle import _premier_plan
                    await asyncio.to_thread(_premier_plan, _ct_reg.windll.user32.FindWindowW(None, "Bramio"))
                except Exception as _e_fen:
                    print(f"[BRAMIO] fenetre non rouverte : {_e_fen!r}")
        else:
            _ouvrir_url(f"http://localhost:{os.environ.get('JARVIS_INTERFACE_PORT', '8001')}/index.html?onglet=settings", new=2)
        if _cmd_reg[0] == "panneau":
            return f"Voilà, {nom_utilisateur()}."
        return f"Voilà, {nom_utilisateur()}, j'ouvre mes réglages."

    # « ouvre LA calculatrice », « lance le bloc note » : l'article cassait la
    # correspondance exacte « ouvre calculatrice ».
    _t_apps = re.sub(r"\b(ouvre|lance|démarre|demarre)\s+(?:moi\s+)?(?:l'|le |la |les |mon |ma |mes )", r"\1 ", t)
    for nom, cmd in apps_standard.items():
        if any(f"{v} {nom}" in _t_apps for v in ("ouvre", "lance", "démarre", "demarre")):
            try:
                if cmd.endswith(":"):          # « ms-settings: » est une adresse Windows, pas un programme
                    os.startfile(cmd)
                else:
                    subprocess.Popen(cmd)
                return f"J'ouvre {nom}, {nom_utilisateur()}."
            except Exception:
                return f"Désolé {nom_utilisateur()}, je n'ai pas réussi à lancer {nom}."

    for cle, info in _APPS_CATALOGUE.items():
        cle_norm = cle.replace("_", " ").replace("-", " ").lower().strip()
        label_norm = info.get("label", "").replace("_", " ").replace("-", " ").lower().strip()
        t_norm = t.replace("_", " ").replace("-", " ").lower().strip()

        if (cle_norm not in t_norm) and (label_norm not in t_norm):
            continue

        if any(m in t for m in mots_fermer):
            ok = _fermer_app(info["noms"])
            if ok:
                return f"J'ai fermé {info['label']}, {nom_utilisateur()}."
            return f"Je n'ai pas trouvé {info['label']} en cours d'exécution."
        if any(m in t for m in mots_ouvrir):
            if _boulot_lancer(info["label"], info["noms"], chemins_hints=info["hints"]):
                return f"Je lance {info['label']}, {nom_utilisateur()}."
            # Introuvable : le dire, au lieu d'un « Je lance » menteur (WhatsApp
            # absent de ce PC, banc d'essai du 24/09). Menu Demarrer, puis site web.
            _ok_menu, _nom_menu = _lancer_menu_demarrer(info["label"])
            if _ok_menu:
                return f"Je lance {_nom_menu}, {nom_utilisateur()}."
            try:
                from tools.pc_controle import SITES as _SITES
            except Exception:
                _SITES = {}
            _url = _SITES.get(info["label"].lower()) or _SITES.get(info["label"].lower() + " web")
            if _url:
                _ouvrir_url(_url, new=2)
                return f"{info['label']} n'est pas installé, j'ouvre la version web, {nom_utilisateur()}."
            return f"Je ne trouve pas {info['label']} sur ce PC, {nom_utilisateur()}."

    # --- YOUTUBE API AVANCÉ (Priorité 2 bis) ---
    # Ces checks sont AVANT le bloc musique pour ne pas interférer

    # Infos détaillées sur une vidéo (vues, likes, durée…)
    _yt_infos_kw = [
        "infos de la vidéo", "infos sur la vidéo", "infos sur cette vidéo",
        "combien de vues", "c'est quoi cette vidéo", "de quoi parle cette vidéo",
        "que sais-tu de cette vidéo", "que sais tu de cette vidéo",
    ]
    for kw in _yt_infos_kw:
        if kw in t:
            # Essayer d'extraire une URL dans la phrase
            import re as _re
            _url_match = _re.search(r"https?://[^\s]+", t)
            _query_id = _url_match.group(0) if _url_match else t
            return yt_infos_video(_query_id)

    # Recherche multi-résultats YouTube (5 vidéos)
    _yt_multi_kw = [
        "cherche des vidéos de ", "cherche des videos de ",
        "montre-moi des vidéos de ", "montre moi des vidéos de ",
        "montre-moi des videos de ", "montre moi des videos de ",
        "montre des vidéos de ", "montre des videos de ",
        "cherche sur youtube ", "recherche sur youtube ",
        "trouve-moi des vidéos sur ", "trouve moi des vidéos sur ",
        "trouve des vidéos sur ", "trouve des videos sur ",
    ]
    for kw in _yt_multi_kw:
        if t.startswith(kw):
            _yt_recherche = t.replace(kw, "").strip()
            if len(_yt_recherche) > 1:
                return yt_chercher_multi(_yt_recherche)

    # Vidéos trending / populaires
    _yt_trend_kw = [
        "les tendances youtube", "tendances youtube", "top youtube",
        "vidéos populaires", "videos populaires", "vidéos tendance",
        "videos tendance", "quoi de neuf sur youtube", "les tops youtube",
        "what's trending", "youtube trending",
    ]
    if any(kw in t for kw in _yt_trend_kw):
        # Détecter une catégorie optionnelle
        _cat = ""
        for _cat_name in ["musique", "jeux", "gaming", "sport", "cinéma", "cinema", "science", "technologie", "humour", "comedie", "comédie"]:
            if _cat_name in t:
                _cat = _cat_name
                break
        return yt_trending(categorie=_cat)

    # Infos sur une chaîne YouTube (abonnés, nb vidéos)
    _yt_chaine_kw = [
        "combien d'abonnés a ", "combien d abonnés a ", "combien d'abonnes a ",
        "combien d abonnes a ", "abonnés de la chaîne ", "infos sur la chaîne ",
        "infos sur la chaine ", "informations sur la chaîne ", "informations sur la chaine ",
        "la chaîne youtube ", "la chaine youtube ",
    ]
    for kw in _yt_chaine_kw:
        if kw in t:
            _nom_chaine = t[t.index(kw) + len(kw):].strip().rstrip("?.")
            if len(_nom_chaine) > 1:
                return yt_infos_chaine(_nom_chaine)

    # Résumé d'une vidéo via sous-titres
    _yt_resume_kw = [
        "résume-moi cette vidéo", "resume-moi cette video",
        "résume cette vidéo", "resume cette video",
        "résume-moi la vidéo", "resume-moi la video",
        "de quoi parle la vidéo", "de quoi parle cette vidéo youtube",
        "quel est le contenu de cette vidéo",
    ]
    for kw in _yt_resume_kw:
        if kw in t:
            import re as _re2
            _url_match2 = _re2.search(r"https?://[^\s]+", t)
            if _url_match2:
                return yt_resumer_video(_url_match2.group(0))
            return f"Donnez-moi l'URL de la vidéo YouTube à résumer, {nom_utilisateur()}."

    # Dernières vidéos d'une chaîne
    _yt_last_kw = [
        "dernières vidéos de ", "dernieres vidéos de ", "dernières videos de ",
        "dernieres videos de ", "quoi de neuf sur la chaîne ",
        "quoi de neuf sur la chaine ", "nouvelles vidéos de ",
        "nouvelles videos de ", "récentes vidéos de ", "recentes videos de ",
    ]
    for kw in _yt_last_kw:
        if kw in t:
            _nom = t[t.index(kw) + len(kw):].strip().rstrip("?.")
            if len(_nom) > 1:
                return yt_dernieres_videos(_nom)

    # --- SPOTIFY / MUSIQUE (Priorité 3) ---
    # --- YOUTUBE / SPOTIFY / MUSIQUE (Priorité 3) ---
    if "youtube" in t and any(k in t for k in ["mets", "met", "lance", "joue", "cherche", "musique", "vidéo", "video"]):
        # import re retire : deja importe en tete de fichier. Le re-importer ICI
        # faisait de 're' un nom LOCAL a TOUTE la fonction, donc UnboundLocalError
        # sur chaque usage situe plus haut. Voir _test_imports_locaux.py.
        recherche = t
        mots_a_supprimer = ["mets", "met", "lance", "joue", "cherche", "une", "de la", "de", "la", "des", "le", "musique", "vidéo", "video", "sur", "youtube", "bramio", "jarvis", "stp", "s'il te plait", "s'il te plaît"]
        for mot in mots_a_supprimer:
            recherche = re.sub(r'\b' + mot + r'\b', ' ', recherche, flags=re.IGNORECASE)
        recherche = " ".join(recherche.split())

        if recherche:
            url, title = chercher_youtube(recherche)
            if url:
                _ouvrir_url(url, new=2)
                time.sleep(5)
                pyautogui.press('f')
                if title:
                    lancer_tache_arriere_plan(fetch_and_broadcast_lyrics(title))
                return f"C'est parti, je lance {recherche} sur YouTube."
            else:
                return f"Désolé {nom_utilisateur()}, je n'ai pas trouvé de vidéo pour cette recherche sur YouTube."
        else:
            url = YOUTUBE_MUSIQUE_URL or "https://www.youtube.com/watch?v=Cr8K88UcO0s"
            _ouvrir_url(url, new=2)
            time.sleep(5)
            pyautogui.press('f')
            return f"C'est parti, je lance ta musique sur YouTube."

    # Commande "mets de la musique" — lien perso en priorité, Spotify sinon
    if any(k in t for k in [
        "met de la musique", "mets de la musique",
        "met de la musique sur spotify", "mets de la musique sur spotify",
        "met de la musique sur sportify", "mets de la musique sur sportify",
        "musique sur spotify", "musique sur sportify",
        "lance ma playlist", "ma playlist"
    ]):
        lien = MUSIQUE_LIEN_PERSO.strip() if MUSIQUE_LIEN_PERSO else ""
        if lien:
            if "spotify" in lien:
                if lien.startswith("spotify:"):
                    ok = spotify_lancer_playlist(lien)
                    if ok:
                        return f"C'est parti, je lance ta playlist Spotify."
                    return f"Je n'ai pas réussi à ouvrir Spotify, {nom_utilisateur()}."
                else:
                    _ouvrir_url(lien, new=2)
                    return f"C'est parti, j'ouvre ta playlist Spotify."
            elif "youtube" in lien or "youtu.be" in lien:
                _ouvrir_url(lien, new=2)
                time.sleep(5)
                pyautogui.press('f')
                return f"C'est parti, je lance ta musique sur YouTube."
            elif "deezer" in lien:
                _ouvrir_url(lien, new=2)
                return f"C'est parti, j'ouvre ta musique sur Deezer."
            elif "music.apple" in lien:
                _ouvrir_url(lien, new=2)
                return f"C'est parti, j'ouvre Apple Music."
            else:
                _ouvrir_url(lien, new=2)
                return f"C'est parti, je lance ta musique."
        # Fallback Spotify par défaut
        ok = spotify_lancer_playlist(SPOTIFY_MUSIQUE_URI)
        if ok:
            return f"C'est parti, je lance ta playlist sur Spotify."
        return f"Je n'ai pas réussi à ouvrir Spotify, {nom_utilisateur()}."

    if any(k in t for k in ["ouvre spotify", "lance spotify", "démarre spotify"]):
        return await spotify_ouvrir()

    if any(k in t for k in ["ouvre le désinstallateur", "ouvre le desinstallateur", "désinstalle un logiciel", "désinstaller un logiciel", "désinstalle un programme", "désinstaller un programme", "lance le désinstallateur", "lance le desinstallateur"]):
        if CONNECTED_CLIENTS:
            async def _dispatch_uninstaller():
                msg = json.dumps({"action": "uninstaller_open"})
                await asyncio.gather(*[ws.send(msg) for ws in CONNECTED_CLIENTS], return_exceptions=True)
            lancer_tache_arriere_plan(_dispatch_uninstaller())
        return f"Très bien {nom_utilisateur()}, j'ouvre la console du désinstallateur de programmes."

    if any(k in t for k in ["mets en pause", "stop la musique", "arrête la musique"]):
        return await spotify_stop()
    if any(k in t for k in ["lecture", "remets la musique", "reprends la musique"]):
        return await spotify_lecture_pause()
    if any(k in t for k in ["suivante", "chanson suivante", "piste suivante"]):
        return await spotify_suivant()
    if any(k in t for k in ["précédente", "chanson précédente", "reviens en arrière"]):
        return await spotify_precedent()
    # Volume de Spotify seulement si on parle de la musique : sinon « baisse
    # le son » reglait Spotify (ou disait qu'il etait ferme) au lieu du volume
    # du PC, gere dans resoudre_extras_locaux.
    _ctx_musique = any(k in t for k in ["spotify", "musique", "chanson", "morceau"])
    if _ctx_musique and any(k in t for k in ["monte le volume", "monte le son", "augmente le son", "plus fort"]):
        return await spotify_volume("monter")
    if _ctx_musique and any(k in t for k in ["baisse le son", "baisse le volume", "moins fort"]):
        return await spotify_volume("baisser")

    # Recherche Spotify générique — en dernier pour ne pas avaler les commandes apps
    prefixes_recherche = ["joue du ", "joue de la ", "mets du ", "mets de la ", "joue ", "recherche "]
    for prefix in prefixes_recherche:
        if t.startswith(prefix):
            recherche = t.replace(prefix, "").replace(" sur spotify", "").strip()
            if len(recherche) > 1:
                return await spotify_rechercher(recherche)

    # ── Ouvrir le panneau scolaire du HUD ────────────────────────────────
    # « Montre/ouvre/affiche le panneau scolaire ». DOIT etre teste ICI et
    # pas plus bas dans traiter_reponse_ia : le filet generique "ouvre X /
    # lance X inconnu" quelques lignes plus bas avalait "ouvre mon emploi
    # du temps" en premier et repondait « je ne sais pas encore ouvrir "mon
    # emploi du temps" » avant que la reconnaissance specifique n'ait sa
    # chance — constate en testant en direct sur le HUD. Meme regle que
    # raccourcis_dossiers juste en dessous : le specifique doit passer
    # avant le general, jamais l'inverse.
    import agenda_scolaire as _ag_ouvrir
    if _ag_ouvrir.reconnait_ouverture_panneau(t):
        import catalogue as _cat_ag3
        if not _cat_ag3.action_autorisee("agenda_scolaire_sync"):
            return _cat_ag3.refus("agenda_scolaire_sync")
        _msg_ouvrir = json.dumps({"action": "open_panel", "panel": "daily", "sub": "scolaire"})
        if CONNECTED_CLIENTS:
            await asyncio.gather(*[ws.send(_msg_ouvrir) for ws in CONNECTED_CLIENTS], return_exceptions=True)
        return f"Voilà, {nom_utilisateur()}."

    # ── Mode mains de l'Orbe de verre (03/12) : poussé au HUD comme les panneaux (voix ou clavier)
    if re.search(r"\bmode\s+(?:des\s+|à\s+la\s+)?mains?\b", t):
        _fermer = bool(re.search(r"ferme|quitte|arr[êe]te|coupe|d[ée]sactive|sors", t))
        _msg_mains = json.dumps({"action": "open_panel", "panel": "mains", "sub": "fermer" if _fermer else "ouvrir"})
        if CONNECTED_CLIENTS:
            await asyncio.gather(*[ws.send(_msg_mains) for ws in CONNECTED_CLIENTS], return_exceptions=True)
        return "Mode mains fermé." if _fermer else "Mode mains. Pincez les doigts pour attraper un panneau."

    # ── Thème du HUD et réglages ─────────────────────────────────────────
    # Avant le filet « ouvre X inconnu » plus bas (le spécifique avant le général). Sans ça le modèle
    # inventait des explications (« c'est l'application qui doit l'appliquer »).
    import hud_commandes as _hud
    _cmd_hud = _hud.analyser(texte)
    if _cmd_hud and _cmd_hud[0] == "theme":
        if not CONNECTED_CLIENTS:
            return f"Le HUD n'est pas connecté, {nom_utilisateur()} : je ne peux pas changer son thème."
        if (_charger_config().get("interface_page") or PAGE_PAR_DEFAUT) == "cartes.html":
            return "Les cartes restent sur fond noir. L'orbe Néa a un thème clair : choisis-le dans les réglages, partie Interface."
        _msg_theme = json.dumps({"action": "set_theme", "theme": _cmd_hud[1]})
        await asyncio.gather(*[ws.send(_msg_theme) for ws in CONNECTED_CLIENTS], return_exceptions=True)
        return _hud.PHRASES_THEME[_cmd_hud[1]]
    raccourcis_dossiers = {
        "bureau": "bureau",
        "documents": "documents", "document": "documents",
        "téléchargements": "downloads", "téléchargement": "downloads",
        "images": "images", "image": "images", "photos": "images", "photo": "images",
        "vidéos": "videos", "vidéo": "videos", "video": "videos", "videos": "videos",
        "musique": "musique", "music": "musique"
    }
    for cle, chemin in raccourcis_dossiers.items():
        # Tester toutes les variantes possibles de préfixes et déterminants devant le nom du dossier
        variantes = [
            f"ouvre mon {cle}", f"ouvre mes {cle}", f"ouvre le {cle}", f"ouvre les {cle}",
            f"ouvre la {cle}", f"ouvre ma {cle}", f"ouvre dossier {cle}", f"ouvre le dossier {cle}",
            f"ouvre mon dossier {cle}", f"ouvre mes dossiers {cle}", f"ouvre le dossier de {cle}",
            f"ouvre le dossier des {cle}", f"ouvre le dossier de la {cle}", f"ouvre le dossier de ma {cle}"
        ]
        if any(v in t for v in variantes) or t == f"ouvre {cle}":
            ouvrir_dossier(chemin)
            return f"J'ouvre ton dossier {cle}."


    # --- DOSSIER / APPLICATION INCONNU(E) ---
    # Si l'utilisateur demande d'ouvrir/lancer quelque chose qu'on ne connait pas
    _mots_action = ["ouvre ", "lance ", "démarre ", "démarres ", "ouvrir ", "lancer ", "ouvre le ", "ouvre la ",
                     "ouvre mon ", "ouvre ma ", "lance le ", "lance la ", "lance mon ", "lance ma ",
                     "ouvre le dossier ", "ouvre mon dossier ", "ouvre l'application ", "lance l'application ",
                     "ouvre l'appli ", "lance l'appli ", "ouvre le logiciel ", "lance le logiciel "]
    for mot in _mots_action:
        if t.startswith(mot):
            nom_demande = t.replace(mot, "").strip().rstrip(".")
            if len(nom_demande) > 1:
                # Avant « je ne connais pas » : le menu Demarrer connait toutes les
                # applis installees (« ouvre hop », jeux, outils...).
                _ok_menu, _nom_menu = _lancer_menu_demarrer(nom_demande)
                if _ok_menu:
                    return f"J'ouvre {_nom_menu}, {nom_utilisateur()}."
                import random as _rnd
                _reponses_inconnu = [
                    f"Desole {nom_utilisateur()}, je ne sais pas encore ouvrir \"{nom_demande}\". "
                    f"C'est une fonction qui n'a pas ete ajoutee.",
                    f"Je ne connais pas \"{nom_demande}\" pour l'instant, {nom_utilisateur()}.",
                    f"\"{nom_demande}\" ne fait pas partie de ce que je sais faire.",
                    f"\"{nom_demande}\" n'est pas dans ma liste, {nom_utilisateur()}. "
                    f"Mon code est ouvert : cette fonction peut y etre ajoutee.",
                ]
                return _rnd.choice(_reponses_inconnu)

    return None

async def modifier_site_web_existant(prompt: str, project_name: str):
    import os, datetime, re, shutil
    file_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sites_internet", project_name, "index.html")
    if not os.path.exists(file_path):
        await parler(f"Erreur, le fichier du projet {project_name} est introuvable.")
        return

    with open(file_path, "r", encoding="utf-8") as f:
        code_actuel = f.read()

    await parler(f"Je modifie le projet {project_name}, deux secondes.")

    sys_prompt = "Tu es un développeur web expert. Voici le code HTML actuel d'un site. L'utilisateur veut y apporter des modifications. Tu dois répondre UNIQUEMENT avec le NOUVEAU code HTML complet (incluant CSS et JS). Ne mets pas de texte avant ou après. Le code doit rester très beau, moderne, avec un thème sombre élégant et des animations fluides. SI TU AS BESOIN DE NOUVELLES IMAGES, utilise des balises de la forme `[JARVIS_IMG: \"description en anglais\"]`."
    full_prompt = f"{sys_prompt}\n\nCODE ACTUEL:\n```html\n{code_actuel}\n```\n\nMODIFICATIONS DEMANDÉES : {prompt}"

    code_html = ""
    try:
        send_web_broadcast_sync({"type": "coding_started"})
        print(f"[WEB] Début de la modification du projet {project_name}")

        # On utilise Gemini par défaut pour la modification car c'est rapide et puissant
        if not gemini_actif:
            await parler("Erreur, le modèle Gemini n'est pas actif pour la modification.")
            return

        print("[WEB] Appel à Gemini pour modification...")
        resp = await asyncio.to_thread(client.models.generate_content, model=CHOSEN_MODELS.get("Gemini", "gemini-3.1-flash-lite"), contents=full_prompt)
        print("[WEB] Réponse Gemini reçue !")
        code_html = resp.text

        if not code_html:
            print("[WEB] code_html est vide.")
            await parler("Je n'ai pas pu modifier le code HTML.")
            return

        print("[WEB] Nettoyage du code HTML...")
        code_html = code_html.strip()
        if code_html.startswith("```html"):
            code_html = code_html[7:]
        elif code_html.startswith("```"):
            code_html = code_html[3:]
        if code_html.endswith("```"):
            code_html = code_html[:-3]

        print("[WEB] Sauvegarde du fichier modifié...")
        site_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sites_internet", project_name)

        # Traitement des nouvelles images
        img_tags = re.findall(r'\[JARVIS_IMG:\s*"(.*?)"\]', code_html)
        if img_tags:
            print(f"[WEB] {len(img_tags)} nouvelles images à générer trouvées.")
            await parler("Je génère les nouvelles images, encore un petit moment.")
            for i, img_prompt in enumerate(img_tags):
                img_filename = f"image_mod_{datetime.datetime.now().strftime('%H%M%S')}_{i}.jpg"
                img_path = os.path.join(site_dir, img_filename)

                res = await generer_image_xai(img_prompt, force_model="gemini")
                if res and "path" in res and os.path.exists(res["path"]):
                    shutil.move(res["path"], img_path)
                    code_html = code_html.replace(f'[JARVIS_IMG: "{img_prompt}"]', f"./{img_filename}")
                else:
                    code_html = code_html.replace(f'[JARVIS_IMG: "{img_prompt}"]', "https://via.placeholder.com/800x600?text=Image+Erreur")

        with open(file_path, "w", encoding="utf-8") as f:
            f.write(code_html.strip())

        print(f"[WEB] Fichier modifié sauvegardé : {file_path}")
        await parler(f"Les modifications du projet {project_name} ont été appliquées avec succès.")
        try:
            import webbrowser
            _ouvrir_url(file_path)
        except Exception:
            pass

    except BaseException as e:
        import traceback
        traceback.print_exc()
        print(f"[ERREUR] Modification de site web (Exception) : {e}")
        await parler("Une erreur est survenue lors de la modification du site internet.")
    finally:
        send_web_broadcast_sync({"type": "coding_finished"})

async def generer_prompt_special(sujet: str):
    sys_prompt = "Tu es un expert en Prompt Engineering. L'utilisateur veut que tu crées un prompt ultra-détaillé et optimisé pour une IA (Grok, Midjourney, ChatGPT, etc.). Réponds UNIQUEMENT avec le prompt généré, sans texte introductif ni conclusion. Le prompt doit être prêt à être copié-collé, extrêmement riche en détails, instructions claires, contexte et format de sortie attendu."

    texte_pour_ia = f"{sys_prompt}\n\nSujet demandé : {sujet}"

    prompt_result = ""
    try:
        exact_model = CHOSEN_MODELS.get("Gemini", "gemini-3.5-flash")
        if gemini_actif and client:
            resp = await asyncio.to_thread(client.models.generate_content, model=exact_model, contents=texte_pour_ia)
            prompt_result = resp.text
        elif groq_client:
            exact_model_groq = CHOSEN_MODELS.get("Groq", "openai/gpt-oss-120b")
            resp = await asyncio.to_thread(groq_client.chat.completions.create, model=exact_model_groq, messages=[{"role": "user", "content": texte_pour_ia}])
            prompt_result = resp.choices[0].message.content
    except Exception as e:
        print(f"[PROMPT_GEN ERROR] {e}")

    if prompt_result:
        # Nettoyer un peu si l'IA ajoute des blocs markdown
        if prompt_result.startswith("```"):
            lines = prompt_result.split("\n")
            if len(lines) > 2:
                prompt_result = "\n".join(lines[1:-1])

        await parler("J'ai écrit le prompt, il est sur ton écran.")
        if CONNECTED_CLIENTS:
            await asyncio.gather(*[ws.send(json.dumps({
                "type": "show_generated_prompt",
                "prompt": prompt_result
            })) for ws in CONNECTED_CLIENTS], return_exceptions=True)
    else:
        await parler("Désolé, je n'ai pas pu générer le prompt.")

async def generer_site_web(prompt: str, model: str, image_model: str = "gemini"):
    agent_capitalized = "ChatGPT" if model == "openai" else model.capitalize()
    defaults = {
        "Gemini": "gemini-2.5-flash",
        "Claude": "claude-3-5-sonnet-latest",
        "Groq": "openai/gpt-oss-120b",
        "Mistral": "mistral-large-latest",
        "Grok": "grok-4.5",
        "ChatGPT": "gpt-5.6-sol"
    }
    exact_model = CHOSEN_MODELS.get(agent_capitalized, defaults.get(agent_capitalized, "inconnu"))

    await parler(f"OK, je crée ton site avec l'agent {agent_capitalized} et le modèle {exact_model}. Ça va prendre un moment.")

    sys_prompt = "Tu es un développeur web expert. L'utilisateur veut créer un site internet. Tu dois répondre UNIQUEMENT avec le code HTML complet (incluant CSS et JS à l'intérieur). Ne mets pas de texte avant ou après, juste le code. Le code doit être très beau, moderne, avec un thème sombre élégant et des animations fluides. SI TU AS BESOIN D'IMAGES POUR ILLUSTRER LE SITE, utilise UNIQUEMENT des balises spéciales de la forme `[JARVIS_IMG: \"description détaillée en anglais de l'image\"]` à la place de l'URL de l'image (par exemple `<img src='[JARVIS_IMG: \"a modern hair salon interior, cinematic lighting\"]' />` ou `background-image: url('[JARVIS_IMG: \"hairdresser at work\"]')`). Je vais générer ces images et les remplacer."
    full_prompt = f"{sys_prompt}\n\nDemande de l'utilisateur : {prompt}"

    code_html = ""
    try:
        send_web_broadcast_sync({"type": "coding_started"})
        print(f"[WEB] Début de la génération avec le modèle {exact_model}")
        if model == "gemini":
            if not gemini_actif:
                await parler("Erreur, le modèle Gemini n'est pas actif.")
                return
            print("[WEB] Appel à Gemini...")
            resp = await asyncio.to_thread(client.models.generate_content, model=exact_model, contents=full_prompt)
            print("[WEB] Réponse Gemini reçue !")
            code_html = resp.text
        elif model == "claude":
            if not anthropic_client:
                await parler("Erreur, le modèle Claude n'est pas actif.")
                return
            print("[WEB] Appel à Claude...")
            resp = await asyncio.to_thread(anthropic_client.messages.create, model=exact_model, max_tokens=4000, messages=[{"role": "user", "content": full_prompt}])
            print("[WEB] Réponse Claude reçue !")
            code_html = resp.content[0].text
        elif model == "groq":
            if not groq_client:
                await parler("Erreur, le modèle Groq n'est pas actif.")
                return
            print("[WEB] Appel à Groq...")
            resp = await asyncio.to_thread(groq_client.chat.completions.create, model=exact_model, messages=[{"role": "user", "content": full_prompt}])
            print("[WEB] Réponse Groq reçue !")
            code_html = resp.choices[0].message.content
        elif model == "mistral":
            if not mistral_client:
                await parler("Erreur, le modèle Mistral n'est pas actif.")
                return
            print("[WEB] Appel à Mistral...")
            resp = await asyncio.to_thread(mistral_client.chat.completions.create, model=exact_model, messages=[{"role": "user", "content": full_prompt}])
            print("[WEB] Réponse Mistral reçue !")
            code_html = resp.choices[0].message.content
        elif model == "grok":
            if not grok_client:
                await parler("Erreur, le modèle Grok n'est pas actif.")
                return
            print("[WEB] Appel à Grok...")
            resp = await asyncio.to_thread(grok_client.chat.completions.create, model=exact_model, messages=[{"role": "user", "content": full_prompt}])
            print("[WEB] Réponse Grok reçue !")
            code_html = resp.choices[0].message.content
        elif model == "openai":
            if not openai_client:
                await parler("Erreur, le modèle ChatGPT n'est pas actif.")
                return
            print("[WEB] Appel à ChatGPT (OpenAI)...")
            resp = await asyncio.to_thread(openai_client.chat.completions.create, model=exact_model, messages=[{"role": "user", "content": full_prompt}])
            print("[WEB] Réponse ChatGPT reçue !")
            code_html = resp.choices[0].message.content
        else:
            await parler("Le modèle choisi n'est pas reconnu.")
            return

        if not code_html:
            print("[WEB] code_html est vide.")
            await parler("Je n'ai pas pu générer le code HTML.")
            return

        print("[WEB] Nettoyage du code HTML...")
        # Clean markdown code blocks
        code_html = code_html.strip()
        if code_html.startswith("```html"):
            code_html = code_html[7:]
        elif code_html.startswith("```"):
            code_html = code_html[3:]
        if code_html.endswith("```"):
            code_html = code_html[:-3]

        print("[WEB] Sauvegarde du fichier...")
        import os, datetime, re
        base_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sites_internet")
        os.makedirs(base_dir, exist_ok=True)
        folder_name = f"Site_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}"
        site_dir = os.path.join(base_dir, folder_name)
        os.makedirs(site_dir, exist_ok=True)

        # Traitement des images
        pattern = r'\[JARVIS_IMG:\s*(.*?)\]'
        matches = list(re.finditer(pattern, code_html, flags=re.DOTALL))
        if matches:
            print(f"[WEB] {len(matches)} images à générer trouvées.")
            await parler("Je génère les images, encore un petit moment.")
            import shutil
            for i, match in enumerate(matches):
                original_tag = match.group(0)
                raw_prompt = match.group(1)
                img_prompt = raw_prompt.replace("&quot;", "").replace('"', "").replace("'", "").replace("\n", " ").strip()
                print(f"[WEB] Génération image {i+1}/{len(matches)} : {img_prompt}")
                img_filename = f"image_{i}.jpg"
                img_path = os.path.join(site_dir, img_filename)

                res = await generer_image_xai(img_prompt, force_model=image_model)
                if res and "path" in res and os.path.exists(res["path"]):
                    shutil.move(res["path"], img_path)
                    code_html = code_html.replace(original_tag, f"./{img_filename}")
                else:
                    code_html = code_html.replace(original_tag, "https://via.placeholder.com/800x600?text=Image+Erreur")

        file_path = os.path.join(site_dir, "index.html")
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(code_html.strip())

        print(f"[WEB] Fichier sauvegardé : {file_path}")
        await parler("Ton site est prêt, il est dans le dossier sites internet.")
        try:
            import webbrowser
            _ouvrir_url(file_path)
        except Exception:
            pass

    except BaseException as e:
        import traceback
        traceback.print_exc()
        print(f"[ERREUR] Création de site web (Exception) : {e}")
        await parler("Une erreur est survenue lors de la création du site internet.")
    finally:
        send_web_broadcast_sync({"type": "coding_finished"})

ATTENTE_CHOIX_MODELE_IMAGE = False
ATTENTE_CHOIX_MODELE_SITE = False
ATTENTE_CHOIX_MODELE_IMAGE_SITE = False
MODELE_SITE_CHOISI = ""
ATTENTE_SUJET_SITE = False
ATTENTE_CREATION_PROMPT = False
ATTENTE_SUJET_MUSIQUE = False
MUSIQUE_GENRE_EN_ATTENTE = None
PROMPT_EN_ATTENTE = ""
ATTENTE_CONFIRMATION_ORCHESTRATION = None  # dict {decomposition, texte_original} ou None

# ── Délégation de code (missions D1/D2, câblée le 2026-09-18) ────────────────
# delegation_code.py existait, testé, mais n'était appelé nulle part : la
# chaîne Claude Code/Codex/OpenCode/OpenClaw/Cursor ne pouvait pas être
# déclenchée. Capacité avancée, désactivée par défaut ; un projet doit avoir
# été déclaré ; confirmation « oui » avant tout lancement.
ATTENTE_CONFIRMATION_DELEGATION = None  # dict {nom, chemin, tache, ts} ou None
_DELEGATION_EN_COURS = None             # nom du projet en cours, ou None
DELEGATION_VALIDITE_CONFIRMATION = 120  # secondes
_OUI_DELEGATION = re.compile(r"\b(oui|ouais|vas[- ]y|confirme|d'accord|lance|go|c'est bon)\b", re.IGNORECASE)
_NON_DELEGATION = re.compile(r"\b(non|annule|annuler|stop|pas|arr[eê]te)\b", re.IGNORECASE)

# ── Action sensible en attente d'un « oui » ──────────────────────────────
# Même mécanisme que la délégation (mêmes mots, même délai) pour ce qui ne
# doit pas partir sur une seule phrase : désarmer l'alarme, déverrouiller une
# porte, et, depuis Discord ou le téléphone, taper au clavier ou lire le
# presse-papiers. `executer` est une fonction bloquante qui renvoie la phrase
# à dire.
ATTENTE_CONFIRMATION_ACTION = None      # dict {libelle, executer, ts} ou None


async def _demander_confirmation_action(libelle, executer):
    global ATTENTE_CONFIRMATION_ACTION
    ATTENTE_CONFIRMATION_ACTION = {"libelle": libelle, "executer": executer, "ts": _maintenant()}
    await parler(f"Je dois {libelle}. Confirmez par « oui », ou dites « non ».")


def _maintenant():
    """time.time() — en fonction de module : traiter_reponse_ia contient un
    `import time` local (tres loin, dans une branche) qui fait de `time` une
    variable LOCALE de toute la fonction, donc `time.time()` y leve
    UnboundLocalError. Trouve par _test_delegation_voix.py."""
    return time.time()


def _agent_natif_disponible():
    """L'agent de fichiers intégré (agent_fichiers.py) peut travailler : Gemini est actif."""
    return bool(gemini_actif and client is not None)


def _modele_agent_natif():
    """Le `modele` de agent_fichiers : Gemini, avec le suivi de coût et de quota de Bramio."""
    import agent_gemini
    nom = CHOSEN_MODELS.get("Gemini", "gemini-3.1-flash-lite")

    def _suivi(rep):
        import cout_suivi
        um = getattr(rep, "usage_metadata", None)
        cout_suivi.enregistrer("gemini", nom,
                               tokens_entree=getattr(um, "prompt_token_count", 0) or 0,
                               tokens_sortie=getattr(um, "candidates_token_count", 0) or 0,
                               contexte="agent_fichiers")

    def _quota(e):
        if _quota_mgr.is_quota_error(e):
            _quota_mgr.mark_quota_exceeded("gemini")

    import agent_taches
    return agent_gemini.creer_modele(client, types, [nom, *agent_taches.MODELES_SECOURS],
                                     suivi=_suivi, sur_erreur=_quota)


async def _executer_delegation_arriere_plan(nom_projet, chemin_projet, tache):
    """
    Corps de la délégation, en arrière-plan : executer_delegation() peut durer
    plusieurs minutes (jusqu'à 5 par outil) — l'attendre dans
    traiter_reponse_ia figerait la conversation.
    """
    global _DELEGATION_EN_COURS
    try:
        import delegation_code
        print(f"[DELEGATION] Début sur « {nom_projet} » : {tache!r}")
        modele = _modele_agent_natif() if _agent_natif_disponible() else None
        res = await asyncio.to_thread(
            lambda: delegation_code.executer_delegation(chemin_projet, tache, modele=modele, journal=print))
        changements = await asyncio.to_thread(delegation_code.resume_changements, chemin_projet)
        phrase = delegation_code.resumer_resultat(res, nom_projet, changements)
        print(f"[DELEGATION] Terminé ({res.get('outil')}) : {phrase}")
        if CONNECTED_CLIENTS:
            msg = json.dumps({"type": "delegation_resultat", "projet": nom_projet,
                              "outil": res.get("outil"), "succes": res.get("succes"),
                              "erreur": res.get("erreur"), "changements": changements[:50],
                              "diff": (res.get("diff") or "")[:20000], "phrase": phrase})
            await asyncio.gather(*[ws.send(msg) for ws in CONNECTED_CLIENTS], return_exceptions=True)
        # Poussé comme un résultat de tâche de fond : respecte les heures calmes.
        import notifications
        await asyncio.to_thread(notifications.envoyer_tache_terminee, "🛠 " + phrase)
        import notifications_slack
        await asyncio.to_thread(notifications_slack.envoyer_tache_terminee, "🛠 " + phrase)
        await parler(phrase)
    except Exception as e:
        print(f"[DELEGATION] Erreur : {e!r}")
        try:
            await parler(f"La délégation sur le projet {nom_projet} a planté, {nom_utilisateur()}.")
        except Exception:
            pass
    finally:
        _DELEGATION_EN_COURS = None


def _demarrer_delegation(nom_projet, chemin_projet, tache):
    """(ok, message_si_refus). Un seul lancement à la fois : deux outils qui
    éditent le même dossier en parallèle se marcheraient dessus."""
    global _DELEGATION_EN_COURS
    if _DELEGATION_EN_COURS:
        return False, f"une délégation tourne déjà sur le projet {_DELEGATION_EN_COURS}"
    _DELEGATION_EN_COURS = nom_projet
    coro = _executer_delegation_arriere_plan(nom_projet, chemin_projet, tache)
    if lancer_tache_arriere_plan(coro) is None:
        coro.close()
        _DELEGATION_EN_COURS = None
        return False, "impossible de lancer la tâche en arrière-plan"
    return True, ""


# ── « Démonte ce site » (REA via Claude Code, 2026-10-16) ────────────────────
# demontage.py fait le travail (plusieurs minutes) ; ici, juste l'arrière-plan,
# la notif et la phrase finale. Un seul démontage à la fois.
_DEMONTAGE_EN_COURS = None


async def _demontage_arriere_plan(url, domaine):
    global _DEMONTAGE_EN_COURS
    try:
        import demontage
        res = await asyncio.to_thread(demontage.demonter, url)
        phrase = demontage.phrase(res, nom_utilisateur())
        print(f"[DEMONTAGE] {domaine} : {phrase}")
        import notifications
        await asyncio.to_thread(notifications.envoyer_tache_terminee, "🔍 " + phrase)
        await parler(phrase)
    except Exception as e:
        print(f"[DEMONTAGE] Erreur : {e!r}")
        try:
            await parler(f"Le démontage de {domaine} a planté, {nom_utilisateur()}.")
        except Exception:
            pass
    finally:
        _DEMONTAGE_EN_COURS = None


def _demarrer_demontage(url, domaine):
    """(ok, message_si_refus)."""
    global _DEMONTAGE_EN_COURS
    if _DEMONTAGE_EN_COURS:
        return False, f"je démonte déjà {_DEMONTAGE_EN_COURS}"
    _DEMONTAGE_EN_COURS = domaine
    coro = _demontage_arriere_plan(url, domaine)
    if lancer_tache_arriere_plan(coro) is None:
        coro.close()
        _DEMONTAGE_EN_COURS = None
        return False, "impossible de lancer la tâche en arrière-plan"
    return True, ""


# ── Tâches en plusieurs étapes (boucle d'agent, 2026-10-22) ──────────────────
# agent_taches.py fait la boucle (Gemini appelle un outil, lit le résultat,
# enchaîne) ; ici, l'arrière-plan, les étapes montrées au HUD et la phrase
# finale. Une tâche à la fois.
_TACHE_AGENT_EN_COURS = None


async def _tache_agent_arriere_plan(objectif):
    global _TACHE_AGENT_EN_COURS
    try:
        import agent_gemini
        import agent_taches
        import cout_suivi
        _nom_modele = CHOSEN_MODELS.get("Gemini", "gemini-2.5-flash")

        def _suivi(rep):
            _um = getattr(rep, "usage_metadata", None)
            cout_suivi.enregistrer("gemini", _nom_modele,
                                   tokens_entree=getattr(_um, "prompt_token_count", 0) or 0,
                                   tokens_sortie=getattr(_um, "candidates_token_count", 0) or 0,
                                   contexte="tache_agent")

        def _etape(ligne):
            # « [AGENT] tour 2 : agenda(...) -> ... » : montrée au HUD comme un outil local.
            print(ligne)
            send_web_broadcast_sync({"type": "tool_call", "mode": "agent", "priorite": 0, "ms": 0,
                                     "nom": "agent : " + ligne.split(" : ", 1)[-1].split("(")[0],
                                     "ok": "-> ERREUR" not in ligne, "detail": ""})

        modele = agent_gemini.creer_modele(client, types, [_nom_modele, *agent_taches.MODELES_SECOURS],
                                           suivi=_suivi)
        res = await asyncio.to_thread(agent_taches.executer, objectif, modele,
                                      nom=nom_utilisateur(), journal=_etape)
        phrase = res["resume"] if res["succes"] else agent_taches.phrase_echec(res["erreur"], nom_utilisateur())
        print(f"[AGENT] {res['tours']} tour(s), outils {res['actions']} : {phrase}")
        _retenir_echange(objectif, phrase)
        import notifications
        await asyncio.to_thread(notifications.envoyer_tache_terminee, "🤖 " + phrase)
        await parler(phrase)
    except Exception as e:
        print(f"[AGENT] Erreur : {e!r}")
        try:
            await parler(f"La tâche a planté, {nom_utilisateur()}.")
        except Exception:
            pass
    finally:
        _TACHE_AGENT_EN_COURS = None


def _demarrer_tache_agent(objectif):
    """(ok, message_si_refus)."""
    global _TACHE_AGENT_EN_COURS
    if not objectif:
        return False, "je n'ai pas compris la tâche"
    if not gemini_actif:
        return False, "il me faut Gemini pour enchaîner des étapes"
    if _TACHE_AGENT_EN_COURS:
        return False, "je termine déjà une autre tâche"
    _TACHE_AGENT_EN_COURS = objectif
    coro = _tache_agent_arriere_plan(objectif)
    if lancer_tache_arriere_plan(coro) is None:
        coro.close()
        _TACHE_AGENT_EN_COURS = None
        return False, "impossible de lancer la tâche en arrière-plan"
    return True, ""


async def traiter_reponse_ia(texte_utilisateur, mobile_ws=None, target_pc=False, canal="voix"):
    # `canal` explicite plutot qu'herite du contexte appelant.
    #
    # La version precedente comptait sur l'heritage de ContextVar : le handler
    # clavier posait "texte" juste avant ensure_future. Ca marchait, mais par
    # chance — la boucle vocale tourne dans un thread a contexte neuf, donc
    # elle retombait sur le defaut. Un jour ou la boucle vocale serait creee
    # pendant une requete tapee, elle aurait herite de "texte" et Bramio
    # serait devenu MUET, sans erreur nulle part. Trop cher pour une economie
    # d'un parametre.
    CANAL_COURANT.set(canal if canal in ("voix", "texte") else "voix")
    EN_REPONSE.set(True)  # parler() : une réponse, jamais retenue pendant un quiz
    global MODE_IRON_MAN, jarvis_actif, dernier_message, _skip_pc_audio
    global ATTENTE_CHOIX_MODELE_IMAGE, ATTENTE_CHOIX_MODELE_SITE, ATTENTE_CHOIX_MODELE_IMAGE_SITE, MODELE_SITE_CHOISI, ATTENTE_SUJET_SITE, PROMPT_EN_ATTENTE, ATTENTE_CREATION_PROMPT, ATTENTE_SUJET_MUSIQUE, MUSIQUE_GENRE_EN_ATTENTE
    global ATTENTE_CONFIRMATION_ORCHESTRATION, ATTENTE_CONFIRMATION_DELEGATION, ATTENTE_CONFIRMATION_ACTION
    global _jarvis_music_instance

    # Reset du flag audio au début de chaque commande
    _skip_pc_audio = False

    # L'orbe et les cartes montrent chaque demande (micro, clavier, mode direct) : tout passe ici.
    if CONNECTED_CLIENTS and (_charger_config().get("interface_page") or PAGE_PAR_DEFAUT) in ("orbe.html", "cartes.html"):
        send_web_broadcast_sync({"action": "open_panel", "panel": "demande", "sub": str(texte_utilisateur)[:200]})

    # « Bramio, combien font 12 fois 8 » à l'écrit : sans son nom, sinon les outils locaux ne reconnaissent pas la demande.
    # Deux mots au plus (« Bramio quitte ») restent tels quels : l'ordre d'arrêt veut le nom.
    _sans_nom = re.sub(r"^\s*" + motif_eveil().pattern + r"[\s,:!.]*", "", str(texte_utilisateur), flags=re.I)
    if len(_sans_nom.split()) > 2:
        texte_utilisateur = _sans_nom

    # « garder_phrases »: true dans jarvis_config.json : chaque phrase est gardée dans jarvis_phrases.jsonl
    # (pour entraîner un classifieur). Désactivé par défaut : rien de ce que tu dis n'est écrit sur le disque.
    try:
        journal_phrases.noter(texte_utilisateur,
                              "discord" if DISCORD_SINK.get() is not None else ("mobile" if mobile_ws else canal),
                              _charger_config().get("garder_phrases", False))
    except Exception as _e_phrase:  # le journal ne doit jamais empêcher de répondre
        print(f"[PHRASES] {_e_phrase!r}")

    # ── Quitter Bramio ────────────────────────────────────────────────────
    # Depuis que fermer le HUD masque au lieu d'eteindre, il FAUT un autre
    # moyen de sortir. Le menu de la zone de notification en est un, mais
    # Windows 11 range ces icones dans le debordement par defaut : compter
    # dessus seul reviendrait a cacher le bouton d'arret.
    #
    # La phrase doit etre L'ORDRE ET RIEN D'AUTRE. Un premier jet cherchait
    # « jarvis » plus un verbe d'arret quelque part dans le texte, avec une
    # liste noire d'exceptions (pc, navigateur, onglet...). « Bramio, arrete
    # la musique » eteignait alors l'assistant : aucune liste noire ne
    # rattrape tous les objets possibles. On exige donc que la phrase entiere
    # se reduise au verbe et au nom, une fois les formules de politesse
    # retirees. Le moindre complement la fait retomber dans le traitement
    # normal, ou « arrete la musique » a deja son handler.
    import unicodedata as _ud
    _t_quit = "".join(c for c in _ud.normalize("NFD", texte_utilisateur.lower())
                      if _ud.category(c) != "Mn")
    # Ponctuation d'abord : sinon « s'il te plait » garde son apostrophe et
    # echappe au filtre de politesse, qui ne verrait plus qu'un complement.
    _t_quit = re.sub(r"[^\w\s]", " ", _t_quit)
    _t_quit = re.sub(r"\b(s ?il te plait|stp|merci|maintenant|completement|"
                     r"totalement|tout de suite)\b", " ", _t_quit)
    _t_quit = re.sub(r"\s+", " ", _t_quit).strip()
    _ordre_arret = re.match(
        r"^((?:bramio|jarvis) )?(quitte|quitter|ferme|fermer|arrete|arreter|eteins|eteindre|"
        r"eteins toi|coupe)( toi)?( (?:bramio|jarvis))?$", _t_quit)
    if _ordre_arret and re.search("bramio|jarvis", _t_quit):
        await parler(f"Extinction. À bientôt, {nom_utilisateur()}.")
        # Laisser la phrase partir avant de couper le processus.
        async def _sortir():
            await asyncio.sleep(2.5)
            print("[BRAMIO] Extinction demandee par l'utilisateur.")
            try:
                import fond_de_tache
                fond_de_tache.arreter()
            except Exception:
                pass
            os._exit(0)
        asyncio.ensure_future(_sortir())
        return

    if ATTENTE_CONFIRMATION_ORCHESTRATION:
        t = texte_utilisateur.lower()
        _attente = ATTENTE_CONFIRMATION_ORCHESTRATION
        ATTENTE_CONFIRMATION_ORCHESTRATION = None
        _approuve_orch = any(kw in t for kw in ["oui", "vas-y", "vas y", "confirme", "continue quand même",
                                                "continue quand meme", "d'accord", "ok"])
        # Journal de confiance : cable en revue de code (2026-09-18). Seul
        # point ou le serveur voit un oui/non de l'utilisateur sur une action
        # consequente ; les confirmations de desinstallation/envoi de mail se
        # font cote HUD, le serveur n'y voit jamais un refus. Informatif
        # seulement, ne debloque rien (voir confiance.py).
        try:
            import confiance
            await asyncio.to_thread(
                confiance.enregistrer, "orchestration_au_dela_limite", _approuve_orch,
                "%d sous-taches demandees" % _attente["decomposition"]["nombre"])
        except Exception as _e_conf:
            print("[CONFIANCE] journalisation ignoree : %r" % (_e_conf,))
        if _approuve_orch:
            import orchestrateur
            _decomposition = _attente["decomposition"]
            print(f"[ORCHESTRATION] Confirmé par l'utilisateur : {_decomposition['plafonne_a']} "
                 f"sous-tâche(s) sur {_decomposition['nombre']} demandées")
            _resultats = await orchestrateur.executer_sous_taches(
                _decomposition, _attente["texte_original"], demander_ia_isolee)
            await parler(orchestrateur.synthese(_resultats))
        else:
            await parler(f"D'accord {nom_utilisateur()}, j'annule l'orchestration.")
        return

    # ── Confirmation d'une délégation de code ────────────────────────────
    # Plus strict que l'orchestration : « ok » en sous-chaîne validait « look »
    # ou « cookie ». Ici on lance un outil qui ÉCRIT dans un dossier, donc mots
    # entiers seulement. Une demande périmée, ou une phrase qui n'est ni un oui
    # ni un non, est abandonnée SANS avaler le message : il repart au
    # traitement normal.
    if ATTENTE_CONFIRMATION_DELEGATION:
        _att_d = ATTENTE_CONFIRMATION_DELEGATION
        ATTENTE_CONFIRMATION_DELEGATION = None
        _perimee = _maintenant() - _att_d["ts"] > DELEGATION_VALIDITE_CONFIRMATION
        _oui_d = bool(_OUI_DELEGATION.search(texte_utilisateur))
        _non_d = bool(_NON_DELEGATION.search(texte_utilisateur))
        if not _perimee and (_oui_d or _non_d):
            _approuve_d = _oui_d and not _non_d
            try:
                import confiance
                await asyncio.to_thread(
                    confiance.enregistrer, "delegation_code", _approuve_d,
                    "projet %s" % _att_d["nom"])
            except Exception as _e_conf_d:
                print("[CONFIANCE] journalisation ignoree : %r" % (_e_conf_d,))
            if _approuve_d:
                _ok_d, _refus_d = _demarrer_delegation(_att_d["nom"], _att_d["chemin"], _att_d["tache"])
                await parler("C'est parti. Je te préviens quand c'est fini."
                             if _ok_d else f"Je ne peux pas lancer ça : {_refus_d}.")
            else:
                await parler(f"D'accord {nom_utilisateur()}, je ne lance rien.")
            return

    # ── Confirmation d'une action sensible (mêmes règles que ci-dessus) ──
    # Un « oui » qui ne dit QUE oui : « lance la musique » contient « lance »
    # et ne doit pas désarmer l'alarme en passant.
    if ATTENTE_CONFIRMATION_ACTION:
        _att_a = ATTENTE_CONFIRMATION_ACTION
        ATTENTE_CONFIRMATION_ACTION = None
        _perimee_a = _maintenant() - _att_a["ts"] > DELEGATION_VALIDITE_CONFIRMATION
        _reste_a = re.sub(r"[\W_]+", " ", _OUI_DELEGATION.sub(" ", texte_utilisateur)).lower().split()
        _oui_a = (bool(_OUI_DELEGATION.search(texte_utilisateur))
                  and all(m in ("bramio", "jarvis", "stp", "merci") for m in _reste_a))
        _non_a = bool(_NON_DELEGATION.search(texte_utilisateur))
        if not _perimee_a and (_oui_a or _non_a):
            if _oui_a and not _non_a:
                try:
                    await parler(await asyncio.to_thread(_att_a["executer"]))
                except Exception as _e_act:
                    await parler(f"Échec : {_e_act}")
            else:
                await parler(f"D'accord {nom_utilisateur()}, je n'y touche pas.")
            return

    if ATTENTE_CREATION_PROMPT:
        t = texte_utilisateur.lower()
        if any(kw in t for kw in ["annule", "annuler", "stop", "quitte", "quitter", "non"]):
            ATTENTE_CREATION_PROMPT = False
            await parler("D'accord, j'annule la création du prompt.")
            return

        ATTENTE_CREATION_PROMPT = False
        await parler("J'écris le prompt détaillé, deux secondes.")
        asyncio.create_task(generer_prompt_special(texte_utilisateur))
        return

    if ATTENTE_SUJET_SITE:
        t = texte_utilisateur.lower()
        if any(kw in t for kw in ["annule", "annuler", "stop", "quitte", "quitter", "non"]):
            ATTENTE_SUJET_SITE = False
            await parler("D'accord, j'annule la création du site internet.")
            return

        ATTENTE_SUJET_SITE = False
        PROMPT_EN_ATTENTE = texte_utilisateur

        ATTENTE_CHOIX_MODELE_SITE = True
        available_models = []
        if gemini_actif: available_models.append("gemini")
        if anthropic_client: available_models.append("claude")
        if groq_client: available_models.append("groq")
        if mistral_client: available_models.append("mistral")
        if grok_client: available_models.append("grok")
        if openai_client: available_models.append("openai")

        await parler("Avec quel modèle d'IA veux-tu que je crée ton site internet ?")
        if CONNECTED_CLIENTS:
            await asyncio.gather(*[ws.send(json.dumps({
                "type": "ask_website_model",
                "prompt": texte_utilisateur,
                "available_models": available_models
            })) for ws in CONNECTED_CLIENTS], return_exceptions=True)
        return

    if ATTENTE_SUJET_MUSIQUE:
        t = texte_utilisateur.lower()
        if any(kw in t for kw in ["annule", "annuler", "stop", "quitte", "quitter", "non"]):
            ATTENTE_SUJET_MUSIQUE = False
            MUSIQUE_GENRE_EN_ATTENTE = None
            await parler("D'accord, j'annule la composition musicale.")
            return

        ATTENTE_SUJET_MUSIQUE = False
        if MUSIQUE_GENRE_EN_ATTENTE:
            _genre_detecte = MUSIQUE_GENRE_EN_ATTENTE
            MUSIQUE_GENRE_EN_ATTENTE = None
            _labels = {"rap": "rap", "chanson": "chanson", "slam": "slam", "reggae": "reggae", "metal": "métal", "pop": "pop", "blues": "blues", "rock": "rock", "electro": "électro"}
            _label = _labels.get(_genre_detecte, _genre_detecte)
            await parler(f"OK, je te compose un {_label} là-dessus...")
            try:
                if _jarvis_music_instance is None:
                    from jarvis_music import JarvisMusic as _JarvisMusic
                    _jarvis_music_instance = _JarvisMusic()
                loop = asyncio.get_event_loop()
                _texte_musique = await loop.run_in_executor(
                    None,
                    lambda: _jarvis_music_instance.generer(theme=texte_utilisateur, genre=_genre_detecte)
                )
                await parler(_texte_musique)
            except Exception as e:
                print(f"[JARVIS_MUSIC] Erreur : {e}")
                await parler(f"Désolé {nom_utilisateur()}, je n'ai pas réussi à composer ce {_label}.")
        else:
            await parler("OK, je compose et je te chante ça...")
            success = await generer_et_chanter_musique("chanson sur " + texte_utilisateur)
            if not success:
                await parler("Désolé, mon module musical a rencontré une petite erreur.")
        return

    if ATTENTE_CHOIX_MODELE_IMAGE:
        t = texte_utilisateur.lower()
        if "gemini" in t or "google" in t or "imagen" in t:
            ATTENTE_CHOIX_MODELE_IMAGE = False
            await parler("Compris, je lance la génération avec Gemini.")
            if CONNECTED_CLIENTS:
                await asyncio.gather(*[ws.send(json.dumps({"type": "close_image_model_selector"})) for ws in CONNECTED_CLIENTS], return_exceptions=True)
                await asyncio.gather(*[ws.send(json.dumps({"type": "generation_loading", "media_type": "image"})) for ws in CONNECTED_CLIENTS], return_exceptions=True)
            result_img = await generer_image_xai(PROMPT_EN_ATTENTE, force_model="gemini")
            await handle_image_result_global(result_img, PROMPT_EN_ATTENTE)
            return
        elif "grok" in t or "xai" in t or "twitter" in t:
            ATTENTE_CHOIX_MODELE_IMAGE = False
            await parler("Compris, je lance la génération avec xAI Grok.")
            if CONNECTED_CLIENTS:
                await asyncio.gather(*[ws.send(json.dumps({"type": "close_image_model_selector"})) for ws in CONNECTED_CLIENTS], return_exceptions=True)
                await asyncio.gather(*[ws.send(json.dumps({"type": "generation_loading", "media_type": "image"})) for ws in CONNECTED_CLIENTS], return_exceptions=True)
            result_img = await generer_image_xai(PROMPT_EN_ATTENTE, force_model="grok")
            await handle_image_result_global(result_img, PROMPT_EN_ATTENTE)
            return
        elif "chatgpt" in t or "openai" in t or "gpt-image" in t or "gpt image" in t or "dall-e" in t or "dall e" in t or "dalle" in t:
            ATTENTE_CHOIX_MODELE_IMAGE = False
            await parler("Compris, je lance la génération avec ChatGPT.")
            if CONNECTED_CLIENTS:
                await asyncio.gather(*[ws.send(json.dumps({"type": "close_image_model_selector"})) for ws in CONNECTED_CLIENTS], return_exceptions=True)
                await asyncio.gather(*[ws.send(json.dumps({"type": "generation_loading", "media_type": "image"})) for ws in CONNECTED_CLIENTS], return_exceptions=True)
            result_img = await generer_image_xai(PROMPT_EN_ATTENTE, force_model="openai")
            await handle_image_result_global(result_img, PROMPT_EN_ATTENTE)
            return
        elif any(keyword in t for keyword in ["annule", "annuler", "stop", "quitte", "quitter", "non"]):
            ATTENTE_CHOIX_MODELE_IMAGE = False
            await parler("Génération d'image annulée.")
            if CONNECTED_CLIENTS:
                await asyncio.gather(*[ws.send(json.dumps({"type": "close_image_model_selector"})) for ws in CONNECTED_CLIENTS], return_exceptions=True)
            return
        else:
            await parler("Je n'ai pas compris le modèle. Dis 'Gemini', 'Grok', ou 'ChatGPT', ou clique sur les boutons à l'écran.")
            return

    if ATTENTE_CHOIX_MODELE_SITE:
        t = texte_utilisateur.lower()
        if any(keyword in t for keyword in ["crée un site", "cree un site", "créer un site", "creer un site", "fais un site", "crée moi un site", "cree moi un site", "génère un site", "genere un site"]):
            # L'utilisateur redemande à créer un site au lieu de répondre par le modèle
            ATTENTE_CHOIX_MODELE_SITE = False
            # On laisse le flux continuer pour qu'il retombe sur l'interception plus bas
            pass
        elif "gemini" in t or "google" in t:
            ATTENTE_CHOIX_MODELE_SITE = False
            MODELE_SITE_CHOISI = "gemini"
        elif "claude" in t or "anthropic" in t:
            ATTENTE_CHOIX_MODELE_SITE = False
            MODELE_SITE_CHOISI = "claude"
        elif "groq" in t or "llama" in t:
            ATTENTE_CHOIX_MODELE_SITE = False
            MODELE_SITE_CHOISI = "groq"
        elif "mistral" in t:
            ATTENTE_CHOIX_MODELE_SITE = False
            MODELE_SITE_CHOISI = "mistral"
        elif "grok" in t or "xai" in t or "twitter" in t:
            ATTENTE_CHOIX_MODELE_SITE = False
            MODELE_SITE_CHOISI = "grok"
        elif "chatgpt" in t or "openai" in t or "chat gpt" in t:
            ATTENTE_CHOIX_MODELE_SITE = False
            MODELE_SITE_CHOISI = "openai"
        elif "annule" in t or "arrête" in t or "stop" in t or "laisse tomber" in t:
            ATTENTE_CHOIX_MODELE_SITE = False
            await parler("Création de site internet annulée.")
            if CONNECTED_CLIENTS:
                await asyncio.gather(*[ws.send(json.dumps({"type": "close_website_model_selector"})) for ws in CONNECTED_CLIENTS], return_exceptions=True)
            return
        else:
            await parler("Je n'ai pas compris le modèle. Dis le nom de l'agent ou clique sur les boutons à l'écran.")
            return

        # Si un modèle de site a été choisi, on demande maintenant le modèle d'image
        if MODELE_SITE_CHOISI:
            if CONNECTED_CLIENTS:
                await asyncio.gather(*[ws.send(json.dumps({"type": "close_website_model_selector"})) for ws in CONNECTED_CLIENTS], return_exceptions=True)
            ATTENTE_CHOIX_MODELE_IMAGE_SITE = True
            await parler("Et avec quel modèle veux-tu que je génère les images du site ?")
            if CONNECTED_CLIENTS:
                await asyncio.gather(*[ws.send(json.dumps({"type": "ask_image_model"})) for ws in CONNECTED_CLIENTS], return_exceptions=True)
            return

    if ATTENTE_CHOIX_MODELE_IMAGE_SITE:
        t = texte_utilisateur.lower()
        if "gemini" in t or "google" in t or "imagen" in t:
            ATTENTE_CHOIX_MODELE_IMAGE_SITE = False
            if CONNECTED_CLIENTS:
                await asyncio.gather(*[ws.send(json.dumps({"type": "close_image_model_selector"})) for ws in CONNECTED_CLIENTS], return_exceptions=True)
            asyncio.create_task(generer_site_web(PROMPT_EN_ATTENTE, MODELE_SITE_CHOISI, image_model="gemini"))
            return
        elif "grok" in t or "xai" in t or "twitter" in t:
            ATTENTE_CHOIX_MODELE_IMAGE_SITE = False
            if CONNECTED_CLIENTS:
                await asyncio.gather(*[ws.send(json.dumps({"type": "close_image_model_selector"})) for ws in CONNECTED_CLIENTS], return_exceptions=True)
            asyncio.create_task(generer_site_web(PROMPT_EN_ATTENTE, MODELE_SITE_CHOISI, image_model="grok"))
            return
        elif "chatgpt" in t or "openai" in t or "gpt-image" in t or "gpt image" in t or "dall-e" in t or "dall e" in t or "dalle" in t:
            ATTENTE_CHOIX_MODELE_IMAGE_SITE = False
            if CONNECTED_CLIENTS:
                await asyncio.gather(*[ws.send(json.dumps({"type": "close_image_model_selector"})) for ws in CONNECTED_CLIENTS], return_exceptions=True)
            asyncio.create_task(generer_site_web(PROMPT_EN_ATTENTE, MODELE_SITE_CHOISI, image_model="openai"))
            return
        elif any(keyword in t for keyword in ["annule", "annuler", "stop", "quitte", "quitter", "non"]):
            ATTENTE_CHOIX_MODELE_IMAGE_SITE = False
            await parler("Génération de site annulée.")
            if CONNECTED_CLIENTS:
                await asyncio.gather(*[ws.send(json.dumps({"type": "close_image_model_selector"})) for ws in CONNECTED_CLIENTS], return_exceptions=True)
            return
        else:
            await parler("Je n'ai pas compris le modèle d'image. Dis 'Gemini', 'Grok', ou 'ChatGPT', ou clique sur les boutons à l'écran.")
            return

    # ── Mode révision (quiz Pronote, revisions.py) ───────────────────────
    # AVANT la chaîne de mots-clés : pendant un quiz, la réponse « -3 »
    # partirait au calcul local et « salut » aux réponses toutes faites.
    # Question, correction et score viennent de revisions.py, PAS du modèle
    # de chat (testé le 28/09 : il comptait faux une bonne réponse et
    # sautait des questions).
    import revisions
    import professeur
    if revisions.quiz_actif() and revisions.reconnait_arret(texte_utilisateur):
        revisions.arreter()
        send_web_broadcast_sync({"action": "quiz", "arret": True})
        await parler(f"Révision arrêtée, {nom_utilisateur()}. Dis « reprends la révision » pour continuer plus tard.")
        return
    _texte_quiz = None
    # Mode Professeur (professeur.py) : quiz sur un sujet libre, petit cours, erreurs à revoir, reprise.
    # Avant « fais-moi réviser » : « interroge-moi sur les fractions » y serait devenu le quiz Pronote.
    _demande_prof = professeur.reconnait(texte_utilisateur)
    if _demande_prof:
        import catalogue as _cat_prof
        if not _cat_prof.action_autorisee("get_revisions"):
            await parler(_cat_prof.refus("get_revisions"))
            return
        _tache_prof = asyncio.ensure_future(professeur.lancer(_demande_prof, demander_ia_isolee))
        if not (await asyncio.wait({_tache_prof}, timeout=3))[0]:
            await parler(f"Je prépare ça, {nom_utilisateur()}, quelques secondes.")
        _texte_quiz, _raison_prof = await _tache_prof
        if not _texte_quiz:
            await parler(f"Pas possible pour l'instant, {nom_utilisateur()} : {_raison_prof}.")
            return
    elif revisions.reconnait_demande(texte_utilisateur):
        import catalogue as _cat_rev
        if not _cat_rev.action_autorisee("get_revisions"):
            await parler(_cat_rev.refus("get_revisions"))
            return
        # Un quiz absent se génère à la volée par le cerveau en ligne (quelques secondes, 1.4) ;
        # qwen-moe en local (2 à 4 minutes) reste le secours, et prépare toujours ceux du soir.
        _boucle_quiz = asyncio.get_running_loop()

        def _appel_quiz(messages):
            try:
                _brut = asyncio.run_coroutine_threadsafe(
                    demander_ia_isolee("\n\n".join(m["content"] for m in messages)), _boucle_quiz).result(timeout=90)
                return professeur._json(_brut)
            except Exception as _e_rapide:
                print(f"[REVISIONS] cerveau en ligne indisponible ({_e_rapide!r}) : modèle local")
                return revisions._ollama(messages)

        _tache_quiz = asyncio.ensure_future(asyncio.to_thread(revisions.quiz_pour, texte_utilisateur,
                                                               appel_modele=_appel_quiz))
        if not (await asyncio.wait({_tache_quiz}, timeout=3))[0]:
            await parler(f"Je prépare le quiz, {nom_utilisateur()}, quelques secondes.")
        _quiz, _raison_quiz = await _tache_quiz
        if not _quiz:
            await parler(f"Pas de révision possible, {nom_utilisateur()} : {_raison_quiz}.")
            return
        _texte_quiz = revisions.demarrer(_quiz)
    elif revisions.quiz_actif():
        _texte_quiz = await asyncio.to_thread(revisions.repondre, texte_utilisateur)
    if _texte_quiz:
        _ecran_quiz = revisions.ecran()
        if _ecran_quiz:
            send_web_broadcast_sync({"action": "quiz", **_ecran_quiz})
        if mobile_ws and not target_pc:
            _skip_pc_audio = True
        await parler(_texte_quiz)
        _skip_pc_audio = False
        return

    t = texte_utilisateur.lower()
    # INTERCEPTION DE LA DEMANDE DE CRÉATION DE PROMPT
    if ("prompt" in t or "prompte" in t) and any(kw in t for kw in ["crée", "cree", "créer", "creer", "génère", "genere", "fais", "rédige", "redige", "faire", "concevoir"]):
        if len(texte_utilisateur.split()) < 6:
            ATTENTE_CREATION_PROMPT = True
            await parler("Quel genre de prompt veux-tu que je crée ?")
            return

        await parler("J'écris le prompt détaillé, deux secondes.")
        asyncio.create_task(generer_prompt_special(texte_utilisateur))
        return

    # INTERCEPTION DE LA DEMANDE DE CRÉATION DE SITE WEB
    if any(keyword in t for keyword in ["crée un site", "cree un site", "créer un site", "creer un site", "fais un site", "crée moi un site", "cree moi un site", "génère un site", "genere un site"]):
        if len(texte_utilisateur.split()) < 6:
            ATTENTE_SUJET_SITE = True
            await parler("Quel genre de site internet veux-tu que je crée ?")
            return

        ATTENTE_CHOIX_MODELE_SITE = True
        PROMPT_EN_ATTENTE = texte_utilisateur

        available_models = []
        if gemini_actif: available_models.append("gemini")
        if anthropic_client: available_models.append("claude")
        if groq_client: available_models.append("groq")
        if mistral_client: available_models.append("mistral")
        if grok_client: available_models.append("grok")
        if openai_client: available_models.append("openai")

        await parler(f"Avec quel modèle d'IA veux tu que je crée ton site internet ?")
        if CONNECTED_CLIENTS:
            await asyncio.gather(*[ws.send(json.dumps({
                "type": "ask_website_model",
                "prompt": texte_utilisateur,
                "available_models": available_models
            })) for ws in CONNECTED_CLIENTS], return_exceptions=True)
        return

    # INTERCEPTION DE LA DEMANDE DE CRÉATION DE MUSIQUE / CHANT
    t = texte_utilisateur.lower()
    if any(keyword in t for keyword in ["crée une musique", "cree une musique", "crée une chanson", "cree une chanson", "génère une musique", "genere une musique", "génère une chanson", "genere une chanson", "chante une chanson", "chante-moi une chanson", "chante-moi un morceau"]):
        if len(texte_utilisateur.split()) < 6:
            ATTENTE_SUJET_MUSIQUE = True
            await parler("Sur quel thème veux-tu que je compose cette musique ?")
            return

        await parler("OK, je compose et je te chante ça...")
        success = await generer_et_chanter_musique(texte_utilisateur)
        if success:
            return
        else:
            await parler(f"Désolé {nom_utilisateur()}, mon module musical a rencontré une petite erreur. Je repasse sur le mode standard.")

    # ── COMMANDES VOCALES MUSIQUE MULTI-GENRES (jarvis_music.py) ─────────────
    # Triggers genre RAP
    _triggers_rap = [
        "rappe-moi", "fais-moi un rap", "fais moi un rap", "crée un rap", "cree un rap",
        "génère un rap", "genere un rap", "compose un rap", "un rap sur",
        "fais du rap", "balance un rap", "balance-moi un rap",
        "pose un couplet", "envoie un couplet", "un couplet sur",
    ]
    # Triggers genre CHANSON
    _triggers_chanson = [
        "compose-moi une chanson", "compose moi une chanson",
        "fais-moi une chanson", "fais moi une chanson",
        "écris une chanson", "ecris une chanson",
        "crée une chanson française", "cree une chanson francaise",
        "une chanson sur", "chansonne",
    ]
    # Triggers genre SLAM
    _triggers_slam = [
        "fais-moi un slam", "fais moi un slam", "crée un slam", "cree un slam",
        "génère un slam", "genere un slam", "compose un slam", "un slam sur",
        "écris un poème", "ecris un poeme", "un spoken word",
    ]
    # Triggers genre REGGAE
    _triggers_reggae = [
        "fais-moi un reggae", "fais moi un reggae", "crée un reggae", "cree un reggae",
        "un reggae sur", "chante du reggae", "compose un reggae",
    ]
    # Triggers genre METAL
    _triggers_metal = [
        "fais-moi du metal", "fais moi du metal", "crée du metal", "cree du metal",
        "un metal sur", "chante du metal", "compose du metal",
        "fais-moi du hard rock", "fais moi du hard rock",
    ]
    # Triggers genre POP
    _triggers_pop = [
        "fais-moi une pop", "fais moi une pop", "crée une pop", "cree une pop",
        "compose une chanson pop", "une chanson pop sur", "fais du pop",
    ]
    # Triggers genre BLUES
    _triggers_blues = [
        "fais-moi du blues", "fais moi du blues", "crée du blues", "cree du blues",
        "un blues sur", "chante du blues", "compose du blues",
    ]
    # Triggers genre ROCK
    _triggers_rock = [
        "fais-moi du rock", "fais moi du rock", "crée du rock", "cree du rock",
        "un rock sur", "chante du rock", "compose du rock", "balance du rock",
    ]
    # Triggers genre ELECTRO
    _triggers_electro = [
        "fais-moi de l'électro", "fais moi de l electro", "crée de l'électro", "cree de l electro",
        "un track electro", "un track sur", "compose de l'électro", "compose de l electro",
        "fais-moi un track", "fais moi un track", "balance un track",
    ]

    _MAP_GENRE_TRIGGERS = [
        ("rap",     _triggers_rap),
        ("chanson", _triggers_chanson),
        ("slam",    _triggers_slam),
        ("reggae",  _triggers_reggae),
        ("metal",   _triggers_metal),
        ("pop",     _triggers_pop),
        ("blues",   _triggers_blues),
        ("rock",    _triggers_rock),
        ("electro", _triggers_electro),
    ]

    _genre_detecte = None
    for _genre_nom, _genre_triggers in _MAP_GENRE_TRIGGERS:
        if any(kw in t for kw in _genre_triggers):
            _genre_detecte = _genre_nom
            break

    if _genre_detecte and _JARVIS_MUSIC_OK:
        _labels = {"rap": "rap", "chanson": "chanson", "slam": "slam",
                   "reggae": "reggae", "metal": "métal", "pop": "pop",
                   "blues": "blues", "rock": "rock", "electro": "électro"}
        _label = _labels.get(_genre_detecte, _genre_detecte)

        # Extraction du thème : on retire le trigger du texte
        _theme_brut = texte_utilisateur.lower()
        for _kw in [kw for _, tlist in _MAP_GENRE_TRIGGERS for kw in tlist]:
            _theme_brut = _theme_brut.replace(_kw, " ").strip()

        # Nettoyage des mots parasites
        for _parasite in ["bramio", "jarvis", "s'il te plait", "s'il te plaît", "stp"]:
            _theme_brut = _theme_brut.replace(_parasite, " ").strip()

        _theme_brut = _theme_brut.strip(" ,.:!?")

        if not _theme_brut or _theme_brut in ["sur", "de", "pour"]:
            ATTENTE_SUJET_MUSIQUE = True
            MUSIQUE_GENRE_EN_ATTENTE = _genre_detecte
            await parler(f"Sur quel thème veux-tu que je te fasse ce {_label} ?")
            return

        await parler(f"OK, je te compose un {_label}...")
        try:
            if _jarvis_music_instance is None:
                _jarvis_music_instance = _JarvisMusic()
            # Génération en thread pour ne pas bloquer la boucle async
            loop = asyncio.get_event_loop()
            _texte_musique = await loop.run_in_executor(
                None,
                lambda: _jarvis_music_instance.generer(theme=_theme_brut, genre=_genre_detecte)
            )
            # Lecture TTS via parler() pour rester dans le flux audio Bramio
            await parler(_texte_musique)
            return
        except Exception as _e_music:
            print(f"[JARVIS_MUSIC] Erreur : {_e_music}")
            await parler(f"Désolé {nom_utilisateur()}, je n'ai pas réussi à composer ce {_label}. Je repasse en mode standard.")
    elif _genre_detecte and not _JARVIS_MUSIC_OK:
        await parler(f"Désolé {nom_utilisateur()}, le module musical multi-genres n'est pas disponible. Vérifiez que jarvis_music.py est bien présent.")
        return
    # ── FIN COMMANDES MUSIQUE MULTI-GENRES ───────────────────────────────────

    # ── Tâche différée « cette nuit » (mission B1/B2) ────────────────────
    # Capacité avancée, désactivée par défaut : le gate est vérifié AVANT
    # même de regarder le texte, pour qu'une installation qui n'a rien
    # choisi n'ait aucun changement de comportement.
    #
    # `reponse` n'existe pas encore ici (sa première affectation, plus bas,
    # est inconditionnelle et écraserait tout ce qu'on y mettrait) — comme
    # les autres interceptions précoces de cette fonction (quitter Bramio,
    # crée un site...), ce bloc répond et sort directement, sans passer
    # par la variable `reponse`.
    import catalogue as _catalogue_nuit
    if _catalogue_nuit.action_autorisee("tache_nocturne"):
        _t_nuit = texte_utilisateur.lower()
        # « termine(-la) à 8h », « d'ici 8h30 », « avant 8h » — mission E :
        # une échéance déclenche le raffinement itératif, pas juste une
        # attente avant de commencer (ça, c'est `heure`, sémantique inverse).
        _m_echeance = re.search(
            r"(?:termine(?:[- ]?(?:la|le))?\s*à|d'ici|avant)\s*(\d{1,2})\s*h\s*(\d{2})?",
            _t_nuit)
        _echeance = None
        if _m_echeance:
            _hh = int(_m_echeance.group(1))
            _mm = int(_m_echeance.group(2) or 0)
            if 0 <= _hh <= 23 and 0 <= _mm <= 59:
                _echeance = "%02d:%02d" % (_hh, _mm)

        _a_marqueur_nuit = ("cette nuit" in _t_nuit or "pendant que je dors" in _t_nuit
                            or _echeance is not None)
        _verbe_tache = any(v in _t_nuit for v in
                           ["fais", "traite", "analyse", "génère", "genere",
                            "prépare", "prepare", "cherche", "résume", "resume",
                            "réfléchis", "reflechis"])
        _est_rappel = "rappelle" in _t_nuit or "rappel" in _t_nuit
        if _a_marqueur_nuit and _verbe_tache and not _est_rappel:
            import taches_nocturnes
            _description = re.sub(
                r"\s*,?\s*(cette nuit|pendant que je dors|"
                r"(?:termine(?:[- ]?(?:la|le))?\s*à|d'ici|avant)\s*\d{1,2}\s*h\s*\d{0,2})\s*",
                " ", texte_utilisateur, flags=re.IGNORECASE).strip()
            _description = re.sub(r"\s+", " ", _description).strip(" ,.")
            if len(_description.split()) < 3:
                await parler(f"D'accord {nom_utilisateur()}, mais qu'est-ce que je dois faire "
                            "exactement ? Précise la tâche.")
            else:
                _id_tache = taches_nocturnes.mettre_en_file(
                    _description, source=CANAL_COURANT.get(), echeance=_echeance)
                print(f"[NOCTURNE] Mise en file : {_id_tache} — {_description!r} — échéance={_echeance}")
                if _echeance:
                    await parler(f"C'est noté, {nom_utilisateur()}. J'y réfléchis et je peaufine "
                                f"la réponse jusqu'à {_echeance}. Aucune action irréversible ne "
                                "sera prise sans votre validation.")
                else:
                    await parler(f"C'est noté, {nom_utilisateur()}. Je m'en occupe cette nuit "
                                "et je vous dirai au réveil. Aucune action irréversible ne sera "
                                "prise sans votre validation.")
            return

    # TENTATIVE DE RÉSOLUTION LOCALE (Commandes, Math, Français, etc.)
    #
    # Ces resolveurs s'accrochent a des mots-cles. Sur une commande vocale
    # courte, c'est parfait et instantane. Sur une question TAPEE et longue,
    # c'est un piege : « Ecris une fonction Python qui INVERSE un dictionnaire
    # en gerant les valeurs dupliquees, avec un test » a ete happe par
    # extras_avancees, qui a renvoye la phrase ecrite a l'envers. Le modele
    # n'a jamais ete consulte.
    #
    # Sur le canal ecrit, une demande longue part donc directement au modele.
    # ponytail: seuil de longueur, grossier mais suffisant — personne ne tape
    # 90 caracteres pour demander l'heure. A remplacer par un vrai routage
    # d'intention le jour ou un outil devra repondre a une demande longue.
    _demande_longue_tapee = (CANAL_COURANT.get() == "texte"
                             and len(texte_utilisateur) > 90)
    if _demande_longue_tapee:
        print("[CERVEAU] Demande ecrite longue (%d car.) : chaine d'outils "
              "court-circuitee, direction le modele." % len(texte_utilisateur))

    # registre tools/ : pc_controle(5) — AVANT les commandes locales, dont le
    # filet final « ouvre X inconnu » et la recherche YouTube sur « mets ...
    # youtube » avalaient « ouvre gmail » ou « mets youtube en plein ecran ».
    reponse = None
    # « Où en est Paperclip ? » — avant les outils et le filet « ouvre X » :
    # Paperclip est un nom propre qu'un filet prendrait pour une appli.
    # Lecture seule de l'API locale, sous la garde du suivi des agents.
    import paperclip_suivi
    if paperclip_suivi.reconnait_demande(texte_utilisateur):
        import catalogue as _cat_pc
        if not _cat_pc.action_autorisee("get_agents"):
            reponse = _cat_pc.refus("get_agents")
        else:
            _etat_pc = await asyncio.to_thread(paperclip_suivi.etat)
            reponse = paperclip_suivi.phrase(_etat_pc, nom_utilisateur())
    # Éclairage RGB du PC (Prisme, 2026-10-17) : la phrase doit dire « RGB » (ou un
    # ordre à « Prisme ») ; « éteins la lumière » reste à la domotique Home Assistant.
    if not reponse:
        import rgb_prisme
        _rgb = rgb_prisme.detecter(texte_utilisateur)
        if _rgb:
            import catalogue as _cat_rgb
            if not _cat_rgb.action_autorisee("prisme_rgb"):
                reponse = _cat_rgb.refus("prisme_rgb")
            else:
                _ok_rgb, _ph_rgb = await asyncio.to_thread(rgb_prisme.executer, _rgb)
                reponse = f"{_ph_rgb[0].upper()}{_ph_rgb[1:]}, {nom_utilisateur()}."
    # « Mission : … » lance la boucle d'agent sans passer par le cerveau : celui-ci
    # peut ignorer l'action tache_agent (constaté via OmniRoute le 22/10/2026).
    if not reponse:
        import agent_taches
        _mission = agent_taches.extraire_mission(texte_utilisateur)
        if _mission:
            import catalogue as _cat_ta
            if not _cat_ta.action_autorisee("tache_agent"):
                reponse = _cat_ta.refus("tache_agent")
            else:
                _ok_ta, _refus_ta = _demarrer_tache_agent(_mission)
                reponse = (f"Mission reçue, {nom_utilisateur()}. Je vous préviens quand c'est fait."
                           if _ok_ta else f"Pas maintenant, {nom_utilisateur()} : {_refus_ta}.")
    # Depuis Discord ou le telephone, personne ne voit l'ecran : taper au
    # clavier (dans un terminal, peut-etre) ou envoyer le presse-papiers
    # (un mot de passe copie) attend un « oui ».
    if not reponse and _TOOLS_OK and not _demande_longue_tapee and (mobile_ws is not None or DISCORD_SINK.get() is not None):
        try:
            from tools import pc_controle as _pc_dist
            _intention = _pc_dist.interpreter(texte_utilisateur)
        except Exception:
            _intention = None
        if _intention and _intention[0] in _pc_dist.A_CONFIRMER_A_DISTANCE:
            await _demander_confirmation_action(
                _pc_dist.A_CONFIRMER_A_DISTANCE[_intention[0]],
                lambda: _pc_dist.executer(*_intention))
            return
    if not reponse and _TOOLS_OK and not _demande_longue_tapee:
        reponse = await tools.resoudre_async(texte_utilisateur, jusqua=9)
        from tools import pc_controle as _pc
        if _pc.proposition:  # « Je ferme Chrome, avec tous ses onglets ? » : le « oui » qui suit le ferme
            _exes, _pc.proposition = _pc.proposition, None
            ATTENTE_CONFIRMATION_ACTION = {"libelle": reponse, "ts": _maintenant(), "executer": lambda: _pc.fermer_navigateurs(_exes)}
    if not reponse and not _demande_longue_tapee:
        reponse = await resoudre_commandes_locales(texte_utilisateur)
    # registre tools/ : infos_systeme(20)
    if not reponse and _TOOLS_OK and not _demande_longue_tapee: reponse = await tools.resoudre_async(texte_utilisateur, jusqua=29)
    # math(30) reste ici (plus d'eval() : calcul_sur, commit 03a3e73)
    if not reponse and not _demande_longue_tapee: reponse = resoudre_math_localement(texte_utilisateur)
    # registre tools/ : francais(40) conversion(50) traduction(60) globe(70)
    if not reponse and _TOOLS_OK and not _demande_longue_tapee: reponse = await tools.resoudre_async(texte_utilisateur, depuis=31, jusqua=79)
    if not reponse and not _demande_longue_tapee: reponse = await resoudre_extras_locaux(texte_utilisateur)
    # registre tools/ : extras_avancees(90) outils_boite(100) web_change(110)
    if not reponse and _TOOLS_OK and not _demande_longue_tapee: reponse = await tools.resoudre_async(texte_utilisateur, depuis=81)
    if not reponse and _EMAIL_HUB_OK:
        try:
            reponse = await asyncio.get_event_loop().run_in_executor(None, email_hub.resoudre_mail, texte_utilisateur)
        except Exception as _e_mail_call:
            print(f"[EMAIL_HUB] Erreur relève mail : {_e_mail_call}")

    # JUGE (« juge-moi » / « arrête de me juger ») : avant la caméra, dont les mots-clés (« la cam ») sont larges
    if not reponse:
        import juge
        _cmd_juge = juge.commande(texte_utilisateur)
        if _cmd_juge is not None:
            reponse = _juge_basculer(_cmd_juge)

    # VISION (Regarde mon écran)
    if not reponse:
        t = texte_utilisateur.lower()
        # Compare sans accents : « regarde mon ecran » (voix, clavier) partait
        # au modele, qui ne voit rien. Constate au banc d'essai du 24/09.
        _vision_kw = ["regarde mon ecran", "analyse mon ecran", "vois tu mon ecran", "vois-tu mon ecran",
                      "qu'est-ce qu'il y a sur mon ecran", "qu'est ce qu'il y a sur mon ecran",
                      "ce qu'il y a sur mon ecran", "ecrit sur mon ecran", "lis mon ecran", "lis l'ecran",
                      "regarde l'ecran", "tu vois mon ecran", "resume la page", "resume cette page",
                      "lis la page", "lis cette page", "ce que je regarde", "regarde ce que je fais"]
        if any(k in _sa(t) for k in _vision_kw):
            await parler("Attends, je regarde...")
            img_b64 = await request_screen_capture()
            if not img_b64:
                # Pas de HUD connecte (ou partage refuse) : Bramio tourne sur ce
                # PC, il peut capturer l'ecran lui-meme.
                img_b64 = await asyncio.to_thread(_capture_ecran_locale_b64)
            if img_b64:
                reponse = await demander_ia_vision(texte_utilisateur, img_b64)
            else:
                reponse = "J'arrive pas à voir ton écran. Vérifie que t'as cliqué sur « Activer la vision » dans l'interface et autorisé le partage."

        # CAMERA (Lance la caméra / Analyse visuelle / Objets / Tenue)
        camera_keywords = [
            # Caméra générale (avec ET sans accents pour la reconnaissance vocale)
            "lance la caméra", "lance la camera",
            "ouvre la caméra", "ouvre la camera",
            "regarde avec la caméra", "regarde avec la camera",
            "active la caméra", "active la camera",
            "analyse ce que tu vois", "qu'est-ce que tu vois", "qu'est ce que tu vois",
            "dis-moi ce que tu vois", "dis moi ce que tu vois",
            "regarde ce que je te montre", "regarde ce que je montre",
            "regarde-moi", "regarde moi", "analyse-moi", "analyse moi",
            # Tenue / Vêtements
            "ma tenue", "mes vêtements", "mes vetements",
            "comment je suis habillé", "comment je suis habille",
            "est-ce que ça me va", "est-ce que ca me va",
            "ça me va", "ca me va",
            "qu'est-ce que je porte", "je porte quoi",
            # Objets / Identification
            "c'est quoi ça", "c'est quoi ca", "qu'est-ce que c'est",
            "décris cet objet", "decris cet objet", "c'est quoi cet objet",
            "identifie", "reconnais", "qu'est-ce que je te montre",
            "je te montre", "regarde ça", "regarde ca",
            "tu vois quoi", "dis-moi ce que c'est", "dis moi ce que c'est", "analyse ça", "analyse ca",
            # Webcam
            "webcam", "la cam",
        ]
        # Webcam Plein Écran / Petit format / Arrêt
        fullscreen_kws = [
            "met la caméra en plein écran", "met la camera en plein ecran",
            "met la webcam en plein écran", "met la webcam en plein ecran",
            "caméra en plein écran", "camera en plein ecran",
            "webcam en plein écran", "webcam en plein ecran",
            "plein écran la caméra", "plein ecran la camera",
            "plein écran la webcam", "plein ecran la webcam",
            "plein écran webcam", "plein ecran webcam",
            "plein écran caméra", "plein ecran camera",
            "caméra en arrière plan", "camera en arrière plan",
            "webcam en arrière plan", "webcam en arrière plan",
            "caméra en arrière-plan", "camera en arrière-plan",
            "webcam en arrière-plan", "webcam en arrière-plan"
        ]

        small_kws = [
            "remets la caméra en petit", "remets la camera en petit",
            "remets la webcam en petit", "remets la webcam en petit",
            "caméra en petit", "camera en petit",
            "webcam en petit", "retire le plein écran",
            "retire le plein ecran", "quitte le plein écran",
            "quitte le plein ecran", "enlève le plein écran",
            "enleve le plein ecran"
        ]

        if any(kw in t for kw in fullscreen_kws) or t in ["webcam", "caméra", "camera"]:
            msg = json.dumps({"type": "open_webcam", "fullscreen": True})
            if CONNECTED_CLIENTS:
                await asyncio.gather(*[ws.send(msg) for ws in CONNECTED_CLIENTS], return_exceptions=True)
            reponse = "J'ai mis ta caméra en plein écran."
        elif any(kw in t for kw in small_kws):
            msg = json.dumps({"type": "open_webcam", "fullscreen": False})
            if CONNECTED_CLIENTS:
                await asyncio.gather(*[ws.send(msg) for ws in CONNECTED_CLIENTS], return_exceptions=True)
            reponse = f"J'ai remis le retour caméra en petit format, {nom_utilisateur()}."
        elif any(kw in t for kw in ["active la caméra", "active la camera", "active la webcam", "ouvre la caméra", "ouvre la camera", "ouvre la webcam", "lance la caméra", "lance la camera", "lance la webcam"]):
            msg = json.dumps({"type": "open_webcam", "fullscreen": False})
            if CONNECTED_CLIENTS:
                await asyncio.gather(*[ws.send(msg) for ws in CONNECTED_CLIENTS], return_exceptions=True)
            reponse = "Caméra activée, regarde en bas à droite de ton écran."
        elif any(kw in t for kw in ["désactive la caméra", "désactive la camera", "désactive la webcam", "desactive la caméra", "desactive la camera", "desactive la webcam", "ferme la caméra", "ferme la camera", "ferme la webcam"]):
            msg = json.dumps({"type": "close_webcam"})
            if CONNECTED_CLIENTS:
                await asyncio.gather(*[ws.send(msg) for ws in CONNECTED_CLIENTS], return_exceptions=True)
            reponse = f"J'ai désactivé le retour de la caméra, {nom_utilisateur()}."
        elif any(keyword in t for keyword in camera_keywords):
            reponse = await jarvis_vision_camera(texte_utilisateur)

    # ── ShadowBroker : avions / navires / satellites proches ────────────
    if not reponse:
        _t_sb = texte_utilisateur.lower()
        if any(k in _t_sb for k in ["avion", "avions", "bateau", "navire", "satellite", "jet", "hélico", "helico", "aéronef", "aeronef"]) \
           and any(k in _t_sb for k in ["proche", "près", "pres", "au-dessus", "au dessus", "autour", "à côté", "a cote", "dans le ciel", "chez moi", "près de moi", "pres de moi"]):
            reponse = await repondre_shadowbroker_proximite(texte_utilisateur)

    # ── Veille du ciel : activation / désactivation vocale ──────────────
    if not reponse:
        _t_sw = texte_utilisateur.lower()
        if any(k in _t_sw for k in ["veille du ciel", "surveille le ciel", "surveillance du ciel", "surveille les avions", "veille aérienne", "veille aerienne"]):
            if any(k in _t_sw for k in ["arrête", "arrete", "désactive", "desactive", "stop", "coupe", "éteins", "eteins"]):
                globals()['SKY_WATCH_ON'] = False
                try:
                    _sauvegarder_config({"sky_watch": False})
                except Exception:
                    pass
                reponse = f"Veille du ciel désactivée, {nom_utilisateur()}."
            else:
                globals()['SKY_WATCH_ON'] = True
                try:
                    _sauvegarder_config({"sky_watch": True})
                except Exception:
                    pass
                reponse = "Veille du ciel activée : je surveille les avions militaires et les jets privés autour de toi."

    # ── Prochain décollage de fusée (à la demande) ──────────────────────
    if not reponse:
        _t_fus = texte_utilisateur.lower()
        if any(k in _t_fus for k in ["prochaine fusée", "prochaine fusee", "prochain décollage", "prochain decollage",
                                     "prochain lancement", "lancement de fusée", "lancement de fusee", "décollage de fusée", "decollage de fusee"]):
            reponse = await prochaine_fusee()

    # ── Presse-papiers intelligent ───────────────────────────────────────
    # Traduire / résumer / expliquer / corriger ce qui vient d'être copié,
    # sans le recoller nulle part. La détection exige DEUX choses (le
    # presse-papiers ET le verbe) : « traduis ça » ne doit pas être
    # détourné vers le presse-papiers — voir presse_papiers.py.
    if not reponse:
        import presse_papiers
        _mode_pp = presse_papiers.reconnaitre_mode(texte_utilisateur)
        if _mode_pp:
            import catalogue as _cat_pp
            if not _cat_pp.action_autorisee("presse_papiers"):
                reponse = _cat_pp.refus("presse_papiers")
            else:
                _prompt_pp, _source_pp, _raison_pp = presse_papiers.preparer(_mode_pp)
                if _raison_pp:
                    reponse = f"Je ne peux pas, {nom_utilisateur()} : {_raison_pp}."
                else:
                    reponse = await demander_ia_isolee(_prompt_pp)
                    # Le texte corrigé RETOURNE dans le presse-papiers :
                    # l'entendre à voix haute ne sert à rien s'il faut le
                    # retaper ensuite.
                    if _mode_pp == "corriger" and reponse:
                        _ok_ecr, _r_ecr = presse_papiers.ecrire(reponse)
                        reponse += ("\n\n(Remis dans le presse-papiers, prêt à coller.)"
                                    if _ok_ecr else
                                    f"\n\n(Je n'ai pas pu le remettre dans le presse-papiers : {_r_ecr}.)")

    # ── Question sur l'emploi du temps (LECTURE) ─────────────────────────
    # Placé AVANT la synchronisation : « quel est mon emploi du temps
    # jeudi » est une question, pas un ordre d'écriture dans Google Agenda.
    #
    # Sans ce routage, la question tombait au modèle, à qui
    # construire_system_prompt affirme « tu AS accès à l'emploi du temps »
    # sans jamais lui passer les données : il répondait des cours et des
    # salles plausibles mais INVENTÉS (des cours et des salles fictifs, en
    # nombre différent de ceux de Pronote). Même famille que les entités
    # fantômes de la domotique :
    # une réponse confiante vaut moins que rien si elle est fausse.
    if not reponse:
        import agenda_scolaire
        _date_edt, _libelle_edt = agenda_scolaire.reconnait_question_emploi_du_temps(
            texte_utilisateur)
        if _date_edt:
            import catalogue as _cat_edt
            if not _cat_edt.action_autorisee("get_agenda_scolaire"):
                reponse = _cat_edt.refus("get_agenda_scolaire")
            else:
                _fiches_edt, _raison_edt = await asyncio.to_thread(
                    agenda_scolaire.cours_du_jour, _date_edt)
                reponse = (
                    f"Je n'ai pas pu lire l'emploi du temps, {nom_utilisateur()} : {_raison_edt}."
                    if _raison_edt else
                    agenda_scolaire.phrase_emploi_du_temps(_libelle_edt, _fiches_edt))

    # ── Emploi du temps vers Google Agenda ───────────────────────────────
    # Deux mots exiges (l'agenda ET un verbe de mise a jour) : « ouvre mon
    # agenda » ne doit pas declencher une ecriture — voir agenda_scolaire.
    if not reponse:
        import agenda_scolaire
        if agenda_scolaire.reconnait_demande(texte_utilisateur):
            import catalogue as _cat_ag2
            if not _cat_ag2.action_autorisee("agenda_scolaire_sync"):
                reponse = _cat_ag2.refus("agenda_scolaire_sync")
            else:
                _cr_ag = await asyncio.to_thread(agenda_scolaire.synchroniser)
                reponse = agenda_scolaire.phrase(_cr_ag)

    # ── Veille de sujets ─────────────────────────────────────────────────
    # « Surveille les annonces AMD » — un contrôle par jour, annoncé au
    # briefing du matin. Placé APRÈS la veille du ciel, qui traite ses
    # propres formulations : sinon « surveille les avions » ouvrirait une
    # veille de presse sur le mot « avions ».
    if not reponse:
        import veille_sujets
        _action_v, _sujet_v = veille_sujets.analyser_demande(texte_utilisateur)
        if _action_v:
            import catalogue as _cat_v
            if not _cat_v.action_autorisee("veille_lister"):
                reponse = _cat_v.refus("veille_lister")
            elif _action_v == "lister":
                _sujets_v = veille_sujets.lister()
                reponse = (f"Je ne surveille aucun sujet pour l'instant, {nom_utilisateur()}."
                           if not _sujets_v else
                           "Je surveille : %s." % ", ".join(s["sujet"] for s in _sujets_v))
            else:
                _ok_v, _raison_v = (veille_sujets.ajouter(_sujet_v) if _action_v == "ajouter"
                                    else veille_sujets.retirer(_sujet_v))
                reponse = (f"C'est noté, {nom_utilisateur()} : {_raison_v}. "
                           "Je vérifie une fois par jour et je vous le dis au briefing."
                           if _ok_v and _action_v == "ajouter"
                           else f"{_raison_v.capitalize()}, {nom_utilisateur()}.")

    # ── « Démonte ce site X » : REA via Claude Code, en arrière-plan ─────
    import catalogue as _catalogue_dem
    if not reponse and _catalogue_dem.action_autorisee("demontage_site"):
        import demontage
        _dem = demontage.detecter(texte_utilisateur)
        if _dem and not _dem["url"]:
            reponse = (f"Donnez-moi l'adresse exacte du site, {nom_utilisateur()}, avec le point : "
                       "par exemple « démonte igloo point inc ».")
        elif _dem:
            _ok_dem, _refus_dem = _demarrer_demontage(_dem["url"], _dem["domaine"])
            reponse = (f"Je démonte {_dem['domaine']}, {nom_utilisateur()}. J'ouvre le site dans un "
                       "navigateur à part et REA analyse son code : comptez quelques minutes, je vous "
                       "préviens quand le rapport est prêt." if _ok_dem
                       else f"Pas maintenant, {nom_utilisateur()} : {_refus_dem}.")

    # ── Délégation de code (missions D1/D2) ──────────────────────────────
    # « Code-moi X dans le projet Y » : le projet doit être NOMMÉ. Sans nom, la
    # phrase reste une conversation ordinaire — « développe ton idée » ne doit
    # pas ouvrir un dialogue de délégation. Gate d'abord (capacité avancée,
    # désactivée par défaut), puis projet connu, puis préconditions, puis un
    # « oui » explicite avant tout lancement.
    import catalogue as _catalogue_del
    if not reponse and _catalogue_del.action_autorisee("delegation_code"):
        import delegation_code
        _enr = delegation_code.detecter_enregistrement(texte_utilisateur)
        if _enr:
            _ok_enr, _msg_enr = await asyncio.to_thread(delegation_code.enregistrer_projet, *_enr)
            reponse = (f"Projet « {_enr[0]} » déclaré, {nom_utilisateur()}." if _ok_enr
                       else f"Je ne peux pas déclarer ce projet : {_msg_enr}.")
        else:
            _deleg = delegation_code.detecter_delegation(texte_utilisateur)
            if _deleg and _deleg["nom_projet"]:
                _nom_d = _deleg["nom_projet"]
                if not _deleg["chemin_projet"]:
                    _connus_d = ", ".join(sorted(delegation_code.projets_connus())) or "aucun"
                    reponse = (f"Je ne connais pas de projet « {_nom_d} », {nom_utilisateur()}. "
                               f"Projets déclarés : {_connus_d}. Pour en déclarer un, écrivez-moi : "
                               "enregistre le projet nom : chemin du dossier.")
                else:
                    _peut_d, _bloq_d, _infos_d = await asyncio.to_thread(
                        delegation_code.preparer_execution, _deleg["chemin_projet"],
                        _agent_natif_disponible())
                    if not _peut_d:
                        reponse = (f"Je ne lance pas ça sur le projet {_nom_d}, {nom_utilisateur()} : "
                                   + " ; ".join(_bloq_d) + ".")
                    elif _DELEGATION_EN_COURS:
                        reponse = (f"Une délégation tourne déjà sur le projet {_DELEGATION_EN_COURS}, "
                                   "j'attends qu'elle finisse.")
                    else:
                        ATTENTE_CONFIRMATION_DELEGATION = {
                            "nom": _nom_d, "chemin": _deleg["chemin_projet"],
                            "tache": _deleg["tache"], "ts": _maintenant()}
                        _natif_d = _agent_natif_disponible()
                        _outil_d = delegation_code.premier_outil_disponible(_natif_d)
                        if _natif_d:
                            # Honnête sur ce qui part vers le modèle : c'est un service externe.
                            reponse = (f"Je peux m'en occuper moi-même sur le projet {_nom_d}, "
                                       f"{nom_utilisateur()}. Je lirai des fichiers du dossier — leur contenu "
                                       "part vers Gemini, sauf les fichiers secrets que je m'interdis — puis "
                                       "je les modifierai, sans rien enregistrer dans git et sans rien "
                                       "exécuter. Ça peut prendre quelques minutes. "
                                       "Dites « oui » pour lancer, ou « non ».")
                        else:
                            reponse = (f"Je peux confier ça à {_outil_d} sur le projet {_nom_d}, "
                                       f"{nom_utilisateur()}. Il pourra lire et modifier des fichiers du "
                                       "dossier, sans rien enregistrer dans git, et ça peut prendre plusieurs "
                                       "minutes. Dites « oui » pour lancer, ou « non ».")
                        if any("baseline" in i for i in _infos_d):
                            reponse += " Ce dossier n'est pas encore sous git : je crée d'abord un point de départ."

    # ── Orchestration multi-sous-tâches (mission A) ──────────────────────
    # Avant le modèle unique : la demande se décompose-t-elle en plusieurs
    # sous-tâches indépendantes ? Le détecteur est déterministe (aucun appel
    # modèle, ne peut pas se convaincre lui-même) — voir orchestrateur.py
    # pour pourquoi. Capacité avancée, désactivée par défaut : le gate se
    # fait AVANT même d'appeler le détecteur, pour qu'une installation qui
    # n'a rien choisi n'ait aucun changement de comportement.
    import catalogue as _catalogue_orch
    if not reponse and _catalogue_orch.action_autorisee("orchestration_sous_taches"):
        import orchestrateur
        _decomposition = orchestrateur.detecter_sous_taches(texte_utilisateur)
        if _decomposition:
            if _decomposition["confirmation_requise"]:
                # Mémorise la décomposition : si le PROCHAIN message est une
                # confirmation claire, on lance sur les plafonne_a premiers
                # éléments — jamais plus haut que la limite, même confirmé.
                ATTENTE_CONFIRMATION_ORCHESTRATION = {
                    "decomposition": _decomposition,
                    "texte_original": texte_utilisateur,
                }
                reponse = (
                    f"Ça fait {_decomposition['nombre']} éléments, {nom_utilisateur()} — "
                    f"au-delà de {orchestrateur.LIMITE_SANS_CONFIRMATION}, je ne lance pas "
                    "l'orchestration sans confirmation explicite. Dis « oui » ou « vas-y » "
                    f"pour que je traite les {orchestrateur.LIMITE_SANS_CONFIRMATION} premiers "
                    "quand même, ou reformule."
                )
            else:
                print(f"[ORCHESTRATION] {_decomposition['nombre']} sous-tâche(s) détectée(s) : {texte_utilisateur!r}")
                _resultats = await orchestrateur.executer_sous_taches(
                    _decomposition, texte_utilisateur, demander_ia_isolee)
                reponse = orchestrateur.synthese(_resultats)

    _anticipation = None
    if not reponse:
        origine = "téléphone" if mobile_ws else "ordinateur"
        texte_pour_ia = texte_utilisateur + f"\n\n[Note système : L'utilisateur te parle actuellement depuis son {origine}. Adapte ta réponse si la question porte sur ton moyen d'écoute.]"
        # Voix sur le PC : la 1re phrase part pendant que la suite s'écrit (parole_anticipee.py).
        if (CANAL_COURANT.get() == "voix" and (not mobile_ws or target_pc) and DISCORD_SINK.get() is None
                and _charger_config().get("parole_anticipee", True)):
            _anticipation = parole_anticipee.Anticipation(parler)
        _jeton_anticipation = PAROLE_ANTICIPEE.set(_anticipation)
        try:
            reponse = await demander_ia(texte_pour_ia)
            if appels_outils.est_seul(reponse):
                # Le modèle n'a écrit qu'un faux appel d'outil (pseudo-XML) : inutilisable, on redemande une réponse.
                print(f"[APPELS] faux appel d'outil seul {appels_outils.extraire(reponse)[1]} : on redemande")
                reponse = await demander_ia(texte_pour_ia + appels_outils.NOTE_REPRISE)
            elif appels_outils.json_message_seul(reponse):
                # Un modèle a répondu {"message": ...} sans action : les {...} sont retirés du texte dit, Bramio resterait muet.
                print("[APPELS] réponse JSON « message » sans action : on redemande")
                reponse = await demander_ia(texte_pour_ia + appels_outils.NOTE_REPRISE_JSON)
                if appels_outils.json_message_seul(reponse):
                    reponse = f"Je n'ai pas réussi à répondre à ça, {nom_utilisateur()}. Tu peux reformuler ?"
        finally:
            PAROLE_ANTICIPEE.reset(_jeton_anticipation)

    # L'impression dans le terminal se fera desormais de maniere synchronisee dans parler()
    # Si commande mobile et que la cible n'est pas forcée sur le PC : activer le flag pour couper l'audio PC et répondre via mobile
    if mobile_ws and not target_pc:
        _skip_pc_audio = True

    # Faux appel d'outil (pseudo-XML du modèle) : jamais dit, jamais affiché, jamais exécuté (appels_outils.py).
    if isinstance(reponse, str):
        reponse, _faux_appels = appels_outils.extraire(reponse)
        if _faux_appels:
            print(f"[APPELS] faux appel d'outil ignoré : {_faux_appels}")
            if not reponse.strip():
                reponse = f"Je n'ai pas réussi à répondre à ça, {nom_utilisateur()}. Tu peux reformuler ?"

    # Recherche de TOUS les blocs JSON dans la réponse
    json_blocks = re.findall(r'\{.*?\}', reponse, re.DOTALL)

    texte_clean = re.sub(r'\{.*?\}', '', reponse, flags=re.DOTALL).strip()
    tache_parler = None

    if _anticipation is not None and _anticipation.tache is not None:
        # La 1re phrase est déjà partie : la mémoire retient la réponse entière, la voix ne dit que la suite.
        _retenir_parole(texte_clean)

        async def _dire_la_suite(texte_entier=texte_clean):
            suite = _anticipation.suite(texte_entier)
            if suite:
                await parler(suite, memoire=False, apres=_anticipation.tache)
            else:
                await _anticipation.tache
        # texte_clean reste intact : des actions plus bas (recherche_images…) ne parlent que s'il est vide.
        tache_parler = asyncio.create_task(_dire_la_suite())

    if not json_blocks:
        if tache_parler:
            await tache_parler
        elif texte_clean:
            await parler(texte_clean)
        _skip_pc_audio = False
        return

    if texte_clean and tache_parler is None:
        tache_parler = asyncio.create_task(parler(texte_clean))

    for block in json_blocks:
        try:
            print(f"[BRAMIO] Execution de l'action : {block}")
            # Timeout de 15s pour chaque action pour eviter de freezer Bramio
            data = json.loads(block)
            action = data.get("action", "")

            # ── Capacité activée ? ────────────────────────────────────────
            # Décocher une capacité à l'installation doit la rendre
            # INOPÉRANTE, pas seulement masquer des boutons : le modèle, lui,
            # continue d'émettre les actions correspondantes. Sans ce
            # contrôle, l'installeur ne ferait qu'une promesse d'affichage.
            #
            # Tant qu'aucun choix n'a été enregistré, seules les capacités
            # par défaut passent (catalogue.activees).
            try:
                import catalogue
                if not catalogue.action_autorisee(action):
                    print(f"[CAPACITE] action refusee : {action}")
                    await parler(catalogue.refus(action))
                    continue
            except Exception as _e_cap:
                print(f"[CAPACITE] controle impossible : {_e_cap!r}")

            # On execute l'action avec un timeout
            try:
                # Note: On utilise asyncio.wait_for pour les actions asynchrones
                # Les actions synchrones comme ha_lumiere devraient idéalement être async aussi
                # mais pour l'instant on les laisse ainsi ou on les wrappe.
                pass
            except asyncio.TimeoutError:
                print(f"[ACTION ERROR] Timeout sur l'action {action}")
                if grok_client:
                    await parler(f"C'est un peu long {nom_utilisateur()}, je demande une vérification à Grok.")
                    rep_grok = await demander_grok(texte_utilisateur + " (L'action domotique a expiré, peux-tu répondre à l'utilisateur ?)")
                    if rep_grok: await parler(rep_grok)
                continue

            if action == "mode_iron_man":
                etat = data.get("etat", "off")
                MODE_IRON_MAN = (etat == "on")
                msg = f"Mode Iron Man activé, {nom_utilisateur()}. Je reste à l'écoute de vos signaux." if MODE_IRON_MAN else "Mode Iron Man désactivé. Je repasse en veille domotique."
                await parler(msg)
            elif action == "afficher_recette":
                titre = data.get("titre", "Recette")
                ingredients = data.get("ingredients", [])
                instructions = data.get("instructions", [])
                msg_json = json.dumps({
                    "type": "show_recipe",
                    "titre": titre,
                    "ingredients": ingredients,
                    "instructions": instructions
                })
                if CONNECTED_CLIENTS:
                    try:
                        await asyncio.gather(*[ws.send(msg_json) for ws in CONNECTED_CLIENTS], return_exceptions=True)
                    except Exception as e:
                        print(f"[ERREUR WS] Broadcast recette: {e}")
                await parler(f"La recette de {titre} est sur ton écran.")
            elif action == "memoriser":
                cle    = data.get("cle",    "info")
                valeur = data.get("valeur", "")
                ajouter_memoire(cle, valeur)
                await parler(f"Bien note {nom_utilisateur()}, je me souviendrai que {valeur}.")
            elif action == "oublier":
                cle     = data.get("cle", "")
                success = supprimer_memoire(cle)
                if success:
                    await parler(f"Information oubliee, {nom_utilisateur()}.")
                else:
                    await parler("Je n avais pas cette information en memoire.")
            elif action == "lister_memoire":
                memoire = charger_memoire()
                if not memoire:
                    await parler(f"Aucune information personnalisee en memoire, {nom_utilisateur()}.")
                else:
                    lignes = [f"Voici ce que je sais sur vous {nom_utilisateur()}."]
                    for cle, data_m in memoire.items():
                        lignes.append(f"{cle} : {data_m['valeur']}.")
                    await parler(" ".join(lignes))
            elif action == "obsidian_creer_note":
                titre = data.get("titre", "")
                contenu = data.get("contenu", "")
                success, msg_res = obsidian_helper.creer_ou_modifier_note(titre, contenu)
                if success:
                    if CONNECTED_CLIENTS:
                        notes_list = obsidian_helper.lister_notes()
                        msg_open = json.dumps({"type": "obsidian_open"})
                        msg_notes = json.dumps({"type": "obsidian_notes", "notes": notes_list})
                        await asyncio.gather(*[ws.send(msg_open) for ws in CONNECTED_CLIENTS], return_exceptions=True)
                        await asyncio.gather(*[ws.send(msg_notes) for ws in CONNECTED_CLIENTS], return_exceptions=True)
                        msg_content = json.dumps({
                            "type": "obsidian_note_content",
                            "titre": titre,
                            "content": contenu
                        })
                        await asyncio.gather(*[ws.send(msg_content) for ws in CONNECTED_CLIENTS], return_exceptions=True)
                await parler(msg_res)
            elif action == "obsidian_lire_note":
                titre = data.get("titre", "")
                success, content = obsidian_helper.lire_note(titre)
                if success:
                    if CONNECTED_CLIENTS:
                        msg_open = json.dumps({"type": "obsidian_open"})
                        msg_content = json.dumps({
                            "type": "obsidian_note_content",
                            "titre": titre,
                            "content": content
                        })
                        await asyncio.gather(*[ws.send(msg_open) for ws in CONNECTED_CLIENTS], return_exceptions=True)
                        await asyncio.gather(*[ws.send(msg_content) for ws in CONNECTED_CLIENTS], return_exceptions=True)
                    preview = content[:200]
                    if len(content) > 200:
                        preview += "..."
                    await parler(f"Voici le contenu de la note {titre} : {preview}")
                else:
                    await parler(content)
            elif action == "obsidian_rechercher":
                query = data.get("query", "")
                results = obsidian_helper.rechercher_notes(query)
                if results:
                    if CONNECTED_CLIENTS:
                        msg_open = json.dumps({"type": "obsidian_open"})
                        msg_results = json.dumps({
                            "type": "obsidian_search_results",
                            "query": query,
                            "results": results
                        })
                        await asyncio.gather(*[ws.send(msg_open) for ws in CONNECTED_CLIENTS], return_exceptions=True)
                        await asyncio.gather(*[ws.send(msg_results) for ws in CONNECTED_CLIENTS], return_exceptions=True)
                    noms = [r["titre"] for r in results]
                    await parler(f"J'ai trouvé {len(results)} note(s) contenant '{query}' {nom_utilisateur()} : {', '.join(noms)}.")
                else:
                    await parler(f"Aucune note ne correspond à la recherche '{query}', {nom_utilisateur()}.")
            elif action == "obsidian_lister":
                notes_list = obsidian_helper.lister_notes()
                if CONNECTED_CLIENTS:
                    msg_open = json.dumps({"type": "obsidian_open"})
                    msg_notes = json.dumps({"type": "obsidian_notes", "notes": notes_list})
                    await asyncio.gather(*[ws.send(msg_open) for ws in CONNECTED_CLIENTS], return_exceptions=True)
                    await asyncio.gather(*[ws.send(msg_notes) for ws in CONNECTED_CLIENTS], return_exceptions=True)
                if notes_list:
                    await parler(f"Voilà tes {len(notes_list)} notes Obsidian.")
                else:
                    await parler("Ton coffre Obsidian est vide pour l'instant.")
            elif action == "ouvrir_dossier":
                chemin = data.get("chemin", "bureau")
                ok, resultat = ouvrir_dossier(chemin)
                if ok:
                    await parler("Dossier ouvert. Dis-moi si tu veux que je le trie.")
                else:
                    await parler(f"Je n ai pas trouve ce dossier, {nom_utilisateur()}. {resultat}")
            elif action == "lister_dossier":
                contenu, err = lister_dossier()
                if err:
                    await parler(err)
                else:
                    nb_fichiers = len(contenu["fichiers"])
                    nb_dossiers = len(contenu["dossiers"])
                    await parler(f"Le dossier contient {nb_fichiers} fichiers et {nb_dossiers} sous-dossiers, {nom_utilisateur()}.")
            elif action == "trier_par_type":
                await parler("Je trie tes fichiers par type.")
                ok, msg = trier_par_type()
                await parler(msg if ok else f"Probleme lors du tri : {msg}")
            elif action == "trier_par_date":
                await parler("Je trie tes fichiers par date.")
                ok, msg = trier_par_date()
                await parler(msg if ok else f"Probleme lors du tri : {msg}")
            elif action == "trier_complet":
                await parler("Je trie tes fichiers par type, puis par date dans chaque catégorie.")
                ok, msg = trier_par_type_puis_date()
                await parler(msg if ok else f"Probleme lors du tri : {msg}")
            elif action == "creer_dossier":
                nom     = data.get("nom", "Nouveau Dossier")
                ok, msg = creer_sous_dossier(nom)
                await parler(msg if ok else f"Erreur : {msg}")
            elif action == "renommer_fichier":
                ancien  = data.get("ancien", "")
                nouveau = data.get("nouveau", "")
                ok, msg = renommer_fichier(ancien, nouveau)
                await parler(msg if ok else f"Erreur : {msg}")
            elif action == "deplacer_fichier":
                fichier = data.get("fichier",     "")
                dest    = data.get("destination", "")
                ok, msg = deplacer_fichier(fichier, dest)
                await parler(msg if ok else f"Erreur : {msg}")
            elif action == "chercher_fichier":
                nom        = data.get("nom", "")
                resultats, err = chercher_fichier(nom)
                if err:
                    await parler(err)
                elif not resultats:
                    await parler(f"Aucun fichier contenant {nom} n a ete trouve, {nom_utilisateur()}.")
                else:
                    noms = [os.path.basename(r) for r in resultats[:5]]
                    await parler(f"J ai trouve {len(resultats)} fichier(s). Par exemple : {', '.join(noms)}.")
            elif action == "ha_lumiere":
                piece      = data.get("piece",      "salon").lower().strip()
                etat       = data.get("etat",       "on")
                couleur    = data.get("couleur",    None)
                luminosite = data.get("luminosite", None)
                # Resolution contre le Home Assistant VIVANT.
                #
                # Ce site consultait PIECES_LUMIERES, puis repliait sur
                # « light.<piece> ». Verifie le 13/08/2026 : sur 48 entites
                # declarees dans ha_config, ZERO existe parmi les 737 reelles.
                # La table ne pouvait donc rien allumer — et le message de
                # confirmation partait quand meme, annoncant « j'eteins le
                # salon » sans qu'aucune lampe ne bouge.
                #
                # ha_resolution existait depuis des semaines pour repondre a
                # ca, et n'etait importe par personne sauf son propre test.
                entity_id = PIECES_LUMIERES.get(piece)
                _origine = "table"
                # to_thread : ha_entite_existe interroge le reseau. Appele
                # directement, il bloquerait la boucle asyncio — le defaut le
                # plus frequent de ce projet.
                _connue = bool(entity_id) and await asyncio.to_thread(
                    ha_entite_existe, entity_id)
                if not _connue:
                    try:
                        import ha_resolution
                        _r = await asyncio.to_thread(
                            ha_resolution.resoudre, piece, "light")
                    except Exception as _e_res:
                        _r = {"trouve": False, "raison": repr(_e_res)}
                    if _r.get("ambigu"):
                        _noms = [c["nom"] for c in (_r.get("candidats") or [])[:3]]
                        await parler("Je sais pas laquelle tu veux : "
                                     + ", ou ".join(_noms) + " ?")
                        continue
                    if not _r.get("trouve"):
                        # Dire ce qui EXISTE, pas seulement ce qui manque. Un
                        # refus sans inventaire laisse croire a une panne,
                        # alors que le Home Assistant ne declare peut-etre
                        # que deux lampes.
                        try:
                            _dispo = [e.get("nom") or e["entity_id"]
                                      for e in await asyncio.to_thread(
                                          ha_resolution.entites)
                                      if e["entity_id"].startswith("light.")]
                        except Exception:
                            _dispo = []
                        if _dispo:
                            await parler(f"Je ne trouve pas de lumière « {piece} ». "
                                         f"Home Assistant n'en déclare que "
                                         f"{len(_dispo)} : {', '.join(_dispo[:4])}.")
                        else:
                            await parler(f"Je ne trouve pas de lumière « {piece} », "
                                         f"et Home Assistant n'en déclare aucune.")
                        continue
                    entity_id = _r["entite"]["entity_id"]
                    _origine = "resolution"
                rgb        = COULEURS_MAP.get(couleur) if couleur else None
                _ha_ok = ha_lumiere(entity_id, etat, luminosite, rgb)
                print(f"[HA] lumiere {entity_id} -> {etat} (via {_origine}) : {'OK' if _ha_ok else 'ECHEC'}")

                if not _ha_ok:
                    # ha_appeler_service a déjà refusé (entité inexistante) ou
                    # HA a répondu autre chose que 200/201 — ne JAMAIS dire
                    # "c'est fait" sur une action physique qui n'a pas eu lieu.
                    msg = (f"Je n'ai pas pu {'éteindre' if etat == 'off' else 'régler'} "
                           f"{piece} : l'appareil ({entity_id}) ne répond pas ou "
                           f"n'existe pas dans Home Assistant.")
                # Message de confirmation amélioré
                elif etat == "off":
                    msg = f"J'éteins {piece}."
                else:
                    details = []
                    if couleur: details.append(f"en {couleur}")
                    if luminosite is not None:
                        pourcent = int((int(luminosite)/255)*100)
                        details.append(f"à {pourcent}%")

                    if details:
                        msg = f"C'est fait, {piece} est réglé{' '.join(details)}."
                    else:
                        msg = f"Lumière {piece} allumée."
                await parler(msg)
            elif action == "ha_prise":
                piece     = data.get("piece", "bureau").lower().strip()
                etat      = data.get("etat",  "on")
                entity_id = PIECES_PRISES.get(piece, f"switch.prise_{piece}")
                _ha_ok = ha_interrupteur(entity_id, etat)
                if _ha_ok:
                    msg = f"Prise {piece} {'activée' if etat == 'on' else 'désactivée'}."
                else:
                    msg = (f"Je n'ai pas pu {'activer' if etat == 'on' else 'désactiver'} "
                           f"la prise {piece} : elle ({entity_id}) ne répond pas ou "
                           f"n'existe pas dans Home Assistant.")
                await parler(msg)
            elif action == "torche_telephone":
                etat = data.get("etat", "on")
                if not mobile_ws:
                    # Jamais dire "c'est fait" pour une action sur un appareil
                    # qui n'existe pas dans ce contexte -- meme discipline
                    # que le fix domotique : verifier avant d'annoncer.
                    await parler("Je ne peux pas allumer une torche : aucun téléphone "
                                 "n'est connecté à cette conversation.")
                else:
                    try:
                        await mobile_ws.send(json.dumps(
                            {"action": "device_command", "command": f"torche_{etat}"}))
                        await parler(f"J'{'allume' if etat == 'on' else 'éteins'} la torche.")
                    except Exception as e:
                        print(f"[TORCHE] Envoi impossible : {e}")
                        await parler("Je n'ai pas pu joindre le téléphone pour la torche.")
            elif action == "ha_temperature":
                piece     = data.get("piece", "salon").lower().strip()
                entity_id = PIECES_CAPTEURS.get(piece)
                if entity_id:
                    temp    = ha_get_etat(entity_id)
                    hum_id  = PIECES_HUMIDITE.get(piece)
                    hum     = ha_get_etat(hum_id) if hum_id else None
                    hum_val = str(hum) if (hum and str(hum) != "inconnu") else None
                    if str(temp) != "inconnu":
                        await send_web_temp_piece({
                            "piece"      : piece,
                            "temperature": str(temp),
                            "humidite"   : hum_val,
                        })
                    await parler(f"La température dans le {piece} est de {temp} degrés.")
                else:
                    await parler(f"Désolé, je n'ai pas de capteur configuré pour le {piece}.")
            elif action == "ha_humidite":
                piece     = data.get("piece", "bureau").lower().strip()
                entity_id = PIECES_HUMIDITE.get(piece) or PIECES_CAPTEURS.get(piece)
                if entity_id:
                    humi = ha_get_etat(entity_id)
                    await parler(f"Le taux d'humidité dans le {piece} est de {humi}%.")
                else:
                    await parler(f"Je n'ai pas de capteur d'humidité pour le {piece}.")
            elif action == "ha_batterie":
                appareil  = data.get("appareil", "").lower()
                # Meme constat que pour les lumieres : les 24 alias de
                # APPAREILS_BATTERIE pointaient sur 15 entites dont AUCUNE
                # n'existe. On demande au Home Assistant vivant.
                entity_id = APPAREILS_BATTERIE.get(appareil)
                if not entity_id:
                    try:
                        import ha_resolution
                        _rb = await asyncio.to_thread(
                            ha_resolution.resoudre, appareil + " batterie", "sensor")
                        if _rb.get("trouve"):
                            entity_id = _rb["entite"]["entity_id"]
                    except Exception as _e_rb:
                        print(f"[HA] resolution batterie : {_e_rb!r}")
                if entity_id:
                    batt = ha_get_etat(entity_id)
                    if batt == "unknown":
                        await parler(f"Je n'arrive pas à récupérer l'état de la batterie pour {appareil}.")
                    else:
                        # Le test portait un prenom code en dur, present dans
                        # les DEUX branches : la seconde etait donc
                        # inatteignable. On distingue simplement le telephone
                        # de l'utilisateur du reste des appareils.
                        if ("telephone" in appareil
                                or nom_utilisateur().lower() in appareil):
                            suff = "Votre téléphone est à "
                        else:
                            suff = f"La batterie de {appareil} est à "
                        await parler(f"{suff}{batt}%.")
                else:
                    await parler(f"Je n'ai pas l'appareil {appareil} dans ma liste de batterie.")
            elif action == "ha_thermostat":
                temp = data.get("temperature", 20)
                ha_thermostat("climate.thermostat", temp)
                await parler(f"Thermostat réglé à {temp} degrés.")
            elif action == "ha_scene":
                nom      = data.get("nom", "")
                scene_id = f"scene.{nom}"
                ha_scene(scene_id)
                await parler(f"Ambiance {nom} activée.")
            elif action == "ha_alarme":
                etat = data.get("etat", "on")
                _alarme = os.getenv("HA_ALARME_ENTITY", "").strip()
                if not _alarme:
                    await parler("Aucune alarme n'est configurée : renseignez HA_ALARME_ENTITY.")
                elif etat == "on":
                    ha_appeler_service("alarm_control_panel", "alarm_arm_away", _alarme)
                    await parler("Alarme activée.")
                else:
                    def _desarmer(_e=_alarme):
                        ha_appeler_service("alarm_control_panel", "alarm_disarm", _e)
                        return "Alarme désactivée."
                    await _demander_confirmation_action("désarmer l'alarme", _desarmer)
            elif action == "ha_verrou":
                entity_id = data.get("entity_id") or os.getenv("HA_VERROU_ENTITY", "").strip()
                etat = data.get("etat", "lock")
                if not entity_id:
                    await parler("Aucun verrou n'est configuré : renseignez HA_VERROU_ENTITY.")
                elif etat == "lock":
                    ha_verrou(entity_id, etat)
                    await parler(f"Porte verrouillée, {nom_utilisateur()}.")
                else:
                    def _deverrouiller(_e=entity_id, _etat=etat):
                        ha_verrou(_e, _etat)
                        return f"Porte déverrouillée, {nom_utilisateur()}."
                    await _demander_confirmation_action(f"déverrouiller {entity_id}", _deverrouiller)
            elif action == "ha_simulation":
                etat = data.get("etat", "on")
                ha_interrupteur("switch.simulation", etat)
                msg = "Simulation de présence activée." if etat == "on" else "Simulation de présence désactivée."
                await parler(msg)
            elif action == "ha_anniversaires":
                events = ha_get_calendrier("calendar.anniversaires")
                if not events:
                    await parler("Rien de prévu aujourd'hui.")
                else:
                    noms = [e.get("summary", "Anniversaire sans nom") for e in events]
                    if len(noms) == 1:
                        await parler(f"Aujourd'hui, nous fêtons l'anniversaire de {noms[0]}. N'oubliez pas de lui souhaiter !")
                    else:
                        liste = ", ".join(noms[:-1]) + " et " + noms[-1]
                        await parler(f"Aujourd'hui, il y a plusieurs anniversaires : {liste}. C'est une journée chargée !")
            elif action == "ha_consommation":
                entity_id = PIECES_CAPTEURS.get("consommation")
                puissance = ha_get_etat(entity_id)
                if puissance == "unknown" or puissance == "inconnu":
                    await parler("Je n'arrive pas à lire la consommation électrique pour le moment.")
                else:
                    await parler(f"La consommation actuelle de la maison est de {puissance} Volt-Ampères.")
            elif action == "ha_tiktok":
                entity_id = PIECES_CAPTEURS.get("tiktok")
                followers = ha_get_etat(entity_id)
                await parler(f"T'as {followers} abonnés en ce moment.")
            elif action == "ha_oeufs":
                entity_id = PIECES_CAPTEURS.get("oeufs")
                # On récupère l'état (le dernier choix) et le moment de la modif
                try:
                    r = requests.get(f"{HA_URL}/api/states/{entity_id}", headers=HA_HEADERS, timeout=5)
                    data = r.json()
                    last_changed = data.get("last_changed", "")
                    if last_changed:
                        dt = datetime.fromisoformat(last_changed.replace("Z", "+00:00"))
                        phrase = dt.strftime("le %d %B à %Hh%M")
                        await parler(f"Le dernier ramassage des œufs a été enregistré {phrase}.")
                    else:
                        await parler("Je n'ai pas d'historique pour le ramassage des œufs.")
                except:
                    await parler("Je n'arrive pas à accéder aux informations sur les œufs.")
            elif action == "ha_energie":
                periode  = data.get("periode", "mois")
                appareil = data.get("appareil", "")

                if appareil:
                    appareil_clean = appareil.lower()
                    entite = APPAREILS_ENERGIE.get(appareil_clean)
                    if entite:
                        val = ha_get_etat(entite)
                        if val != "inconnu" and val != "unknown":
                            kwh = float(val)
                            await parler(f"La consommation de {appareil} pour ce mois est de {kwh:.1f} kWh.")
                        else:
                            await parler(f"Je n'ai pas de données de consommation pour {appareil} pour le moment.")
                    else:
                        await parler(f"Je n'ai pas d'appareil nommé {appareil} dans mon suivi énergétique.")
                elif not os.getenv("HA_LINKY_PREFIX", "").strip():
                    await parler("Le compteur électrique n'est pas configuré : renseignez HA_LINKY_PREFIX.")
                elif periode == "hier":
                    total_kwh = 0
                    total_cost = 0
                    try:
                        for i in range(1, 7):
                            e_id = f"{os.getenv('HA_LINKY_PREFIX', '').strip()}_p{i}_daily"
                            val = ha_get_etat(e_id, attribut="last_period")
                            if val != "inconnu" and val != "unknown":
                                k = float(val)
                                total_kwh += k
                                total_cost += k * HA_TARIFS.get(f"p{i}", 0.16)
                        await parler(f"Hier, la maison a consommé {total_kwh:.1f} kWh, pour un coût estimé à {total_cost:.2f} euros.")
                    except:
                        await parler("J'ai eu un problème pour calculer la consommation d'hier.")
                else: # mois
                    total_kwh = 0
                    total_cost = 0
                    try:
                        for i in range(1, 7):
                            e_id = f"{os.getenv('HA_LINKY_PREFIX', '').strip()}_p{i}_mensuel"
                            val = ha_get_etat(e_id)
                            if val != "inconnu" and val != "unknown":
                                k = float(val)
                                total_kwh += k
                                total_cost += k * HA_TARIFS.get(f"p{i}", 0.16)
                        await parler(f"Ce mois-ci, la consommation totale est de {total_kwh:.1f} kWh, pour un montant de {total_cost:.2f} euros.")
                    except:
                        await parler("Je n'ai pas pu calculer la consommation mensuelle.")
            elif action == "ha_aspirateur":
                commande = data.get("commande", "start")
                _aspi = os.getenv("HA_ASPIRATEUR_ENTITY", "").strip()
                if not _aspi:
                    await parler("Aucun aspirateur n'est configuré : renseignez HA_ASPIRATEUR_ENTITY.")
                elif commande == "start":
                    ha_appeler_service("vacuum", "start", _aspi)
                    await parler("C'est parti, l'aspirateur lance le nettoyage.")
                elif commande == "stop":
                    ha_appeler_service("vacuum", "stop", _aspi)
                    await parler("J'ai arrêté l'aspirateur.")
                elif commande == "pause":
                    ha_appeler_service("vacuum", "pause", _aspi)
                    await parler("L'aspirateur est en pause.")
                elif commande == "base":
                    ha_appeler_service("vacuum", "return_to_base", _aspi)
                    await parler("L'aspirateur retourne à sa base.")
            elif action == "create_doc":
                titre   = data.get("title",   "Document Bramio")
                contenu = data.get("content", "")
                result  = creer_google_doc(titre, contenu)
                await parler(result)
            elif action == "write_doc":
                contenu = data.get("content", "")
                result  = modifier_google_doc(contenu)
                await parler(result)
            elif action == "create_sheet":
                titre  = data.get("title", "Feuille Bramio")
                result = creer_google_sheet(titre)
                await parler(result)
            elif action == "read_emails":
                result = lire_emails()
                await parler(f"Tes derniers mails : {result}")
            elif action == "read_calendar":
                result = lister_evenements_calendar()
                await parler(f"Tes prochains événements : {result}")
            elif action == "meteo":
                ville = data.get("ville") or None
                await parler("Je regarde la météo.")
                result = await asyncio.to_thread(get_meteo_actuelle, ville)
                meteo_data = await asyncio.to_thread(get_meteo_structuree, ville)
                if meteo_data:
                    await send_web_meteo(meteo_data)
                await parler(result)
            elif action == "alerte_meteo":
                ville = data.get("ville") or None
                result = await asyncio.to_thread(get_alertes_meteo, ville)
                await parler(result)
            elif action == "tache_agent":
                _objectif_ta = str(data.get("objectif") or texte_utilisateur or "").strip()
                _ok_ta, _refus_ta = _demarrer_tache_agent(_objectif_ta)
                await parler("Je m'en occupe, je te préviens quand c'est fait." if _ok_ta
                             else f"Pas maintenant : {_refus_ta}.")
            elif action == "recherche_web":
                query = data.get("query", "")
                await parler(f"Je lance une recherche sur internet pour {query}.")
                result = recherche_web_serpapi(query)
                await parler(result)
            elif action == "generer_image":
                prompt_fr = data.get("prompt", "")
                if not prompt_fr:
                    await parler("J'ai pas compris ce que tu veux que je génère.")
                else:
                    ATTENTE_CHOIX_MODELE_IMAGE = True
                    PROMPT_EN_ATTENTE = prompt_fr

                    await parler(f"Avec quel modèle de génération d'image veux tu que je crée ton image ?")
                    if CONNECTED_CLIENTS:
                        await asyncio.gather(*[ws.send(json.dumps({
                            "type": "ask_image_model",
                            "prompt": prompt_fr
                        })) for ws in CONNECTED_CLIENTS], return_exceptions=True)


            elif action == "generer_video":
                prompt_fr = data.get("prompt", "")
                if not prompt_fr:
                    await parler("J'ai pas compris quelle vidéo tu veux.")
                elif not grok_client:
                    await parler(f"Désolé {nom_utilisateur()}, le client xAI n'est pas configuré. La génération vidéo nécessite une clé xAI.")
                else:
                    await parler("Je génère ta vidéo avec xAI, ça peut prendre une ou deux minutes.")

                    # Notifier le frontend pour afficher l'animation de chargement
                    msg_loading = json.dumps({"type": "generation_loading", "media_type": "video"})
                    if CONNECTED_CLIENTS:
                        try:
                            await asyncio.gather(*[ws.send(msg_loading) for ws in CONNECTED_CLIENTS], return_exceptions=True)
                        except Exception: pass

                    result_vid = await generer_video_xai(prompt_fr)
                    if "error" in result_vid:
                        print(f"[VIDEO_GEN] Erreur : {result_vid['error']}")
                        if CONNECTED_CLIENTS:
                            try:
                                await asyncio.gather(*[ws.send(json.dumps({"type": "hide_generation_loading"})) for ws in CONNECTED_CLIENTS], return_exceptions=True)
                            except: pass
                        await parler(f"Désolé {nom_utilisateur()}, la génération vidéo a échoué : {result_vid['error'][:80]}")
                    else:
                        source = result_vid.get('source', 'xAI')
                        msg_json = json.dumps({
                            "type": "show_generated_video",
                            "prompt_fr": prompt_fr,
                            "prompt_en": result_vid.get("prompt_en", prompt_fr),
                            "url": result_vid["url"],
                            "path": result_vid.get("path", ""),
                            "source": source,
                        })
                        if CONNECTED_CLIENTS:
                            try:
                                await asyncio.gather(*[ws.send(msg_json) for ws in CONNECTED_CLIENTS], return_exceptions=True)
                            except Exception as _e:
                                print(f"[ERREUR WS] Broadcast vidéo: {_e}")
                        await parler(f"Voilà {nom_utilisateur()} ! La vidéo a été générée par {source}, elle s'affiche à l'écran et est automatiquement sauvegardée dans mon dossier d'installation.")

            elif action == "recherche_images":
                query = data.get("query", "")
                nb    = int(data.get("nb", 6))
                if not texte_clean:
                    await parler(f"Je cherche des images de {query}.")
                cfg = _charger_config()
                engine = cfg.get("image_search_engine", "serpapi")
                urls = await asyncio.to_thread(recherche_images_web, query, nb_images=nb, engine=engine)
                if urls:
                    msg_json = json.dumps({
                        "type":   "show_images",
                        "query":  query,
                        "images": urls,
                    })
                    if CONNECTED_CLIENTS:
                        try:
                            await asyncio.gather(*[ws.send(msg_json) for ws in CONNECTED_CLIENTS], return_exceptions=True)
                        except Exception as e:
                            print(f"[ERREUR WS] Broadcast images: {e}")
                    if not texte_clean:
                        await parler(f"Voilà, j'affiche {len(urls)} image{'s' if len(urls) > 1 else ''} de {query} sur ton écran.")
                else:
                    if not texte_clean:
                        await parler(f"J'ai rien trouvé pour {query}. Vérifie ta connexion internet.")

            elif action == "antivirus_scan":
                if CONNECTED_CLIENTS:
                    msg = json.dumps({"type": "av_open"})
                    await asyncio.gather(*[ws.send(msg) for ws in CONNECTED_CLIENTS], return_exceptions=True)
                await parler("Je lance l'analyse de sécurité de ton PC.")

            elif action == "restaurant_search":
                global LAST_SHOWN_RESTAURANTS
                LAST_SHOWN_RESTAURANTS = [] # fresh search
                location = data.get("location", "")
                if location:
                    # User specified a location, search without overriding with default coordinates
                    lat, lng = None, None
                else:
                    if VILLE_PAR_DEFAUT:
                        location = VILLE_PAR_DEFAUT
                        lat = LAT_PAR_DEFAUT if LAT_PAR_DEFAUT else None
                        lng = LON_PAR_DEFAUT if LON_PAR_DEFAUT else None
                    else:
                        location = obtenir_ville_par_ip()
                        lat = USER_LOCATION_GPS.get("lat") if USER_LOCATION_GPS else None
                        lng = USER_LOCATION_GPS.get("lng") if USER_LOCATION_GPS else None
                await parler(f"Je recherche des restaurants à proximité de {location.split(',')[0]} et je les mets sur la carte.")
                lancer_recherche_restaurants_background(location, lat, lng, [], False)

            elif action == "sport_resultats":
                equipe = data.get("equipe") or None
                ligue  = data.get("ligue")  or None
                print(f"[SPORT] Action sport_resultats pour {equipe or ligue}")
                await parler(f"Je regarde pour {equipe or ligue}.")
                result = get_resultats_football(equipe=equipe, ligue=ligue)
                if "pas trouvé" in result or "Impossible" in result:
                    print(f"[SPORT] Echec recherche locale. Verification avec Grok...")
                    if grok_client:
                        res_grok = await demander_grok(f"{USER_NAME} veut savoir : {texte_utilisateur}. Je n'ai pas trouvé l'info dans ma base de données football, peux-tu chercher pour lui ?")
                        if res_grok: result = res_grok
                await parler(result)
            elif action == "sport_classement":
                ligue  = data.get("ligue", "Ligue 1")
                await parler(f"Je recupere le classement {ligue}.")
                result = get_classement_football(ligue=ligue)
                await parler(result)
            elif action == "sport_live":
                question = data.get("question", "derniers resultats sportifs 2026")
                await parler("Je regarde les résultats en direct.")
                from datetime import datetime as _dt
                _date_auj = _dt.now().strftime("%d/%m/%Y")
                # Toujours utiliser Gemini + Google Search pour les données sportives en temps réel
                # (Grok et autres LLMs n'ont pas accès à internet live)
                result = get_resultats_sport_gemini(
                    f"Aujourd'hui c'est le {_date_auj}. {question}. "
                    f"Donne tous les matchs programmés CE SOIR ({_date_auj}) ainsi que les résultats du jour. "
                    f"Coupe du monde 2026, Ligue 1, Liga, Premier League, Champions League, etc."
                )
                await parler(result)
            elif action == "voir_ecran":
                inst = data.get("instruction", "")
                res = await jarvis_vision_cliquer(inst)
                await parler(res)
            elif action == "whatsapp_appel":
                contact = data.get("contact", "Ma vie")
                await action_whatsapp_appel(contact)
            elif action == "vision_ecrire":
                # Lecture seule sur les sites sensibles. Bramio peut REGARDER
                # une page de banque — l'utilisateur l'a demandee — mais il
                # n'a aucune raison d'y taper ou d'y valider quoi que ce soit.
                _ok, _raison = await asyncio.to_thread(
                    _garde_web, data.get("url", ""), "vision_ecrire")
                if not _ok:
                    await parler(_raison)
                    continue
                inst = data.get("instruction", "")
                txt  = data.get("texte", "")
                res  = await jarvis_vision_ecrire(inst, txt)
                await parler(res)
            elif action == "vision_chercher_sur_site":
                _ok, _raison = await asyncio.to_thread(
                    _garde_web, data.get("url", ""), "vision_chercher_sur_site")
                if not _ok:
                    await parler(_raison)
                    continue
                txt = data.get("texte", "")
                await parler(f"Je cherche la barre de recherche sur ce site, {nom_utilisateur()}.")
                res = await jarvis_vision_rechercher_sur_site(txt)
                await parler(res)
            elif action == "lance_camera":
                res = await jarvis_vision_camera(texte_utilisateur)
                await parler(res)
            elif action == "juge":
                await parler(_juge_basculer(data.get("actif") is not False))
            elif action == "vision_navigateur":
                _ok, _raison = await asyncio.to_thread(
                    _garde_web, data.get("url", ""), "vision_navigateur")
                if not _ok:
                    await parler(_raison)
                    continue
                res = await jarvis_vision_navigateur(texte_utilisateur)
                await parler(res)
            elif action == "dictee":
                texte = data.get("texte", "")
                if texte:
                    import pyautogui
                    import pyperclip
                    import time
                    pyperclip.copy(texte)
                    time.sleep(0.1)
                    pyautogui.hotkey('ctrl', 'v')
                    await parler(f"C'est tapé, {nom_utilisateur()}.")
            elif action == "spotify_ouvrir":
                await parler(f"J'ouvre Spotify, {nom_utilisateur()}.")
                res = await spotify_ouvrir()
                await parler(res)
            elif action == "spotify_rechercher":
                recherche = data.get("recherche", "")
                await parler(f"Je recherche '{recherche}' sur Spotify, {nom_utilisateur()}.")
                res = await spotify_rechercher(recherche)
                await parler(res)
            elif action == "spotify_lecture_pause":
                res = await spotify_lecture_pause()
                await parler(res)
            elif action == "spotify_stop":
                res = await spotify_stop()
                await parler(res)
            elif action == "spotify_suivant":
                res = await spotify_suivant()
                await parler(res)
            elif action == "spotify_precedent":
                res = await spotify_precedent()
                await parler(res)
            elif action == "spotify_volume":
                direction = data.get("direction", "monter")
                paliers   = data.get("paliers", 4)
                res = await spotify_volume(direction, paliers)
                await parler(res)
            elif action == "deezer_ouvrir":
                await parler(f"J'ouvre Deezer, {nom_utilisateur()}.")
                res = await deezer_ouvrir()
                await parler(res)
            elif action == "deezer_rechercher":
                recherche = data.get("recherche", "")
                await parler(f"Je recherche '{recherche}' sur Deezer, {nom_utilisateur()}.")
                res = await deezer_rechercher(recherche)
                await parler(res)
            elif action == "deezer_lecture_pause":
                res = await deezer_lecture_pause()
                await parler(res)
            elif action == "deezer_stop":
                res = await deezer_stop()
                await parler(res)
            elif action == "deezer_suivant":
                res = await deezer_suivant()
                await parler(res)
            elif action == "deezer_precedent":
                res = await deezer_precedent()
                await parler(res)
            elif action == "deezer_volume":
                direction = data.get("direction", "monter")
                paliers   = data.get("paliers", 4)
                res = await deezer_volume(direction, paliers)
                await parler(res)

        except Exception as e:
            print(f"[ACTION ERROR] Block failed: {block} | Error: {e}")
            if grok_client:
                print("[BRAMIO] Bascule sur Grok suite a une erreur d'action...")
                res_grok = await demander_grok(f"{USER_NAME} m'a demandé : {texte_utilisateur}. J'ai tenté de lancer une action mais j'ai eu une erreur technique ({e}). Peux-tu prendre le relais et lui répondre élégamment ?")
                if res_grok: await parler(res_grok)
            continue

    if tache_parler:
        await tache_parler

    # Si du texte reste après les commandes, on ne fait rien de plus car `parler` a déjà été appelé pour chaque action ou la réponse globale.
    # Réinitialiser le flag audio PC
    _skip_pc_audio = False

def motif_eveil():
    """Le mot d'éveil. « Bramio » et « Jarvis » (l'ancien nom) se valent ; un mot choisi à la main reste seul."""
    mots = ("bramio", "jarvis") if WAKE_WORD in ("bramio", "jarvis") else (WAKE_WORD,)
    return re.compile(r"\b(?:" + "|".join(map(re.escape, mots)) + r")\b")


def nom_entendu(texte):
    """Son nom, même déformé par la reconnaissance vocale (oreille.py) ; un mot d'éveil choisi à la main reste seul."""
    return oreille.nom_entendu(texte) if WAKE_WORD in ("bramio", "jarvis") else texte


def nettoyer_commande(texte):
    global WAKE_WORD
    t = texte.lower().strip()

    # Nettoyage des tics de langage, hésitations et politesses superflues au début/fin
    hesitations = ["euh", "hein", "ouais", "bah", "ah", "alors", "du coup", "s'il te plaît", "sil te plait", "s'il vous plaît", "sil vous plait", "merci"]

    # Nettoyage au début
    words = t.split()
    while words and words[0] in hesitations:
        words.pop(0)
    t = " ".join(words)

    t = re.sub(r"^" + motif_eveil().pattern + r",?\s*", "", t)

    # Nettoyage à la fin après avoir retiré le wake word
    words = t.split()
    while words and words[-1] in hesitations:
        words.pop()
    t = " ".join(words)

    return t

WAKE_WORD       = _charger_config().get("wake_word", "bramio").lower().strip()
SESSION_TIMEOUT = 30
SUITE_CONVERSATION = 12  # s après une réponse où l'on peut enchaîner sans redire « Bramio » (réglage « suite_conversation »)
STOP_PARLER      = False
MIC_MUTED        = False
is_listening     = False
is_speaking      = False
jarvis_actif     = False
dernier_message  = 0
interface_deja_connectee = False


# ══════════════════════════════════════════════════════════════
#  DÉTECTION MICROPHONE — Énumération + Fallback automatique
# ══════════════════════════════════════════════════════════════

def reveiller_ecoute():
    """Bouton micro de l'Orbe de verre (1.5) : la prochaine phrase est prise sans redire « Bramio »,
    comme juste après une réponse (la session expire au bout de SESSION_TIMEOUT)."""
    global jarvis_actif, dernier_message
    jarvis_actif = True
    dernier_message = time.time()


def _sauvegarder_config(data: dict) -> None:
    """Sauvegarde les données dans jarvis_config.json."""
    try:
        import json
        cfg = _charger_config()
        cfg.update(data)
        with open(_JARVIS_CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"[MIC] Impossible de sauvegarder la config : {e}")

# ── Boucle asynchrone de vérification des rappels ─────────────────────────────
async def boucle_rappels():
    """Vérifie en arrière-plan si des rappels enregistrés sont arrivés à échéance."""
    while True:
        try:
            cfg = _charger_config()
            reminders = cfg.get("reminders", [])

            now = datetime.now()
            current_time = now.strftime("%H:%M")
            current_date = now.strftime("%Y-%m-%d")

            modifie = False
            for r in reminders:
                if not r.get("triggered", False):
                    r_time = r.get("time") # "14:00"
                    r_date = r.get("date") # "2026-06-18" ou None/vide

                    if r_time == current_time:
                        if not r_date or r_date == current_date:
                            r["triggered"] = True
                            modifie = True

                            # Diffuser l'alerte
                            msg = json.dumps({
                                "type": "reminder_trigger",
                                "id": r["id"],
                                "text": r["text"],
                                "time": r_time,
                                "date": r_date or "Tous les jours"
                            })
                            print(f"[RAPPELS] Déclenchement du rappel : {r['text']}")
                            if CONNECTED_CLIENTS:
                                asyncio.ensure_future(asyncio.gather(*[ws.send(msg) for ws in CONNECTED_CLIENTS], return_exceptions=True))

                            import promesses as _prom
                            asyncio.create_task(parler(_prom.phrase_rappel(r, nom_utilisateur())))

            if modifie:
                _sauvegarder_config({"reminders": reminders})
                if CONNECTED_CLIENTS:
                    # asyncio.to_thread : voir la note sur get_settings (ws_handler).
                    # boucle_rappels tourne toutes les 15s ; sans le thread,
                    # un rappel qui se declenche gelait toute la boucle asyncio
                    # (voix comprise) juste au moment ou Bramio doit parler.
                    msg_settings = json.dumps({
                        "type": "settings_data",
                        "data": await asyncio.to_thread(_config_pour_hud)})
                    asyncio.ensure_future(asyncio.gather(*[ws.send(msg_settings) for ws in CONNECTED_CLIENTS], return_exceptions=True))

        except Exception as e:
            print(f"[RAPPELS] Erreur boucle : {e}")

        await asyncio.sleep(15)


async def boucle_agenda_scolaire():
    """
    Recopie l'emploi du temps dans Google Agenda, toutes les 30 minutes.

    Pourquoi cette cadence : l'integration Pronote se rafraichit toutes les
    15 minutes, resynchroniser plus souvent ne peut rien apprendre de neuf.

    Le premier passage a lieu au demarrage : l'agenda est a jour avant que
    l'utilisateur regarde son telephone, sans qu'il ait rien demande. Une
    synchronisation qui ne trouve aucun cours NE SUPPRIME RIEN (voir
    agenda_scolaire.synchroniser) — pendant les vacances, elle se contente
    de dire pourquoi dans le journal.
    """
    import catalogue as _cat_boucle_ag
    while True:
        try:
            # Tache de fond : uniquement si l'option est COCHEE (activees()
            # renvoie les defauts, donc rien, tant que l'assistant n'a pas tourne).
            if "agenda_scolaire" in _cat_boucle_ag.activees():
                import agenda_scolaire
                # asyncio.wait_for : si le jeton Google est perime,
                # get_google_creds() (google_services.py) ouvre un flow OAuth
                # interactif (flow.run_local_server) qui bloque tant que
                # personne ne valide dans un navigateur. Sans borne, Bramio
                # sans personne devant l'ecran (service, headless) perdait
                # ce passage de boucle indefiniment. Trouve en revue de code
                # (2026-09-18). Le thread bloque n'est pas tue (impossible
                # sans toucher google-auth-oauthlib), mais la boucle, elle,
                # reprend son cycle normal au lieu de rester pendue.
                try:
                    cr = await asyncio.wait_for(
                        asyncio.to_thread(agenda_scolaire.synchroniser), timeout=60)
                except asyncio.TimeoutError:
                    print("[AGENDA] synchro toujours en cours apres 60s "
                          "(consentement Google en attente ?) — nouvel essai dans 30 min")
                    cr = None
                if cr is not None:
                    if cr.get("ok"):
                        if cr["crees"] or cr["modifies"] or cr["supprimes"]:
                            print("[AGENDA] %s" % agenda_scolaire.phrase(cr))
                        for echec in cr.get("echecs", []):
                            print("[AGENDA] echec : %s" % echec)
                    else:
                        print("[AGENDA] %s" % cr.get("raison"))
        except Exception as e:
            print(f"[AGENDA] Erreur boucle : {e!r}")
        await asyncio.sleep(1800)


async def boucle_veille_sujets():
    """
    Contrôle une fois par jour les sujets mis sous surveillance.

    NE PARLE PAS SPONTANÉMENT. Interrompre quelqu'un pour annoncer un
    article, c'est le comportement d'une notification, pas d'un assistant :
    ce qui est trouvé est déposé et dit au briefing suivant. Discord, lui,
    est poussé tout de suite — c'est là qu'on regarde quand on n'est pas
    devant le PC, et notifications.envoyer() est silencieux si aucun
    webhook n'est configuré.

    La cadence est dans veille_sujets.a_controler() (24 h par sujet) ; ce
    réveil toutes les 30 minutes ne fait que lui demander s'il y a du
    travail — sans quoi un sujet ajouté à 9h attendrait le lendemain matin.
    """
    import catalogue as _cat_veille
    while True:
        try:
            if _cat_veille.action_autorisee("veille_lister"):
                import veille_sujets
                for sujet in veille_sujets.a_controler():
                    nouveaux, raison = await asyncio.to_thread(veille_sujets.controler, sujet)
                    if raison:
                        # Un échec le DIT dans le journal et ne consomme pas
                        # le tour : veille_sujets ne met pas la date à jour,
                        # donc le sujet repasse au réveil suivant.
                        print(f"[VEILLE] {sujet} : {raison}")
                        continue
                    phrase = veille_sujets.phrase(sujet, nouveaux)
                    if phrase:
                        print(f"[VEILLE] {phrase}")
                        veille_sujets.deposer_annonce(phrase)
                        try:
                            import notifications
                            await asyncio.to_thread(notifications.envoyer, phrase)
                        except Exception as _e_notif:
                            print(f"[VEILLE] notification impossible : {_e_notif!r}")
        except Exception as e:
            print(f"[VEILLE] Erreur boucle : {e!r}")
        await asyncio.sleep(1800)


async def boucle_revisions():
    """
    Prépare les quiz de révision des évaluations du lendemain (revisions.py).

    Après 17h30 (fin des cours), chaque réveil demande les quiz MANQUANTS :
    un quiz déjà sur disque n'est ni régénéré ni re-signalé, donc passer
    toutes les 30 minutes jusqu'à minuit ne coûte qu'une lecture de Home
    Assistant — et rattrape une évaluation ajoutée dans la soirée ou un
    Ollama éteint à 17h30. Notification Discord par quiz créé (heures
    calmes respectées par envoyer_tache_terminee).
    """
    import catalogue as _cat_rev
    while True:
        try:
            import revisions
            if ("revisions" in _cat_rev.activees()
                    and time.strftime("%H:%M") >= revisions.HEURE_PREPARATION):
                for phrase in await asyncio.to_thread(revisions.preparer):
                    print(f"[REVISIONS] {phrase}")
                    try:
                        import notifications
                        await asyncio.to_thread(notifications.envoyer_tache_terminee, phrase)
                    except Exception as _e_notif:
                        print(f"[REVISIONS] notification impossible : {_e_notif!r}")
        except Exception as e:
            print(f"[REVISIONS] Erreur boucle : {e!r}")
        await asyncio.sleep(1800)


async def boucle_taches_nocturnes():
    """
    Traite en arrière-plan les tâches mises en file par « fais ça cette
    nuit » (mission B2).

    Une seule à la fois, en séquence — contrairement à l'orchestration
    (mission A), pas de parallélisme ici : ces tâches tournent sans
    supervision directe, la prudence prime sur la vitesse.

    N'exécute JAMAIS de bloc JSON d'action : demander_ia_isolee() ne
    renvoie que du texte, jamais une action domotique/mail/désinstallation.
    C'est la garantie du brief — aucune action irréversible pendant que
    l'utilisateur dort, quoi que le modèle réponde.
    """
    while True:
        try:
            import taches_nocturnes
            # verrou_executeur : defense en profondeur en plus de
            # instance_unique.py (qui tue les autres process Bramio au
            # demarrage) - couvre le cas ou ce module tournerait seul, hors
            # main2.py. Cable en revue de code (2026-09-18).
            with taches_nocturnes.verrou_executeur():
                tache = taches_nocturnes.prochaine_en_attente()
                if tache:
                    taches_nocturnes.marquer_en_cours(tache["id"])
                    print(f"[NOCTURNE] Traitement : {tache['id']} — {tache['description']!r}")
                    try:
                        if tache.get("echeance"):
                            # Mission E : réflexion/critique répétée jusqu'à l'échéance,
                            # au lieu d'un aller-retour unique.
                            import raffinement
                            r = await raffinement.raffiner_jusqu_a(
                                tache["description"], tache["echeance"], demander_ia_isolee)
                            resultat = "%s\n\n[%d passe(s), arrêt : %s]" % (
                                r["reponse"], r["iterations"], r["arret"])
                        else:
                            resultat = await demander_ia_isolee(tache["description"])
                        taches_nocturnes.marquer_terminee(tache["id"], resultat)
                        print(f"[NOCTURNE] Terminée : {tache['id']}")
                        # envoyer_tache_terminee (pas envoyer) : respecte les
                        # heures calmes, non critique - reste visible au
                        # prochain briefing via a_signaler() de toute facon.
                        import notifications
                        await asyncio.to_thread(notifications.envoyer_tache_terminee,
                            f"✅ Tâche terminée : « {tache['description']} »\n{resultat}")
                        import notifications_slack
                        await asyncio.to_thread(notifications_slack.envoyer_tache_terminee,
                            f"✅ Tâche terminée : « {tache['description']} »\n{resultat}")
                    except Exception as e:
                        raison = str(e) or repr(e)  # TimeoutError etc. ont un message vide
                        taches_nocturnes.marquer_echouee(tache["id"], raison)
                        print(f"[NOCTURNE] Échouée : {tache['id']} — {raison}")
                        import notifications
                        await asyncio.to_thread(notifications.envoyer_tache_terminee,
                            f"❌ Tâche échouée : « {tache['description']} »\n{raison}")
                        import notifications_slack
                        await asyncio.to_thread(notifications_slack.envoyer_tache_terminee,
                            f"❌ Tâche échouée : « {tache['description']} »\n{raison}")
        except taches_nocturnes.DejaEnCours:
            pass  # un autre executeur tient le verrou ; on retente au tick suivant
        except Exception as e:
            print(f"[NOCTURNE] Erreur boucle : {e}")

        await asyncio.sleep(30)


async def boucle_surveillance_bureau():
    """
    Détection de présence par webcam (mission F, opt-in — voir
    surveillance_bureau.py). Désactivée par défaut : ne capture RIEN tant
    que surveillance_bureau.activer(True) n'a pas été appelé.
    """
    import surveillance_bureau
    import vision_module
    import notifications

    while True:
        try:
            if surveillance_bureau.surveillance_active():
                frame, erreur = await vision_module.capturer_frame_camera()
                if frame is None:
                    print(f"[SURVEILLANCE] Capture impossible : {erreur}")
                elif surveillance_bureau.detecter_visage(frame):
                    if surveillance_bureau.alerte_due():
                        import cv2
                        import uuid
                        chemin = f"jarvis_surveillance_{uuid.uuid4().hex[:8]}.jpg"
                        cv2.imwrite(chemin, frame)
                        ok, raison = notifications.envoyer_photo(
                            chemin, "👤 Présence détectée dans le bureau.")
                        if not ok:
                            print(f"[SURVEILLANCE] Envoi photo échoué : {raison}")
                        os.remove(chemin)
                        surveillance_bureau.marquer_alerte_envoyee()
                        print("[SURVEILLANCE] Visage détecté, alerte envoyée.")
        except Exception as e:
            print(f"[SURVEILLANCE] Erreur boucle : {e}")

        await asyncio.sleep(surveillance_bureau.INTERVALLE_VERIFICATION)


async def boucle_juge():
    """
    Le juge (juge.py, opt-in : « juge-moi ») : webcam + écran au modèle local toutes les 3 minutes ; s'il ne fait
    rien ~6 minutes, Bramio le lui dit. Rien pendant une partie, la nuit, ou pendant que Bramio réfléchit déjà.
    """
    import catalogue as _cat_juge
    import juge
    import vision_module
    etat = juge.Juge()
    while True:
        try:
            if not is_thinking and _cat_juge.action_autorisee("juge") and juge.doit_regarder():
                sans_clavier = await asyncio.to_thread(juge.secondes_sans_clavier)
                fenetre = await asyncio.to_thread(juge.fenetre_active)
                if juge.occupe(sans_clavier, fenetre):
                    etat.observer(juge.OCCUPE, time.time())  # il tape : ni webcam ni modèle
                else:
                    frame, erreur = await vision_module.capturer_frame_camera()
                    if frame is None:
                        print(f"[JUGE] Webcam indisponible : {erreur}")
                    else:
                        ecran = await asyncio.to_thread(juge.ecran_b64)
                        obs = await asyncio.to_thread(juge.regarder, frame, nom_utilisateur(), etat.niveau(), ecran,
                                                      infos=juge.contexte(sans_clavier, fenetre))
                        print(f"[JUGE] {obs['activite'] if obs else 'pas de réponse lisible du modèle'}"
                              f"{' (ne fait rien)' if obs and obs['inactif'] else ''}")
                        if etat.observer(obs, time.time()):
                            import rgb_prisme
                            rouge = (await asyncio.to_thread(rgb_prisme.passer_rouge)
                                     if _cat_juge.action_autorisee("prisme_rgb") else None)
                            await parler(obs["remarque"])
                            if rouge:
                                await asyncio.sleep(juge.DUREE_ROUGE)
                                await asyncio.to_thread(rgb_prisme.restaurer, rouge)
        except Exception as e:
            print(f"[JUGE] Erreur boucle : {e!r}")
        await asyncio.sleep(juge.INTERVALLE)

# ── Protection Antivirus en temps réel (LIVE) ───────────────────────────────
AV_LIVE_PROTECTION_ENABLED = False
AV_LIVE_REPORTED_THREATS = set()

async def boucle_antivirus_live():
    """Surveille les dossiers sensibles et processus actifs toutes les 3 secondes."""
    global AV_LIVE_PROTECTION_ENABLED, AV_LIVE_REPORTED_THREATS
    import json
    import os
    import time
    import stat
    import shutil
    import psutil
    from antivirus_scanner import is_file_suspicious, get_exclusions, is_excluded, lance_depuis_temp

    # Charger l'état initial depuis la config
    try:
        cfg = _charger_config()
        AV_LIVE_PROTECTION_ENABLED = cfg.get("av_live_protection", False)
    except Exception:
        AV_LIVE_PROTECTION_ENABLED = False

    print(f"[AV LIVE] Protection en temps réel initialisée : {'ACTIF' if AV_LIVE_PROTECTION_ENABLED else 'INACTIF'}")

    last_check_time = time.time()

    while True:
        try:
            import jeu_leger                # en jeu (option « Bramio léger » du mode jeu) : on saute le tour
            if AV_LIVE_PROTECTION_ENABLED and not jeu_leger.actif():
                folders = [
                    os.path.expanduser("~/Desktop"),
                    os.path.expanduser("~/Downloads"),
                    os.environ.get("TEMP"),
                    os.environ.get("TMP"),
                    os.path.dirname(os.path.abspath(__file__))
                ]
                folders = list(set([os.path.abspath(f) for f in folders if f and os.path.exists(f)]))
                exclusions = get_exclusions()
                current_time = time.time()

                # 1. Surveillance des fichiers physiques
                for folder in folders:
                    try:
                        for file in os.listdir(folder):
                            filepath = os.path.join(folder, file)
                            if os.path.isfile(filepath):
                                try:
                                    mtime = os.path.getmtime(filepath)
                                    if mtime > last_check_time:
                                        normalized_filepath = os.path.normpath(filepath).lower()
                                        if normalized_filepath in AV_LIVE_REPORTED_THREATS:
                                            continue

                                        t_class, t_desc = is_file_suspicious(filepath)
                                        if t_class:
                                            if is_excluded(filepath, exclusions):
                                                continue

                                            AV_LIVE_REPORTED_THREATS.add(normalized_filepath)
                                            print(f"[AV LIVE] Menace détectée : {filepath} ({t_class})")

                                            # Tenter d'arrêter les processus verrouillant le fichier
                                            for proc in psutil.process_iter(['pid', 'name', 'exe']):
                                                try:
                                                    exe_path = proc.info.get('exe')
                                                    if exe_path and os.path.normpath(exe_path).lower() == normalized_filepath:
                                                        print(f"[AV LIVE] Arrêt du processus {proc.info['name']} (PID {proc.info['pid']})")
                                                        p = psutil.Process(proc.info['pid'])
                                                        p.terminate()
                                                        try:
                                                            p.wait(timeout=1.0)
                                                        except psutil.TimeoutExpired:
                                                            p.kill()
                                                except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                                                    pass

                                            # Rendre le fichier modifiable/supprimable
                                            try:
                                                os.chmod(filepath, stat.S_IWRITE)
                                            except Exception:
                                                pass

                                            # Déplacer vers quarantaine
                                            quarantine_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "quarantine")
                                            os.makedirs(quarantine_dir, exist_ok=True)
                                            safe_name = f"{int(time.time())}_{file}.quarantine"
                                            dest = os.path.join(quarantine_dir, safe_name)
                                            shutil.move(filepath, dest)

                                            # Alerte WebSocket
                                            msg = {
                                                "type": "av_live_threat_intercepted",
                                                "threat": {
                                                    "type": "file",
                                                    "name": file,
                                                    "target": filepath,
                                                    "class": t_class,
                                                    "desc": f"INTERCEPTÉ & SÉCURISÉ. {t_desc}"
                                                },
                                                "quarantine_file": safe_name
                                            }
                                            if CONNECTED_CLIENTS:
                                                asyncio.ensure_future(asyncio.gather(*[ws.send(json.dumps(msg)) for ws in CONNECTED_CLIENTS], return_exceptions=True))

                                            # Notification vocale
                                            asyncio.create_task(parler(f"Alerte sécurité, {nom_utilisateur()}. J'ai détecté et neutralisé une menace en temps réel : {file}. Le fichier suspect a été placé en quarantaine."))
                                except OSError:
                                    pass
                    except Exception as e:
                        print(f"[AV LIVE] Erreur dossier {folder} : {e}")

                # 2. Surveillance des processus actifs suspects
                for proc in psutil.process_iter(['pid', 'name', 'exe']):
                    try:
                        pid = proc.info.get('pid')
                        name = proc.info.get('name') or ''
                        exe = proc.info.get('exe') or ''

                        target_key = f"PID {pid} ({exe})"
                        normalized_exe = os.path.normpath(exe).lower() if exe else ""

                        if target_key in AV_LIVE_REPORTED_THREATS or (normalized_exe and normalized_exe in AV_LIVE_REPORTED_THREATS):
                            continue

                        name_lower = name.lower()
                        exe_lower = exe.lower()

                        detected = False
                        desc = ""
                        if "mimikatz" in name_lower or "miner.exe" in name_lower or "keylogger" in name_lower:
                            detected = True
                            desc = "Processus suspect (menace connue)"
                        elif lance_depuis_temp(name, exe):
                            if ("docker" in name_lower and "installer" in name_lower) or name_lower == "7zr.exe":
                                detected = False
                            else:
                                detected = True
                                desc = "Processus actif lancé depuis le dossier temporaire"

                        if detected:
                            if is_excluded(target_key, exclusions) or (exe and is_excluded(exe, exclusions)):
                                continue

                            AV_LIVE_REPORTED_THREATS.add(target_key)
                            print(f"[AV LIVE] Processus suspect neutralisé : {name} (PID {pid})")

                            # Arrêter le processus
                            p = psutil.Process(pid)
                            p.terminate()
                            try:
                                p.wait(timeout=1.0)
                            except psutil.TimeoutExpired:
                                p.kill()

                            # Alerte WebSocket
                            msg = {
                                "type": "av_live_threat_intercepted",
                                "threat": {
                                    "type": "process",
                                    "name": name,
                                    "target": target_key,
                                    "class": "Suspicious.ActiveProcess",
                                    "desc": f"PROCESSUS ARRÊTÉ & NEUTRALISÉ. {desc}"
                                }
                            }
                            if CONNECTED_CLIENTS:
                                asyncio.ensure_future(asyncio.gather(*[ws.send(json.dumps(msg)) for ws in CONNECTED_CLIENTS], return_exceptions=True))

                            asyncio.create_task(parler(f"Sécurité système, {nom_utilisateur()}. J'ai intercepté et arrêté un processus suspect actif : {name}."))
                    except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                        pass

                last_check_time = current_time
        except Exception as e:
            print(f"[AV LIVE] Erreur boucle principale : {e}")

        await asyncio.sleep(3)

def detecter_microphone() -> int | None:
    """
    Détecte le meilleur microphone disponible.

    Stratégie :
      1. Essaie l'index mémorisé dans jarvis_config.json
      2. Essaie le micro par défaut du système (index None)
      3. Parcourt tous les périphériques d'entrée disponibles
      4. Sauvegarde l'index retenu pour le prochain lancement

    Retourne l'index (int) du micro retenu, ou None si aucun trouvé
    (dans ce cas sr.Microphone() utilisera le défaut OS).
    """
    import json

    # ── Lister tous les périphériques PyAudio ────────────────
    if pyaudio:
        try:
            p = pyaudio.PyAudio()
            nb = p.get_device_count()
            inputs = []
            print("[MIC] Périphériques audio détectés :")
            for i in range(nb):
                try:
                    info = p.get_device_info_by_index(i)
                    if info.get("maxInputChannels", 0) > 0:
                        nom = info.get("name", f"Périphérique {i}")
                        inputs.append((i, nom))
                        print(f"      [{i}] {nom}")
                except Exception:
                    pass
            p.terminate()

            if not inputs:
                print("[MIC] ⚠ Aucun périphérique d'entrée détecté par PyAudio.")
        except Exception as e:
            print(f"[MIC] Impossible de lister les périphériques : {e}")
            inputs = []
    else:
        inputs = []
        print("[MIC] PyAudio absent — mode fallback speech_recognition uniquement.")

    # ── Récupérer l'index mémorisé ───────────────────────────
    cfg = _charger_config()
    index_memo = cfg.get("mic_device_index", None)

    # ── Fonction de test d'un index ──────────────────────────
    def _tester_index(idx):
        """Retourne True si sr.Microphone(device_index=idx) s'ouvre correctement."""
        try:
            kwargs = {} if idx is None else {"device_index": idx}
            mic_test = sr.Microphone(**kwargs)
            r_test = sr.Recognizer()
            with mic_test as src:
                r_test.adjust_for_ambient_noise(src, duration=0.3)
            return True
        except Exception as e:
            label = "défaut" if idx is None else str(idx)
            print(f"[MIC]   Index {label} → KO ({e})")
            return False

    # ── Priorité 1 : index mémorisé ──────────────────────────
    if index_memo is not None:
        nom_memo = next((n for i, n in inputs if i == index_memo), f"Index {index_memo}")
        print(f"[MIC] Test du micro mémorisé : [{index_memo}] {nom_memo}")
        if _tester_index(index_memo):
            print(f"[MIC] ✔ Micro retenu (mémorisé) : [{index_memo}] {nom_memo}")
            return index_memo
        else:
            print(f"[MIC] Micro mémorisé introuvable, recherche d'un remplaçant…")

    # ── Priorité 2 : micro par défaut OS ─────────────────────
    print("[MIC] Test du micro par défaut système…")
    if _tester_index(None):
        # Identifier son index réel si possible
        idx_reel = None
        if pyaudio:
            try:
                p = pyaudio.PyAudio()
                idx_reel = p.get_default_input_device_info().get("index", None)
                p.terminate()
            except Exception:
                pass
        nom_defaut = next((n for i, n in inputs if i == idx_reel), "Défaut système")
        print(f"[MIC] ✔ Micro retenu (défaut) : [{idx_reel}] {nom_defaut}")
        _sauvegarder_config({"mic_device_index": idx_reel})
        return idx_reel

    # ── Priorité 3 : parcourir tous les périphériques ────────
    print("[MIC] Recherche sur tous les périphériques disponibles…")
    for idx, nom in inputs:
        print(f"[MIC]   Test [{idx}] {nom}…")
        if _tester_index(idx):
            print(f"[MIC] ✔ Micro retenu (fallback) : [{idx}] {nom}")
            _sauvegarder_config({"mic_device_index": idx})
            return idx

    # ── Aucun micro fonctionnel ───────────────────────────────
    print("[MIC] ⚠ Aucun microphone fonctionnel trouvé.")
    accueil_console.dire("  Aucun micro trouvé : écris-moi, ou branche-en un.")
    print("[MIC]   Vérifiez que votre micro est branché et autorisé dans")
    print("[MIC]   Paramètres Windows → Confidentialité → Microphone.")
    _sauvegarder_config({"mic_device_index": None})
    return None

def _fermer_micro(mic):
    """Ferme le flux gardé ouvert entre deux écoutes ; ne fait rien s'il l'est déjà."""
    if getattr(mic, "stream", None) is not None:
        try:
            mic.__exit__(None, None, None)
        except Exception as e:
            print(f"[MIC] Fermeture : {e!r}")
            mic.stream = None


def ecouter():
    global is_listening, jarvis_actif, dernier_message, STOP_PARLER, is_speaking, MIC_NEED_RELOAD

    import oreille
    if _charger_config().get("oreille", "parakeet") != "google" and not oreille.jeu_en_cours():
        oreille.demarrer()  # Parakeet se charge (~20 s) pendant que Google assure les premières phrases

    r   = sr.Recognizer()

    # ── Détection automatique du micro ───────────────────────
    mic_index = detecter_microphone()
    if mic_index is not None:
        mic = sr.Microphone(device_index=mic_index)
        print(f"[BRAMIO] Microphone sélectionné : index {mic_index}")
    else:
        mic = None
        while mic is None:
            try:
                mic = sr.Microphone()
            except OSError:   # aucun micro : le clavier marche, on réessaie sans planter l'écoute (vu sur un Windows neuf)
                time.sleep(30)
        print("[BRAMIO] Microphone : périphérique par défaut système")

    # -- Réglages de patience (Patience de l'écoute) --
    r.pause_threshold        = 0.8  # Temps de silence autorisé (en s) avant de couper (ajusté pour un confort naturel et rapide)
    r.non_speaking_duration  = 0.6  # Durée de silence minimale pour valider (ajusté pour un confort naturel et rapide)
    r.energy_threshold       = 300  # Sensibilité au bruit
    r.dynamic_energy_threshold = True

    # ── Calibration bruit ambiant ─────────────────────────────
    try:
        with mic as source:
            r.adjust_for_ambient_noise(source, duration=1)
    except Exception as e:
        print(f"[MIC] ⚠ Calibration impossible : {e}")
        # Retenter avec le micro par défaut
        mic = sr.Microphone()
        try:
            with mic as source:
                r.adjust_for_ambient_noise(source, duration=1)
        except Exception:
            pass

    print("[BRAMIO] Microphone pret. En attente de 'Bramio' ou session active...")

    while True:
        try:
            # Bramio EN TRAIN DE PARLER — pause silencieuse pour éviter le larsen/feedback
            if is_speaking:
                _fermer_micro(mic)
                time.sleep(0.2)
                continue

            # MICRO COUPÉ — pause silencieuse
            if MIC_MUTED:
                _fermer_micro(mic)
                time.sleep(0.3)
                continue

            # CHANGEMENT DE MICRO demandé depuis les paramètres
            if MIC_NEED_RELOAD:
                _fermer_micro(mic)
                MIC_NEED_RELOAD = False
                _forced = MIC_FORCED_INDEX
                MIC_FORCED_INDEX = None
                if _forced is not None:
                    # Index imposé explicitement par l'utilisateur — application directe
                    try:
                        _mic_test = sr.Microphone(device_index=_forced)
                        with _mic_test as _src:
                            r.adjust_for_ambient_noise(_src, duration=0.3)
                        mic = _mic_test
                        print(f"[MIC] ✔ Micro changé vers index forcé : {_forced}")
                    except Exception as _e:
                        print(f"[MIC] ⚠ Index forcé {_forced} KO ({_e}), repli sur détection auto")
                        _auto_idx = detecter_microphone()
                        mic = sr.Microphone(device_index=_auto_idx) if _auto_idx is not None else sr.Microphone()
                else:
                    # Reload standard (micro débranché, etc.)
                    new_idx = detecter_microphone()
                    mic = sr.Microphone(device_index=new_idx) if new_idx is not None else sr.Microphone()
                    try:
                        with mic as source:
                            r.adjust_for_ambient_noise(source, duration=0.5)
                    except Exception:
                        pass
                    print(f"[MIC] Micro rechargé → index {new_idx}")
                continue

            # Mise à jour en direct de la sensibilité (seuil d'énergie) et du mode dynamique
            # `sens` est posé AVANT le try : il sert plus bas au plancher de
            # bruit, et une config illisible ne doit pas y provoquer un
            # NameError au milieu de la boucle d'écoute.
            sens = 300
            try:
                cfg = _charger_config()
                dynamic_sens = cfg.get("mic_dynamic_sensitivity", True)
                sens = cfg.get("mic_sensitivity", 300)

                if r.dynamic_energy_threshold != dynamic_sens:
                    r.dynamic_energy_threshold = dynamic_sens
                    print(f"[MIC] Sensibilité dynamique mise à jour : {dynamic_sens}")

                if not dynamic_sens:
                    if r.energy_threshold != sens:
                        r.energy_threshold = sens
                        print(f"[MIC] Sensibilité manuelle (seuil d'énergie) mise à jour : {sens}")
                else:
                    if r.energy_threshold < sens:
                        r.energy_threshold = sens
            except Exception as _cfg_err:
                print(f"[MIC] Erreur lecture config sensibilité : {_cfg_err}")

            # GESTION DU TIMEOUT DE SESSION
            if jarvis_actif and (time.time() - dernier_message > SESSION_TIMEOUT):
                print("[BRAMIO] Timeout session. Retour en veille.")
                jarvis_actif = False

            # L'oreille (oreille.py) écoute en continu : micro + Silero + Parakeet, même pendant qu'il parle.
            # Sinon (absente, en chargement, partie en cours, « oreille »: « google »), l'écoute d'avant.
            texte = None
            if _charger_config().get("oreille", "parakeet") != "google":
                is_listening = True
                send_web_broadcast_sync({"action": "set_state", "state": "active" if jarvis_actif else "listening"})
                texte = oreille.prochaine_phrase(attente=2)
                is_listening = False
                if texte == "":
                    continue  # rien entendu
                if texte is not None:
                    send_web_broadcast_sync({"action": "set_state", "state": "thinking"})
            if texte is None:
                try:
                    # Le micro reste ouvert d'une écoute à l'autre : le rouvrir toutes les 2 s rendait sourd un instant, et
                    # « Bramio, pourquoi mon PC rame » arrivait en « pc rame ».
                    if mic.stream is None:
                        mic.__enter__()
                    is_listening = True
                    state = "active" if jarvis_actif else "listening"
                    send_web_broadcast_sync({"action": "set_state", "state": state})
                    if jarvis_actif:
                        send_web_broadcast_sync({"action": "user_listening"})

                    # Un « oui » dure 0,2 s, et speech_recognition jette tout ce qui dure moins de 0,3 s : on l'accepte quand
                    # Bramio vient de parler. Le reste du temps, 0,3 s évite d'envoyer chaque clic de souris à Google.
                    r.phrase_threshold = 0.1 if jarvis_actif else 0.3
                    audio = r.listen(mic, timeout=2, phrase_time_limit=15)

                    is_listening = False
                    send_web_broadcast_sync({"action": "set_state", "state": "thinking"})
                except sr.WaitTimeoutError:
                    is_listening = False
                    raise  # Re-lever pour le gestionnaire WaitTimeoutError existant
                except (OSError, AttributeError, ValueError) as _mic_hw_err:
                    is_listening = False
                    _fermer_micro(mic)
                    _err_str = str(_mic_hw_err)
                    if any(k in _err_str for k in ["Invalid input device", "No Default Input", "unanticipated", "[Errno"]):
                        print(f"[MIC] ⚠ Périphérique audio invalide/perdu ({_mic_hw_err}) — rechargement demandé")
                        MIC_NEED_RELOAD = True
                        time.sleep(1)
                        continue
                    raise

                # ── Transcription — Nemotron ASR (local) ou Google (cloud) ──
                raw_data = audio.get_raw_data(convert_rate=16000, convert_width=2)

                # Filtrage par durée minimale de 0.5s pour éviter les micro-bruits
                audio_duration = len(raw_data) / 32000.0
                if audio_duration < 0.5:
                    print(f"[ASR] Segment ignoré (trop court : {audio_duration:.2f}s)")
                    send_web_broadcast_sync({"action": "set_state", "state": "idle"})
                    continue

                # Vérification de l'énergie moyenne du segment (RMS) pour éliminer les bruits/souffles
                try:
                    import numpy as _np
                    _pcm = _np.frombuffer(raw_data, dtype=_np.int16).astype(_np.float32)
                    rms_energy = int(_np.sqrt(_np.mean(_pcm ** 2))) if len(_pcm) > 0 else 0
                except Exception:
                    rms_energy = 9999  # Fallback si numpy indisponible

                # Plancher de bruit — SUIT le reglage de sensibilite, au lieu du
                # 250 code en dur qu'aucun reglage ne pouvait atteindre.
                #
                # Mesure du 31/08/2026 sur ce poste : l'entree par defaut donne
                # RMS 9 a 42, cretes ~200. Le seuil de 250 rejetait donc CHAQUE
                # segment, y compris la parole — et le seul message etait une
                # ligne de console que personne ne lit. « Bramio ne m'entend
                # pas » venait de la, pas du micro.
                #
                # Le facteur 0.5 garde la proportion d'origine (250 pour une
                # sensibilite de 500) tout en rendant le plancher REGLABLE : la
                # meme molette du panneau agit desormais sur les deux verrous.
                # Plancher absolu de 20 pour continuer a jeter le silence pur.
                _seuil_rms = max(20, int(sens * 0.5))
                print(f"[ASR] Énergie moyenne du segment : {rms_energy} "
                      f"(seuil minimum : {_seuil_rms}, sensibilité : {sens})")
                if rms_energy < _seuil_rms:
                    print("[ASR] Segment ignoré (bruit ou silence sous le seuil)")
                    send_web_broadcast_sync({"action": "set_state", "state": "idle"})
                    continue

                if NEMOTRON_ASR_ENABLED and _nemotron_instance is not None:
                    texte = _nemotron_instance.transcrire(raw_data, sample_rate=16000).lower().strip()
                else:
                    # L'oreille (oreille.py : Parakeet en local, processus à part) ; Google si elle est absente,
                    # en chargement, désactivée (« oreille »: « google ») ou pendant une partie.
                    # Google d'abord (meilleur sur ce micro, mesuré le 23/10) ; sans Internet, Parakeet (oreille.py).
                    try:
                        texte = oreille.choisir_phrase(r.recognize_google(audio, language="fr-FR", show_all=True))
                        if not texte:
                            raise sr.UnknownValueError()
                    except sr.RequestError:
                        texte = oreille.transcrire(raw_data)
                        if texte is None:
                            raise
                    texte = texte.lower().strip()
            texte = nom_entendu(texte.lower().strip())

            if not texte:
                send_web_broadcast_sync({"action": "set_state", "state": "idle"})
                continue  # Transcription vide — on ignore

            print(f"[ENTENDU] {texte}")

            if oreille.est_coupure_seule(texte):  # « stop », « Bramio, attends » : il s'est tu, rien à répondre
                jarvis_actif = True
                dernier_message = time.time() - SESSION_TIMEOUT + SUITE_CONVERSATION
                continue

            # GESTION INTERRUPTION DURANT LA PAROLE
            if is_speaking and ("tais-toi" in texte or "silence" in texte or "tais toi" in texte):
                STOP_PARLER = True
                continue

            # MOTS-CLÉS DE SOMMEIL
            SLEEP_WORDS = ["merci", "ce sera tout", "repos", "au revoir", "silence", "tais-toi", "tais toi"]
            if any(word in texte for word in SLEEP_WORDS):
                if jarvis_actif:
                    jarvis_actif = False
                    loop = asyncio.new_event_loop()
                    loop.run_until_complete(parler("OK, je me mets en veille."))
                    loop.close()
                continue

            # Détection du mot-clé avec vérification stricte (mot entier) pour éviter les déclenchements accidentels
            wake_word_detected = False
            if motif_eveil().search(texte):
                wake_word_detected = True

            if wake_word_detected or jarvis_actif:
                _fermer_micro(mic)  # il va parler : rien de sa propre voix ne doit rester dans le tampon
                # Envoi de la transcription de l'utilisateur au frontend
                send_web_broadcast_sync({"action": "user_speech", "text": texte})

                accueil_console.dire("  Toi     " + texte)
                if wake_word_detected:
                    print("[BRAMIO] Mot-clé détecté.")
                    jarvis_actif = True

                dernier_message = time.time()
                commande = nettoyer_commande(texte)

                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)

                if commande:
                    # Une commande a été reçue -> on désactive la veille prolongée immédiatement
                    # pour éviter d'écouter les bruits de fond après l'exécution.
                    jarvis_actif = False
                    action_pc = executer_action_pc(commande)
                    if action_pc:
                        loop.run_until_complete(parler(action_pc))
                    else:
                        loop.run_until_complete(traiter_reponse_ia(commande))
                    # Suite de conversation : quelques secondes après la réponse, on répond sans redire
                    # « Bramio » (la session expire SUITE_CONVERSATION s après, via SESSION_TIMEOUT).
                    jarvis_actif = True
                    dernier_message = time.time() - SESSION_TIMEOUT + float(_charger_config().get("suite_conversation", SUITE_CONVERSATION))
                else:
                    if wake_word_detected: # "Bramio" tout seul
                        loop.run_until_complete(parler("Oui, je t'écoute."))

                loop.close()
            else:
                pass

        except sr.WaitTimeoutError:
            pass
        except sr.UnknownValueError:
            pass
        except OSError as e:
            # Micro débranché ou périphérique perdu — on tente de le relancer
            _fermer_micro(mic)
            print(f"[MIC] ⚠ Périphérique audio perdu ({e}). Tentative de récupération…")
            time.sleep(2)
            try:
                mic_index = detecter_microphone()
                if mic_index is not None:
                    mic = sr.Microphone(device_index=mic_index)
                else:
                    mic = sr.Microphone()
                with mic as source:
                    r.adjust_for_ambient_noise(source, duration=0.5)
                print("[MIC] ✔ Microphone récupéré avec succès.")
            except Exception as e2:
                print(f"[MIC] Impossible de récupérer le microphone : {e2}")
                time.sleep(3)
        except Exception as e:
            print(f"Erreur écoute : {e}")
            time.sleep(1)

def monitor_claps():
    if not pyaudio:
        print("[CLAP] PyAudio absent — detection des applaudissements desactivee.")
        return
    try:
        import numpy as _np_clap
        p = pyaudio.PyAudio()
        # On ouvre le flux
        # Utiliser le même micro que la détection vocale
        cfg_clap = _charger_config()
        mic_idx_clap = cfg_clap.get("mic_device_index", None)
        open_kwargs = dict(format=pyaudio.paInt16, channels=1, rate=44100,
                          input=True, frames_per_buffer=1024)
        if mic_idx_clap is not None:
            open_kwargs["input_device_index"] = mic_idx_clap
        stream = p.open(**open_kwargs)
        print("[CLAP] Détection des applaudissements activée.")

        print("[CLAP] Détection des doubles applaudissements activée.")

        last_clap_time = 0

        while True:
            try:
                data = stream.read(1024, exception_on_overflow=False)
                _pcm_clap = _np_clap.frombuffer(data, dtype=_np_clap.int16).astype(_np_clap.float32)
                rms = int(_np_clap.sqrt(_np_clap.mean(_pcm_clap ** 2))) if len(_pcm_clap) > 0 else 0

                # ON IGNORE LE CLAP UNIQUEMENT SI LE MODE IRON MAN EST ÉTEINT OU SI Bramio PARLE
                if not MODE_IRON_MAN or is_speaking or is_thinking:
                    last_clap_time = 0
                    continue

                if rms > CLAP_THRESHOLD:
                    current_time = time.time()
                    diff = current_time - last_clap_time

                    if 0.1 < diff < 0.8:
                        global VIDEO_LANCEE
                        print(f"\n[CLAP] !!! DOUBLE CLAP DÉTECTÉ !!!")
                        entity_id = PIECES_LUMIERES.get("salon", "light.salon")

                        # On vérifie l'état actuel
                        etat_actuel = ha_get_etat(entity_id)

                        if etat_actuel != "on":
                            # ON ALLUME
                            print(f"[CLAP] Action : ALLUMER")
                            ha_lumiere(entity_id, "on")

                            if not VIDEO_LANCEE:
                                print(f"[CLAP] Lancement initial de la vidéo...")
                                _ouvrir_url("https://www.youtube.com/watch?v=KU5V5WZVcVE")
                                VIDEO_LANCEE = True
                                def seq():
                                    time.sleep(5)
                                    pyautogui.press('f')
                                threading.Thread(target=seq, daemon=True).start()
                            else:
                                print(f"[CLAP] Reprise de la vidéo (Play)...")
                                pyautogui.press('k')
                        else:
                            # ON ÉTEINT
                            print(f"[CLAP] Action : ÉTEINDRE")
                            ha_lumiere(entity_id, "off")
                            if VIDEO_LANCEE:
                                print(f"[CLAP] Mise en pause de la vidéo...")
                                pyautogui.press('k')

                        # Gros debounce après une action réussie
                        time.sleep(3.0)
                        last_clap_time = 0 # Reset
                    else:
                        # C'est peut-être le premier clap
                        last_clap_time = current_time
            except Exception as e:
                # Si erreur de lecture (ex: micro débranché), on attend et on continue
                time.sleep(0.5)
                continue

    except Exception as e:
        print(f"[CLAP] Erreur fatale détection claps : {e}")

def verifier_mises_a_jour():
    """Vérifie si une nouvelle version est disponible sur le serveur."""
    global DERNIERE_MAJ_INFO
    try:
        print(f"[UPDATE] Verification des mises a jour...")
        response = requests.get(UPDATE_JSON_URL, timeout=10)
        if response.status_code == 200:
            data = response.json()
            remote_version = data.get("version", "4.0")

            # Comparaison de version
            if remote_version > CURRENT_VERSION:
                print(f"[UPDATE] NOUVELLE VERSION DETECTEE : {remote_version}")
                DERNIERE_MAJ_INFO = {
                    "type": "update_available",
                    "version": remote_version,
                    "url": data.get("download_url", "https://github.com/bramio-app/bramio/releases"),
                    "changelog": data.get("changelog", "")
                }
            else:
                print(f"[UPDATE] Systeme a jour (v{CURRENT_VERSION})")
                DERNIERE_MAJ_INFO = None
        else:
            print(f"[UPDATE] Serveur injoignable (Status: {response.status_code})")
    except Exception as e:
        print(f"[UPDATE] Erreur lors de la verification : {e}")

def verifier_mises_a_jour_loop():
    """Boucle de vérification périodique (toutes les 4 heures)."""
    while True:
        time.sleep(14400)
        verifier_mises_a_jour()

def start_ia():
    threading.Thread(target=monitor_claps, daemon=True).start()
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)

    async def start_ws():
        global WEB_LOOP
        WEB_LOOP = asyncio.get_running_loop()
        # Sans jeton, le WebSocket n'a aucune authentification : on ne
        # l'ouvre alors qu'a cette machine. Le reseau (telephone, autre PC)
        # exige JARVIS_ACCESS_TOKEN.
        _hote_ws = "0.0.0.0" if jeton_acces() and not MODE_SERVEUR else "127.0.0.1"
        print(f"[WEB] Serveur WebSocket demarre sur ws://{_hote_ws}:8765")
        if jeton_acces():
            print(f"[WEB] Accessible depuis le reseau : ws://{LOCAL_IP}:8765")
        else:
            print("[WEB] JARVIS_ACCESS_TOKEN vide : WebSocket limite a cette machine. "
                  "Pour y acceder depuis le telephone ou le reseau, relancez "
                  "l'assistant de configuration (installeur.py), qui genere le "
                  "jeton dans .env, puis redemarrez Bramio.")

        # Lancer le monitoring système en arrière-plan
        asyncio.create_task(broadcast_system_stats())

        # Lancer la boucle de vérification des rappels
        asyncio.create_task(boucle_rappels())

        # Lancer la boucle de protection antivirus en temps réel
        asyncio.create_task(boucle_antivirus_live())

        # Lancer la boucle de veille du ciel (avions militaires / jets privés)
        asyncio.create_task(boucle_surveillance_ciel())

        # Prévenir si le micro est coupé dans Windows (micro_etat.py)
        asyncio.create_task(boucle_micro_coupe())

        # Lancer la boucle de surveillance des décollages de fusées
        asyncio.create_task(boucle_surveillance_fusees())

        # Lancer la boucle de traitement des tâches « pour cette nuit »
        asyncio.create_task(boucle_taches_nocturnes())

        # Veille des sujets choisis par l'utilisateur (un contrôle par jour)
        asyncio.create_task(boucle_veille_sujets())

        # Emploi du temps Pronote recopié dans Google Agenda
        asyncio.create_task(boucle_agenda_scolaire())

        # Quiz de révision des évaluations du lendemain (après 17h30)
        asyncio.create_task(boucle_revisions())

        # Detection de presence webcam (opt-in, desactivee par defaut)
        asyncio.create_task(boucle_surveillance_bureau())

        # Le juge : remarque quand l'utilisateur ne fait rien (opt-in, « juge-moi »)
        asyncio.create_task(boucle_juge())

        # Bot Discord (texte, commandes complètes) — no-op silencieux si
        # DISCORD_BOT_TOKEN/DISCORD_USER_ID absents du .env.
        import discord_bot
        asyncio.create_task(discord_bot.demarrer_bot_discord())

        async with websockets.serve(ws_handler, _hote_ws, 8765):
            await asyncio.Future()

    threading.Thread(target=lambda: asyncio.run(start_ws()), daemon=True).start()

    # Message d'accueil personnalisé et dynamique au démarrage (surtout pour Fenrir)
    cfg = _charger_config()
    voix_choisie = cfg.get("voice", "male")
    if voix_choisie == "gemini_fenrir":
        import random
        greetings = [
            f"Bonjour {nom_utilisateur()}, comment vas-tu aujourd'hui ?",
            f"Bonjour {nom_utilisateur()}, j'espère que tu as passé une bonne nuit. Que faisons-nous aujourd'hui ?",
            f"Bonjour {nom_utilisateur()}. Ravi de te retrouver. J'espère que tout se passe bien pour toi.",
            f"Bonjour {nom_utilisateur()}. Protocoles opérationnels. Je suis prêt à t'assister pour cette journée.",
            f"Salut {nom_utilisateur()} ! Prêt pour une nouvelle session de travail ?",
            f"Bonjour {nom_utilisateur()}. Content de te revoir. J'espère que tout va pour le mieux aujourd'hui !",
            f"Bonjour {nom_utilisateur()}. Je suis en ligne. Comment puis-je t'aider en ce moment ?"
        ]
        startup_msg = random.choice(greetings)
    else:
        startup_msg = f"Bonjour, {nom_utilisateur()}"

    loop.run_until_complete(parler(startup_msg))
    loop.close()
    if not MODE_SERVEUR:
        ecouter()

# ==========================================
# LANCEMENT — MODE CONSOLE + FRONTEND WEB
# ==========================================
# Ursina desactive : l'interface est maintenant le frontend Three.js
# Interface : le HUD (voir INTERFACE_DIR / INTERFACE_PORT plus bas).
# L'ancien frontend Three.js reste sur disque dans frontend/, en reserve.
# Le WebSocket est deja demarre par start_ia() sur ws://localhost:8765

if pygame:
    pygame.init()
    try:
        pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
    except pygame.error as _e_son:   # ni haut-parleur ni casque : Bramio s'arrêtait ici (vu sur un Windows neuf, 02/01)
        print(f"[AUDIO] Aucune sortie son ({_e_son}) : Bramio répond à l'écran seulement. Branche-en une puis relance-le.")
        os.environ["SDL_AUDIODRIVER"] = "dummy"
        pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
else:
    print("[INFO] Pygame absent — demarrage sans audio TTS.")

def start_mobile_http_server():
    """Serveur HTTP multi-thread pour servir l'interface mobile sur le port 8000.

    Le serveur est multi-thread (ThreadingHTTPServer) pour gérer les requêtes
    parallèles des navigateurs mobiles sans bloquer (CSS, JS, HTML en simultané).
    Lance aussi un serveur de redirection sur le port 80 :
      → http://<IP-du-PC>  redirige automatiquement vers http://<IP-du-PC>:8000
    """
    import http.server
    import socketserver
    mobile_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mobile")
    if not os.path.exists(mobile_dir):
        print("[MOBILE] Dossier mobile/ introuvable, serveur non demarre.")
        return

    class MobileHandler(http.server.SimpleHTTPRequestHandler):
        """Sert mobile/ — avec contrôle d'accès par jeton.

        Sans ce contrôle, tout le dossier est public : interface, code, et tout
        fichier qu'on y déposerait (les modèles IA, par exemple). Anodin sur un
        réseau domestique, inacceptable dès qu'un tunnel est ouvert.

        Le jeton s'apporte une seule fois par `?k=<jeton>` : il est alors posé
        en cookie et l'URL est nettoyée par une redirection, pour qu'il ne
        traîne ni dans l'historique ni dans les en-têtes Referer.
        """

        def __init__(self, *args, **kwargs):
            # Doit exister AVANT super().__init__ : celui-ci traite la requete
            # immediatement et end_headers() lit cet attribut.
            self._cookie_a_poser = None
            super().__init__(*args, directory=mobile_dir, **kwargs)

        def log_message(self, format, *args):
            pass  # Silencieux

        def _jeton_fourni(self):
            """Jeton présenté par la requête : cookie, sinon paramètre ?k=."""
            from http.cookies import SimpleCookie
            brut = self.headers.get("Cookie", "")
            if brut:
                try:
                    biscuit = SimpleCookie(brut)
                    if "jarvis_k" in biscuit:
                        return biscuit["jarvis_k"].value
                except Exception:
                    pass
            requete = urlparse(self.path).query
            return parse_qs(requete).get("k", [""])[0]

        def _autorise(self) -> bool:
            attendu = jeton_acces()
            if not attendu:
                return True  # non configuré : comportement historique
            return hmac.compare_digest(self._jeton_fourni() or "", attendu)

        def _refuser(self):
            corps = ("<!doctype html><meta charset=utf-8>"
                     "<title>Bramio</title>"
                     "<body style='font-family:system-ui;background:#111;color:#ddd;"
                     "display:flex;align-items:center;justify-content:center;height:100vh'>"
                     "<div style='text-align:center'><h1>🔒 Accès restreint</h1>"
                     "<p>Ajoute <code>?k=&lt;ton-jeton&gt;</code> à l'adresse, une seule fois."
                     "</p></div></body>").encode("utf-8")
            self.send_response(401)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(corps)))
            self.end_headers()
            self.wfile.write(corps)

        def end_headers(self):
            """Pose le cookie d'accès sur la réponse en cours, si besoin.

            ⚠️ SURTOUT PAS DE REDIRECTION 302 ICI.
            Un service worker déjà installé intercepte la navigation et appelle
            `fetch(event.request)`, dont le mode de redirection est "manual"
            pour une navigation : la 302 devient une réponse *opaqueredirect*
            que Safari refuse de renvoyer, d'où
            « FetchEvent.respondWith received an error: Returned response is null ».
            Résultat : la page ne charge plus, DONC le service worker ne peut
            plus se mettre à jour — l'app se retrouve définitivement bloquée.

            On sert donc le contenu directement (200) en joignant le cookie.
            """
            if getattr(self, "_cookie_a_poser", None):
                # HttpOnly : illisible en JavaScript. SameSite=Lax : pas envoyé
                # depuis un site tiers. 1 an, pour ne pas redemander à chaque visite.
                self.send_header("Set-Cookie",
                                 f"jarvis_k={self._cookie_a_poser}; Path=/; "
                                 f"Max-Age=31536000; HttpOnly; SameSite=Lax")
                self._cookie_a_poser = None
            super().end_headers()

        def _controler(self) -> bool:
            if not self._autorise():
                self._refuser()
                return False
            # Jeton correct passé dans l'URL : on le mémorise pour le poser en
            # cookie sur cette même réponse, sans rediriger.
            if "k=" in urlparse(self.path).query:
                self._cookie_a_poser = self._jeton_fourni()
                # On retire ?k= du chemin pour que le fichier soit bien trouvé.
                morceaux = urlparse(self.path)
                restant = [(c, v) for c, v in parse_qsl(morceaux.query) if c != "k"]
                self.path = morceaux.path + (("?" + urlencode(restant)) if restant else "")
            return True

        def do_GET(self):
            if not self._controler():
                return
            # Le cookie est HttpOnly, donc illisible en JS — mais le WebSocket a
            # besoin du jeton. Ce point d'accès le délivre, et il n'est
            # atteignable qu'avec un cookie déjà valide (_controler ci-dessus).
            if urlparse(self.path).path == "/__ws_token":
                corps = json.dumps({"token": jeton_acces()}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(corps)))
                self.end_headers()
                self.wfile.write(corps)
                return
            super().do_GET()

        def do_HEAD(self):
            if self._controler():
                super().do_HEAD()

    class ThreadingHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
        """Serveur HTTP multi-thread — chaque requête est traitée dans son propre thread."""
        daemon_threads = True  # Les threads s'arrêtent proprement avec le programme

    # ── Serveur principal sur :8000 ─────────────────────────────────────────
    server = ThreadingHTTPServer(("0.0.0.0", 8000), MobileHandler)
    print(f"[MOBILE] Serveur HTTP demarre sur http://{LOCAL_IP}:8000")

    # ── Redirection automatique depuis le port 80 → 8000 ───────────────────
    # Permet de taper juste l'IP sur le téléphone sans mettre :8000
    class RedirectHandler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            target = f"http://{LOCAL_IP}:8000{self.path}"
            self.send_response(301)
            self.send_header("Location", target)
            self.end_headers()
        def log_message(self, format, *args):
            pass  # Silencieux

    def _start_redirect_server():
        try:
            redirect_server = ThreadingHTTPServer(("0.0.0.0", 80), RedirectHandler)
            print(f"[MOBILE] Redirection port 80 → 8000 active (tapez juste l'IP sur mobile)")
            redirect_server.serve_forever()
        except OSError as e:
            # Port 80 peut nécessiter des droits admin — pas bloquant
            print(f"[MOBILE] Redirection port 80 non disponible (droits insuffisants) : {e}")
            print(f"[MOBILE] Sur mobile, utilisez http://{LOCAL_IP}:8000")

    threading.Thread(target=_start_redirect_server, daemon=True).start()
    server.serve_forever()

def pid_ecoute_toutes_interfaces(netstat, port):
    """PID qui ecoute sur 0.0.0.0:port ou [::]:port dans une sortie de `netstat -ano`, sinon None.

    Port exact (avant, « :80 » attrapait aussi 8000, 8001, 8443...) et seulement l'adresse que Bramio
    prend lui-meme : un service local sur 127.0.0.1 au meme port (ShadowBroker sur 127.0.0.1:8000)
    cohabite avec lui et etait tue a chaque demarrage (08/10/2026).
    """
    for line in netstat.splitlines():
        parts = line.split()
        if (len(parts) >= 5 and parts[0] == "TCP" and parts[1] in (f"0.0.0.0:{port}", f"[::]:{port}")
                and parts[3] in ("LISTENING", "ÉCOUTE") and parts[-1].isdigit()):
            return int(parts[-1])
    return None


def attendre_vite(processus, ecoute, delai, pas=1.0, dormir=time.sleep):
    """« ok » quand l'interface repond, « mort » si npm s'est arrete, « delai » s'il tourne encore.

    Au demarrage de Windows, vite a mis 2 min 30 a ouvrir :8001 (22/10/2026). Le delai fixe de
    15 s faisait alors servir dist/ par Python (build du 04/09) pendant que vite demarrait quand
    meme : deux serveurs sur :8001, et la fenetre ouverte sur la vieille version du HUD.
    """
    fin = time.monotonic() + delai
    while True:
        if ecoute():
            return "ok"
        if processus.poll() is not None:
            return "mort"
        if time.monotonic() >= fin:
            return "delai"
        dormir(pas)


def liberer_port(port):
    """Tue l'instance precedente qui occupe le port donne sur toutes les interfaces (Windows)."""
    try:
        result = subprocess.run(
            ["netstat", "-ano"],
            capture_output=True
        )
        stdout = result.stdout.decode(errors='ignore')
        pid = pid_ecoute_toutes_interfaces(stdout, port)
        if pid is not None and pid != os.getpid():
            fait = subprocess.run(["taskkill", "/F", "/PID", str(pid)], capture_output=True).returncode == 0
            print(f"[DÉMARRAGE] Port {port} {'libéré' if fait else 'toujours pris'} (PID {pid}).")
    except Exception as e:
        print(f"[DÉMARRAGE] Impossible de libérer le port {port} : {e}")

# ── NETTOYAGE CACHE WEBVIEW (anti-cache après mise à jour) ─────────────────
def vider_cache_webview_si_nouvelle_version():
    """
    Supprime le cache WebView2 (EBWebView/Default/*) si la version
    enregistrée dans un fichier marqueur est différente de CURRENT_VERSION.
    Cela force le rechargement complet de l'interface après une mise à jour.
    """
    import shutil
    app_dir = os.path.dirname(os.path.abspath(__file__))
    marker_file = os.path.join(app_dir, ".jarvis_cache_version")

    # Lire la version précédente
    version_en_cache = None
    try:
        if os.path.exists(marker_file):
            with open(marker_file, "r", encoding="utf-8") as f:
                version_en_cache = f.read().strip()
    except Exception:
        pass

    if version_en_cache == CURRENT_VERSION:
        # Même version → rien à faire
        return

    # Nouvelle version ou premier lancement → vider le cache WebView2
    print(f"[CACHE] Version changée ({version_en_cache} → {CURRENT_VERSION}) : nettoyage du cache WebView2...")

    # Le cache pywebview est dans %APPDATA%\pywebview\EBWebView\Default\
    appdata = os.environ.get("APPDATA", "")
    webview_data_dir = os.path.join(appdata, "pywebview", "EBWebView", "Default")

    # Sous-dossiers à supprimer (cache pur, pas les données utilisateur critiques)
    cache_folders = [
        "Cache",
        "Code Cache",
        "Service Worker",
        "GPUCache",
        "DawnGraphiteCache",
        "DawnWebGPUCache",
        "blob_storage",
        "Session Storage",
        "Local Storage",
        "IndexedDB",
    ]

    if os.path.isdir(webview_data_dir):
        for folder in cache_folders:
            target = os.path.join(webview_data_dir, folder)
            if os.path.isdir(target):
                try:
                    shutil.rmtree(target)
                    print(f"[CACHE]   ✓ Supprimé : {folder}")
                except Exception as e:
                    print(f"[CACHE]   ✗ Erreur sur {folder} : {e}")
        print("[CACHE] Cache WebView2 nettoyé avec succès.")
    else:
        print("[CACHE] Dossier WebView2 introuvable — probablement premier lancement.")

    # Mettre à jour le marqueur de version
    try:
        with open(marker_file, "w", encoding="utf-8") as f:
            f.write(CURRENT_VERSION)
    except Exception as e:
        print(f"[CACHE] Impossible d'écrire le marqueur de version : {e}")


def vider_cache_webview_complet():
    """
    Vide intégralement le cache WebView2 (appelé manuellement via le bouton frontend).
    Retourne True si succès, False sinon.
    """
    import shutil
    appdata = os.environ.get("APPDATA", "")
    webview_data_dir = os.path.join(appdata, "pywebview", "EBWebView", "Default")
    cache_folders = [
        "Cache",
        "Code Cache",
        "Service Worker",
        "GPUCache",
        "DawnGraphiteCache",
        "DawnWebGPUCache",
        "blob_storage",
        "Session Storage",
    ]
    success = True
    if os.path.isdir(webview_data_dir):
        for folder in cache_folders:
            target = os.path.join(webview_data_dir, folder)
            if os.path.isdir(target):
                try:
                    shutil.rmtree(target)
                    print(f"[CACHE] Manuel — Supprimé : {folder}")
                except Exception as e:
                    print(f"[CACHE] Manuel — Erreur : {folder} : {e}")
                    success = False
    # Réinitialiser le marqueur pour forcer un rechargement au prochain lancement
    app_dir = os.path.dirname(os.path.abspath(__file__))
    marker_file = os.path.join(app_dir, ".jarvis_cache_version")
    try:
        if os.path.exists(marker_file):
            os.remove(marker_file)
    except Exception:
        pass
    return success


def main():
    # ── Un seul Bramio a la fois, et une trace de vie ────────────────────
    # AVANT tout le reste : un ancien processus tient le port 8765 ET le
    # micro. Sans ce nettoyage, le nouveau demarre, n'obtient pas le micro,
    # et on parle a un Bramio qui n'ecoute pas — en croyant utiliser la
    # version qu'on vient de modifier. Voir instance_unique.py.
    try:
        import instance_unique
        instance_unique.armer_traces()
        _menage = instance_unique.terminer_anciennes()
        if _menage.get("tuees"):
            print("[INSTANCE] %d ancienne(s) instance(s) fermee(s) : %s"
                  % (len(_menage["tuees"]), _menage["tuees"]))
        elif _menage.get("raison"):
            print("[INSTANCE] %s" % _menage["raison"])
        if _menage.get("recalcitrantes"):
            print("[INSTANCE] arret force pour : %s" % _menage["recalcitrantes"])
    except Exception as _e_inst:
        # Le menage ne doit jamais empecher Bramio de demarrer : au pire on
        # se retrouve avec l'ancien comportement, et on le DIT.
        print("[INSTANCE] menage impossible (%r) — un ancien processus peut "
              "encore tenir le micro." % (_e_inst,))

    # Fix Windows AppUserModelID early to ensure correct taskbar icon
    if os.name == 'nt':
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Jarvis.Assistant.Local")
        except Exception:
            pass

    # Fix Windows asyncio ProactorEventLoop concurrent-write crash
    if hasattr(asyncio, "WindowsSelectorEventLoopPolicy"):
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

    accueil_console.accueil(VERSION)
    # Liberer les ports si une instance precedente tourne encore
    liberer_port(8765)
    # Ces deux-la ne servent qu'au dossier mobile/ : sans lui, on ne ferme pas le serveur web de quelqu'un d'autre.
    _mobile = os.path.isdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), "mobile"))
    if _mobile:
        liberer_port(8000)
        liberer_port(80)   # Redirection automatique port 80 → 8000

    # ── Interface principale ──────────────────────────────────────────────
    # Bascule du 2026-08-12 : la fenetre Bramio affiche desormais le HUD.
    # L'ancien frontend reste INTACT sur disque dans frontend/ et redevient
    # l'interface en remettant les deux valeurs de rollback ci-dessous.
    #
    # ROLLBACK IMMEDIAT (une ligne chacune) :
    #   INTERFACE_DIR  = os.path.join(os.path.dirname(os.path.abspath(__file__)), "frontend")
    #   INTERFACE_PORT = 5173
    #
    # Le script `npm run dev` du HUD demarre DEUX processus : son backend
    # (:9999, adaptateur vers ce WebSocket) et vite (:8001). Les deux sont
    # necessaires — le HUD parle a Bramio via son backend, pas en direct.
    # Par defaut : le frontend livre dans ce depot. Un HUD externe se
    # branche par JARVIS_INTERFACE_DIR / JARVIS_INTERFACE_PORT (.env).
    INTERFACE_DIR = os.environ.get("JARVIS_INTERFACE_DIR", "").strip() or \
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "frontend")
    INTERFACE_PORT = int(os.environ.get("JARVIS_INTERFACE_PORT", "") or "5173")

    # L'oreille et le HUD de l'ancien Bramio lui survivent : les fermer avant d'en lancer d'autres
    # (le HUD part juste en dessous, l'oreille avec start_ia).
    try:
        import instance_unique
        _compagnons = instance_unique.terminer_compagnons(dossier_hud=INTERFACE_DIR)
        if _compagnons:
            print("[INSTANCE] %d oreille(s) ou HUD laisses par l'ancien Bramio fermes" % len(_compagnons))
    except Exception as _e_comp:
        print("[INSTANCE] menage de l'oreille et du HUD impossible (%r)" % (_e_comp,))

    frontend_dir = INTERFACE_DIR
    frontend_process = None
    FRONTEND_URL = f"http://localhost:{INTERFACE_PORT}"
    # 1.5 : la page qu'ouvre la fenêtre. « interface_page » (jarvis_config.json) ou JARVIS_INTERFACE_PAGE :
    # "verre.html" = l'Orbe de verre ; "cartes.html" = les cartes ; vide = le tableau de bord complet (index.html), comme avant.
    _page = str(os.environ.get("JARVIS_INTERFACE_PAGE") or _charger_config().get("interface_page") or PAGE_PAR_DEFAUT)
    PAGE_ACCUEIL = f"{FRONTEND_URL}/{_page.strip().lstrip('/')}" if _page.strip() else FRONTEND_URL

    def _port_ecoute(port, timeout=4.0):
        """Retourne True si quelque chose ecoute sur le port donne."""
        import socket
        debut = time.time()
        while time.time() - debut < timeout:
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=0.3):
                    return True
            except (ConnectionRefusedError, OSError):
                time.sleep(0.2)
        return False

    def _servir_dist_python(port=INTERFACE_PORT):
        """Sert le dossier dist/ avec le serveur HTTP Python (fallback sans npm)."""
        import http.server, socketserver
        dist_dir = os.path.join(frontend_dir, "dist")
        os.chdir(dist_dir)
        handler = http.server.SimpleHTTPRequestHandler
        handler.log_message = lambda *a: None  # silencieux
        with socketserver.TCPServer(("", port), handler) as httpd:
            print(f"[BRAMIO] Frontend servi via Python HTTP sur http://localhost:{port}")
            httpd.serve_forever()

    def _servir_dist():
        """Tentative 2 : servir dist/ avec Python (pas besoin de npm). Vrai si ca repond."""
        dist_dir = os.path.join(frontend_dir, "dist")
        if not os.path.exists(os.path.join(dist_dir, "index.html")):
            print("[BRAMIO] Aucun dossier dist/ trouve. Interface non disponible.")
            print("[BRAMIO] Pour corriger : cd frontend && npm install && npm run build")
            return False
        print("[BRAMIO] Fallback : service du dossier dist/ via Python HTTP...")
        threading.Thread(target=_servir_dist_python, args=(INTERFACE_PORT,), daemon=True).start()
        ok = _port_ecoute(INTERFACE_PORT, timeout=3.0)
        if ok:
            print("[BRAMIO] Frontend dist/ servi correctement.")
        return ok

    def _vite_repond():
        return _port_ecoute(INTERFACE_PORT, timeout=0.5)

    vite_ok = False
    vite_en_route = False      # npm tourne mais vite n'ecoute pas encore : la fenetre l'attendra
    if os.path.exists(frontend_dir):
        # L'installeur .exe n'installe que les paquets Python : sans ceci, l'interface
        # ne démarrait jamais chez qui n'avait pas lancé install.bat. Une seule fois.
        if (not os.path.isdir(os.path.join(frontend_dir, "node_modules"))
                and os.path.exists(os.path.join(frontend_dir, "package.json"))
                and shutil.which("npm")):
            accueil_console.dire("  Premier lancement : j'installe l'interface. Une à deux minutes, une seule fois...")
            print("[BRAMIO] Premier lancement de l'interface : installation de ses paquets (npm install, "
                  "une à deux minutes)...")
            try:
                subprocess.run("npm install --no-audit --no-fund", cwd=frontend_dir, shell=True,
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=900)
            except Exception as e:
                print(f"[BRAMIO] npm install a échoué : {e}")
        # Tentative 1 : Vite (npm run dev)
        try:
            # Une chaîne, pas une liste : avec shell=True, Linux ne lançait que « npm » tout court.
            _cmd_hud = "npm run serveur" if MODE_SERVEUR else "npm run dev"
            print(f"[BRAMIO] Tentative de lancement de l'interface ({_cmd_hud})...")
            _env_hud = {**os.environ, "PORT": str(INTERFACE_PORT), "HOST": "127.0.0.1"} if MODE_SERVEUR else \
                {**os.environ, "BRAMIO_CLE_TELEPHONE": accueil_console.cle_telephone()}
            frontend_process = subprocess.Popen(
                _cmd_hud, cwd=frontend_dir, shell=True, env=_env_hud,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
            )
            _etat_vite = attendre_vite(frontend_process, _vite_repond, 15.0)
            vite_ok, vite_en_route = _etat_vite == "ok", _etat_vite == "delai"
            if vite_ok:
                print(f"[BRAMIO] Interface demarree sur localhost:{INTERFACE_PORT}")
            elif vite_en_route:
                print("[BRAMIO] Vite demarre lentement : la fenetre l'attendra, les services partent sans lui.")
            else:
                print("[BRAMIO] Vite n'a pas demarre (npm/vite absent ou erreur).")
                frontend_process = None
        except Exception as e:
            print(f"[BRAMIO] Impossible de lancer Vite : {e}")
            frontend_process = None

        if not vite_ok and not vite_en_route:
            vite_ok = _servir_dist()

    # Verification initiale des mises a jour
    verifier_mises_a_jour()

    # Lancer les services en arriere-plan
    threading.Thread(target=start_mobile_http_server, daemon=True).start()
    threading.Thread(target=start_ia, daemon=True).start()
    threading.Thread(target=verifier_mises_a_jour_loop, daemon=True).start()

    # Nettoyage automatique du cache WebView2 si version changée
    vider_cache_webview_si_nouvelle_version()

    # Vite lent (demarrage de Windows) : les services tournent deja, seule la fenetre attend.
    if vite_en_route:
        vite_ok = attendre_vite(frontend_process, _vite_repond, 240.0) == "ok"
        if vite_ok:
            print(f"[BRAMIO] Interface demarree sur localhost:{INTERFACE_PORT}")
        else:
            # /T : npm lance par cmd (shell=True) ; terminate() ne tuait que cmd, vite survivait.
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(frontend_process.pid)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            frontend_process = None
            vite_ok = _servir_dist()

    if not vite_ok:
        print("[BRAMIO] ATTENTION : l'interface visuelle ne sera pas disponible.")
        print("[BRAMIO] Bramio reste fonctionnel en mode vocal uniquement.")
    _lien_tel = "" if MODE_SERVEUR or LOCAL_IP == "127.0.0.1" else \
        f"http://{LOCAL_IP}:{INTERFACE_PORT}/cartes.html?cle={accueil_console.cle_telephone()}"
    accueil_console.pret(PAGE_ACCUEIL, _lien_tel if frontend_process else "", vite_ok)

    if MODE_SERVEUR:
        print(f"[BRAMIO] Mode serveur : {PAGE_ACCUEIL}")
        threading.Event().wait()   # jusqu'à l'arrêt du service

    # Choisir le mode d'affichage
    if _WEBVIEW_OK and webview is not None:
        # MODE FENETRE NATIVE (pywebview)
        print("[BRAMIO] Ouverture dans une fenetre native (pywebview)...")

        # Taille ET position en pixels LOGIQUES — l'unite que pywebview
        # attend et remultiplie par l'echelle de l'ecran (voir
        # config.ecran_logique, qui documente le bug reel : 4096 physiques
        # passes ici donnaient une fenetre de 7832 px, hors de l'ecran).
        #
        # Centrage calcule explicitement plutot que laisse a WinForms :
        # omettre x/y devait declencher son CenterScreen, mais la fenetre
        # atterrissait dans le quart bas-droit (mesure en reel). Le calcul
        # explicite, lui, est verifie.
        from config import ecran_logique as _ecran_logique
        _sw, _sh = _ecran_logique()

        # 85% de l'écran, min 1280x780
        _win_w = max(1280, int(_sw * 0.85))
        _win_h = max(780,  int(_sh * 0.85))
        _win_x = max(0, (_sw - _win_w) // 2)
        _win_y = max(0, (_sh - _win_h) // 2)

        window = webview.create_window(
            title            = "Bramio",
            url              = PAGE_ACCUEIL,
            width            = _win_w,
            height           = _win_h,
            x                = _win_x,
            y                = _win_y,
            resizable        = True,
            min_size         = (900, 600),
            background_color = "#0a0a0f",
        )
        global _WEBVIEW_WINDOW
        _WEBVIEW_WINDOW = window

        # Vrai / faux : la fermeture du HUD masque-t-elle au lieu de quitter ?
        # Une liste plutot qu'un booleen : les fermetures la lisent, et
        # _au_demarrage l'ecrit une fois l'icone confirmee.
        _fond_actif = [False]

        def _eteindre():
            """La seule extinction volontaire de Bramio."""
            print("\n[BRAMIO] Extinction du systeme...")
            try:
                import fond_de_tache
                fond_de_tache.arreter()
            except Exception:
                pass
            if frontend_process:
                subprocess.run(
                    ["taskkill", "/F", "/T", "/PID", str(frontend_process.pid)],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
                )
            # import os retire : deja importe en tete de fichier. Le re-importer ICI
            # faisait de 'os' un nom LOCAL a TOUTE la fonction, donc UnboundLocalError
            # sur chaque usage situe plus haut. Voir _test_imports_locaux.py.
            os._exit(0)

        def _on_closing():
            """
            Renvoyer False ANNULE la fermeture. Oui, dans ce sens.

            pywebview : `should_cancel = self.closing.set()`, et Event.set()
            renvoie `len(false_values) != 0` — il annule quand un handler a
            renvoye False. Renvoyer True laisse donc la fenetre se fermer.
            Verifie a la lecture de webview/event.py apres qu'un premier jet,
            ecrit dans l'autre sens, ait laisse Bramio s'eteindre.

            On ne masque que si l'icone de notification tourne vraiment.
            Sinon Bramio deviendrait un programme sans fenetre et sans moyen
            de l'arreter autrement que par le gestionnaire de taches.
            """
            if not _fond_actif[0]:
                return True                      # laisser fermer, donc eteindre
            window.hide()
            try:
                import fond_de_tache
                fond_de_tache.notifier(
                    "Bramio tourne toujours",
                    "Ctrl+Alt+J pour la barre rapide. "
                    "Clic sur l'icone pour rouvrir, clic droit pour quitter.")
            except Exception:
                pass
            return False                         # annuler : masquer, pas quitter

        def _on_closed():
            _eteindre()

        window.events.closing += _on_closing
        window.events.closed += _on_closed

        def _on_loaded():
            # Le HUD lit le jeton du WebSocket dans localStorage : sans lui,
            # une installation avec jeton (genere par l'assistant) laissait le
            # HUD refuse. Sa reconnexion automatique le reprend au tour suivant.
            if jeton_acces():
                try:
                    window.evaluate_js("localStorage.setItem('jarvisToken', %s)"
                                       % json.dumps(jeton_acces()))
                except Exception as _e_jeton:
                    print(f"[BRAMIO] Jeton non transmis au HUD : {_e_jeton!r}")
            try:
                import ctypes
                # import os retire : voir plus haut (nom local = UnboundLocalError)

                # Masquer complètement la console (SW_HIDE = 0)
                try:
                    hwnd_console = ctypes.windll.kernel32.GetConsoleWindow()
                    if hwnd_console:
                        ctypes.windll.user32.ShowWindow(hwnd_console, 0)
                except Exception:
                    pass

                # Remplacement de l'icone de la fenetre webview
                hwnd = ctypes.windll.user32.FindWindowW(None, "Bramio")
                if hwnd:
                    icon_path = os.path.abspath("jarvis.ico")
                    if os.path.exists(icon_path):
                        hicon = ctypes.windll.user32.LoadImageW(0, icon_path, 1, 0, 0, 0x0010)
                        if hicon:
                            ctypes.windll.user32.SendMessageW(hwnd, 0x0080, 0, hicon) # ICON_SMALL
                            ctypes.windll.user32.SendMessageW(hwnd, 0x0080, 1, hicon) # ICON_BIG

                # Associer la fenetre principale pour secure_browser et ajouter le redimensionnement automatique
                try:
                    import secure_browser
                    secure_browser._main_webview_window = window

                    def on_main_window_resized(width, height):
                        secure_browser.resize_docked_window()
                    window.events.resized += on_main_window_resized
                    print("[BRAMIO] Module de navigation securise connecte au redimensionnement.")
                except Exception as ex:
                    print(f"[BRAMIO] Erreur initialisation secure_browser : {ex}")

            except Exception as e:
                print(f"[BRAMIO] Erreur chargement icone : {e}")

        window.events.loaded += _on_loaded

        # ── Barre rapide (Ctrl+Alt+J) ────────────────────────────────────
        # Creee ici, masquee, DANS LE MEME PROCESSUS que le HUD : deux
        # processus pywebview se disputeraient le dossier de donnees de
        # WebView2 et le second echouerait en 0x8007139F. La creer a la
        # premiere pression couterait aussi une seconde de chargement a
        # chaque appel, ce qu'une barre « rapide » ne peut pas se permettre.
        _barre = None
        try:
            import barre_rapide
            _barre = barre_rapide.creer(FRONTEND_URL)
        except Exception as _e_barre:
            print(f"[BRAMIO] Barre rapide indisponible : {_e_barre!r}")

        # ── Orbe flottante ───────────────────────────────────────────────
        # Meme processus que le HUD, pour la meme raison que la barre.
        _orbe = None
        try:
            import orbe_flottante
            _orbe = orbe_flottante.creer(FRONTEND_URL)
        except Exception as _e_orbe:
            print(f"[BRAMIO] Orbe flottante indisponible : {_e_orbe!r}")

        def _au_demarrage():
            """Apres le lancement de la boucle graphique."""
            if _orbe is not None:
                try:
                    import orbe_flottante
                    print("[ORBE] %s" % orbe_flottante.demarrer()[1])
                except Exception as _e_ob:
                    print(f"[BRAMIO] Orbe flottante : {_e_ob!r}")
            if _barre is not None:
                try:
                    import barre_rapide
                    actif, raison = barre_rapide.demarrer()
                    if not actif:
                        print(f"[BRAMIO] Raccourci global inactif : {raison}")
                except Exception as _e_hk:
                    print(f"[BRAMIO] Raccourci global impossible : {_e_hk!r}")

            # ── Zone de notification ─────────────────────────────────────
            # _fond_actif ne passe a True qu'une fois l'icone CONFIRMEE
            # visible. Tant qu'elle ne l'est pas, fermer le HUD eteint
            # Bramio comme avant : mieux vaut le comportement d'hier qu'un
            # programme qu'on ne peut plus arreter.
            # Ces rappels sont declenches depuis le fil de pystray. Une
            # erreur avalee ici couterait le seul moyen de rouvrir le HUD
            # sans qu'on sache pourquoi : on la journalise.
            def _rouvrir_hud():
                try:
                    window.show()
                except Exception as _e:
                    print(f"[BRAMIO] show() a echoue : {_e!r}")
                try:
                    window.restore()
                except Exception as _e:
                    print(f"[BRAMIO] restore() a echoue : {_e!r}")

            def _ouvrir_barre():
                try:
                    import barre_rapide
                    barre_rapide.afficher()
                except Exception as _e:
                    print(f"[BRAMIO] barre rapide : {_e!r}")

            try:
                import fond_de_tache
                ok, raison = fond_de_tache.demarrer(
                    ouvrir_hud=_rouvrir_hud,
                    ouvrir_barre=_ouvrir_barre,
                    quitter=_eteindre)
                _fond_actif[0] = ok
                print("[BRAMIO] Zone de notification : %s (%s)"
                      % ("active" if ok else "inactive", raison))
                if not ok:
                    print("[BRAMIO] Fermer la fenetre eteindra Bramio, "
                          "faute d'un autre moyen de le quitter.")
            except Exception as _e_ft:
                print(f"[BRAMIO] Zone de notification impossible : {_e_ft!r}")

        # webview.start() DOIT etre appele depuis le thread principal
        try:
            webview.start(_au_demarrage, private_mode=False)
        except Exception as e:
            print(f"[BRAMIO] PyWebView impossible : {e} — bascule sur navigateur")
            _ouvrir_dans_navigateur(PAGE_ACCUEIL, frontend_process)
    else:
        # MODE NAVIGATEUR (fallback si pywebview absent)
        _ouvrir_dans_navigateur(PAGE_ACCUEIL, frontend_process)


def _ouvrir_dans_navigateur(url, frontend_process):
    """
    Tente d'ouvrir l'URL en mode 'Application' (sans barres d'outils)
    pour conserver l'aspect 'Application Dédiée'.
    """
    print(f"[BRAMIO] Tentative d'ouverture en Mode App Dédiée sur {url}...")

    # Liste des navigateurs supportant le mode --app par ordre de préférence
    try:
        success = False
        # On tente msedge d'abord (présent sur tous les Windows 10/11) puis chrome
        for browser in ["msedge", "chrome"]:
            try:
                # La commande 'start' permet de lancer le processus indépendamment
                subprocess.Popen(f'start {browser} --app="{url}"', shell=True)
                print(f"[BRAMIO] Interface lancée via {browser} (Mode App)")
                success = True
                break
            except:
                continue

        if success:
            _attendre_interface(frontend_process)
            return
    except Exception as e:
        print(f"[BRAMIO] Erreur lancement Mode App : {e}")

    # Fallback ultime : Navigateur par défaut standard
    print("[BRAMIO] Fallback : Ouverture dans le navigateur par défaut...")
    _ouvrir_url(url)
    _attendre_interface(frontend_process)

def _attendre_interface(frontend_process):
    """Gère la boucle d'attente et l'extinction du système."""
    try:
        while True:
            time.sleep(1)
            # On ne ferme que si l'interface a été connectée au moins une fois
            if interface_deja_connectee and len(CONNECTED_CLIENTS) == 0:
                print("\n[BRAMIO] Interface deconnectee. Attente de reconnexion (60s)...")
                time.sleep(60)
                if len(CONNECTED_CLIENTS) == 0:
                    print("[BRAMIO] Aucune reconnexion. Extinction automatique...")
                    break
                else:
                    print("[BRAMIO] Reconnexion detectee. Reprise.")
    except KeyboardInterrupt:
        print("\n[BRAMIO] Arret manuel.")

    if frontend_process:
        print("[BRAMIO] Arret du serveur Web...")
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(frontend_process.pid)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )

builtins.demander_ia_vision = demander_ia_vision
if __name__ == "__main__":
    main()
