"""Baralho de 40 cartas do Truco Paulista com embaralhamento configurável."""

from __future__ import annotations

import random

from truco.engine.rules import BASE_RANKS, SUIT_MANILHA_ORDER
from truco.models.card import Card


class Deck:
    """Gerencia o baralho limpo de 40 cartas do Truco Paulista."""

    def __init__(self, seed: int | None = None) -> None:
        self._rng = random.Random(seed)
        self._cards: list[Card] = []
        self.reset()

    def reset(self) -> None:
        """Reconstrói e embaralha as 40 cartas."""
        self._cards = [
            Card(rank=rank, suit=suit, face_up=False, is_manilha=False)
            for suit in SUIT_MANILHA_ORDER
            for rank in BASE_RANKS
        ]
        self._rng.shuffle(self._cards)

    def draw(self, *, face_up: bool = True, manilha_rank: str | None = None) -> Card:
        """Compra uma carta do topo do baralho."""
        if not self._cards:
            raise RuntimeError("Baralho vazio.")
        raw = self._cards.pop()
        is_manilha = manilha_rank is not None and raw.rank == manilha_rank
        return Card(
            rank=raw.rank,
            suit=raw.suit,
            face_up=face_up,
            is_manilha=is_manilha,
        )

    @property
    def remaining(self) -> int:
        return len(self._cards)
