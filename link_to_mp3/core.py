"""Núcleo del skill link_to_mp3: yt-dlp + ffmpeg -> /tmp/audio_out/*.mp3"""
from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path

import yt_dlp

DEFAULT_OUT_DIR = Path("/tmp/audio_out")


class LinkToMp3Error(RuntimeError):
    """Error controlado del skill (URL no soportada, demasiado largo, etc.)."""


@dataclass
class Mp3Result:
    path: Path
    title: str
    duration: int | None
    source_url: str


def link_to_mp3(
    url: str,
    out_dir: str | Path = DEFAULT_OUT_DIR,
    bitrate: str = "192",
    max_duration: int | None = 3600,
    allow_playlists: bool = False,
) -> Mp3Result:
    """Descarga el mejor audio de `url` y lo convierte a MP3.

    Devuelve un Mp3Result con la ruta del archivo generado.
    Lanza LinkToMp3Error si algo falla.
    """
    if shutil.which("ffmpeg") is None:
        raise LinkToMp3Error("ffmpeg no está instalado o no está en el PATH")

    out_dir = Path(out_dir).expanduser()
    out_dir.mkdir(parents=True, exist_ok=True)

    opts = {
        "format": "bestaudio/best",
        "outtmpl": str(out_dir / "%(title).150B [%(id)s].%(ext)s"),
        "restrictfilenames": False,
        "windowsfilenames": True,
        "noplaylist": not allow_playlists,
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "postprocessors": [
            {"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": bitrate},
            {"key": "FFmpegMetadata"},
        ],
    }

    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)
            if info is None:
                raise LinkToMp3Error("No se pudo obtener información de la URL")
            if info.get("_type") == "playlist" and not allow_playlists:
                raise LinkToMp3Error("Las playlists no están permitidas")
            duration = info.get("duration")
            if max_duration and duration and duration > max_duration:
                raise LinkToMp3Error(
                    f"El audio dura {duration // 60} min, el máximo es {max_duration // 60} min"
                )
            info = ydl.process_ie_result(info, download=True)
            # Tras el postprocesado, la ruta final queda en requested_downloads
            downloads = info.get("requested_downloads") or []
            final = downloads[0].get("filepath") if downloads else None
            if not final:
                final = str(Path(ydl.prepare_filename(info)).with_suffix(".mp3"))
    except yt_dlp.utils.DownloadError as exc:
        raise LinkToMp3Error(f"Fallo de descarga: {exc}") from exc

    path = Path(final)
    if not path.exists():
        raise LinkToMp3Error(f"No se encontró el MP3 generado: {path}")
    return Mp3Result(path=path, title=info.get("title") or path.stem, duration=duration, source_url=url)
