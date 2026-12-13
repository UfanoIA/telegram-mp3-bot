"""Configuración por variables de entorno (o archivo .env en la carpeta del proyecto)."""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent

try:
    from dotenv import load_dotenv

    # Se carga el .env del proyecto, no el del directorio actual: así funciona igual desde systemd.
    load_dotenv(PROJECT_DIR / ".env", encoding="utf-8")
except ImportError:  # python-dotenv es opcional
    pass


def _set(name: str, default: str = "") -> set[str]:
    return {x.strip() for x in os.getenv(name, default).split(",") if x.strip()}


def default_music_dir() -> Path:
    """Carpeta Música del usuario según XDG (Música, Music, Musique...), o ~/Music."""
    home = Path.home()
    cfg = Path(os.getenv("XDG_CONFIG_HOME", home / ".config")) / "user-dirs.dirs"
    try:
        m = re.search(r'^XDG_MUSIC_DIR="(.+)"', cfg.read_text(encoding="utf-8"), re.M)
        if m:
            p = Path(m.group(1).replace("$HOME", str(home)))
            if p != home:
                return p
    except OSError:
        pass
    for name in ("Música", "Music"):
        if (home / name).is_dir():
            return home / name
    return home / "Music"


def _music_dir() -> Path:
    raw = os.getenv("MUSIC_DIR", "").strip()
    return Path(raw).expanduser() if raw else default_music_dir()


@dataclass
class Config:
    telegram_token: str = field(default_factory=lambda: os.getenv("TELEGRAM_BOT_TOKEN", "").strip())
    # IDs de chat/remitente permitidos (Telegram chat_id o número de WhatsApp)
    allowed_senders: set[str] = field(default_factory=lambda: _set("ALLOWED_SENDERS"))
    allowed_domains: set[str] = field(
        default_factory=lambda: _set(
            "ALLOWED_DOMAINS", "youtube.com,www.youtube.com,m.youtube.com,music.youtube.com,youtu.be"
        )
    )
    tmp_dir: Path = field(default_factory=lambda: Path(os.getenv("AUDIO_TMP_DIR", "/tmp/audio_out")))
    music_dir: Path = field(default_factory=_music_dir)
    bitrate: str = field(default_factory=lambda: os.getenv("MP3_BITRATE", "192"))
    max_duration: int = field(default_factory=lambda: int(os.getenv("MAX_DURATION_SECONDS", "3600") or 0))
    # Si es true, además de guardar en la carpeta de música, se devuelve el MP3 al chat
    send_audio_back: bool = field(default_factory=lambda: os.getenv("SEND_AUDIO_BACK", "false").lower() == "true")
