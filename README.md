# Bot Telegram → MP3

Le envías un enlace (por ejemplo de YouTube) a tu bot de Telegram; el bot comprueba que el mensaje viene de un chat autorizado, descarga el audio con **yt-dlp**, lo convierte a MP3 con **ffmpeg** y lo guarda en la carpeta **Música** de tu PC.

Pensado para instalarse en cualquier PC con **Ubuntu 22.04 o superior** (también Debian 12, Linux Mint 21+ y derivados) con un solo comando, y quedar funcionando como servicio que arranca solo al encender el equipo.

```
[Telegram] ──enlace──► bot/worker.py  (¿chat autorizado? ¿dominio permitido?)
                             │
                             ▼
                 link_to_mp3: yt-dlp + ffmpeg ──► /tmp/audio_out/*.mp3
                             │
                             ▼
                 se mueve a ~/Música  (y opcionalmente se reenvía al chat)
```

## Instalación rápida

### 1. Crea tu bot en Telegram

1. En Telegram, abre **@BotFather** y envía `/newbot`.
2. Elige un nombre y un usuario (tiene que acabar en `bot`).
3. Copia el **token** que te da (algo como `123456789:AAH...`). Lo pedirá el instalador.

### 2. Descarga e instala

```bash
sudo apt install -y git
git clone https://github.com/TU_USUARIO/telegram-mp3-bot.git ~/telegram-mp3-bot
cd ~/telegram-mp3-bot
./install.sh
```

Ejecútalo con tu usuario normal, **sin `sudo` delante**: el script pide la contraseña solo cuando la necesita.

El instalador hace todo esto:

| Paso | Qué instala / hace |
|---|---|
| Paquetes del sistema | `python3`, `python3-venv`, `python3-pip`, `ffmpeg`, `git`, `curl` (con `apt`) |
| Entorno de Python | Crea `.venv/` con `python-telegram-bot`, `yt-dlp` y **deno** (el motor JavaScript que YouTube exige a yt-dlp desde finales de 2025) |
| Configuración | Te pide el token, lo valida con Telegram, te pide que le envíes `/start` a tu bot para detectar tu `chat_id`, y lo guarda todo en `.env` (permisos 600) |
| Diagnóstico | `python main.py check` comprueba ffmpeg, deno, yt-dlp, token y carpeta |
| Servicio | Crea el servicio systemd `telegram-mp3-bot` (arranca al encender el PC y se reinicia si falla) |
| Auto-actualización | Un temporizador semanal actualiza yt-dlp y reinicia el bot |

Si prefieres no crear el servicio: `./install.sh --no-service` y arráncalo a mano (ver más abajo).

### 3. Pruébalo

Envía a tu bot un enlace, por ejemplo `https://youtu.be/XXXXXXXXXXX`. Responderá "⏳ Descargando y convirtiendo…" y luego "✅ Guardado en /home/tu-usuario/Música/Título [id].mp3".

El bot ignora en silencio a cualquier chat que no esté en `ALLOWED_SENDERS`. El comando `/id` siempre responde con tu `chat_id` para que puedas añadirlo.

## Uso diario

```bash
sudo systemctl status telegram-mp3-bot     # ¿está funcionando?
journalctl -u telegram-mp3-bot -f          # ver logs en vivo (Ctrl+C para salir)
sudo systemctl restart telegram-mp3-bot    # reiniciar (p. ej. tras editar .env)
sudo systemctl stop telegram-mp3-bot       # pararlo
./update.sh                                # git pull + actualizar dependencias + reiniciar
./uninstall.sh                             # quitar el servicio (--purge borra también .venv y .env)
.venv/bin/python scripts/configure.py      # volver a ejecutar el asistente de configuración
.venv/bin/python main.py check             # diagnóstico
```

Arrancarlo a mano, sin servicio:

```bash
.venv/bin/python main.py            # Telegram (Ctrl+C para parar)
```

### Usar el conversor solo, desde terminal

```bash
.venv/bin/python -m link_to_mp3 "https://youtu.be/XXXXXXXXXXX"                 # → /tmp/audio_out/...
.venv/bin/python -m link_to_mp3 "https://youtu.be/XXXXXXXXXXX" --out ~/Música --bitrate 320
```

## Configuración (`.env`)

El archivo `.env` contiene el token del bot: **no lo compartas ni lo subas a GitHub** (ya está en `.gitignore`). Tras editarlo, reinicia el servicio.

| Variable | Por defecto | Descripción |
|---|---|---|
| `TELEGRAM_BOT_TOKEN` | — | Token de @BotFather |
| `ALLOWED_SENDERS` | vacío | `chat_id` autorizados, separados por coma. Vacío = nadie |
| `ALLOWED_DOMAINS` | dominios de YouTube | Dominios de enlace aceptados |
| `AUDIO_TMP_DIR` | `/tmp/audio_out` | Carpeta temporal de conversión |
| `MUSIC_DIR` | tu carpeta Música | Destino final. Vacío = la carpeta Música de tu usuario (`Música`, `Music`… según el idioma del sistema) |
| `MP3_BITRATE` | `192` | Calidad en kbps (128, 192, 320) |
| `MAX_DURATION_SECONDS` | `3600` | Rechaza vídeos más largos (0 = sin límite) |
| `SEND_AUDIO_BACK` | `false` | Si `true`, también envía el MP3 al chat (límite de 50 MB de Telegram) |

## Estructura

| Ruta | Qué hace |
|---|---|
| `install.sh` / `update.sh` / `uninstall.sh` | Instalar, actualizar y desinstalar en Ubuntu |
| `scripts/configure.py` | Asistente que crea el `.env` |
| `main.py` | Arranque: `telegram`, `whatsapp` o `check` |
| `bot/worker.py` | Lógica: lista de chats autorizados, validación de dominio, conversión, mover a Música |
| `bot/adapters/telegram_adapter.py` | Canal Telegram (polling: no necesita IP pública ni abrir puertos) |
| `bot/adapters/whatsapp_adapter.py` | Canal WhatsApp opcional (Cloud API de Meta, webhook) |
| `link_to_mp3/` | Conversor independiente (librería + CLI), no sabe nada de Telegram |

## WhatsApp (opcional)

Usa la **WhatsApp Cloud API** de Meta (necesitas una app en developers.facebook.com con un número de prueba).

```bash
.venv/bin/pip install -r requirements-whatsapp.txt
# rellena WHATSAPP_* en .env y pon tu número (sin +) en ALLOWED_SENDERS
.venv/bin/python main.py whatsapp
cloudflared tunnel --url http://localhost:8080   # o ngrok http 8080
```

Registra `https://<tu-túnel>/webhook` como webhook en Meta con el mismo `WHATSAPP_VERIFY_TOKEN` y suscríbete al campo `messages`.

## Problemas comunes

- **El bot no responde**: tu `chat_id` no está en `ALLOWED_SENDERS`. Envía `/id`, añádelo al `.env` y `sudo systemctl restart telegram-mp3-bot`.
- **"Sign in to confirm you're not a bot", errores 403 o "n challenge"**: YouTube ha cambiado algo. Ejecuta `./update.sh` para tener el yt-dlp más reciente (el temporizador semanal ya lo hace solo).
- **"ffmpeg no está instalado"**: `sudo apt install ffmpeg`.
- **`Conflict: terminated by other getUpdates request`**: el bot está arrancado dos veces (por ejemplo, el servicio y otro a mano). Deja solo uno.
- **Ver qué pasa**: `journalctl -u telegram-mp3-bot -n 100`.

Úsalo solo con contenido que tengas derecho a descargar.
