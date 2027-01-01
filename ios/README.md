# JARVIS sur iPhone

L'app affiche l'interface **cartes** du PC (`frontend/cartes.html`) en plein écran, à travers Tailscale. Il n'y a
qu'une interface : la changer sur le PC change l'app. Le PC doit être allumé, avec JARVIS lancé.

## 1. Sur le PC : ouvrir l'accès

*JARVIS tourne sur un petit PC Linux toujours allumé ? `installer_serveur.sh` ouvre déjà l'accès et affiche
l'adresse : passe au point 2. Voir [SERVEUR.md](../SERVEUR.md).*

1. Tailscale installé et connecté au même compte sur le PC et sur l'iPhone.
2. JARVIS lancé.
3. Double-clic sur `ACCES_TELEPHONE.bat`. Il affiche l'adresse, par exemple
   `https://mon-pc.tail1234.ts.net:5443/cartes.html`. La première fois, Tailscale peut donner un lien pour activer HTTPS.

**Ne partage pas ton réseau Tailscale avec n'importe qui** : tout appareil qui y a accès peut piloter JARVIS sans mot
de passe. N'utilise jamais `tailscale funnel`, qui publie sur Internet (JARVIS refuse ces visites).

## 2. Sur l'iPhone, le plus simple : sans app

Ouvre l'adresse dans Safari, puis **Partager → Sur l'écran d'accueil**. Plein écran, avec une icône, et rien à refaire.

## 3. Ou la vraie app, avec xtool

[xtool](https://github.com/xtool-org/xtool) construit et installe une app iPhone sans Mac. Ici, GitHub construit
l'app : inutile de télécharger Xcode.

1. Sur GitHub, onglet **Actions → App iPhone**, ouvre la dernière exécution et télécharge **JARVIS-iPhone** ;
   décompresse pour avoir `JARVIS.ipa`.
2. Dans WSL, installe `usbmuxd` et xtool, et relie l'iPhone en USB :
   [guide officiel](https://xtool.sh/documentation/xtooldocs/installation-linux). Les étapes Swift et Xcode ne servent pas.
3. `xtool auth login`, puis `xtool install JARVIS.ipa`.
4. Sur l'iPhone : Réglages → Général → VPN et gestion de l'appareil → faire confiance. Puis ouvre JARVIS et écris
   l'adresse du PC.

Avec un compte Apple gratuit, l'app s'arrête au bout de **7 jours** : refais l'étape 3. La version Safari n'a pas
cette limite. xtool conseille un compte Apple à part pour se connecter par mot de passe.

## Ce que l'app ne fait pas

- La lampe torche, les capacités et les clés API de l'ancienne app : ces écrans n'existent plus.
- Répondre à voix haute : la réponse s'affiche. Le bouton micro écoute sur l'iPhone, ou ouvre le clavier pour dicter.
