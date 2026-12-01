"""Contrato base para agentes de IA do Truco Paulista."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING

from truco.models.player import SeatPosition

if TYPE_CHECKING:
    from truco.engine.game_engine import GameEngine


class ActionType(Enum):
    """Tipos de ação que uma IA pode decidir executar."""

    PLAY_CARD = "play_card"
    CALL_TRUCO = "call_truco"
    ACCEPT_TRUCO = "accept_truco"
    FOLD_TRUCO = "fold_truco"


@dataclass(frozen=True)
class AIDecision:
    """Decisão tomada pela IA acompanhada de justificativa para depuração."""

    action: ActionType
    card_index: int | None = None
    covered: bool = False
    reasoning: str = ""


class AIPlayer(ABC):
    """Interface abstrata para estratégias de IA."""

    @abstractmethod
    def choose_action(self, engine: GameEngine, seat: SeatPosition) -> AIDecision:
        """Escolhe uma ação válida para o assento `seat` no estado atual da engine."""
