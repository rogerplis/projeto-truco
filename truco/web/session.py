"""Sessão de jogo web conectando GameEngine e HeuristicTrucoAI a payloads JSON."""

from __future__ import annotations

import threading
from typing import Any

from truco.ai import ActionType, AIPlayer, HeuristicTrucoAI
from truco.engine import GameEngine, GamePhase, PartnerDirective, RankingStore, TrucoSignal, card_strength
from truco.engine.game_state import DebugEvent
from truco.models.card import Card
from truco.models.player import SeatPosition


class WebGameSession:
    """Mantém o estado da partida no backend Python e expõe operações seguras para a API Web."""

    def __init__(
        self,
        *,
        seed: int | None = None,
        ranking_store: RankingStore | None = None,
    ) -> None:
        self._lock = threading.RLock()
        self._logs: list[str] = []
        self._debug_events: list[dict[str, str]] = []
        self._reveal_all_cards = False

        self._ai_players: dict[SeatPosition, AIPlayer] = {
            SeatPosition.WEST: HeuristicTrucoAI(seed=None if seed is None else seed + 1),
            SeatPosition.NORTH: HeuristicTrucoAI(seed=None if seed is None else seed + 2),
            SeatPosition.EAST: HeuristicTrucoAI(seed=None if seed is None else seed + 3),
        }

        store = ranking_store if ranking_store is not None else RankingStore.default_project_store()
        self.engine = GameEngine(
            seed=seed,
            ranking_store=store,
            on_log=self._on_log,
            on_debug=self._on_debug,
        )

    def _on_log(self, message: str) -> None:
        self._logs.append(message)
        if len(self._logs) > 200:
            self._logs = self._logs[-150:]

    def _on_debug(self, event: DebugEvent) -> None:
        self._debug_events.append(
            {
                "timestamp": event.timestamp,
                "category": event.category,
                "message": event.message,
            }
        )
        if len(self._debug_events) > 500:
            self._debug_events = self._debug_events[-400:]

    def get_snapshot(self) -> dict[str, Any]:
        """Serializa o estado completo da mesa, placar, ações válidas, histórico e debug."""
        with self._lock:
            table_state = self.engine.state.to_table_state(reveal_all_cards=self._reveal_all_cards)
            hand = self.engine.state.hand
            assert hand is not None

            actions = self.engine.get_valid_actions(SeatPosition.SOUTH)
            active_seat = self.engine.active_seat
            active_is_bot = active_seat in self._ai_players if active_seat is not None else False

            players_payload: dict[str, Any] = {}
            for seat, player in table_state.players.items():
                players_payload[seat.value] = {
                    "id": player.player_id,
                    "name": player.name,
                    "team_id": player.team.team_id,
                    "team_name": player.team.name,
                    "is_human_team": player.team.is_human_team,
                    "is_human": player.is_human,
                    "is_active": player.is_active,
                    "card_count": player.card_count,
                    "hand": [self._serialize_card(c, hand.manilha_rank) for c in player.hand],
                }

            played_payload: dict[str, Any] = {
                seat.value: self._serialize_card(card, hand.manilha_rank)
                for seat, card in table_state.played_cards.items()
            }

            challenge_payload = None
            if hand.challenge is not None:
                ch = hand.challenge
                challenge_payload = {
                    "caller_seat": ch.caller_seat.value,
                    "caller_name": self.engine.state.players[ch.caller_seat].name,
                    "calling_team": ch.calling_team,
                    "responder_seat": ch.responder_seat.value,
                    "responder_name": self.engine.state.players[ch.responder_seat].name,
                    "previous_value": ch.previous_value,
                    "proposed_value": ch.proposed_value,
                }

            return {
                "phase": self.engine.state.phase.value,
                "active_seat": active_seat.value if active_seat is not None else None,
                "active_name": self.engine.state.players[active_seat].name if active_seat is not None else None,
                "active_is_bot": active_is_bot,
                "match_winner_team": self.engine.state.match_winner_team,
                "reveal_all_cards": self._reveal_all_cards,
                "max_score": self.engine.state.max_score,
                "hand_number": hand.hand_number,
                "current_round": table_state.current_round,
                "total_rounds": table_state.total_rounds,
                "hand_value": hand.hand_value,
                "hand_value_label": table_state.hand_value_label,
                "is_mao_de_onze": hand.is_mao_de_onze,
                "is_mao_de_ferro": hand.is_mao_de_ferro,
                "manilha_rank": table_state.manilha_rank,
                "vira": self._serialize_card(table_state.vira, hand.manilha_rank),
                "round_markers": list(table_state.round_markers),
                "teams": {
                    "us": {
                        "name": self.engine.state.team_us.name,
                        "score": self.engine.state.team_us.score,
                    },
                    "them": {
                        "name": self.engine.state.team_them.name,
                        "score": self.engine.state.team_them.score,
                    },
                },
                "players": players_payload,
                "played_cards": played_payload,
                "challenge": challenge_payload,
                "valid_actions": {
                    "can_play": actions.can_play,
                    "can_play_covered": actions.can_play_covered,
                    "can_truco": actions.can_truco,
                    "truco_label": actions.truco_label,
                    "next_truco_value": actions.next_truco_value,
                    "can_accept": actions.can_accept,
                    "can_fold": actions.can_fold,
                },
                "available_directives": [d.to_dict() for d in PartnerDirective],
                "active_directives": sorted(
                    d.code for d in self.engine.get_directives_for(SeatPosition.NORTH)
                ),
                "last_partner_reply": hand.last_partner_reply,
                "partner_question": hand.partner_question,
                "partner_can_truco": self.engine._can_seat_call_truco(SeatPosition.NORTH)[0],
                "available_signals": [sig.to_dict() for sig in TrucoSignal],
                "partner_signals": [
                    ev.to_dict() for ev in hand.signals.get(SeatPosition.NORTH, [])
                ],
                "partner_signal": (
                    hand.signals[SeatPosition.NORTH][0].to_dict()
                    if hand.signals.get(SeatPosition.NORTH)
                    else None
                ),
                "my_signals": [
                    ev.to_dict() for ev in hand.signals.get(SeatPosition.SOUTH, [])
                ],
                "my_signal": (
                    hand.signals[SeatPosition.SOUTH][0].to_dict()
                    if hand.signals.get(SeatPosition.SOUTH)
                    else None
                ),
                "ranking": self.engine.ranking_store.to_dict(),
                "logs": list(self._logs),
                "debug_events": list(self._debug_events),
            }

    @staticmethod
    def _serialize_card(card: Card, manilha_rank: str) -> dict[str, Any]:
        if not card.face_up:
            return {
                "face_up": False,
                "rank": "?",
                "suit_key": "",
                "suit_symbol": "",
                "suit_label": "",
                "is_red": False,
                "is_manilha": False,
                "short_name": "?",
                "full_name": "Carta oculta",
            }
        return {
            "face_up": True,
            "rank": card.rank,
            "suit_key": card.suit.name.lower(),
            "suit_symbol": card.suit.symbol,
            "suit_label": card.suit.label,
            "is_red": card.suit.is_red,
            "is_manilha": card.is_manilha,
            "strength": card_strength(card, manilha_rank),
            "short_name": card.short_name,
            "full_name": card.full_name,
        }

    # --- Ações do Jogador Humano ---

    def play_human_card(self, card_index: int, *, covered: bool = False) -> dict[str, Any]:
        with self._lock:
            self.engine.play_card(SeatPosition.SOUTH, card_index, covered=covered)
            return self.get_snapshot()

    def call_human_truco(self) -> dict[str, Any]:
        with self._lock:
            self.engine.call_truco(SeatPosition.SOUTH)
            return self.get_snapshot()

    def accept_human_truco(self) -> dict[str, Any]:
        with self._lock:
            self.engine.accept_truco(SeatPosition.SOUTH)
            return self.get_snapshot()

    def fold_human_truco(self) -> dict[str, Any]:
        with self._lock:
            self.engine.fold_truco(SeatPosition.SOUTH)
            return self.get_snapshot()

    def send_human_signal(self, signal_code: str) -> dict[str, Any]:
        with self._lock:
            signal = TrucoSignal.from_code(signal_code)
            self.engine.send_signal(SeatPosition.SOUTH, signal)
            return self.get_snapshot()

    def send_human_directive(self, directive_code: str) -> dict[str, Any]:
        with self._lock:
            directive = PartnerDirective.from_code(directive_code)
            self.engine.send_partner_directive(SeatPosition.SOUTH, directive)
            return self.get_snapshot()

    def respond_partner_advice(self, choice: str) -> dict[str, Any]:
        with self._lock:
            self.engine.respond_partner_advice(choice)
            return self.get_snapshot()

    # --- Avanço de Turnos de IA e Transições de Vaza/Mão ---

    def step_ai_or_transition(self) -> dict[str, Any]:
        """Executa exatamente um passo automático (fim de sinais, jogada de bot, fim de vaza ou nova mão)."""
        with self._lock:
            phase = self.engine.state.phase
            if phase == GamePhase.SIGNALING:
                self.engine.finish_signaling()
                return self.get_snapshot()

            if phase == GamePhase.TRICK_OVER:
                self.engine.advance_after_trick()
                return self.get_snapshot()

            if phase == GamePhase.HAND_OVER:
                self.engine.start_new_hand()
                return self.get_snapshot()

            active = self.engine.active_seat
            if active is not None and active in self._ai_players:
                ai = self._ai_players[active]
                decision = ai.choose_action(self.engine, active)
                player_name = self.engine.state.players[active].name
                self._on_debug(
                    DebugEvent.create(
                        "AI",
                        f"{player_name} ({active.value}) -> {decision.action.value} | {decision.reasoning}",
                    )
                )

                if decision.action == ActionType.PLAY_CARD:
                    assert decision.card_index is not None
                    self.engine.play_card(active, decision.card_index, covered=decision.covered)
                elif decision.action == ActionType.CALL_TRUCO:
                    self.engine.call_truco(active)
                elif decision.action == ActionType.ACCEPT_TRUCO:
                    self.engine.accept_truco(active)
                elif decision.action == ActionType.FOLD_TRUCO:
                    self.engine.fold_truco(active)

            return self.get_snapshot()

    def reset_match(self) -> dict[str, Any]:
        with self._lock:
            self._logs.clear()
            self.engine.reset_match()
            return self.get_snapshot()

    def reset_ranking(self) -> dict[str, Any]:
        with self._lock:
            self.engine.ranking_store.reset()
            self._on_debug(DebugEvent.create("STATE", "Ranking de partidas zerado."))
            return self.get_snapshot()

    # --- Operações do Console de Depuração ---

    def inspect_state(self) -> dict[str, Any]:
        with self._lock:
            summary = self.engine.inspect_state_summary()
            for line in summary.splitlines():
                self._on_debug(DebugEvent.create("STATE", line))
            return self.get_snapshot()

    def toggle_reveal_cards(self) -> dict[str, Any]:
        with self._lock:
            self._reveal_all_cards = not self._reveal_all_cards
            self._on_debug(
                DebugEvent.create(
                    "UI",
                    f"Modo depuração: cartas dos bots {'REVELADAS' if self._reveal_all_cards else 'OCULTAS'}.",
                )
            )
            return self.get_snapshot()

    def clear_debug(self) -> dict[str, Any]:
        with self._lock:
            self._debug_events.clear()
            return self.get_snapshot()

    def log_ui_debug(self, category: str, message: str) -> dict[str, Any]:
        with self._lock:
            self._on_debug(DebugEvent.create(category, message))
            return self.get_snapshot()
