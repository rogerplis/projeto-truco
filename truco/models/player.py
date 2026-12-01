"""Modelos de jogadores, duplas, assentos relativos e estado visual da mesa."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from truco.models.card import Card


class SeatPosition(Enum):
    """Posições na mesa relativas ao jogador humano (sempre ao Sul na perspectiva padrão)."""

    SOUTH = "south"
    WEST = "west"
    NORTH = "north"
    EAST = "east"

    @classmethod
    def clockwise_order(cls) -> tuple[SeatPosition, ...]:
        """Ordem horária dos assentos a partir do Sul."""
        return (cls.SOUTH, cls.WEST, cls.NORTH, cls.EAST)

    @classmethod
    def counter_clockwise_order(cls) -> tuple[SeatPosition, ...]:
        """Ordem anti-horária dos assentos a partir do Sul (Sul -> Leste -> Norte -> Oeste)."""
        return (cls.SOUTH, cls.EAST, cls.NORTH, cls.WEST)

    def rotated(self, steps_clockwise: int) -> SeatPosition:
        """Permite rotacionar a orientação da mesa no sentido horário."""
        order = self.clockwise_order()
        idx = order.index(self)
        return order[(idx + steps_clockwise) % len(order)]

    def next_counter_clockwise(self, steps: int = 1) -> SeatPosition:
        """Avança assentos no sentido anti-horário (sequência oficial do Truco: Sul -> Leste -> Norte -> Oeste)."""
        order = self.counter_clockwise_order()
        idx = order.index(self)
        return order[(idx + steps) % len(order)]


@dataclass(frozen=True)
class Team:
    """Identificação e pontuação demonstrativa de uma dupla."""

    team_id: str
    name: str
    score: int = 0
    is_human_team: bool = False


@dataclass
class Player:
    """Dados visuais de um participante na mesa."""

    player_id: str
    name: str
    team: Team
    seat: SeatPosition
    is_human: bool = False
    is_active: bool = False
    hand: list[Card] = field(default_factory=list)

    @property
    def card_count(self) -> int:
        return len(self.hand)


@dataclass
class TableState:
    """Snapshot visual da mesa para renderização desacoplada de dados fictícios."""

    teams: tuple[Team, Team]
    players: dict[SeatPosition, Player]
    vira: Card
    manilha_rank: str
    current_round: int
    total_rounds: int
    max_score: int
    hand_value_label: str
    played_cards: dict[SeatPosition, Card]
    round_markers: tuple[str, str, str]  # 'us', 'them', 'tie', 'pending'
    initial_log: list[str]
    orientation_offset: int = 0

    def player_at_visual_seat(self, visual_seat: SeatPosition) -> Player:
        """Resolve qual jogador ocupa um assento visual considerando a rotação da mesa."""
        logical_seat = visual_seat.rotated(-self.orientation_offset)
        return self.players[logical_seat]

    def played_card_at_visual_seat(self, visual_seat: SeatPosition) -> Card | None:
        """Resolve a carta jogada no centro para um assento visual."""
        logical_seat = visual_seat.rotated(-self.orientation_offset)
        return self.played_cards.get(logical_seat)
