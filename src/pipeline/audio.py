"""
Extrae audio de un .mp4 y devuelve la ruta del .wav generado.
"""
import subprocess
from pathlib import Path

from src.config import AUDIO_DIR


def extract_audio(video_path: Path) -> Path | None:
    """
    Extrae audio de un .mp4 y devuelve la ruta del .wav generado.
    Formato: 16kHz mono (óptimo para WhisperX).
    """
    if not video_path.exists():
        raise FileNotFoundError(f"{video_path} no existe")

    wav_path = AUDIO_DIR / f"{video_path.stem}.wav"

    cmd = [
        "ffmpeg",
        "-y",              # overwrite si existe
        "-i", str(video_path),
        "-ar", "16000",    # sample rate 16 kHz
        "-ac", "1",        # mono
        str(wav_path)
    ]

    try:
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except subprocess.CalledProcessError:
        print(f"[AUDIO] ❌ Error extrayendo {video_path.name}")
        return None

    # Validar duración > 5s
    duration = get_wav_duration(wav_path)
    if duration < 5.0:
        print(f"[AUDIO] ⚠️ {video_path.name} demasiado corto ({duration:.1f}s)")
        return None

    print(f"[AUDIO] ✅ {video_path.name} → {wav_path.name} ({duration:.1f}s)")
    return wav_path


def get_wav_duration(wav_path: Path) -> float:
    """Devuelve duración en segundos usando ffprobe."""
    cmd = [
        "ffprobe",
        "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(wav_path)
    ]
    try:
        output = subprocess.check_output(cmd).decode().strip()
        return float(output)
    except Exception:
        return 0.0
