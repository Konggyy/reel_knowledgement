"""
Extracción de metadata de posts de Instagram desde los .info.json de yt-dlp.
"""
import json
import re
from pathlib import Path
from pydantic import BaseModel
from datetime import datetime


class PostMetadata(BaseModel):
    instagram_id: str
    description: str
    uploader: str
    upload_date: str | None = None
    tags: list[str] = []
    urls_in_description: list[str] = []
    original_url: str = ""
    duration: float | None = None


# Regex para extraer URLs del texto
URL_REGEX = re.compile(
    r'https?://[^\s<>"{}|\\^`\[\]]+|'  # URLs completas
    r'(?:www\.)[^\s<>"{}|\\^`\[\]]+',   # URLs con www.
    re.IGNORECASE
)

# Regex para extraer hashtags
HASHTAG_REGEX = re.compile(r'#(\w+)', re.UNICODE)


def extract_metadata(info_json_path: Path) -> PostMetadata | None:
    """
    Lee un .info.json de yt-dlp y devuelve PostMetadata estructurada.
    """
    if not info_json_path.exists():
        print(f"[METADATA] ❌ {info_json_path} no existe")
        return None

    try:
        with open(info_json_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        description = data.get('description', '') or ''

        # Extraer URLs del texto de la descripción
        urls = URL_REGEX.findall(description)

        # Extraer hashtags como tags
        hashtags = HASHTAG_REGEX.findall(description)

        # Tags de yt-dlp + hashtags de la descripción
        tags = list(set(
            [t.lower() for t in (data.get('tags', []) or [])] +
            [h.lower() for h in hashtags]
        ))

        instagram_id = data.get('id', info_json_path.stem.replace('.info', ''))

        return PostMetadata(
            instagram_id=instagram_id,
            description=description,
            uploader=data.get('uploader', data.get('channel', 'unknown')),
            upload_date=data.get('upload_date'),
            tags=tags,
            urls_in_description=urls,
            original_url=data.get('webpage_url', data.get('original_url', '')),
            duration=data.get('duration'),
        )

    except Exception as e:
        print(f"[METADATA] ❌ Error leyendo {info_json_path.name}: {e}")
        return None


def find_info_json(video_path: Path, meta_dir: Path) -> Path | None:
    """
    Busca el .info.json correspondiente a un vídeo.
    Primero en meta_dir, luego junto al vídeo.
    """
    stem = video_path.stem

    # Buscar en meta_dir
    candidates = [
        meta_dir / f"{stem}.info.json",
        meta_dir / f"{stem}.json",
    ]

    # Buscar junto al vídeo
    candidates += [
        video_path.with_suffix('.info.json'),
        video_path.parent / f"{stem}.info.json",
    ]

    for p in candidates:
        if p.exists():
            return p

    return None


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("Uso: python -m src.pipeline.metadata <ruta_info.json>")
        sys.exit(1)

    meta = extract_metadata(Path(sys.argv[1]))
    if meta:
        print(meta.model_dump_json(indent=2))
