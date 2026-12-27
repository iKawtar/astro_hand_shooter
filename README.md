# Astro Dash — Jeu de vaisseau spatial contrôlé par la main


## 1. Version de Python recommandée

- **Python 3.12** (recommandé : roues précompilées stables pour `mediapipe`, `opencv-python`, `numpy` et `pygame` sous Windows, macOS et Linux).
- Python 3.11 fonctionne également.
- Évitez Python 3.13+ avec les versions `0.10.x` de MediaPipe (risque d'absence de wheel précompilée).

---

## 2. Installation (dans un environnement virtuel)

Ouvrez un terminal dans le dossier `astro_hand_shooter` :

```powershell
# 1. Créer un environnement virtuel propre avec Python 3.12
py -3.12 -m venv .venv

# 2. Activer l'environnement virtuel (Windows PowerShell)
.\.venv\Scripts\Activate.ps1
# (macOS / Linux : source .venv/bin/activate)

# 3. Mettre à jour pip et installer les dépendances compatibles
python -m pip install --upgrade pip
pip install -r requirements.txt

# 4. Télécharger le modèle MediaPipe Hand Landmarker (optionnel : auto au lancement)
python download_model.py
```

---

## 3. Architecture du projet

```text
astro_hand_shooter/
├── main.py               # Point d'entrée CLI (--no-camera, --camera N, --video fichier.mp4)
├── config.py             # Constantes (couleurs, gameplay, résolution caméra, seuils gestes)
├── assets_procedural.py  # Graphismes originaux dessinés par code (aucune image externe)
├── entities.py           # Joueur, projectiles, ennemis (Météore, OVNI, Croiseur Nova), particules
├── game.py               # Boucle Pygame 60 FPS, états (Menu/Jeu/Pause/Game Over), HUD, record JSON
├── hand_tracker.py       # Thread séparé OpenCV + MediaPipe Hand Landmarker (API Tasks) + preview
├── download_model.py     # Téléchargement du modèle officiel hand_landmarker.task
├── requirements.txt      # Versions compatibles testées
├── .gitignore            # Fichiers ignorés par Git
└── README.md             # Ce guide
```

### Choix d'architecture pour la fluidité
La capture caméra (`640×480`) et l'inférence **MediaPipe Tasks (`RunningMode.VIDEO`)** tournent dans un **thread séparé** (`HandTrackerThread`).  
Les résultats sont partagés sous forme d'un objet léger `HandState` protégé par un `threading.Lock`.  
Ainsi, même si votre caméra est lente (ex. **Camo** en Wi-Fi à 15 FPS), la boucle de jeu **Pygame reste parfaitement fluide à 60 FPS**.

La petite fenêtre caméra (`cv2.imshow`) est rafraîchie depuis le thread principal (fiable sous Windows), et affiche les **21 points de la main**, le squelette, la ligne pouce–index, le **geste détecté**, la barre de maintien du signe L et les **FPS** de détection.

---

## 4. Lancement et tests par étapes

### Étape 1 — Tester le jeu au clavier (sans caméra)
```powershell
python main.py --no-camera
```
Contrôles clavier (toujours actifs en secours) :
- **Flèches** ou **WASD** : déplacer la fusée
- **Espace** : tirer
- **Shift** ou **B** : activer le bouclier (recharge de 5 s)
- **P** ou **Échap** : pause / reprise
- **Entrée** (menu) / **R** (game over) : démarrer / redémarrer

### Étape 2 — Tester le contrôle par la main

Avec votre webcam (ou externe) :
```powershell
python main.py --camera 0
```
```powershell
python main.py --camera 1
```
*(En mode par défaut `--backend auto`, le programme teste automatiquement `CAP_MSMF` (Media Foundation) puis `CAP_DSHOW` (DirectShow) sous Windows, et vérifie que l'image n'est pas noire avant de choisir le backend. Cela fonctionne donc aussi bien avec **Camo** qu'avec une webcam classique sur Windows/macOS/Linux. Tu peux aussi forcer un backend via `--backend msmf`, `--backend dshow` ou `--backend default`.)*

Avec une **vidéo enregistrée** (bouclée automatiquement) :
```powershell
python main.py --video ma_video_main.mp4
```
Options supplémentaires :
- `--no-flip` : désactive l'effet miroir (utile si votre vidéo est déjà inversée).
- `--no-preview` : masque la petite fenêtre caméra OpenCV.
- `--model chemin/hand_landmarker.task` : précise un autre emplacement pour le modèle.
- Touche `q` (fenêtre caméra active) : ferme proprement l'application.

---

## 5. Gestes et explication mathématique de chaque calcul

MediaPipe Hand Landmarker fournit **21 points normalisés** $(x_i, y_i) \in [0, 1]^2$ par main (`0` = poignet, `1–4` = pouce, `5–8` = index, `9–12` = majeur, `13–16` = annulaire, `17–20` = auriculaire).

### Taille de référence de la main (invariance à la distance)
Pour que les seuils fonctionnent que la main soit proche ou loin de la caméra, on calcule une taille de référence rigide :

$$S = \| P_0 - P_9 \|_2$$

où $P_0$ est le **poignet** et $P_9$ l'articulation **MCP du majeur**. Cette distance varie très peu lorsqu'on plie les doigts.

### 1. Position du vaisseau (miroir + lissage)
- L'image caméra est inversée horizontalement (`cv2.flip(frame, 1)`).
- Le point de pilotage est le **centre de la paume**, barycentre de 5 repères stables (`0, 5, 9, 13, 17`) :

$$C = \frac{1}{5} \sum_{i \in \{0,5,9,13,17\}} P_i$$

- Les coordonnées sont remappées depuis la zone active $[0.12, 0.88] \times [0.14, 0.86]$ vers $[0, 1]$ afin d'atteindre facilement les bords de l'écran.
- Un **lissage exponentiel (EMA)** adapté au framerate supprime les tremblements :

$$x_t = x_{t-1} + \alpha_{\Delta t} \cdot (x_{\text{cible}} - x_{t-1})$$

avec $\alpha_{\Delta t} = 1 - (1 - \alpha)^{60 \Delta t}$ ($\alpha = 0.28$).

### 2. Pincer pouce + index → Tir
On normalise la distance entre le bout du pouce ($P_4$) et le bout de l'index ($P_8$) par la taille de la main $S$ :

$$r_{\text{pinch}} = \frac{\| P_4 - P_8 \|_2}{S}$$

Pour éviter le scintillement à la limite du seuil, on applique une **hystérésis** :
- Activation du tir si $r_{\text{pinch}} < 0.36$
- Relâchement du tir si $r_{\text{pinch}} > 0.46$

*(La ligne entre le pouce et l'index passe du blanc au jaune/cyan sur la fenêtre caméra lorsqu'un pincement est détecté.)*

### 3. Détection doigt tendu / replié
Pour chacun des 4 doigts principaux (index `(8,6)`, majeur `(12,10)`, annulaire `(16,14)`, auriculaire `(20,18)`), un doigt est considéré **tendu** si son extrémité est significativement plus éloignée du poignet ($P_0$) que son articulation intermédiaire (PIP) :

$$\| P_{\text{tip}} - P_0 \|_2 > 1.12 \times \| P_{\text{pip}} - P_0 \|_2$$

Pour le pouce, la comparaison se fait par rapport à la base de l'auriculaire ($P_{17}$) :

$$\| P_4 - P_{17} \|_2 > 1.08 \times \| P_3 - P_{17} \|_2$$

Cette formulation est **invariante à l'échelle ET à la rotation** de la main dans le plan de la caméra.

### 4. Poing fermé → Bouclier (avec recharge)
- Condition : les 4 doigts principaux sont repliés (`extended_count == 0`).
- **Priorité** sur le pincement : lorsque vous fermez le poing, le vaisseau active le **bouclier** (2,5 s d'invulnérabilité + destruction des ennemis touchés, puis 5 s de recharge) sans tirer par erreur.

### 5. Signe L (pouce + index en équerre) pendant 1,2 s → Pause / Reprise
*(Évite les pauses accidentelles lorsque la main est naturellement ouverte en pilotant le vaisseau.)*
- Condition : **index et pouce tendus**, les **3 autres doigts repliés** (`majeur`, `annulaire`, `auriculaire`).
- Le pouce et l'index doivent être nettement écartés : $r_{\text{pinch}} \ge 0.65$ (aucune confusion possible avec le pincement pour tirer).
- L'angle entre le vecteur du pouce $\vec{v}_p = P_4 - P_2$ et le vecteur de l'index $\vec{v}_i = P_8 - P_5$ doit être compris entre **$40°$ et $135°$** :

$$\theta = \arccos\!\left(\frac{\vec{v}_p \cdot \vec{v}_i}{\|\vec{v}_p\|_2 \, \|\vec{v}_i\|_2}\right) \in [40^\circ, 135^\circ]$$

- Un compteur accumule la durée continue $\Delta t$. Dès qu'elle atteint **1,2 s**, un événement unique `pause_toggle` est envoyé au jeu, puis verrouillé jusqu'au relâchement du geste (+ 0,8 s de réarmement).
- Une **jauge de progression** se remplit à la fois sur la fenêtre caméra et sur l'écran du jeu.

### 6. Poing fermé avec pouce vers le haut (0,8 s) → Jouer / Rejouer
- Condition : les **4 doigts principaux sont repliés** (`extended_count == 0`), le **pouce est tendu** et pointe nettement vers le haut :
  - $y_4 < y_3 < y_2$ (en coordonnées image où $y=0$ est en haut)
  - $y_2 - y_4 > 0.26 \times S$
- Distinct du **poing fermé** (`bouclier`), donc faire 👍 ne déclenche jamais le bouclier par erreur.
- Sur l'écran d'accueil (**SUIVANT**), puis sur l'écran de **sélection de vaisseau** (**NOVA**, **ÉCLAIR** ou **PHÉNIX**) : **glisser la main gauche/droite** fait défiler le carrousel en douceur, et **fermer le poing (0,7 s)** sélectionne le vaisseau et lance la partie.
- Sur l'écran *Game Over*, le **pouce vers le haut (0,8 s)** relance la partie (et la touche `V` permet de revenir au choix du vaisseau).

### Axe de déplacement verrouillé (anti-tremblement)
Par défaut (`PLAYER_MOVE_AXIS = "horizontal"` dans `config.py`), le vaisseau coulisse uniquement à **gauche/droite** en bas de l'écran (avec une **zone morte** `HAND_DEADZONE = 0.012` et un lissage renforcé `HAND_SMOOTHING_ALPHA = 0.20`).  
Vous pouvez changer cette valeur pour `"vertical"` (haut/bas uniquement) ou `"free"` (les deux axes).






