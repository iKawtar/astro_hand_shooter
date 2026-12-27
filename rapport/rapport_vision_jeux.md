# Contrôle gestuel de jeux vidéo par vision par ordinateur
## Deux approches complémentaires : pilotage d'un jeu navigateur (*Subway Surfers*) et conception d'un jeu natif Python (*Astro Dash*)

> **Cadre du projet :** Projet universitaire d'interaction homme-machine et de *Computer Vision*  
> **Volet A (Jeu navigateur) :** *Contrôle gestuel de Subway Surfers* — Chaymaa Akrraye  
> **Volet B (Jeu natif Python) :** *Astro Dash — Mission Vision* — `[Votre nom / Prénom]`  
> **Année académique :** `[2025 – 2026]`  
> **Établissement / Module :** `[Université / Filière / Matière]`

---

## 1. Introduction générale : vision par ordinateur et gamification

Les interfaces homme-machine classiques reposent principalement sur le clavier, la souris ou la manette. Bien que précises, ces commandes physiques créent une distance entre le mouvement naturel de l'utilisateur et l'action affichée à l'écran. L'essor des bibliothèques de **vision par ordinateur** temps réel — en particulier **OpenCV** et **MediaPipe** — permet aujourd'hui de transformer une simple webcam grand public en **interface naturelle sans contact** (*Natural User Interface*), sans capteur spécialisé ni matériel coûteux.

Dans le domaine de la **gamification** et du jeu vidéo interactif, la vision par ordinateur ouvre plusieurs apports concrets :

- **Immersion et engagement accrus :** le corps ou la main du joueur devient directement le contrôleur, ce qui rend l'expérience immédiatement intuitive et ludique.
- **Accessibilité et ergonomie :** suppression de la barrière matérielle et possibilité d'adapter les gestes (amplitude, durée de maintien, sensibilité) au profil de chaque utilisateur.
- **Activité motrice et apprentissage actif :** intégration de mouvements physiques (se pencher, sauter, coordonner ses doigts) dans des applications ludiques, éducatives ou de démonstration scientifique.
- **Démonstration pédagogique de l'IA embarquée :** illustration concrète d'une chaîne complète de *Computer Vision* (capture vidéo → détection de points clés → géométrie normalisée → lissage temporel → action temps réel).

Toutefois, concevoir une expérience jouable impose de relever **quatre défis techniques communs** :
1. **Latence temps réel :** la réaction du jeu doit rester fluide même lorsque la caméra fonctionne à basse fréquence d'images (15–30 FPS).
2. **Robustesse morphologique et distance :** les seuils doivent être invariants à la taille de l'utilisateur et à son éloignement par rapport à l'objectif.
3. **Filtrage du bruit et anti-faux positifs :** éviter les déclenchements accidentels (hystérésis, lissage exponentiel, délais de maintien, priorité entre gestes).
4. **Confort d'utilisation et sécurité :** prévoir un mécanisme d'armement, une pause volontaire et des commandes clavier de secours.

---

## 2. Deux approches pour intégrer la vision par ordinateur dans les jeux vidéo

Lorsqu'on souhaite associer **MediaPipe** à un jeu vidéo, deux grandes stratégies d'architecture se dégagent. Ce rapport présente et compare ces deux approches complémentaires à travers deux réalisations concrètes.

### 2.1 Approche 1 — Piloter un jeu existant dans le navigateur (*wrapper* clavier)

Cette stratégie consiste à exécuter un programme Python externe qui observe le joueur via la webcam, reconnaît ses gestes et **simule des pressions de touches clavier** (via `PyAutoGUI`) vers un jeu tiers déjà existant dans le navigateur (comme *Subway Surfers*).

- **Atouts :** déploiement rapide, aucun besoin d'accéder au code source du jeu, réutilisable sur de nombreux jeux clavier.
- **Contraintes :** dépendance stricte au **focus clavier** de la fenêtre du navigateur, commandes essentiellement **discrètes** (appuis de touches), impossible d'afficher un retour de calibration *à l'intérieur* de l'interface du jeu.

### 2.2 Approche 2 — Développer un jeu natif conçu sur mesure (*couplage direct*)

Cette stratégie intègre directement le moteur de détection de vision au sein d'une application de bureau développée en Python (ici avec **Pygame**). Le jeu reçoit l'état continu des gestes en mémoire via un **thread dédié**, sans jamais passer par l'émulation clavier.

