"""
Ingest: detecta vídeos nuevos en data/videos/ y los registra en SQLite.
"""
from pathlib import Path

from src.config import VIDEOS_DIR, DB_PATH
from src.utils.hashing import sha256_file
from src.utils.sqllite_helper import get_connection, file_exists, insert_file


def ingest_videos() -> list[dict]:
    """
    Escanea VIDEOS_DIR, calcula hash de cada .mp4 y devuelve los que
    aún no han sido procesados. Los registra en la DB como 'downloaded'.
    """
    if not VIDEOS_DIR.exists():
        print(f"[INGEST] ❌ {VIDEOS_DIR} no existe")
        return []

    conn = get_connection(str(DB_PATH))
    to_process = []

    for video_path in sorted(VIDEOS_DIR.glob("*.mp4")):
        if not video_path.is_file():
            continue

        try:
            file_hash = sha256_file(video_path)
        except Exception as e:
            print(f"[INGEST] ❌ Error hashing {video_path.name}: {e}")
            continue

        if file_exists(conn, file_hash):
            print(f"[INGEST] ⏭️  Skipping {video_path.name} (ya procesado)")
            try:
                if video_path.exists():
                    video_path.unlink()
            except Exception:
                pass
            continue

        # Extraer instagram_id del nombre del archivo (yt-dlp usa el ID como nombre)
        instagram_id = video_path.stem

        # Registrar en DB
        insert_file(conn, file_hash, video_path.name, instagram_id)
        print(f"[INGEST] ✅ Nuevo: {video_path.name}")

        to_process.append({
            "path": video_path,
            "hash": file_hash,
            "filename": video_path.name,
            "instagram_id": instagram_id,
        })

    conn.close()
    return to_process


if __name__ == "__main__":
    videos = ingest_videos()
    if not videos:
        print("[INGEST] No hay vídeos nuevos.")
    else:
        print(f"[INGEST] {len(videos)} vídeo(s) nuevos:")
        for v in videos:
            print(f"  - {v['filename']}")
