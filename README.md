<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/logo-bramio-sombre.svg">
  <img src="docs/images/logo-bramio-clair.svg" alt="Bramio" width="320">
</picture>

# Bramio

[English](README.en.md) · **Français** · [Español](README.es.md) · [中文](README.zh-CN.md) · [हिन्दी](README.hi.md) · [Português](README.pt-BR.md) · [Русский](README.ru.md)

Un assistant vocal gratuit pour PC Windows, en français. On lui parle, il répond, et il agit
sur l'ordinateur.

[**Site**](https://bramio-app.github.io/bramio/) · [**Télécharger**](../../releases/latest)

<sub>Parti du <b>J.A.R.V.I.S.</b> v9 de <a href="https://techenclair.fr">TechEnClair</a> — voir les <a href="#crédits">crédits</a>.</sub>

<a href="https://bramio-app.github.io/bramio/"><img src="docs/images/demo.webp" alt="Le site de Bramio : des milliers de points passent d'une sphère à une bougie, une ampoule, une voiture et la Lune" width="100%"></a>

</div>

Il tourne en fond, sans fenêtre, et s'invoque au clavier depuis n'importe quelle
application.

---

## Ce qu'on peut lui demander

| | |
|---|---|
| « Pourquoi mon PC rame ? » | il nomme l'appli qui prend le plus de mémoire, et propose de fermer le navigateur si c'est lui |
| « Minuteur 7 minutes » | le minuteur s'affiche et sonne |
| « Combien font 12 fois 8 ? » | 96 |
| « Ouvre YouTube », « onglet suivant » | c'est fait, sans toucher la souris |

Tout ça marche **sans clé et sans compte**. Pour une vraie conversation, il lui faut un modèle : une clé Gemini, ou
Ollama sur votre PC.

**Il demande avant** de fermer un navigateur, d'envoyer un e-mail ou de désinstaller un logiciel.

**Il dit quand il ne sait pas**, et n'annonce jamais « c'est fait » quand ça a échoué.

**Tout le reste est éteint** tant que vous ne l'allumez pas : pas de webcam, pas de Discord, pas de courrier.
[Ce qui sort de votre PC](#vie-privée).

<details>
<summary><b>Toutes les fonctions, pour aller plus loin</b></summary>

**Maison et PC.** Lumières et prises Home Assistant, tri du courrier et brouillons de réponse, mises à jour `winget`,
VPN, désinstallation de logiciels, Spotify et Deezer, onglets, vidéos et fenêtres.

**Tenir sans Gemini.** Si Gemini ne répond pas, il bascule sur un modèle Ollama local.

**Travailler à distance et en fond.**

| | | |
|---|---|---|
| **Discord** | discuter avec Bramio, lui donner des ordres ; il demande confirmation avant une action sensible. Il peut aussi rejoindre un salon vocal | jeton et identifiant dans `.env` |
| **Notifications** | un message Discord ou Slack quand une tâche de fond se termine, sauf pendant les heures calmes | webhook dans `.env` |
| **Cette nuit** | « fais ça cette nuit » : la tâche attend, le compte rendu arrive au briefing du matin | |
| **Sous-tâches** | une demande qui compare plusieurs choses est découpée et traitée en parallèle ; au-delà de 5 sous-tâches, il demande | |
| **Jusqu'à l'échéance** | il relit et améliore son travail tant qu'il reste du temps | |

**Coder.** Il confie une tâche de code à Claude Code, Codex, OpenCode, Cursor Agent ou
OpenClaw, dans un projet que vous avez déclaré. Sans eux, son propre agent de fichiers lit,
cherche et modifie le projet, enfermé dans le dossier du projet.

**Rendre des comptes.** Le coût et les jetons de chaque appel aux modèles sont visibles. Un
journal de confiance par type d'action : l'autonomie se gagne action par action, elle n'est
pas donnée d'avance.

**Suivre.** Capacités facultatives, à cocher à l'installation ou dans les réglages — toutes
désactivées par défaut :

| | | |
|---|---|---|
| **Compétences ajoutées** | voir celles que Bramio s'est écrites, en éteindre une sans la supprimer, savoir laquelle est cassée | « liste des compétences », « désactive la compétence *nom* » |
| **Presse-papiers** | traduire, résumer, expliquer ou corriger ce qui vient d'être copié — le texte corrigé retourne dans le presse-papiers | « traduis le presse-papiers », « corrige les fautes du presse-papiers » |
| **Veille de sujets** | un contrôle par jour sur les sujets choisis ; ce qui est nouveau est dit au briefing du matin, jamais en vous coupant | « surveille les annonces AMD », « qu'est-ce que tu surveilles ? » |
| **Rappels système** | confiés au Planificateur de tâches : ils se déclenchent même Bramio fermé, même après un redémarrage | action `rappel_os_creer` (HUD, app iOS) |
| **Notes Notion** | créer, lire, modifier, supprimer et chercher des notes | jeton Notion dans `.env` |

### Options désactivées par défaut

Certaines fonctions dépendent d'une installation précise : une maison, un établissement
scolaire, un service tiers. Elles sont livrées **éteintes**, sans aucune valeur par défaut.
Tant que vous ne les réglez pas, elles ne font rien et le disent.

| | | |
|---|---|---|
| **Emploi du temps** | les cours Pronote recopiés dans un agenda Google à part, les cours annulés marqués et le créneau rendu libre | Home Assistant avec l'intégration Pronote, compte Google |
| **Révisions** | un quiz préparé la veille d'une évaluation, et « fais-moi réviser » | l'emploi du temps ci-dessus, Ollama |
| **Présence par webcam** | une photo envoyée sur Discord quand quelqu'un passe devant le bureau | webcam, bot Discord |
| **Carte OSINT 3D** | ouvre God's Eye View et ShadowBroker depuis Bramio | ces deux programmes, installés à part |
| **Délégation de code** | voir *Coder* plus haut | l'agent de code de votre choix |

**Pour en activer une :** relancez l'installeur (`installeur.py`), rubrique *Capacités*,
cochez-la, puis remplissez les réglages qu'il demande. Les options marquées « avancées »
n'apparaissent qu'en mode avancé. Chaque réglage est décrit dans `.env.example`.

</details>

## L'interface

<img src="docs/images/cartes-pc.jpg" alt="Les cartes sur un ordinateur : la météo" width="100%">

<img src="docs/images/cartes-mobile.jpg" alt="Les cartes sur un téléphone : un minuteur de 7 minutes" width="260" align="right">

**Les cartes** (`frontend/cartes.html`) sont l'interface de tous les jours : une grande carte par réponse, sur fond noir, avec des objets dessinés en milliers de points. Elles tiennent sur un ordinateur et sur un téléphone. Écrivez, ou appuyez sur Espace pour parler. Le bouton à curseurs ouvre les réglages : cerveau et clés, voix, micro, ville, et l'interface à ouvrir. Il y a aussi un « mode mains » à la webcam. Sur iPhone, par Tailscale : [ios/README.md](ios/README.md). Sur un petit PC Linux toujours allumé : [SERVEUR.md](SERVEUR.md).

**L'orbe Néa** (`frontend/orbe.html`), un écran calme avec l'orbe et rien d'autre, clair ou sombre, et l'ancien **Orbe de verre** (`frontend/verre.html`) sont toujours là : choisissez-les dans les réglages, partie *Interface*.

Le **tableau de bord complet** est à un clic (le bouton en grille, dans le coin) : un *Data center* à onglets : tâches, compétences, mémoire, planning, médias, quotidien, maison, sécurité, réglages, contrôles, agents et système. L'onglet **Agents** liste les outils d'IA trouvés sur la machine (assistants de code, serveurs MCP, moteurs de modèles) et lesquels tournent.

![L'onglet Agents du tableau de bord complet liste les outils d'IA trouvés sur la machine](docs/images/hud-agents.jpg)

L'interface est construite sur [openclaw-jarvis-ui](https://github.com/jincocodev/openclaw-jarvis-ui)
de **JincocoDev** (licence ISC, voir [`frontend/LICENSE`](frontend/LICENSE)), lui-même basé sur
le [Three.js Orb Visualizer](https://codepen.io/filipz/pen/yyyRgry) de **Filip Zrnzevic**. Elle
a été rebranchée pour parler directement à Bramio.

L'interface utilise **Node.js** (apporté par l'installeur Windows ; ailleurs, 22 LTS conseillé, 20.19 minimum). Au premier lancement, Bramio installe
lui-même ses paquets (`npm install`, une à deux minutes). Sans Node.js, Bramio marche quand
même à la voix et avec la barre rapide.

<br clear="right">

## Comment on lui parle

| | |
|---|---|
| **Voix** | dire « Bramio », puis la demande |
| **Ctrl+Alt+J** | une barre apparaît au centre de l'écran, depuis n'importe quelle application |
| **Le HUD** | l'interface complète — domotique, courrier, agenda, sécurité, réglages |

Fermer la fenêtre ne l'arrête pas : il continue en fond, avec une icône près de l'horloge.
Pour l'arrêter : « quitter bramio », ou le menu de cette icône.

---

## Installation

**Sous Windows, rien à installer avant.** Téléchargez l'installeur depuis la page des [versions](../../releases/latest), et
lancez-le. Il récupère la dernière version, prépare tout, puis ouvre l'assistant de configuration.

Si votre PC n'a pas Python ou Node.js, il en pose une copie officielle dans le dossier de Bramio, vérifiée par son
empreinte : aucun droit d'administrateur, rien d'autre ne change sur le PC.

Windows peut afficher un avertissement (SmartScreen), parce que l'installeur n'est pas signé et encore peu téléchargé.
Comparez d'abord son empreinte SHA-256 avec celle de la page des versions.

| Système | Fichier | État |
|---|---|---|
| Windows 10 / 11 | `Installer-Bramio.exe` | éprouvé |
| Linux | `python3 amorceur/amorceur.py` | démarre, avec moins de fonctions |

L'installeur pèse 11 Mo : il télécharge Bramio plutôt que de l'embarquer. Vous pouvez donc
lire le code avant qu'il ne s'installe — ce qui compte pour un programme qui pilote votre
machine.

Pour installer à la main, ou sous Linux, il faut **Python 3.10 à 3.13**. La 3.14 est trop récente : plusieurs dépendances n'ont pas
encore de version compilée pour elle.

### À la main, si vous préférez

```bash
git clone <url-du-depot> bramio
cd bramio
python -m venv venv
```

**Windows**
```bash
venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env
venv\Scripts\python.exe installeur.py
```

**Linux / macOS**
```bash
venv/bin/python3 -m pip install -r requirements.txt
cp .env.example .env
venv/bin/python3 installeur.py
```

Pour savoir ce qui manque à tout moment (`venv\Scripts\python.exe` sous Windows,
`venv/bin/python3` sous Linux/macOS) :

```bash
config.py
```

Cette commande liste ce qui est disponible sur votre machine et **quelles fonctions sont
dégradées, avec la raison**.

`requirements.txt` contient aussi `discord.py`, `discord-ext-voice-recv` et `PyNaCl`, pour le
bot et le vocal Discord. Ils ne servent que si un jeton Discord est renseigné.

### Parler ne demande rien de plus

Le micro marche dès l'installation, avec la reconnaissance vocale de Google. `requirements-voix.txt` (plusieurs
gigaoctets) est facultatif : il ajoute une reconnaissance sur votre PC, utilisée quand Internet manque.

## Réglages

Rien n'est obligatoire pour essayer. `.env.example` dit à quoi chaque réglage sert et où l'obtenir. Les deux principaux :

| | |
|---|---|
| `GEMINI_API_KEY` | le modèle principal. Sans lui, seuls les outils locaux répondent |
| `JARVIS_ACCESS_TOKEN` | protège le WebSocket, **qui exécute les commandes système** |

Le second n'est pas optionnel en pratique : sans lui, l'authentification est désactivée et
n'importe quel programme de la machine peut piloter Bramio. L'installeur en génère un long et
aléatoire.

---

## Systèmes

**Windows 10 et 11** — développé et éprouvé là.

**Linux, macOS** — Bramio démarre, mais une partie des fonctions est indisponible : celles qui
reposent sur PowerShell, `winget`, le registre ou l'API Windows. Elles le **disent** au lieu
d'échouer en vol, et `config.py` les énumère.

> macOS n'a jamais été essayé sur une vraie machine. Ce qui est écrit ici est ce que le code
> prévoit, pas ce qui a été constaté.

## Vie privée

Ce qui sort de votre PC :

- **votre voix**, quand vous lui parlez : elle est envoyée à Google pour être transcrite ;
- **le texte de ses réponses**, quand il parle : il est envoyé à Microsoft pour être lu à voix haute ;
- vos demandes, au modèle que vous configurez, et votre ville, à la météo ;
- Home Assistant, Discord, Slack, Notion et Google Agenda, seulement si vous les activez.

Le micro écoute en continu pour repérer son nom : tout ce qu'il prend pour une phrase part donc chez Google. Pour
éviter ça, coupez le micro et écrivez-lui.

Les conversations, la configuration et le courrier restent en local. Les clés vivent dans
`.env`, que `git` ignore. Le HUD masque les clés à l'affichage : il ne reçoit jamais leur
valeur, seulement leur présence.

Les actions irréversibles — envoyer un e-mail, désinstaller un logiciel — demandent un accord
explicite et **montrent exactement ce qui va partir** avant de le faire.

## Sécurité

- **WebSocket protégé.** Un jeton est généré à l'installation. Sans jeton, Bramio n'écoute
  que sur la machine locale.
- **Options éteintes pour de bon.** Une option non cochée reste désactivée, même sans passer
  par l'installeur.
- **Confirmation avant les actions à risque.** Alarme, serrure et pilotage du PC à distance
  demandent un accord explicite.
- **Délégation de code et rappels.** Le texte d'une tâche ou d'un rappel n'est jamais exécuté
  comme une commande.

## Mises à jour

Version actuelle : **1.10.0**. Ce qui change est décrit dans [NOTES-1.10.0.md](NOTES-1.10.0.md).

Au lancement, Bramio demande à GitHub s'il existe une version plus récente et le signale. Il
n'installe rien tout seul. Pour couper cette vérification, mettez `JARVIS_DEPOT=non` dans `.env`.

---

## Contribuer

Le projet garde deux règles, qui expliquent la forme du code :

**Une fonction indisponible le dit.** Elle ne renvoie pas une liste vide, ne répond pas
« c'est fait », n'invente pas de valeur par défaut. La plupart des corrections de ce dépôt
viennent d'avoir enfreint cette règle quelque part.

**Ce qui est affirmé est vérifié.** Les fichiers `tests/` s'exécutent directement, sans
cadre de test :

```bash
venv\Scripts\python.exe banc.py machine
```

Ils ne vérifient pas que le code fait ce qu'il fait, mais qu'il ne refait pas les erreurs
déjà commises — une phrase qui figeait le programme, un prénom codé en dur, une comparaison
de versions par ordre alphabétique.

## Crédits

- **TechEnClair** ([techenclair.fr](https://techenclair.fr), [@techenclair](https://www.tiktok.com/@techenclair) sur TikTok) a créé le
  **J.A.R.V.I.S.** d'origine, gratuit et interdit à la revente. Ce projet est parti de sa version 9 (juillet 2026),
  réécrite et étendue depuis. Le Mode Professeur de la 1.4 (quiz, cartes mémoire, cours) s'inspire de celui de sa
  version 10.6.
- **JincocoDev** a fait [openclaw-jarvis-ui](https://github.com/jincocodev/openclaw-jarvis-ui), la base de l'interface (licence ISC, voir
  [`frontend/LICENSE`](frontend/LICENSE)).

## Licence

[MIT](LICENSE). L'interface du dossier `frontend/` est sous licence ISC (JincocoDev), voir [`NOTICE`](NOTICE) pour les autres crédits.
