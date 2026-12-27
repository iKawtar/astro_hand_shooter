from dataclasses import dataclass
import math
from pathlib import Path
import sys
import threading
import time
from typing import Optional, Sequence, Tuple, Union

import cv2
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision

import config
from download_model import ensure_model


# Connexions officielles entre les 21 landmarks de la main MediaPipe
HAND_CONNECTIONS = (
    (0, 1), (1, 2), (2, 3), (3, 4),          # Pouce
    (0, 5), (5, 6), (6, 7), (7, 8),          # Index
    (5, 9), (9, 10), (10, 11), (11, 12),     # Majeur
    (9, 13), (13, 14), (14, 15), (15, 16),   # Annulaire
    (13, 17), (0, 17), (17, 18), (18, 19), (19, 20),  # Auriculaire & paume
)

# Indices des articulations pour tester si chaque doigt est tendu ou replié
FINGER_TIPS_PIPS_MCPS = (
    (8, 6, 5),     # Index : bout (8), PIP (6), base MCP (5)
    (12, 10, 9),   # Majeur
    (16, 14, 13),  # Annulaire
    (20, 18, 17),  # Auriculaire
)
PALM_CENTER_INDICES = (0, 5, 9, 13, 17)


def _dist2d(a: Tuple[float, float], b: Tuple[float, float]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, value))


@dataclass
class HandState:
    """Instantané immuable partagé entre le thread vision et la boucle Pygame."""

    hand_detected: bool = False
    x: float = 0.5
    y: float = 0.5
    is_pinching: bool = False
    is_fist: bool = False
    is_l_gesture: bool = False
    is_thumbs_up: bool = False
    folded_count: int = 0
    pause_progress: float = 0.0     # 0.0 -> 1.0 pendant le maintien du signe L
    restart_progress: float = 0.0   # 0.0 -> 1.0 pendant le maintien du pouce levé (rejouer)
    gesture_label: str = "AUCUNE MAIN"
    pinch_ratio: float = 1.0
    hand_size: float = 0.0
    fps: float = 0.0


