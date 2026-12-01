"""Estruturas de estado da partida, da mão e eventos de depuração."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

from truco.engine.signals import PartnerDirective, SignalEvent
from truco.models.card import Card
from truco.models.player import Player, SeatPosition, TableState, Team


class GamePhase(Enum):
    """Fases do ciclo de vida de uma partida de Truco Paulista."""

    SIGNALING = "signaling"
    WAITING_MAO_DE_ONZE = "waiting_mao_de_onze"
    WAITING_PARTNER_ADVICE = "waiting_partner_advice"
    WAITING_PLAY = "waiting_play"
    WAITING_TRUCO_RESPONSE = "waiting_truco_response"
    TRICK_OVER = "trick_over"
    HAND_OVER = "hand_over"
    MATCH_OVER = "match_over"


@dataclass(frozen=True)
class DebugEvent:
    """Evento estruturado enviado ao console de depuração."""

    timestamp: str
    category: str  # ENGINE, RULE, AI, STATE, UI
    message: str

    @classmethod
    def create(cls, category: str, message: str) -> DebugEvent:
        now = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        return cls(timestamp=now, category=category.upper(), message=message)


@dataclass(frozen=True)
class ValidActions:
    """Ações permitidas para um jogador em determinado instante."""

    can_play: bool = False
    can_play_covered: bool = False
    can_truco: bool = False
    truco_label: str = "Pedir Truco (3)"
    next_truco_value: int | None = None
    can_accept: bool = False
    can_fold: bool = False


@dataclass
class TrucoChallenge:
    """Representa um pedido de Truco/Seis/Nove/Doze aguardando resposta."""

    caller_seat: SeatPosition
    calling_team: str  # 'us' ou 'them'
    responder_seat: SeatPosition
    previous_value: int
    proposed_value: int
    return_turn_seat: SeatPosition


@dataclass
class TrickRecord:
    """Registro de uma vaza concluída."""

    trick_number: int
    cards: dict[SeatPosition, Card]
    winner_team: str  # 'us', 'them', 'tie'
    winner_seat: SeatPosition | None


@dataclass
class HandState:
    """Estado mutável da mão (rodada de até 3 vazas) atual."""

    hand_number: int
    vira: Card
    manilha_rank: str
    starter_seat: SeatPosition
    trick_leader_seat: SeatPosition
    current_turn: SeatPosition
    hand_value: int = 1
    last_truco_team: str | None = None
    is_mao_de_onze: bool = False
    mao_de_onze_team: str | None = None  # 'us' ou 'them'
    mao_de_onze_decider: SeatPosition | None = None
    is_mao_de_ferro: bool = False
    trick_number: int = 1
    current_trick_cards: dict[SeatPosition, Card] = field(default_factory=dict)
    completed_tricks: list[TrickRecord] = field(default_factory=list)
    challenge: TrucoChallenge | None = None
    hand_winner_team: str | None = None  # 'us', 'them', 'tie'
    signals: dict[SeatPosition, list[SignalEvent]] = field(default_factory=dict)
    partner_directives: dict[SeatPosition, set[PartnerDirective]] = field(default_factory=dict)
    last_partner_reply: str | None = None
    partner_question: str | None = None
    partner_consulted_turn_key: tuple[int, int] | None = None


@dataclass
class MatchState:
    """Estado completo da partida (até 12 pontos)."""

    team_us: Team
    team_them: Team
    players: dict[SeatPosition, Player]
    max_score: int = 12
    dealer_seat: SeatPosition = SeatPosition.EAST
    phase: GamePhase = GamePhase.WAITING_PLAY
    hand: HandState | None = None
    match_winner_team: str | None = None

    def get_team(self, team_id: str) -> Team:
        return self.team_us if team_id == "us" else self.team_them

    def to_table_state(self, *, reveal_all_cards: bool = False) -> TableState:
        """Converte o estado interno da engine no snapshot visual esperado pela UI."""
        assert self.hand is not None, "Não há mão ativa para renderizar."

        if self.phase == GamePhase.SIGNALING:
            active_seat = None
        elif self.phase == GamePhase.WAITING_MAO_DE_ONZE:
            active_seat = self.hand.mao_de_onze_decider
        elif self.phase == GamePhase.WAITING_PARTNER_ADVICE:
            active_seat = SeatPosition.SOUTH
        elif self.phase == GamePhase.WAITING_TRUCO_RESPONSE and self.hand.challenge is not None:
            active_seat = self.hand.challenge.responder_seat
        else:
            active_seat = self.hand.current_turn
        if self.phase in (GamePhase.TRICK_OVER, GamePhase.HAND_OVER, GamePhase.MATCH_OVER):
            active_seat = None

        # Na decisão da Mão de 11 da dupla humana, revela as cartas da parceira (Norte)
        show_partner_for_mao_de_onze = (
            self.phase == GamePhase.WAITING_MAO_DE_ONZE
            and self.hand.mao_de_onze_team == "us"
        )

        visual_players: dict[SeatPosition, Player] = {}
        for seat, player in self.players.items():
            show_cards = (
                reveal_all_cards
                or (player.is_human and not self.hand.is_mao_de_ferro)
                or (show_partner_for_mao_de_onze and seat == SeatPosition.NORTH)
            )
            visual_hand = [
                Card(
                    rank=c.rank,
                    suit=c.suit,
                    face_up=show_cards,
                    is_manilha=c.is_manilha,
                )
                for c in player.hand
            ]
            visual_players[seat] = Player(
                player_id=player.player_id,
                name=player.name,
                team=self.team_us if player.team.is_human_team else self.team_them,
                seat=seat,
                is_human=player.is_human,
                is_active=(seat == active_seat),
                hand=visual_hand,
            )

        markers: list[str] = [t.winner_team for t in self.hand.completed_tricks[:3]]
        while len(markers) < 3:
            markers.append("pending")

        value_label = f"Vale {self.hand.hand_value} {'ponto' if self.hand.hand_value == 1 else 'pontos'}"
        if self.hand.is_mao_de_ferro:
            value_label = "Mão de Ferro (às cegas)"
        elif self.phase == GamePhase.SIGNALING:
            value_label = "Troca de sinais..."
        elif self.phase == GamePhase.WAITING_PARTNER_ADVICE:
            value_label = "Parceira aguardando sua orientação..."
        elif self.phase == GamePhase.WAITING_MAO_DE_ONZE:
            team_lbl = self.get_team(self.hand.mao_de_onze_team or "us").name
            value_label = f"Mão de 11 ({team_lbl}): Ir (3) ou Correr (1)"
        elif self.hand.is_mao_de_onze:
            value_label = f"Mão de 11 ({self.hand.hand_value} pts)"
        elif self.hand.challenge is not None:
            value_label = f"Em disputa: {self.hand.challenge.proposed_value} pts"

        return TableState(
            teams=(self.team_us, self.team_them),
            players=visual_players,
            vira=self.hand.vira,
            manilha_rank=self.hand.manilha_rank,
            current_round=min(self.hand.trick_number, 3),
            total_rounds=3,
            max_score=self.max_score,
            hand_value_label=value_label,
            played_cards=dict(self.hand.current_trick_cards),
            round_markers=(markers[0], markers[1], markers[2]),
            initial_log=[],
        )