- **Atouts :** contrôle **continu** et très fluide, retour visuel intégré au HUD (jauges de pause, de validation, de bouclier), performance découplée (60 FPS constants indépendamment de la caméra), liberté artistique complète.
- **Contraintes :** temps de développement plus élevé (boucle de jeu, physique, graphismes, états d'écran, scores).

### 2.3 Comparaison synthétique

| Critère | Approche 1 : *Subway Surfers* (Navigateur) | Approche 2 : *Astro Dash* (Natif Python) |
| :--- | :--- | :--- |
| **Nature du jeu** | Jeu web tiers existant | Jeu d'arcade original développé en Python |
| **Modèle MediaPipe** | **MediaPipe Pose** (corps entier) | **MediaPipe Hand Landmarker — API Tasks** (21 points) |
| **Type de contrôle** | Discret (touches `← ↑ → ↓`) | Hybride : continu (position / carrousel) + discret |
| **Communication** | `PyAutoGUI` (focus requis) | Mémoire partagée (`HandState` + `threading.Lock`) |
| **Fluidité** | Boucle vidéo + délai anti-répétition | Thread séparé (`640×480`), jeu Pygame à **60 FPS** |
| **Retour visuel** | Fenêtre d'aperçu caméra | Fenêtre caméra (`360×270`) **+** jauges intégrées en jeu |
| **Source vidéo** | Webcam temps réel | Webcam (`--camera N`, auto Camo) **et** `--video` |
| **Clavier** | Contrôles outils (`G`, `R`, `M`, `Q/Échap`) | Secours complet toujours actif |

---

## 3. Partie A — Contrôle gestuel de *Subway Surfers* (jeu navigateur)

> **Auteur du prototype :** Chaymaa Akrraye  
> **Dépôt GitHub :** https://github.com/chaymaa09/subway-computer-vision

### 3.1 Présentation et objectifs

Ce premier volet est un prototype d'interaction homme-machine permettant de piloter la version navigateur de ***Subway Surfers*** grâce à des gestes réalisés devant une webcam. L'objectif est de proposer une interaction plus naturelle et physique pour un jeu conçu à l'origine pour le clavier.

### 3.2 Fonctionnement

La webcam fournit une suite d'images analysée par **MediaPipe Pose** (épaules, hanches, poignets). La position des épaules estime le déplacement latéral et vertical ; le rapprochement des poignets pendant **dix images consécutives** arme le suivi et active l'envoi des touches fléchées vers le navigateur au premier plan. Un délai minimal entre commandes évite les répétitions trop rapides.

### 3.3 Gestes et commandes

| Geste | Commande clavier | Action dans *Subway Surfers* |
| :--- | :--- | :--- |
| Haut du corps vers la gauche | `Flèche gauche` | Changer de voie à gauche |
| Haut du corps vers la droite | `Flèche droite` | Changer de voie à droite |
| Sauter | `Flèche haut` | Sauter |
| S'accroupir | `Flèche bas` | Faire une roulade |
| Joindre les mains (10 images) | — | Démarrer le suivi et activer le contrôleur |

**Raccourcis utiles :** `G` (activer/désactiver l'envoi), `R` (réinitialiser et désarmer), `M` (miroir), `Q`/`Échap` (quitter).

### 3.4 Technologies et organisation logicielle

**Technologies :** Python, OpenCV, MediaPipe Pose, NumPy, PyAutoGUI.

- `main.py` : orchestration globale.
- `src/camera.py` : ouverture webcam, lecture des images et aperçu.
- `src/pose_tracker.py` et `src/pose_measurements.py` : suivi de pose et mesures corporelles.
- `src/gesture_detector.py` : conversion mesures → actions.
- `src/action_controller.py` : association actions → touches PyAutoGUI.
- `src/overlay.py` : affichage de l'état du suivi.
- `src/config.py` : seuils et paramètres.

### 3.5 Captures d'écran — Volet A (*[À INSÉRER]*)

- **[Capture A.1]** : aperçu caméra avec repères *MediaPipe Pose* lors du geste d'armement (mains jointes).
- **[Capture A.2]** : *Subway Surfers* au premier plan + aperçu caméra pendant un déplacement latéral, un saut ou une roulade.

---

## 4. Partie B — *Astro Dash* : jeu spatial natif contrôlé par la main

### 4.1 Présentation et objectifs

*Astro Dash* est un jeu d'arcade spatial original développé en Python avec **Pygame**, **OpenCV** et **MediaPipe Hand Landmarker (API Tasks)**, doté de graphismes vectoriels procéduraux (aucune image externe requise).

### 4.2 Parcours utilisateur et gameplay

1. **Page 1 — Présentation (`MENU`)** : logo, instructions, meilleur score et bouton `SUIVANT` (clic, `Entrée` ou pouce levé 👍).
2. **Page 2 — Sélection de vaisseau (`SHIP_SELECT`)** : carrousel glissant piloté en déplaçant la main gauche/droite entre **NOVA** (équilibré), **ÉCLAIR** (tir rapide) et **PHÉNIX** (bouclier +) ; **poing fermé (`0,55 s`)** pour valider et lancer.
3. **Jeu (`PLAYING`)** : météores (50 pts), OVNI (100 pts), croiseurs Nova (250 pts), vitesse croissante, score, bouclier rechargeable (`5 s`), 3 vies, record sauvegardé dans `highscore.json`.
4. **Pause & Game Over** : **signe L (`1,2 s`)** pour pause/reprise, **pouce levé 👍 (`0,8 s`)** pour rejouer, touche `V` pour changer de vaisseau.

### 4.3 Gestes et commandes de secours

| Geste (miroir) | Maintien | Action | Clavier |
| :--- | :--- | :--- | :--- |
| Déplacer la main (gauche/droite) | Continu | Piloter la fusée / glisser le carrousel | `←`/`→` ou `A`/`D` |
| Pincer pouce + index | Continu | Tirer | `Espace` |
| Poing fermé | Instant / `0,55 s` | Bouclier (`5 s`) / valider le vaisseau | `Shift`/`B` ou `Entrée` |
| Signe L (pouce + index en équerre) | `1,2 s` | Pause / Reprise | `P` ou `Échap` |
| Pouce vers le haut 👍 | `0,8 s` | Suivant / Rejouer | `Entrée` ou `R` |

### 4.4 Calcul mathématique des gestes

- **Taille de référence :** $S = \|P_0 - P_9\|_2$ (poignet → articulation MCP du majeur).
- **Position lissée :** barycentre $C$ de $\{0, 5, 9, 13, 17\}$, remappé depuis $[0.12, 0.88] \times [0.14, 0.86]$, zone morte (`0.012`), lissage exponentiel (`0.20`), axe horizontal verrouillé par défaut.
- **Pincement (tir) :** $r_{\text{pinch}} = \|P_4 - P_8\|_2 / S$, hystérésis `0.36` / `0.46`.
- **Doigt tendu / replié :** tendu si $\|P_{\text{tip}} - P_0\|_2 > 1.12 \times \|P_{\text{pip}} - P_0\|_2$ ; replié si $\le 1.18 \times \|P_{\text{pip}} - P_0\|_2$ ou $\|P_{\text{tip}} - P_{\text{mcp}}\|_2 \le 0.62 \times S$.
- **Poing fermé & pouce levé :** séparation stricte entre poing (bouclier / validation avec verrouillage du carrousel dès 3 doigts repliés) et pouce levé ($y_4 < y_3 < y_2$, $y_2 - y_4 > 0.26 \times S$).
- **Signe L (pause) :** index + pouce tendus, 3 autres doigts repliés, $r_{\text{pinch}} \ge 0.65$, angle entre $(P_4 - P_2)$ et $(P_8 - P_5)$ dans $[40^\circ, 135^\circ]$.

### 4.5 Technologies et architecture

**Technologies :** Python 3.12, Pygame 2.6.x, OpenCV 4.10.x, MediaPipe Hand Landmarker (API Tasks, `0.10.x`), NumPy `< 2.0`.  
**Architecture :** `main.py`, `config.py`, `assets_procedural.py`, `entities.py`, `game.py`, `hand_tracker.py` (thread séparé `640×480` + détection auto `CAP_MSMF`/`CAP_DSHOW` anti-écran noir), `download_model.py`, `requirements.txt`.

### 4.6 Captures d'écran — Volet B (*Astro Dash*)

![Écran d'accueil Astro Dash](screenshots/page1_menu.png)
![Carrousel de sélection de vaisseau](screenshots/page2_select_v2.png)
![Phase de jeu active](screenshots/game_eclair.png)
![Écran Game Over](screenshots/page3_gameover_v2.png)

- **[Capture B.1 — À INSÉRER]** : fenêtre caméra OpenCV (`360×270`) avec points de la main, geste détecté et FPS.
- **[Capture B.2 — À INSÉRER]** : jeu *Astro Dash* + fenêtre caméra côte à côte en démonstration live.

---

## 5. Analyse comparative, limites et perspectives

Les deux volets sont complémentaires : *Subway Surfers* montre la souplesse d'une commande corporelle globale sur un jeu web tiers, tandis qu'*Astro Dash* illustre la précision, le confort et la fluidité d'un couplage direct natif multithreadé.

**Limites communes :** sensibilité à l'éclairage et à l'arrière-plan, latence accrue sur caméra virtuelle en Wi-Fi (préférer USB), fatigue bras levé, dépendance au focus fenêtre (Volet A).

**Pistes d'amélioration :** calibration automatique par joueur, audio procédural dans *Astro Dash*, mode coopératif à deux mains, évaluation quantitative (taux de reconnaissance, latence, FPS).

---

## 6. Conclusion

Ce travail propose une vision unifiée du contrôle gestuel appliqué aux jeux vidéo : de l'adaptation rapide d'un jeu navigateur existant (*Subway Surfers*, *MediaPipe Pose* + *PyAutoGUI*) à la création d'une expérience native complète (*Astro Dash*, *MediaPipe Hand Landmarker Tasks* + *Pygame*). Les deux projets confirment que la vision par ordinateur offre dès aujourd'hui des interfaces ludiques accessibles, naturelles et techniquement robustes avec une simple webcam.
