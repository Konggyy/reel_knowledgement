"""
Bot de Telegram para ingestar Instagram Reels al pipeline.
El usuario le envía URLs de Reels, y el bot usa yt-dlp para descargar el .mp4 y generar el metadata .info.json.
"""

import os
import sys
import json
import asyncio
import subprocess
import glob
import shutil
from pathlib import Path
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

from src.config import TELEGRAM_BOT_TOKEN, VIDEOS_DIR, META_DIR

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Send a message when the command /start is issued."""
    user = update.effective_user
    await update.message.reply_html(
        rf"¡Hola {user.first_name}! Soy el bot de Reel Knowledge. 🧠"
        "\n\nEnvíame un enlace de un Instagram Reel (https://www.instagram.com/reel/...) y lo descargaré para procesarlo automáticamente."
    )

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Maneja mensajes que contienen URLs."""
    text = update.message.text
    
    if "instagram.com/reel/" not in text and "instagram.com/p/" not in text:
        await update.message.reply_text("Por favor, envíame un enlace válido de un Instagram Reel.")
        return

    urls = [word for word in text.split() if "instagram.com/" in word]
    
    if not urls:
        return
        
    for url in urls:
        await update.message.reply_text(f"⏳ Descargando Reel: {url}...")
        
        try:
            # Ejecutamos yt-dlp usando subprocess de forma síncrona/bloqueante,
            # lo ideal sería usar asyncio.create_subprocess_exec pero para simplificar
            # usamos run() en un thread o directo, como esto es uso personal, bloqueamos es OK.
            
            # Formato de nombre de archivo: id del video
            # yt-dlp guarda el info json con --write-info-json
            
            print(f"[BOT] Descargando {url}...")
            # Definimos la plantilla de salida para que acabe en VIDEOS_DIR
            out_template = str(VIDEOS_DIR / "%(id)s.%(ext)s")
            
            # Buscamos yt-dlp directamente dentro del entorno virtual actual
            # así no dependemos de que 'uv' esté en el PATH del sevidor (systemd)
            venv_bin = Path(sys.executable).parent
            yt_dlp_path = str(venv_bin / "yt-dlp")
            
            archive_path = str(META_DIR / "download_archive.txt")
            process = await asyncio.create_subprocess_exec(
                yt_dlp_path,
                "--write-info-json",
                "--no-playlist",
                "--download-archive", archive_path,
                "-o", out_template,
                url,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            
            stdout, stderr = await process.communicate()
            
            if process.returncode == 0:
                stdout_str = stdout.decode()
                print(f"[BOT] yt-dlp success. Output: {stdout_str[:100]}...")
                
                if "has already been recorded in the archive" in stdout_str or "already been downloaded" in stdout_str:
                    await update.message.reply_text("⏭️ Este Reel ya lo me lo habías enviado y ya está procesado. ¡Saltando para ahorrar espacio!")
                    continue
                
                # yt-dlp descarga el .info.json junto al .mp4 en VIDEOS_DIR.
                # Movemos el .info.json a META_DIR.
                
                json_files = glob.glob(str(VIDEOS_DIR / "*.info.json"))
                for jf in json_files:
                    target_path = META_DIR / Path(jf).name
                    shutil.move(jf, target_path)
                    print(f"[BOT] Movido metadata a {target_path}")
                
                await update.message.reply_text(f"✅ ¡Reel descargado y guardado!\nEn la próxima ejecución del pipeline será procesado.")
            else:
                error_msg = stderr.decode()
                print(f"[BOT] yt-dlp failed: {error_msg}")
                await update.message.reply_text(f"❌ Error descargando el Reel con yt-dlp (puede ser privado o hubo un error de red).")
                
        except Exception as e:
            print(f"[BOT] Error general: {e}")
            await update.message.reply_text(f"❌ Ocurrió un error inesperado: {str(e)}")

def run_bot() -> None:
    """Start the bot."""
    if not TELEGRAM_BOT_TOKEN:
        print("❌ Error: TELEGRAM_BOT_TOKEN no configurado en .env", file=sys.stderr)
        sys.exit(1)
        
    print("[BOT] Iniciando Telegram Bot...")
    application = Application.builder().token(TELEGRAM_BOT_TOKEN).build()

    application.add_handler(CommandHandler("start", start))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    print("[BOT] Escuchando mensajes (Presiona Ctrl+C para detener)...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    import os
    run_bot()
