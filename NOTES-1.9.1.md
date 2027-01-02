# Bramio 1.9.1

*English below.*

**Bramio demande avant de fermer ton navigateur.** « Ferme Chrome » le fermait d'un coup, avec tous les onglets.
Maintenant il demande « Je ferme Chrome, avec tous ses onglets ? » et attend ton « oui ». Pareil pour « ferme le
navigateur » et « arrête la musique » quand ils fermeraient un navigateur.

**« Pourquoi mon PC rame ? » répond en mots simples.** Une appli, un chiffre, plus de `svchost`. Si la mémoire est
presque pleine à cause d'un navigateur, Bramio propose de le fermer, puis donne la mémoire mesurée avant et après.

**Plus de « Monsieur ».** Sans prénom dans les réglages, Bramio n'en utilise pas.

**Dire « Bramio » marche mieux.** La reconnaissance vocale de Google ne connaît pas ce nom : avec 8 voix d'essai, elle
a écrit « braggio », « bram » ou « brami », jamais « Bramio ». Ces écritures comptent maintenant, et Bramio lit aussi
les autres propositions de Google.

**Il entend le début des phrases, et un « oui » court.** Il attendait à chaque tour un module vocal
facultatif, et n'écoutait plus pendant ce temps : « Bramio, pourquoi mon PC rame » devenait « pc rame ». Et un « oui » de 0,2 seconde était jeté comme un bruit.

**Corrigé :** la mémoire d'une appli est celle qu'elle rend vraiment en se fermant (la mémoire partagée était comptée
plusieurs fois) ; `install.bat` enregistre vraiment ton prénom.

**Si tu as la 1.8 ou une version plus ancienne, mets à jour** : elles ont une faille de sécurité, corrigée depuis la 1.9.

---

# Bramio 1.9.1 (English)

**Bramio asks before closing your browser.** "Ferme Chrome" used to close it at once, with every tab. Now it asks
"Je ferme Chrome, avec tous ses onglets ?" and waits for your "oui". Same for "ferme le navigateur" and "arrête la
musique" when they would close a browser.

**"Pourquoi mon PC rame ?" answers in plain words.** One app, one number, no more `svchost`. If memory is nearly full
because of a browser, Bramio offers to close it, then gives the memory measured before and after.

**No more "Monsieur".** Without a first name in the settings, Bramio simply does not use one.

**Saying "Bramio" works better.** Google's speech recognition does not know the name: with 8 test voices it wrote
"braggio", "bram" or "brami", never "Bramio". Those spellings now count, and Bramio also reads Google's other guesses.

**It hears the start of sentences, and a short "oui".** It kept waiting for an optional voice module and
stopped listening meanwhile. And a
0.2-second "oui" was thrown away as noise.

**Fixed:** the memory of an app is now what closing it really frees (shared memory was counted several times);
`install.bat` really saves your first name.

**If you have 1.8 or older, please update:** they have a security flaw, fixed since 1.9.
