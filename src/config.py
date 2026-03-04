import os
from pathlib import Path
from dotenv import load_dotenv

# Cargar .env desde la raíz del proyecto
PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / '.env')

# --- OpenRouter / LLM ---
OPENROUTER_API_KEY = os.getenv('OPENROUTER_API_KEY', '')
OPENROUTER_BASE_URL = 'https://openrouter.ai/api/v1'
LLM_MODEL = 'meta-llama/llama-3.3-70b-instruct'

# --- WhisperX ---
WHISPER_MODEL = os.getenv('WHISPER_MODEL', 'large-v3')
WHISPER_DEVICE = os.getenv('WHISPER_DEVICE', 'cuda')
WHISPER_COMPUTE_TYPE = os.getenv('WHISPER_COMPUTE_TYPE', 'float16')

# --- Paths ---
DATA_DIR = PROJECT_ROOT / 'data'
VIDEOS_DIR = DATA_DIR / 'videos'
AUDIO_DIR = DATA_DIR / 'audio'
META_DIR = DATA_DIR / 'meta'
DB_DIR = DATA_DIR / 'db'
EMBEDDINGS_DIR = DATA_DIR / 'embeddings'
DB_PATH = DB_DIR / 'files.db'
OBSIDIAN_VAULT_PATH = Path(os.getenv('OBSIDIAN_VAULT_PATH', str(PROJECT_ROOT / 'obsidian_vault')))

# --- Instagram ---
IG_USERNAME = os.getenv('IG_USERNAME', 'ivan_konggy')
IG_MAX_VIDEOS = int(os.getenv('IG_MAX_VIDEOS', '10'))
IG_SCROLL_TIMES = int(os.getenv('IG_SCROLL_TIMES', '5'))
IG_SCROLL_SLEEP = int(os.getenv('IG_SCROLL_SLEEP', '3'))

# --- Telegram Bot ---
TELEGRAM_BOT_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN', '')

# --- Crear directorios ---
for d in [VIDEOS_DIR, AUDIO_DIR, META_DIR, DB_DIR, EMBEDDINGS_DIR, OBSIDIAN_VAULT_PATH]:
    d.mkdir(parents=True, exist_ok=True)
