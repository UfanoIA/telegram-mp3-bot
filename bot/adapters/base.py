"""Interfaz común para adaptadores de mensajería."""
from abc import ABC, abstractmethod


class ChatAdapter(ABC):
    @abstractmethod
    def run(self) -> None:
        """Arranca el adaptador (bloqueante)."""
