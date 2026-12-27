from pathlib import Path

# === Chemins du projet ===
BASE_DIR = Path(__file__).resolve().parent
HIGHSCORE_FILE = BASE_DIR / "highscore.json"
MODELS_DIR = BASE_DIR / "models"
DEFAULT_MODEL_PATH = MODELS_DIR / "hand_landmarker.task"
MODEL_DOWNLOAD_URL = (
    "https://storage.googleapis.com/mediapipe-models/"
    "hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"
)

# === Fenêtre du jeu ===
SCREEN_WIDTH = 960
SCREEN_HEIGHT = 640
TARGET_FPS = 60
GAME_TITLE = "Astro Dash — Mission Vision"

# === Palette cosmique (inspirée d'un univers arcade violet/rose/or) ===
COLOR_BG_TOP = (15, 7, 43)        # Indigo nuit profond
COLOR_BG_MID = (36, 14, 82)       # Violet cosmique
COLOR_BG_BOTTOM = (68, 25, 128)   # Violet lumineux
COLOR_NEBULA_PINK = (255, 79, 163)
COLOR_NEBULA_MAGENTA = (196, 56, 186)
COLOR_NEBULA_PURPLE = (118, 52, 182)
COLOR_MOON_MAIN = (108, 68, 190)
COLOR_MOON_DARK = (74, 42, 142)
COLOR_MOON_CRATER = (44, 24, 92)

COLOR_WHITE = (255, 255, 255)
COLOR_SOFT_WHITE = (232, 226, 255)
COLOR_CYAN = (82, 232, 255)
COLOR_CYAN_DARK = (32, 142, 212)
COLOR_GOLD = (255, 214, 68)
COLOR_ORANGE = (255, 146, 48)
COLOR_PINK = (255, 92, 172)
COLOR_VIOLET = (162, 102, 255)
COLOR_VIOLET_DARK = (78, 36, 148)
COLOR_GREEN = (98, 240, 164)
COLOR_RED = (255, 86, 112)
COLOR_PANEL_BG = (28, 14, 62, 232)

# === Joueur ===
PLAYER_SPEED = 460.0          # px/s au clavier
PLAYER_LIVES = 3
PLAYER_SHOOT_COOLDOWN = 0.22  # secondes entre deux tirs
PLAYER_INVULN_DURATION = 1.6  # secondes d'invulnérabilité après un coup
PLAYER_MARGIN_X = 48
PLAYER_MARGIN_Y = 48
# Axe de déplacement : "horizontal" (gauche/droite, Y fixe en bas — classique arcade)
# ou "vertical" (haut/bas, X fixe au centre). Mettre "free" pour les deux axes.
PLAYER_MOVE_AXIS = "horizontal"
PLAYER_FIXED_Y_OFFSET = 96    # distance depuis le bas en mode horizontal
PLAYER_FIXED_X_RATIO = 0.50   # position horizontale en mode vertical

# === Bouclier (poing fermé ou touche S / Maj) ===
SHIELD_DURATION = 2.5         # secondes d'activation
SHIELD_COOLDOWN = 5.0         # secondes de recharge après la fin du bouclier

# === Projectiles ===
BULLET_SPEED = 740.0          # px/s

# === Ennemis & progression ===
ENEMY_SPAWN_INTERVAL_START = 1.35  # secondes entre deux vagues au début
ENEMY_SPAWN_INTERVAL_MIN = 0.36    # intervalle minimal à haute difficulté
ENEMY_BASE_SPEED = 115.0           # vitesse verticale de base (px/s)
ENEMY_SPEED_STEP = 14.0            # accélération par palier de difficulté
DIFFICULTY_SCORE_STEP = 200        # un palier tous les 200 points

# === Caméra & détection MediaPipe (Étape 2) ===
CAMERA_WIDTH = 640
CAMERA_HEIGHT = 480
PREVIEW_WIDTH = 360
PREVIEW_HEIGHT = 270
PREVIEW_WINDOW_NAME = "Vision Main - Astro Dash"

# Zone active normalisée dans l'image caméra (facilite l'atteinte des bords)
HAND_ACTIVE_X_MIN = 0.12
HAND_ACTIVE_X_MAX = 0.88
HAND_ACTIVE_Y_MIN = 0.14
HAND_ACTIVE_Y_MAX = 0.86

# Lissage exponentiel du déplacement (0 = figé, 1 = sans lissage) + zone morte anti-tremblement
HAND_SMOOTHING_ALPHA = 0.20
HAND_DEADZONE = 0.012

# Seuils des gestes (proportionnels à la taille de la main : poignet -> MCP majeur)
PINCH_ON_RATIO = 0.36         # déclenche le tir
PINCH_OFF_RATIO = 0.46        # relâche le tir (hystérésis anti-clignotement)
FINGER_EXTEND_RATIO = 1.12    # dist(tip, wrist) > dist(pip, wrist) * ratio
FINGER_FOLD_RATIO = 1.18      # seuil tolérant pour un doigt replié (poing plus fiable)
FINGER_FOLD_MCP_RATIO = 0.62  # ou bout du doigt proche de sa base MCP (main légèrement inclinée)
THUMB_EXTEND_RATIO = 1.08     # dist(tip4, mcp17) > dist(ip3, mcp17) * ratio
PAUSE_HOLD_SECONDS = 1.2      # signe L (pouce + index en équerre) maintenu pour pause / reprise
PAUSE_REARM_COOLDOWN = 0.8    # délai minimal après relâchement avant nouvelle pause
L_MIN_PINCH_RATIO = 0.65      # pouce et index nettement écartés (ratio / taille de la main)
L_ANGLE_MIN_DEG = 40.0        # angle minimal entre pouce et index pour le signe L
L_ANGLE_MAX_DEG = 135.0       # angle maximal entre pouce et index pour le signe L
THUMBS_UP_HOLD_SECONDS = 0.8  # poing fermé avec pouce vers le haut maintenu pour rejouer
THUMBS_UP_MIN_RISE = 0.26     # élévation verticale minimale du pouce (ratio / taille de la main)
SELECT_CONFIRM_SECONDS = 0.55 # poing fermé maintenu sur l'écran de choix pour valider & lancer
