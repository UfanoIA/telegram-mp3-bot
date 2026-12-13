#!/usr/bin/env bash
# Instalador del bot Telegram → MP3 para Ubuntu / Debian.
#
#   ./install.sh                 instala todo y deja el bot como servicio (arranca con el PC)
#   ./install.sh --no-service    instala dependencias y .env, sin servicio systemd
#
# Ejecútalo como tu usuario normal (NO con sudo); pedirá la contraseña cuando haga falta.
set -euo pipefail

SERVICE=telegram-mp3-bot
APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RUN_USER="$(id -un)"
RUN_GROUP="$(id -gn)"
VENV="$APP_DIR/.venv"
WITH_SERVICE=1

for arg in "$@"; do
  case "$arg" in
    --no-service) WITH_SERVICE=0 ;;
    -h|--help) sed -n '2,8p' "$0"; exit 0 ;;
    *) echo "Opción desconocida: $arg" >&2; exit 1 ;;
  esac
done

c_ok()   { printf '\033[1;32m✔ %s\033[0m\n' "$*"; }
c_step() { printf '\n\033[1;34m==> %s\033[0m\n' "$*"; }
c_err()  { printf '\033[1;31m✘ %s\033[0m\n' "$*" >&2; }

if [[ $EUID -eq 0 ]]; then
  c_err "No lo ejecutes como root ni con sudo: el bot debe correr con tu usuario (para guardar en tu carpeta Música)."
  exit 1
fi
if ! command -v apt-get >/dev/null; then
  c_err "Este instalador es para Ubuntu/Debian (necesita apt-get)."
  exit 1
fi

# 1. Paquetes del sistema --------------------------------------------------------
c_step "Instalando paquetes del sistema (python3, venv, ffmpeg, git)"
sudo apt-get update -y
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y \
  python3 python3-venv python3-pip ffmpeg git ca-certificates curl
c_ok "ffmpeg $(ffmpeg -version | head -n1 | awk '{print $3}')"

PY_OK=$(python3 -c 'import sys; print(int(sys.version_info >= (3, 10)))')
if [[ "$PY_OK" != 1 ]]; then
  c_err "Hace falta Python 3.10 o superior (tienes $(python3 -V)). Usa Ubuntu 22.04 o más reciente."
  exit 1
fi
c_ok "$(python3 -V)"

# 2. Entorno virtual de Python ------------------------------------------------------
c_step "Creando entorno virtual en $VENV e instalando dependencias (yt-dlp, deno, python-telegram-bot)"
[[ -x "$VENV/bin/python" ]] || python3 -m venv "$VENV"
"$VENV/bin/pip" install --upgrade --quiet pip
"$VENV/bin/pip" install --upgrade --quiet -r "$APP_DIR/requirements.txt"
c_ok "yt-dlp $("$VENV/bin/yt-dlp" --version)"

# 3. Configuración (.env) ----------------------------------------------------------
c_step "Configuración (.env)"
if [[ $WITH_SERVICE == 1 ]] && systemctl is-active --quiet "$SERVICE" 2>/dev/null; then
  sudo systemctl stop "$SERVICE"   # evita conflicto al leer mensajes del bot
fi
if [[ -f "$APP_DIR/.env" ]] && grep -qE '^TELEGRAM_BOT_TOKEN=.+' "$APP_DIR/.env" \
   && grep -qE '^ALLOWED_SENDERS=.+' "$APP_DIR/.env"; then
  c_ok ".env ya existe, se conserva (para cambiarlo: .venv/bin/python scripts/configure.py)"
else
  "$VENV/bin/python" "$APP_DIR/scripts/configure.py"
fi
chmod 600 "$APP_DIR/.env" 2>/dev/null || true

# 4. Diagnóstico ------------------------------------------------------------------
c_step "Comprobando la instalación"
"$VENV/bin/python" "$APP_DIR/main.py" check || true

# 5. Servicio systemd -------------------------------------------------------------
if [[ $WITH_SERVICE == 1 ]]; then
  c_step "Creando servicio systemd '$SERVICE' (arranca al encender el PC)"
  sudo tee "/etc/systemd/system/$SERVICE.service" >/dev/null <<UNIT
[Unit]
Description=Bot Telegram -> MP3 ($RUN_USER)
Wants=network-online.target
After=network-online.target

[Service]
Type=simple
User=$RUN_USER
Group=$RUN_GROUP
WorkingDirectory=$APP_DIR
Environment=PYTHONUNBUFFERED=1
Environment="PATH=$VENV/bin:/usr/local/bin:/usr/bin:/bin"
ExecStart="$VENV/bin/python" "$APP_DIR/main.py" telegram
Restart=always
RestartSec=10
NoNewPrivileges=true
ProtectSystem=full

[Install]
WantedBy=multi-user.target
UNIT

  # Actualización semanal de yt-dlp (YouTube cambia a menudo y rompe versiones antiguas)
  sudo tee "/etc/systemd/system/$SERVICE-update.service" >/dev/null <<UNIT
[Unit]
Description=Actualiza yt-dlp del bot Telegram -> MP3
Wants=network-online.target
After=network-online.target

[Service]
Type=oneshot
User=$RUN_USER
Group=$RUN_GROUP
ExecStart="$VENV/bin/pip" install --upgrade --quiet "yt-dlp[default,deno]"
ExecStartPost=+/bin/systemctl try-restart $SERVICE.service
UNIT
  sudo tee "/etc/systemd/system/$SERVICE-update.timer" >/dev/null <<UNIT
[Unit]
Description=Actualización semanal de yt-dlp para el bot Telegram -> MP3

[Timer]
OnCalendar=weekly
RandomizedDelaySec=1h
Persistent=true

[Install]
WantedBy=timers.target
UNIT

  sudo systemctl daemon-reload
  sudo systemctl enable --now "$SERVICE-update.timer" >/dev/null
  sudo systemctl enable "$SERVICE" >/dev/null
  sudo systemctl restart "$SERVICE"
  sleep 3
  if systemctl is-active --quiet "$SERVICE"; then
    c_ok "Servicio en marcha"
  else
    c_err "El servicio no arrancó. Mira los logs: journalctl -u $SERVICE -n 50"
  fi
fi

cat <<MSG

──────────────────────────────────────────────────────────────
 Instalación terminada.

 Envía un enlace de YouTube a tu bot y el MP3 aparecerá en:
   $(grep -E '^MUSIC_DIR=' "$APP_DIR/.env" | cut -d= -f2-)

 Comandos útiles:
   sudo systemctl status $SERVICE       # estado
   journalctl -u $SERVICE -f            # logs en vivo
   sudo systemctl restart $SERVICE      # reiniciar tras editar .env
   ./update.sh                          # actualizar bot y yt-dlp
   ./uninstall.sh                       # quitar el servicio
──────────────────────────────────────────────────────────────
MSG
