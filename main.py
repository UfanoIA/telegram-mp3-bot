"""Punto de entrada: python main.py [telegram|whatsapp|check]"""
import logging
import os
import sys
from pathlib import Path

# yt-dlp busca "deno" en el PATH: añadimos la carpeta bin del venv (donde lo instala pip)
os.environ["PATH"] = str(Path(sys.executable).parent) + os.pathsep + os.environ.get("PATH", "")

from bot.config import Config
from bot.worker import Worker

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)


def check(cfg: Config) -> int:
    """Diagnóstico rápido de la instalación. Devuelve 0 si todo está bien."""
    import shutil

    import yt_dlp

    ok = True

    def line(good: bool, msg: str) -> None:
        nonlocal ok
        ok = ok and good
        print(("  [OK]  " if good else "  [!!]  ") + msg)

    print("Comprobando instalación:")
    line(sys.version_info >= (3, 10), f"Python {sys.version.split()[0]} (mínimo 3.10)")
    line(shutil.which("ffmpeg") is not None, f"ffmpeg: {shutil.which('ffmpeg') or 'NO encontrado'}")
    deno = shutil.which("deno")
    line(deno is not None, f"deno (runtime JS para YouTube): {deno or 'NO encontrado'}")
    line(True, f"yt-dlp {yt_dlp.version.__version__}")
    line(bool(cfg.telegram_token), "TELEGRAM_BOT_TOKEN configurado" if cfg.telegram_token else "Falta TELEGRAM_BOT_TOKEN en .env")
    if cfg.allowed_senders:
        line(True, f"ALLOWED_SENDERS: {', '.join(sorted(cfg.allowed_senders))}")
    else:
        print("  [--]  ALLOWED_SENDERS vacío: el bot solo responderá a /id hasta que añadas tu chat_id")
    line(True, f"Carpeta de música: {cfg.music_dir}")
    return 0 if ok else 1


def main() -> None:
    channel = (sys.argv[1] if len(sys.argv) > 1 else "telegram").lower()
    cfg = Config()
    if channel == "check":
        raise SystemExit(check(cfg))
    worker = Worker(cfg)
    if channel == "telegram":
        from bot.adapters.telegram_adapter import TelegramAdapter as Adapter
    elif channel == "whatsapp":
        from bot.adapters.whatsapp_adapter import WhatsAppAdapter as Adapter
    else:
        raise SystemExit(f"Canal desconocido: {channel} (usa telegram, whatsapp o check)")
    Adapter(worker).run()


if __name__ == "__main__":
    main()
