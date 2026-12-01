"""Modelo de dados para cartas de baralho."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Suit(Enum):
    """Naipes do baralho na ordem tradicional do Truco Paulista (Paus > Copas > Espadas > Ouros)."""

    CLUBS = ("Paus", "♣", False)
    HEARTS = ("Copas", "♥", True)
    SPADES = ("Espadas", "♠", False)
    DIAMONDS = ("Ouros", "♦", True)

    def __init__(self, label: str, symbol: str, is_red: bool) -> None:
        self.label = label
        self.symbol = symbol
        self.is_red = is_red


@dataclass(frozen=True)
class Card:
    """Representa uma carta de baralho no estado visual."""

    rank: str
    suit: Suit
    face_up: bool = True
    is_manilha: bool = False
    covered: bool = False

    @property
    def short_name(self) -> str:
        """Retorna abreviação legível, ex: '4♣' (ou '🂠' se jogada coberta)."""
        if self.covered:
            return "Coberta"
        return f"{self.rank}{self.suit.symbol}"

    @property
    def full_name(self) -> str:
        """Retorna nome completo em português, ex: '4 de Paus'."""
        if self.covered:
            return "Carta coberta"
        return f"{self.rank} de {self.suit.label}"
