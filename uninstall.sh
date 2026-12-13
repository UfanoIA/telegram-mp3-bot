#!/usr/bin/env bash
# Quita los servicios systemd del bot. Con --purge borra también el entorno virtual y el .env.
# No toca tus MP3 ni los paquetes del sistema (ffmpeg, python3...).
set -euo pipefail
APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SERVICE=telegram-mp3-bot

sudo systemctl disable --now "$SERVICE.service" "$SERVICE-update.timer" 2>/dev/null || true
sudo rm -f "/etc/systemd/system/$SERVICE.service" \
           "/etc/systemd/system/$SERVICE-update.service" \
           "/etc/systemd/system/$SERVICE-update.timer"
sudo systemctl daemon-reload
echo "Servicios eliminados."

if [[ "${1:-}" == "--purge" ]]; then
  rm -rf "$APP_DIR/.venv" "$APP_DIR/.env"
  echo "Entorno virtual y .env borrados. Ya puedes borrar la carpeta $APP_DIR."
fi
