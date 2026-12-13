#!/usr/bin/env bash
# Actualiza el código (git pull), las dependencias de Python y reinicia el servicio.
set -euo pipefail
APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SERVICE=telegram-mp3-bot

if [[ -d "$APP_DIR/.git" ]]; then
  git -C "$APP_DIR" pull --ff-only
fi
"$APP_DIR/.venv/bin/pip" install --upgrade --quiet -r "$APP_DIR/requirements.txt"
echo "yt-dlp $("$APP_DIR/.venv/bin/yt-dlp" --version)"
if systemctl list-unit-files "$SERVICE.service" >/dev/null 2>&1 && systemctl is-enabled --quiet "$SERVICE" 2>/dev/null; then
  sudo systemctl restart "$SERVICE"
  echo "Servicio reiniciado."
fi
