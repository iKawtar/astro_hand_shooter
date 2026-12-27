import argparse
import sys
from pathlib import Path

import config
from game import AstroDashGame


def parse_args():
    parser = argparse.ArgumentParser(
        description="Astro Dash : jeu de vaisseau spatial contrôlé par la main (MediaPipe Tasks)."
    )
    source = parser.add_mutually_exclusive_group()
    source.add_argument(
        "--camera",
        type=int,
        default=None,
        help="Index de la caméra OpenCV (ex: 0, 1, 2 pour Camo).",
    )
    source.add_argument(
        "--video",
        type=str,
        default=None,
        help="Chemin d'une vidéo .mp4 pour tester la détection sans webcam.",
    )
    source.add_argument(
        "--no-camera",
        action="store_true",
        help="Lance le jeu uniquement au clavier (Étape 1 / mode secours).",
    )
    parser.add_argument(
        "--model",
        type=str,
        default=str(config.DEFAULT_MODEL_PATH),
        help="Chemin vers le modèle hand_landmarker.task.",
    )
    parser.add_argument(
        "--no-flip",
        action="store_true",
        help="Désactive l'effet miroir horizontal (utile pour une vidéo déjà inversée).",
    )
    parser.add_argument(
        "--no-preview",
        action="store_true",
        help="Masque la petite fenêtre caméra OpenCV.",
    )
    parser.add_argument(
        "--backend",
        choices=("auto", "default", "msmf", "dshow"),
        default="auto",
        help="Backend OpenCV sous Windows (auto teste MSMF puis DSHOW et évite les écrans noirs).",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    hand_tracker = None

    if not args.no_camera:
        try:
            from hand_tracker import HandTracker
        except ImportError as exc:
            print(
                f"[ATTENTION] Impossible de charger le module de vision ({exc}).\n"
                "Installe les dépendances : pip install -r requirements.txt\n"
                "Tu peux déjà jouer au clavier avec : python main.py --no-camera"
            )
            sys.exit(1)

        if args.video is not None and not Path(args.video).exists():
            print(f"[ERREUR] Fichier vidéo introuvable : {args.video}")
            sys.exit(1)

        source = args.video if args.video is not None else (0 if args.camera is None else args.camera)
        hand_tracker = HandTracker(
            source=source,
            model_path=Path(args.model),
            mirror=not args.no_flip,
            backend=args.backend,
        )
        try:
            hand_tracker.start()
        except Exception as exc:
            print(f"[ATTENTION] Démarrage de la détection impossible : {exc}")
            print("Le jeu démarre en mode clavier uniquement.")
            hand_tracker = None

    game = AstroDashGame(
        hand_tracker=hand_tracker,
        show_camera_window=not args.no_preview,
    )
    game.run()


if __name__ == "__main__":
    main()
