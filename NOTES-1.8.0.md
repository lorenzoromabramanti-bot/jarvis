# JARVIS 1.8.0

*Français plus bas.*

**Fixed: on a fresh install, the interface could not reach JARVIS.** Its server stopped at startup because
of a setting that nothing created. If you tried JARVIS and the screen stayed silent, try again with this
version.

**A new interface: the cards.** One big card per answer, on black, with objects drawn in thousands of fine
dots: a candle for a timer, a bulb for the lights, the Moon. It fits a phone. To open it by default, set
`"interface_page": "cartes.html"` in `jarvis_config.json`. The Néa orb stays the default.

**JARVIS on your phone.** Through Tailscale, so only your own devices can open it. On Windows, run
`ACCES_TELEPHONE.bat`, then add the page to your home screen. There is also an iPhone app, to install
yourself: see [ios/README.md](ios/README.md).

**JARVIS on a small always-on Linux PC**, without a screen or microphone. It answers your phone even when
your main PC is off: see [SERVEUR.md](SERVEUR.md).

**New cards:** the weather, with sun, clouds, rain, snow or a storm, today and the next two days; your
homework from Pronote, tests marked; your music, on a record that only spins while it plays; a quiz on any
subject, with buttons, corrections and a score; and a sports car in dots, because why not.

**Try it in your browser** before downloading: https://lorenzoromabramanti-bot.github.io/jarvis/cartes/cartes.html

**New commands** (in French): "allume mon PC" wakes a PC on your network, once it is set up; "mon
anniversaire est le 3 mai 2012" gets you a birthday card with one candle per year; "combien de
téléchargements" reads JARVIS's public counter.

**Also fixed:** "météo de demain" gave the current temperature; "annule le minuteur" asked for a duration
instead of stopping the timer; "ajoute 2 minutes" now really moves the alarm; on Linux, the interface did
not start.

**Good to know:** anyone on your Tailscale network can control JARVIS without a password. Never use
`tailscale funnel`.

---

# JARVIS 1.8.0 (français)

**Corrigé : sur une installation neuve, l'interface ne pouvait pas parler à JARVIS.** Son serveur s'arrêtait
au démarrage à cause d'un réglage que rien ne créait. Si tu as essayé JARVIS et que l'écran restait muet,
réessaie avec cette version.

**Une nouvelle interface : les cartes.** Une grande carte par réponse, sur fond noir, avec des objets
dessinés en milliers de points fins : une bougie pour un minuteur, une ampoule pour les lumières, la Lune.
Elle tient sur un téléphone. Pour l'ouvrir par défaut, mets `"interface_page": "cartes.html"` dans
`jarvis_config.json`. L'orbe Néa reste l'interface par défaut.

**JARVIS sur ton téléphone.** À travers Tailscale, donc seuls tes appareils peuvent l'ouvrir. Sous Windows,
lance `ACCES_TELEPHONE.bat`, puis ajoute la page à l'écran d'accueil. Il y a aussi une app iPhone, à
installer soi-même : voir [ios/README.md](ios/README.md).

**JARVIS sur un petit PC Linux toujours allumé**, sans écran ni micro. Il répond à ton téléphone même quand
ton PC est éteint : voir [SERVEUR.md](SERVEUR.md).

**De nouvelles cartes :** la météo, avec soleil, nuages, pluie, neige ou orage, pour aujourd'hui et les deux
jours suivants ; tes devoirs Pronote, avec les contrôles signalés ; ta musique, sur un vinyle qui ne tourne
que si ça joue ; un quiz sur le sujet que tu veux, avec des boutons, la correction et ta note ; et une voiture
de sport en points, pour le plaisir.

**Essaie dans ton navigateur** avant de télécharger :
https://lorenzoromabramanti-bot.github.io/jarvis/cartes/cartes.html

**Nouvelles demandes :** « allume mon PC » réveille un PC de ton réseau, une fois réglé ; « mon anniversaire
est le 3 mai 2012 » te vaut une carte avec une bougie par an ; « combien de téléchargements » lit le
compteur public de JARVIS.

**Aussi corrigé :** « météo de demain » donnait la température du moment ; « annule le minuteur » demandait
une durée au lieu de l'arrêter ; « ajoute 2 minutes » décale enfin la sonnerie ; sous Linux, l'interface ne
se lançait pas.

**À savoir :** tout appareil de ton réseau Tailscale peut piloter JARVIS sans mot de passe. N'utilise jamais
`tailscale funnel`.
