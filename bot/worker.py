"""Agente / Bot Worker: independiente del canal (Telegram, WhatsApp...).

1. Valida la URL y que el remitente esté permitido.
2. Invoca el skill link_to_mp3.
3. Mueve el MP3 resultante a la carpeta de música local.
"""
from __future__ import annotations

import asyncio
import logging
import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

from link_to_mp3 import LinkToMp3Error, link_to_mp3

from .config import Config

log = logging.getLogger(__name__)
URL_RE = re.compile(r"https?://\S+")


class WorkerError(Exception):
    """Error que se puede mostrar tal cual al usuario."""


@dataclass
class JobResult:
    title: str
    path: Path  # ruta final en la carpeta de música


class Worker:
    def __init__(self, config: Config):
        self.cfg = config
        self._lock = asyncio.Semaphore(2)  # máximo 2 conversiones simultáneas

    def is_allowed(self, sender_id: str | int) -> bool:
        # Si no hay lista configurada se deniega todo (más seguro)
        return str(sender_id) in self.cfg.allowed_senders

    def extract_url(self, text: str) -> str:
        m = URL_RE.search(text or "")
        if not m:
            raise WorkerError("Envíame un enlace (por ejemplo de YouTube).")
        url = m.group(0).rstrip(").,>")
        host = (urlparse(url).hostname or "").lower()
        if host not in self.cfg.allowed_domains:
            raise WorkerError(f"Dominio no permitido: {host or 'desconocido'}")
        return url

    async def handle(self, sender_id: str | int, text: str) -> JobResult:
        if not self.is_allowed(sender_id):
            log.warning("Remitente no autorizado: %s", sender_id)
            raise WorkerError("No estás autorizado para usar este bot.")
        url = self.extract_url(text)
        async with self._lock:
            try:
                result = await asyncio.to_thread(
                    link_to_mp3, url, self.cfg.tmp_dir, self.cfg.bitrate, self.cfg.max_duration or None
                )
            except LinkToMp3Error as exc:
                raise WorkerError(str(exc)) from exc
        final = self._move_to_music(result.path)
        log.info("Guardado %s", final)
        return JobResult(title=result.title, path=final)

    def _move_to_music(self, src: Path) -> Path:
        self.cfg.music_dir.mkdir(parents=True, exist_ok=True)
        dest = self.cfg.music_dir / src.name
        i = 1
        while dest.exists():
            dest = self.cfg.music_dir / f"{src.stem} ({i}){src.suffix}"
            i += 1
        shutil.move(str(src), dest)
        return dest
