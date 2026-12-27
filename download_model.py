import urllib.request
from pathlib import Path

import config


def ensure_model(model_path: Path = config.DEFAULT_MODEL_PATH) -> Path:
    """Vérifie la présence du modèle .task et le télécharge si nécessaire."""
    model_path = Path(model_path)
    if model_path.exists() and model_path.stat().st_size > 1_000_000:
        return model_path

    model_path.parent.mkdir(parents=True, exist_ok=True)
    print(f"[INFO] Téléchargement du modèle MediaPipe vers {model_path} ...")
    try:
        urllib.request.urlretrieve(config.MODEL_DOWNLOAD_URL, str(model_path))
    except Exception as exc:
        raise RuntimeError(
            "Échec du téléchargement automatique de hand_landmarker.task.\n"
            f"Télécharge-le manuellement depuis :\n  {config.MODEL_DOWNLOAD_URL}\n"
            f"et place-le ici :\n  {model_path}"
        ) from exc

    size_mb = model_path.stat().st_size / (1024 * 1024)
    print(f"[INFO] Modèle prêt ({size_mb:.1f} Mo).")
    return model_path


if __name__ == "__main__":
    ensure_model()
