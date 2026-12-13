"""Skill reutilizable: descarga el audio de una URL y lo convierte a MP3."""
from .core import LinkToMp3Error, Mp3Result, link_to_mp3

__all__ = ["link_to_mp3", "Mp3Result", "LinkToMp3Error"]
