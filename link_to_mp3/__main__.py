"""CLI: python -m link_to_mp3 <URL> [--out DIR] [--bitrate 192]"""
import argparse
import sys

from .core import DEFAULT_OUT_DIR, LinkToMp3Error, link_to_mp3


def main() -> int:
    p = argparse.ArgumentParser(prog="link_to_mp3", description="Convierte un enlace (YouTube, etc.) a MP3")
    p.add_argument("url")
    p.add_argument("--out", default=str(DEFAULT_OUT_DIR), help="Carpeta de salida (por defecto /tmp/audio_out)")
    p.add_argument("--bitrate", default="192", help="Calidad MP3 en kbps (128, 192, 320)")
    p.add_argument("--max-duration", type=int, default=3600, help="Duración máxima en segundos (0 = sin límite)")
    a = p.parse_args()
    try:
        r = link_to_mp3(a.url, a.out, a.bitrate, a.max_duration or None)
    except LinkToMp3Error as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1
    print(r.path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