class GestureClassifier:
    """Transforme les 21 landmarks MediaPipe en commandes de jeu stables.

    Toutes les distances sont normalisées par `hand_size` (poignet -> MCP majeur)
    ou par des rapports de distances au poignet afin d'être invariantes à la
    distance main-caméra et à la rotation de la main dans le plan.
    """

    def __init__(self):
        self.smooth_x = 0.5
        self.smooth_y = 0.5
        self._has_position = False
        self._pinch_active = False
        self._fist_active = False
        self._l_hold_time = 0.0
        self._pause_triggered = False
        self._pause_rearm_timer = 0.0
        self._thumbs_hold_time = 0.0
        self._restart_triggered = False
        self._restart_rearm_timer = 0.0

    def reset_tracking(self):
        """Appelé quand aucune main n'est détectée."""
        self._pinch_active = False
        self._fist_active = False
        self._l_hold_time = 0.0
        self._pause_triggered = False
        self._thumbs_hold_time = 0.0
        self._restart_triggered = False

    def update(
        self,
        landmarks: Sequence,
        dt: float,
    ) -> Tuple[HandState, bool, bool]:
        """Analyse une liste de 21 landmarks et retourne (HandState, pause_toggle, restart_trigger)."""
        pts = [(lm.x, lm.y) for lm in landmarks]
        wrist = pts[0]
        middle_mcp = pts[9]

        # 1. Taille de référence de la main (rigide même quand on plie les doigts)
        hand_size = max(_dist2d(wrist, middle_mcp), 1e-4)

        # 2. Centre de la paume -> position normalisée et lissée (EMA)
        raw_x = sum(pts[i][0] for i in PALM_CENTER_INDICES) / len(PALM_CENTER_INDICES)
        raw_y = sum(pts[i][1] for i in PALM_CENTER_INDICES) / len(PALM_CENTER_INDICES)

        mapped_x = _clamp01(
            (raw_x - config.HAND_ACTIVE_X_MIN)
            / (config.HAND_ACTIVE_X_MAX - config.HAND_ACTIVE_X_MIN)
        )
        mapped_y = _clamp01(
            (raw_y - config.HAND_ACTIVE_Y_MIN)
            / (config.HAND_ACTIVE_Y_MAX - config.HAND_ACTIVE_Y_MIN)
        )

        # Lissage indépendant du framerate caméra + zone morte anti-tremblement
        alpha = 1.0 - (1.0 - config.HAND_SMOOTHING_ALPHA) ** max(1.0, dt * 60.0)
        if not self._has_position:
            self.smooth_x, self.smooth_y = mapped_x, mapped_y
            self._has_position = True
        else:
            if abs(mapped_x - self.smooth_x) > config.HAND_DEADZONE:
                self.smooth_x += (mapped_x - self.smooth_x) * alpha
            if abs(mapped_y - self.smooth_y) > config.HAND_DEADZONE:
                self.smooth_y += (mapped_y - self.smooth_y) * alpha

        # 3. Détection de chaque doigt tendu / replié (méthode invariante à l'échelle)
        fingers_extended = []
        fingers_folded = []
        for tip_idx, pip_idx, mcp_idx in FINGER_TIPS_PIPS_MCPS:
            d_tip_wrist = _dist2d(pts[tip_idx], wrist)
            d_pip_wrist = _dist2d(pts[pip_idx], wrist)
            d_tip_mcp = _dist2d(pts[tip_idx], pts[mcp_idx])
            fingers_extended.append(d_tip_wrist > d_pip_wrist * config.FINGER_EXTEND_RATIO)
            fingers_folded.append(
                (d_tip_wrist <= d_pip_wrist * config.FINGER_FOLD_RATIO)
                or (d_tip_mcp <= hand_size * config.FINGER_FOLD_MCP_RATIO)
            )

        extended_count = sum(fingers_extended)
        folded_count = sum(fingers_folded)
        index_ext, middle_ext, ring_ext, pinky_ext = fingers_extended

        # Pouce comparé à l'articulation MCP de l'auriculaire (landmark 17)
        pinky_mcp = pts[17]
        thumb_extended = (
            _dist2d(pts[4], pinky_mcp) > _dist2d(pts[3], pinky_mcp) * config.THUMB_EXTEND_RATIO
        )

        # 4. Pouce levé (poing fermé + pouce vers le haut) -> REJOUER / JOUER
        thumb_pointing_up = (
            thumb_extended
            and pts[4][1] < pts[3][1] < pts[2][1]
            and (pts[2][1] - pts[4][1]) > hand_size * config.THUMBS_UP_MIN_RISE
        )
        is_thumbs_up = (folded_count == 4) and thumb_pointing_up

        # 5. Poing fermé avec hystérésis (évite les clignotements en fermant la main)
        if is_thumbs_up:
            self._fist_active = False
        elif not self._fist_active and folded_count == 4:
            self._fist_active = True
        elif self._fist_active and extended_count >= 2:
            self._fist_active = False
        is_fist = self._fist_active

        # 6. Pincement pouce (4) + index (8), seuil proportionnel à hand_size
        pinch_dist = _dist2d(pts[4], pts[8])
        pinch_ratio = pinch_dist / hand_size

        # 7. Signe L : pouce + index tendus à angle droit, 3 autres doigts repliés -> PAUSE
        is_l_gesture = False
        if (
            index_ext
            and thumb_extended
            and not middle_ext
            and not ring_ext
            and not pinky_ext
            and pinch_ratio >= config.L_MIN_PINCH_RATIO
        ):
            vx_t, vy_t = pts[4][0] - pts[2][0], pts[4][1] - pts[2][1]
            vx_i, vy_i = pts[8][0] - pts[5][0], pts[8][1] - pts[5][1]
            norm_t = math.hypot(vx_t, vy_t)
            norm_i = math.hypot(vx_i, vy_i)
            if norm_t > 1e-4 and norm_i > 1e-4:
                cos_ang = max(-1.0, min(1.0, (vx_t * vx_i + vy_t * vy_i) / (norm_t * norm_i)))
                angle_deg = math.degrees(math.acos(cos_ang))
                is_l_gesture = config.L_ANGLE_MIN_DEG <= angle_deg <= config.L_ANGLE_MAX_DEG

        # Hystérésis du pincement (priorité au poing fermé, au pouce levé et au signe L)
        if is_fist or is_thumbs_up or is_l_gesture:
            self._pinch_active = False
        elif not self._pinch_active and pinch_ratio < config.PINCH_ON_RATIO:
            self._pinch_active = True
        elif self._pinch_active and pinch_ratio > config.PINCH_OFF_RATIO:
            self._pinch_active = False

        is_pinching = self._pinch_active

        # 8. Maintien du signe L -> pause / reprise (événement unique par geste)
        pause_toggle = False
        if self._pause_rearm_timer > 0.0:
            self._pause_rearm_timer = max(0.0, self._pause_rearm_timer - dt)

        if is_l_gesture and not self._pause_triggered and self._pause_rearm_timer <= 0.0:
            self._l_hold_time += dt
            if self._l_hold_time >= config.PAUSE_HOLD_SECONDS:
                pause_toggle = True
                self._pause_triggered = True
                self._l_hold_time = config.PAUSE_HOLD_SECONDS
        else:
            self._l_hold_time = 0.0
            if not is_l_gesture:
                if self._pause_triggered:
                    self._pause_rearm_timer = config.PAUSE_REARM_COOLDOWN
                self._pause_triggered = False

        pause_progress = _clamp01(self._l_hold_time / config.PAUSE_HOLD_SECONDS)

        # 9. Maintien du pouce levé -> rejouer / démarrer (événement unique par geste)
        restart_trigger = False
        if self._restart_rearm_timer > 0.0:
            self._restart_rearm_timer = max(0.0, self._restart_rearm_timer - dt)

        if is_thumbs_up and not self._restart_triggered and self._restart_rearm_timer <= 0.0:
            self._thumbs_hold_time += dt
            if self._thumbs_hold_time >= config.THUMBS_UP_HOLD_SECONDS:
                restart_trigger = True
                self._restart_triggered = True
                self._thumbs_hold_time = config.THUMBS_UP_HOLD_SECONDS
        else:
            self._thumbs_hold_time = 0.0
            if not is_thumbs_up:
                if self._restart_triggered:
                    self._restart_rearm_timer = config.PAUSE_REARM_COOLDOWN
                self._restart_triggered = False

        restart_progress = _clamp01(self._thumbs_hold_time / config.THUMBS_UP_HOLD_SECONDS)

        # Libellé lisible affiché sur la fenêtre caméra et dans le HUD
        if is_thumbs_up:
            label = "POUCE HAUT (REJOUER)" if not self._restart_triggered else "POUCE HAUT (OK)"
        elif is_fist:
            label = "POING (BOUCLIER)"
        elif is_l_gesture:
            label = "SIGNE L (PAUSE)" if not self._pause_triggered else "SIGNE L (OK)"
        elif is_pinching:
            label = "PINCE (TIR)"
        else:
            label = "DEPLACEMENT"

        state = HandState(
            hand_detected=True,
            x=self.smooth_x,
            y=self.smooth_y,
            is_pinching=is_pinching,
            is_fist=is_fist,
            is_l_gesture=is_l_gesture,
            is_thumbs_up=is_thumbs_up,
            folded_count=folded_count,
            pause_progress=pause_progress,
            restart_progress=restart_progress,
            gesture_label=label,
            pinch_ratio=pinch_ratio,
            hand_size=hand_size,
        )
        return state, pause_toggle, restart_trigger


