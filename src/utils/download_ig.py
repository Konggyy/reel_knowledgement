"""
Módulo para descargar Reels guardados usando Instaloader.
Extrae el vídeo y los metadatos (.info.json) compatibles con el pipeline.
"""

import os
import json
import instaloader
from pathlib import Path
from src.config import IG_USERNAME, IG_MAX_VIDEOS

def init_instaloader() -> instaloader.Instaloader:
    """Configura y devuelve la instancia de Instaloader"""
    L = instaloader.Instaloader(
        download_pictures=False,
        download_video_thumbnails=False,
        download_geotags=False,
        download_comments=False,
        save_metadata=False, # Guardaremos nuestra propia metadata limpia
    )
    return L

def get_session(L: instaloader.Instaloader):
    """Obtiene la sesión, usando sesión de Firefox (menos baneos) o login manual"""
    try:
        # 1. Intentar importar la sesión de Firefox (requiere estar logueado en Firefox en WSL/host OS que pueda leer cookies)
        print("[DOWNLOAD] Intentando cargar sesión desde Firefox...")
        L.load_session_from_file(IG_USERNAME) # Intenta cargar session file guardada previamente
        print("[DOWNLOAD] ✅ Sesión cargada desde archivo")
    except FileNotFoundError:
        print("[DOWNLOAD] No hay sesión guardada.")
        try:
            print("[DOWNLOAD] Importando cookies de Firefox...")
            L.load_session_from_browser('firefox')
            print("[DOWNLOAD] ✅ Sesión importada de Firefox.")
            L.save_session_to_file()
        except Exception as e:
            print(f"[DOWNLOAD] No se pudo importar de Firefox: {e}")
            print(f"[DOWNLOAD] Por favor ejecuta primero: instaloader -l {IG_USERNAME}")
            raise Exception("No hay sesión válida de Instagram")

def download_saved_reels():
    """Descarga los reels guardados más recientes."""
    from src.config import VIDEOS_DIR, META_DIR
    
    L = init_instaloader()
    get_session(L)
    
    print(f"[DOWNLOAD] Empezando a escanear hasta {IG_MAX_VIDEOS} posts guardados...")
    profile = instaloader.Profile.from_username(L.context, IG_USERNAME)
    
    count = 0
    downloaded = 0
    # Iterar sobre los posts guardados 
    # instaloader no tiene una API directa para 'saved', pero usa get_saved_posts()
    for post in profile.get_saved_posts():
        if count >= IG_MAX_VIDEOS:
            break
            
        count += 1
        print(f"[DOWNLOAD] Post {count}: {post.shortcode}")
        
        if not post.is_video:
            print(f"  ⏭️ Saltando (no es video)")
            continue
            
        video_path = VIDEOS_DIR / f"{post.shortcode}.mp4"
        meta_path = META_DIR / f"{post.shortcode}.info.json"
        
        if video_path.exists():
            print(f"  ⏭️ Ya descargado: {post.shortcode}")
            continue
            
        print(f"  ⬇️ Descargando video: {post.shortcode}")
        try:
            # Instaloader por defecto descarga en un directorio con el nombre de usuario
            # Usaremos su función interna para saltar esto o simplemente mover el archivo.
            # En su lugar, hacemos fetch de la url directa del vídeo:
            import requests
            
            # Descargar video
            response = requests.get(post.video_url, stream=True)
            response.raise_for_status()
            with open(video_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            
            # Guardar metadata (formato compatible con nuestro yt-dlp parser anterior)
            metadata = {
                "id": post.shortcode,
                "title": post.caption[:50] + "..." if post.caption else "Sin título",
                "description": post.caption or "",
                "uploader": post.owner_username,
                "webpage_url": f"https://www.instagram.com/reel/{post.shortcode}/",
                # Opcional, compatibilidad con format viejo
                "source": "instaloader"
            }
            with open(meta_path, 'w', encoding='utf-8') as f:
                json.dump(metadata, f, ensure_ascii=False, indent=2)
                
            print(f"  ✅ Descargado con éxito")
            downloaded += 1
            
        except Exception as e:
            print(f"  ❌ Error descargando {post.shortcode}: {e}")
            if video_path.exists():
                video_path.unlink()
                
    print(f"[DOWNLOAD] Completado. Se procesaron {count} posts, se descargaron {downloaded} vídeos nuevos.")

if __name__ == "__main__":
    download_saved_reels()