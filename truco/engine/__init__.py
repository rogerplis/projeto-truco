"""Motor de regras e estado do jogo de Truco Paulista."""

from truco.engine.deck import Deck
from truco.engine.game_engine import GameEngine
from truco.engine.game_state import GamePhase, HandState, MatchState, TrickRecord, TrucoChallenge
from truco.engine.ranking import MatchHistoryEntry, RankingStats, RankingStore
from truco.engine.rules import (
    BASE_RANKS,
    SUIT_MANILHA_ORDER,
    TRUCO_STEPS,
    card_strength,
    evaluate_trick,
    get_manilha_rank,
    next_truco_value,
    resolve_hand_winner,
    truco_label_for_value,
)
from truco.engine.signals import (
    PartnerDirective,
    SignalEvent,
    TrucoSignal,
    infer_honest_signal,
    infer_honest_signals,
)

__all__ = [
    "BASE_RANKS",
    "SUIT_MANILHA_ORDER",
    "TRUCO_STEPS",
    "Deck",
    "GameEngine",
    "GamePhase",
    "HandState",
    "MatchHistoryEntry",
    "MatchState",
    "PartnerDirective",
    "RankingStats",
    "RankingStore",
    "SignalEvent",
    "TrickRecord",
    "TrucoChallenge",
    "TrucoSignal",
    "card_strength",
    "evaluate_trick",
    "get_manilha_rank",
    "infer_honest_signal",
    "infer_honest_signals",
    "next_truco_value",
    "resolve_hand_winner",
    "truco_label_for_value",
]