class HandTracker:
    """Capture vidéo + MediaPipe Hand Landmarker exécutés dans un thread dédié."""

    def __init__(
        self,
        source: Union[int, str] = 0,
        model_path: Path = config.DEFAULT_MODEL_PATH,
        mirror: bool = True,
        backend: str = "auto",
    ):
        self.source = source
        self.is_video_file = isinstance(source, str)
        self.model_path = Path(model_path)
        self.mirror = mirror
        self.backend = backend

        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None

        self._state = HandState()
        self._pending_pause_toggle = False
        self._pending_restart_trigger = False
        self._preview_frame = None
        self._classifier = GestureClassifier()

        self._detector = None
        self._cap = None
        self._last_timestamp_ms = 0

    def start(self):
        """Charge le modèle MediaPipe, ouvre la caméra/vidéo et lance le thread."""
        model_file = ensure_model(self.model_path)

        # Création du détecteur MediaPipe Hand Landmarker (API Tasks)
        base_options = mp_python.BaseOptions(model_asset_path=str(model_file))
        options = vision.HandLandmarkerOptions(
            base_options=base_options,
            running_mode=vision.RunningMode.VIDEO,
            num_hands=1,
            min_hand_detection_confidence=0.5,
            min_hand_presence_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        self._detector = vision.HandLandmarker.create_from_options(options)

        # Ouverture de la source (Camo / webcam USB ou fichier .mp4)
        self._cap = self._open_capture()
        if not self._cap or not self._cap.isOpened():
            self._detector.close()
            self._detector = None
            raise RuntimeError(
                f"Impossible d'ouvrir la source vidéo : {self.source}.\n"
                "Astuce Camo : vérifie que Camo Studio est lancé puis teste --camera 0, 1 ou 2."
            )

        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run_loop, name="HandTrackerThread", daemon=True)
        self._thread.start()

    def _open_capture(self):
        if self.is_video_file:
            return cv2.VideoCapture(self.source)

        index = int(self.source)
        candidates = self._get_backend_candidates()
        fallback_open = None

        for label, api in candidates:
            cap = cv2.VideoCapture(index) if api is None else cv2.VideoCapture(index, api)
            if not cap.isOpened():
                cap.release()
                continue

            cap.set(cv2.CAP_PROP_FRAME_WIDTH, config.CAMERA_WIDTH)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, config.CAMERA_HEIGHT)
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

            # Vérifie que le backend fournit une vraie image (pas un écran noir,
            # bug fréquent avec Camo sous CAP_DSHOW qui s'ouvre malgré tout).
            has_valid_frame, got_any_frame = self._probe_capture(cap)
            if has_valid_frame:
                print(f"[INFO] Caméra {index} ouverte avec le backend : {label}")
                if fallback_open is not None:
                    fallback_open.release()
                return cap

            if got_any_frame and fallback_open is None:
                fallback_open = cap
                print(
                    f"[ATTENTION] Le backend {label} renvoie une image noire ; "
                    "essai du backend suivant..."
                )
            else:
                cap.release()

        if fallback_open is not None:
            print("[ATTENTION] Tous les backends renvoient une image sombre/noire ; utilisation du premier disponible.")
            return fallback_open

        return None

    def _get_backend_candidates(self):
        """Retourne les backends OpenCV à tester selon l'OS et --backend."""
        if self.backend == "msmf":
            return [("MSMF (Media Foundation)", cv2.CAP_MSMF)]
        if self.backend == "dshow":
            return [("DSHOW (DirectShow)", cv2.CAP_DSHOW)]
        if self.backend == "default":
            return [("défaut OpenCV", None)]

        # Mode "auto" : universel (Windows : MSMF d'abord pour compatibilité Camo & webcams récentes)
        if sys.platform == "win32":
            return [
                ("MSMF (Media Foundation)", cv2.CAP_MSMF),
                ("DSHOW (DirectShow)", cv2.CAP_DSHOW),
                ("défaut OpenCV", None),
            ]
        return [("défaut OpenCV", None)]

    @staticmethod
    def _probe_capture(cap, max_frames: int = 12):
        """Lit quelques images pour distinguer un flux actif d'un écran noir."""
        got_any = False
        for _ in range(max_frames):
            ok, frame = cap.read()
            if ok and frame is not None and frame.size > 0:
                got_any = True
                if float(frame.mean()) > 2.0:
                    return True, True
            time.sleep(0.03)
        return False, got_any

    def stop(self):
        """Arrête proprement le thread et libère la caméra et MediaPipe."""
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None
        if self._cap is not None:
            self._cap.release()
            self._cap = None
        if self._detector is not None:
            self._detector.close()
            self._detector = None

    def get_state(self) -> HandState:
        with self._lock:
            return self._state

    def consume_pause_toggle(self) -> bool:
        with self._lock:
            flag = self._pending_pause_toggle
            self._pending_pause_toggle = False
            return flag

    def consume_restart_trigger(self) -> bool:
        with self._lock:
            flag = self._pending_restart_trigger
            self._pending_restart_trigger = False
            return flag

    def get_preview_frame(self):
        with self._lock:
            return None if self._preview_frame is None else self._preview_frame.copy()

    def _run_loop(self):
        prev_time = time.monotonic()
        fps_smooth = 0.0
        target_video_dt = 0.0
        if self.is_video_file:
            native_fps = self._cap.get(cv2.CAP_PROP_FPS) or 30.0
            if 5.0 <= native_fps <= 120.0:
                target_video_dt = 1.0 / native_fps

        while not self._stop_event.is_set():
            loop_start = time.monotonic()
            ok, frame = self._cap.read()
            if not ok:
                if self.is_video_file:
                    # Boucle la vidéo de test automatiquement
                    self._cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    continue
                time.sleep(0.02)
                continue

            # Redimensionne à 640x480 si le pilote caméra ignore CAP_PROP_FRAME_WIDTH/HEIGHT
            if frame.shape[1] != config.CAMERA_WIDTH or frame.shape[0] != config.CAMERA_HEIGHT:
                frame = cv2.resize(frame, (config.CAMERA_WIDTH, config.CAMERA_HEIGHT))

            if self.mirror:
                frame = cv2.flip(frame, 1)

            now = time.monotonic()
            dt = max(1e-3, min(0.25, now - prev_time))
            prev_time = now
            instant_fps = 1.0 / dt
            fps_smooth = instant_fps if fps_smooth == 0.0 else (fps_smooth * 0.85 + instant_fps * 0.15)

            # Horodatage strictement croissant requis par RunningMode.VIDEO
            timestamp_ms = int(now * 1000)
            if timestamp_ms <= self._last_timestamp_ms:
                timestamp_ms = self._last_timestamp_ms + 1
            self._last_timestamp_ms = timestamp_ms

            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            result = self._detector.detect_for_video(mp_image, timestamp_ms)

            pause_toggle = False
            restart_trigger = False
            landmarks = result.hand_landmarks[0] if result.hand_landmarks else None
            if landmarks is not None:
                state, pause_toggle, restart_trigger = self._classifier.update(landmarks, dt)
            else:
                self._classifier.reset_tracking()
                state = HandState(hand_detected=False, gesture_label="AUCUNE MAIN")
            state.fps = fps_smooth

            # Annotation visuelle pour la petite fenêtre caméra
            preview = self._draw_preview(frame, landmarks, state)

            with self._lock:
                self._state = state
                if pause_toggle:
                    self._pending_pause_toggle = True
                if restart_trigger:
                    self._pending_restart_trigger = True
                self._preview_frame = preview

            # Cadence réaliste pour la lecture d'un fichier vidéo de test
            if target_video_dt > 0.0:
                elapsed = time.monotonic() - loop_start
                remaining = target_video_dt - elapsed
                if remaining > 0:
                    time.sleep(remaining)

    def _draw_preview(self, frame, landmarks, state: HandState):
        """Dessine le squelette de la main, la ligne de pincement, le geste et les FPS."""
        h, w = frame.shape[:2]

        # Cadre discret de la zone active de pilotage
        x1 = int(config.HAND_ACTIVE_X_MIN * w)
        y1 = int(config.HAND_ACTIVE_Y_MIN * h)
        x2 = int(config.HAND_ACTIVE_X_MAX * w)
        y2 = int(config.HAND_ACTIVE_Y_MAX * h)
        cv2.rectangle(frame, (x1, y1), (x2, y2), (160, 100, 255), 1)

        if landmarks is not None:
            pts = [(int(lm.x * w), int(lm.y * h)) for lm in landmarks]

            # Squelette de la main
            for a, b in HAND_CONNECTIONS:
                cv2.line(frame, pts[a], pts[b], (220, 180, 255), 2, cv2.LINE_AA)

            # Ligne entre le pouce (4) et l'index (8) pour visualiser le pincement
            pinch_color = (0, 255, 255) if state.is_pinching else (255, 255, 255)
            cv2.line(frame, pts[4], pts[8], pinch_color, 3 if state.is_pinching else 1, cv2.LINE_AA)

            # Points clés (bout des doigts mis en valeur)
            tip_indices = {4, 8, 12, 16, 20}
            for idx, (px, py) in enumerate(pts):
                if idx in tip_indices:
                    cv2.circle(frame, (px, py), 6, (255, 214, 68), -1, cv2.LINE_AA)
                    cv2.circle(frame, (px, py), 6, (60, 20, 110), 1, cv2.LINE_AA)
                else:
                    cv2.circle(frame, (px, py), 4, (82, 232, 255), -1, cv2.LINE_AA)

            # Repère du centre de la paume (point de pilotage)
            cx = int(sum(landmarks[i].x for i in PALM_CENTER_INDICES) / len(PALM_CENTER_INDICES) * w)
            cy = int(sum(landmarks[i].y for i in PALM_CENTER_INDICES) / len(PALM_CENTER_INDICES) * h)
            cv2.circle(frame, (cx, cy), 8, (100, 245, 165), 2, cv2.LINE_AA)

        # Bandeau supérieur sombre pour le geste et les FPS
        overlay = frame.copy()
        cv2.rectangle(overlay, (0, 0), (w, 56), (26, 12, 54), -1)
        cv2.addWeighted(overlay, 0.72, frame, 0.28, 0, frame)

        # Couleur du texte selon l'état
        if state.is_thumbs_up:
            badge_color = (120, 255, 160)  # vert vif (BGR)
        elif state.is_fist:
            badge_color = (164, 240, 98)   # vert clair (BGR)
        elif state.is_l_gesture:
            badge_color = (68, 214, 255)   # or (BGR)
        elif state.is_pinching:
            badge_color = (255, 232, 82)   # cyan (BGR)
        elif state.hand_detected:
            badge_color = (255, 255, 255)
        else:
            badge_color = (120, 140, 255)

        cv2.putText(
            frame,
            f"Geste : {state.gesture_label}",
            (12, 34),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.72,
            badge_color,
            2,
            cv2.LINE_AA,
        )
        cv2.putText(
            frame,
            f"{state.fps:.0f} FPS",
            (w - 110, 34),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.72,
            (255, 230, 130),
            2,
            cv2.LINE_AA,
        )

        # Barre de progression pour la pause (signe L) ou le redémarrage (pouce haut)
        if state.restart_progress > 0.01:
            bar_w = int((w - 24) * state.restart_progress)
            cv2.rectangle(frame, (12, h - 24), (w - 12, h - 8), (40, 20, 75), -1)
            cv2.rectangle(frame, (12, h - 24), (12 + bar_w, h - 8), (120, 255, 160), -1)
            cv2.rectangle(frame, (12, h - 24), (w - 12, h - 8), (255, 255, 255), 1)
        elif state.pause_progress > 0.01:
            bar_w = int((w - 24) * state.pause_progress)
            cv2.rectangle(frame, (12, h - 24), (w - 12, h - 8), (40, 20, 75), -1)
            cv2.rectangle(frame, (12, h - 24), (12 + bar_w, h - 8), (68, 214, 255), -1)
            cv2.rectangle(frame, (12, h - 24), (w - 12, h - 8), (255, 255, 255), 1)

        return cv2.resize(frame, (config.PREVIEW_WIDTH, config.PREVIEW_HEIGHT))
