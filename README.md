# Reel Knowledge 🧠📱

Un pipeline de Inteligencia Artificial que extrae el conocimiento de los Instagram Reels que guardas y lo transforma automáticamente en notas estructuradas en tu bóveda de Obsidian.

## 🌟 ¿Cómo Funciona?

El proyecto está diseñado para funcionar en segundo plano con dos piezas principales:
1. **El Bot de Ingesta:** Escucha mensajes de Telegram. Cuando le envías un enlace de un Reel de Instagram, lo descarga a tu servidor local.
2. **El Procesador (Pipeline):** Extrae el audio, lo transcribe con IA (WhisperX), extrae los metadatos (título, autor), se lo envía a un LLM (Llama 3.3 70B vía OpenRouter) para que extraiga la información útil, y genera una nota Markdown final.

## 🚀 Uso y Despliegue

La principal ventaja del proyecto es que está preparado para ejecutarse **nativamente en tu servidor (Home Server)** usando `systemd`, lo que permite aprovechar al 100% tu GPU (por ejemplo, NVIDIA GTX 1650, es la que se ha usado para el desarollo) para la transcripción con WhisperX y los modelos de HuggingFace locales sin penalizaciones de virtualización.

### Despliegue Automático Constante (Recomendado)
El proyecto está pensado para configurarse como tres servicios nativos en Ubuntu:
1. **El Bot (`reel-knowledge-bot.service`):** Se ejecuta en segundo plano 24/7 escuchando URLs de Instagram.
2. **El Procesador (`reel-knowledge-processor.timer` / `.service`):** Un temporizador que despierta al procesador de IA (`main.py process`) automáticamente cada 30 minutos, transcribe los vídeos acumulados, genera las notas en Obsidian y luego se apaga para liberar RAM.

### Comandos de Uso Manual
También puedes controlar el pipeline entero interactuando tú mismo con la terminal. Instala el entorno ultrarrápido con `uv sync` y ejecuta:

- `uv run python main.py bot` -> Inicia el bot de Telegram de forma interactiva.
- `uv run python main.py process` -> Activa toda la cadena de IA (Audio -> WhisperX -> LLMs -> Embeddings FAISS -> Markdown) para todos los vídeos pendientes encontrados.
- `uv run python main.py status` -> Te lista una bonita tabla en terminal mostrando el progreso de ingesta de todos tus Reels.
- `uv run python main.py search "lo que busques"` -> Busca directamente en la memoria semántica de las notas gracias a los vectores.

## 🏗️ Arquitectura del Código

El proyecto está modularizado en la carpeta `src/`. Cada script tiene una sola responsabilidad clara:

- **`main.py`**: El CLI (Command Line Interface). Orquesta la llamada a todos los demás scripts y te muestra el output bonito en la terminal.
- **`src/config.py`**: El corazón de la configuración. Carga el `.env` y define dónde van a ir a parar todos los archivos temporales y las notas finales.
- **`src/utils/telegram_bot.py`**: El bot de Telegram que espera tus mensajes y usa `yt-dlp` en segundo plano para obtener el vídeo (`.mp4`) y la info (`.info.json`).
- **`src/pipeline/ingest.py`**: Lee la carpeta de vídeos descargados, les saca el "Hash" (para no procesar el mismo vídeo dos veces) y los registra en la base de datos (SQLite).
- **`src/pipeline/audio.py`**: Usa la herramienta por consola `ffmpeg` para extraer solo el audio (`.wav`) de los vídeos, ahorrando peso y memoria para el transcriptor.
- **`src/pipeline/transcribe.py`**: Carga el modelo de IA **WhisperX** (configurado para usar poca RAM en CPU con el modelo `base`), detecta el idioma, separa las voces y genera un bloque de texto puro con lo que dicen en el vídeo.
- **`src/pipeline/metadata.py`**: Lee el archivo `.info.json` que generó el bot al descargar el vídeo para sacar quién es el autor, cuántos likes tiene y qué había escrito en la descripción del post original.
- **`src/pipeline/analyze.py`**: Junta la **Transcripción** y la **Metadata**, y se la manda mediante una API a un modelo de lenguaje avanzado (LLM). Le exige (mediante *Instructor/Pydantic*) que devuelva la respuesta en un formato JSON estricto: título, categoría, lista de conceptos clave, herramientas y un resumen.
- **`src/pipeline/note_generator.py`**: Recibe ese JSON perfecto del modelo e inyecta los huecos en una plantilla `.md` (Jinja2) pre-diseñada para crear la nota final que irá directa a tu directorio de Obsidian.
- **`src/pipeline/embeddings.py`**: Toma el resumen del vídeo, lo convierte a un vector numérico (Embedding) usando un modelo pequeñito (`all-MiniLM-L6-v2`) y lo guarda en `FAISS`. Esto sirve para que después, mediante `main.py search`, puedas buscar ideas por "concepto/significado" en lugar de palabras exactas.

## 🛠️ Requisitos del Entorno y Dependencias
Para que el pipeline IA funcione necesitas:
- **Ubuntu/Debian Linux** (o WSL).
- **Python 3.11+** y el gestor de paquetes **`uv`**.
- **ffmpeg** (Indispensable para extraer el audio del `.mp4` original).
- Modelo de IA en la nube: Clave de `OPENROUTER_API_KEY`.
- Bot de Telegram: Clave de `TELEGRAM_BOT_TOKEN`.

### Step-by-Step Rápido de Instalación

1. **Instalar dependencias del Sistema Operativo:**
```bash
sudo apt update && sudo apt install -y ffmpeg curl
```

2. **Instalar y Sincronizar el Entorno (Python y PyTorch):**
Vamos a usar `uv` para que descargue PyTorch precompilado con CUDA e instale todo hiper-rápido:
```bash
# Instalar uv
curl -LsSf https://astral.sh/uv/install.sh | sh
source $HOME/.local/bin/env

# Clonar/entrar al proyecto y sincronizar paquetes
cd reel_knowledge
uv sync
```

3. **Configurar las credenciales:**
Crea o edita tu archivo `.env` en la raíz del proyecto asegurándote de incluir tu `TELEGRAM_BOT_TOKEN` y tu `OPENROUTER_API_KEY`.

4. **Arrancar:**
Puedes probarlo de forma manual desde tu terminal:
```bash
uv run python main.py bot
uv run python main.py process
```
*(O utilizar los archivos `.service` incluidos para dejarlo corriendo eternamente en segundo plano con `systemd`).*
