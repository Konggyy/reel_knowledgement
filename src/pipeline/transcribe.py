"""
Transcripción de audio usando WhisperX.
Recibe un .wav y devuelve texto + segmentos con timestamps.
"""

# --- Comprehensive compatibility patch for torchaudio >= 2.9 ---
# torchaudio 2.9+ removed AudioMetaData, list_audio_backends, and other APIs
# that pyannote.audio and speechbrain still depend on.
import torchaudio
from collections import namedtuple

if not hasattr(torchaudio, 'AudioMetaData'):
    torchaudio.AudioMetaData = namedtuple(
        'AudioMetaData',
        ['sample_rate', 'num_frames', 'num_channels', 'bits_per_sample', 'encoding']
    )

if not hasattr(torchaudio, 'list_audio_backends'):
    def _list_audio_backends():
        return ['soundfile']
    torchaudio.list_audio_backends = _list_audio_backends

if not hasattr(torchaudio, 'get_audio_backend'):
    def _get_audio_backend():
        return 'soundfile'
    torchaudio.get_audio_backend = _get_audio_backend

if not hasattr(torchaudio, 'set_audio_backend'):
    def _set_audio_backend(backend):
        pass
    torchaudio.set_audio_backend = _set_audio_backend

# Patch torch.load: PyTorch 2.6+ treats weights_only=None as True.
# lightning_fabric passes weights_only=None explicitly, so setdefault doesn't help.
# We force weights_only=False whenever it's None or not provided.
import torch
_original_torch_load = torch.load
def _patched_torch_load(*args, **kwargs):
    if kwargs.get('weights_only') is None:
        kwargs['weights_only'] = False
    return _original_torch_load(*args, **kwargs)
torch.load = _patched_torch_load
# --- End patch ---

import whisperx
from pathlib import Path
from pydantic import BaseModel

from src.config import WHISPER_MODEL, WHISPER_DEVICE, WHISPER_COMPUTE_TYPE


class Segment(BaseModel):
    start: float
    end: float
    text: str


class TranscriptionResult(BaseModel):
    full_text: str
    language: str
    segments: list[Segment]


# Cache del modelo para no recargarlo en cada llamada
_model = None


def _get_model():
    global _model
    if _model is None:
        device = WHISPER_DEVICE
        compute = WHISPER_COMPUTE_TYPE
        print(f"[TRANSCRIBE] Cargando modelo WhisperX ({WHISPER_MODEL}) en {device}...")
        try:
            _model = whisperx.load_model(
                WHISPER_MODEL,
                device=device,
                compute_type=compute,
            )
        except Exception as e:
            if device != "cpu":
                print(f"[TRANSCRIBE] ⚠️ GPU falló ({e}), cayendo a CPU...")
                _model = whisperx.load_model(
                    WHISPER_MODEL,
                    device="cpu",
                    compute_type="int8",
                )
            else:
                raise
    return _model


def transcribe(wav_path: Path) -> TranscriptionResult | None:
    """
    Transcribe un archivo .wav usando WhisperX.
    Devuelve TranscriptionResult con texto completo, idioma y segmentos.
    """
    if not wav_path.exists():
        print(f"[TRANSCRIBE] ❌ {wav_path} no existe")
        return None

    try:
        model = _get_model()

        # Cargar audio
        audio = whisperx.load_audio(str(wav_path))

        # Transcribir
        result = model.transcribe(audio, batch_size=16)

        language = result.get("language", "unknown")
        segments_raw = result.get("segments", [])

        # Construir segmentos
        segments = []
        for seg in segments_raw:
            segments.append(Segment(
                start=seg.get("start", 0.0),
                end=seg.get("end", 0.0),
                text=seg.get("text", "").strip(),
            ))

        full_text = " ".join(s.text for s in segments)

        print(f"[TRANSCRIBE] ✅ {wav_path.name} → {len(segments)} segmentos, idioma: {language}")

        return TranscriptionResult(
            full_text=full_text,
            language=language,
            segments=segments,
        )

    except Exception as e:
        print(f"[TRANSCRIBE] ❌ Error transcribiendo {wav_path.name}: {e}")
        return None


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("Uso: python -m src.pipeline.transcribe <ruta_wav>")
        sys.exit(1)

    result = transcribe(Path(sys.argv[1]))
    if result:
        print(f"\nIdioma: {result.language}")
        print(f"Texto: {result.full_text[:500]}...")
