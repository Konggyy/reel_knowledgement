#!/bin/bash
# Instala un cron job semanal para ejecutar el pipeline completo.
# Uso: bash scripts/cron_setup.sh

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"

# Cron: cada domingo a las 10:00
CRON_SCHEDULE="0 10 * * 0"
CRON_CMD="cd $PROJECT_DIR && /home/ivan/.local/bin/uv run python main.py run >> $PROJECT_DIR/data/cron.log 2>&1"

# Verificar si ya existe
if crontab -l 2>/dev/null | grep -q "reel_knowledge"; then
    echo "[CRON] ⚠️ Ya existe un cron para reel_knowledge. Actualizando..."
    crontab -l 2>/dev/null | grep -v "reel_knowledge" | crontab -
fi

# Añadir nuevo cron
(crontab -l 2>/dev/null; echo "$CRON_SCHEDULE $CRON_CMD  # reel_knowledge") | crontab -

echo "[CRON] ✅ Cron instalado: $CRON_SCHEDULE"
echo "[CRON]    Comando: $CRON_CMD"
echo "[CRON]    Log: $PROJECT_DIR/data/cron.log"
echo ""
echo "Para verificar: crontab -l"
echo "Para eliminar:  crontab -l | grep -v reel_knowledge | crontab -"
