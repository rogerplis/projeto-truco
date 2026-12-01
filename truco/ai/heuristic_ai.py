"""IA heurística para Truco Paulista com avaliação de mão, tática de vaza e blefe controlado."""

from __future__ import annotations

import random
from typing import TYPE_CHECKING

from truco.ai.base import ActionType, AIDecision, AIPlayer
from truco.engine.game_state import GamePhase
from truco.engine.rules import card_strength, seat_team_id
from truco.engine.signals import PartnerDirective
from truco.models.player import SeatPosition

if TYPE_CHECKING:
    from truco.engine.game_engine import GameEngine


class HeuristicTrucoAI(AIPlayer):
    """Agente heurístico com noções táticas de Truco Paulista."""

    def __init__(self, *, seed: int | None = None, bluff_rate: float = 0.06) -> None:
        self._rng = random.Random(seed)
        self._bluff_rate = max(0.0, min(0.35, bluff_rate))

    def choose_action(self, engine: GameEngine, seat: SeatPosition) -> AIDecision:
        hand = engine.state.hand
        assert hand is not None, "IA chamada sem mão ativa."

        actions = engine.get_valid_actions(seat)
        if engine.state.phase == GamePhase.WAITING_MAO_DE_ONZE:
            return self._decide_mao_de_onze(engine, seat)

        if engine.state.phase == GamePhase.WAITING_TRUCO_RESPONSE:
            return self._decide_truco_response(engine, seat, actions.can_truco)

        if engine.state.phase == GamePhase.WAITING_PLAY:
            # Avalia se vale pedir Truco antes de jogar a carta
            if actions.can_truco:
                truco_decision = self._maybe_call_truco(engine, seat)
                if truco_decision is not None:
                    return truco_decision
            return self._choose_card_to_play(engine, seat)

        raise RuntimeError(f"IA chamada em fase inesperada: {engine.state.phase}")

    def _evaluate_confidence(self, engine: GameEngine, seat: SeatPosition) -> tuple[float, str]:
        """Retorna confiança estimada [0.0, 1.0] de vencer a mão atual + resumo para debug."""
        hand = engine.state.hand
        assert hand is not None
        my_team = seat_team_id(seat)
        player = engine.state.players[seat]
        manilha = hand.manilha_rank

        strengths = [card_strength(c, manilha) for c in player.hand]
        if strengths:
            # Normaliza cada carta (0..13 -> 0..1), dando peso extra à carta mais forte
            norm_vals = [s / 13.0 for s in strengths]
            avg_strength = sum(norm_vals) / len(norm_vals)
            max_strength = max(norm_vals)
            manilhas_count = sum(1 for s in strengths if s >= 10)
            hand_score = avg_strength * 0.48 + max_strength * 0.42 + min(0.25, manilhas_count * 0.14)
        else:
            hand_score = 0.45

        # Ajuste pelas vazas já concluídas
        trick_bonus = 0.0
        wins_us = sum(1 for t in hand.completed_tricks if t.winner_team == my_team)
        wins_opp = sum(1 for t in hand.completed_tricks if t.winner_team not in (my_team, "tie"))
        if wins_us > wins_opp:
            trick_bonus += 0.22
        elif wins_opp > wins_us:
            trick_bonus -= 0.20

        # Ajuste pela mesa atual (parceiro já vencendo com carta forte)
        table_bonus = 0.0
        if hand.current_trick_cards:
            winning_team, best_str = self._current_table_leader(hand.current_trick_cards, manilha)
            if winning_team == my_team and best_str >= 8:
                table_bonus += 0.14
            elif winning_team not in (my_team, "tie") and best_str >= 11:
                table_bonus -= 0.12

        # Ajuste pelos sinais recebidos do parceiro (Mão Cheia, Manilhas, 3, 2, Lixo)
        signal_bonus = 0.0
        partner_sigs = engine.get_partner_signals(seat)
        sig_codes: list[str] = []
        for ev in partner_sigs:
            sig_str = ev.signal.implied_strength
            sig_codes.append(ev.signal.code)
            if sig_str >= 14:  # Mão Cheia (2+ manilhas)
                signal_bonus += 0.26
            elif sig_str >= 12:  # Zap / Copas
                signal_bonus += 0.18
            elif sig_str >= 10:  # Espadas / Ouros
                signal_bonus += 0.12
            elif sig_str == 9:  # Três
                signal_bonus += 0.07
            elif sig_str == 8:  # Dois
                signal_bonus += 0.03
            elif sig_str == 0:  # Lixo
                signal_bonus -= 0.07
        signal_bonus = max(-0.10, min(0.32, signal_bonus))
        sig_label = "+".join(sig_codes) if sig_codes else "nenhum"

        confidence = max(0.0, min(1.0, hand_score + trick_bonus + table_bonus + signal_bonus))
        detail = (
            f"conf={confidence:.2f} (hand={hand_score:.2f}, trick={trick_bonus:+.2f}, "
            f"table={table_bonus:+.2f}, sig={signal_bonus:+.2f}[{sig_label}], forças={strengths})"
        )
        return confidence, detail

    def _decide_mao_de_onze(self, engine: GameEngine, seat: SeatPosition) -> AIDecision:
        """Na Mão de 11, a dupla pode ver as 6 cartas (própria mão + parceiro) e decidir ir ou correr."""
        hand = engine.state.hand
        assert hand is not None
        partner_seat = seat.rotated(2)
        my_cards = engine.state.players[seat].hand
        partner_cards = engine.state.players[partner_seat].hand
        manilha = hand.manilha_rank

        combined = list(my_cards) + list(partner_cards)
        strengths = sorted((card_strength(c, manilha) for c in combined), reverse=True)
        top3 = strengths[:3]
        top3_norm = (sum(top3) / (len(top3) * 13.0)) if top3 else 0.0
        manilhas = sum(1 for s in strengths if s >= 10)
        threes = sum(1 for s in strengths if s == 9)

        score = min(1.0, top3_norm * 0.78 + manilhas * 0.14 + threes * 0.06)
        cards_summary = ", ".join(c.short_name for c in combined)
        threshold = 0.60

        if score >= threshold:
            return AIDecision(
                action=ActionType.ACCEPT_TRUCO,
                reasoning=(
                    f"Mão de 11: ACEITAR (ir valendo 3 pts) | score={score:.2f} >= {threshold:.2f} | "
                    f"6 cartas=[{cards_summary}] top3={top3}"
                ),
            )
        return AIDecision(
            action=ActionType.FOLD_TRUCO,
            reasoning=(
                f"Mão de 11: CORRER (cede 1 pt) | score={score:.2f} < {threshold:.2f} | "
                f"6 cartas=[{cards_summary}] top3={top3}"
            ),
        )

    def _decide_truco_response(
        self,
        engine: GameEngine,
        seat: SeatPosition,
        can_raise: bool,
    ) -> AIDecision:
        hand = engine.state.hand
        assert hand is not None and hand.challenge is not None
        confidence, detail = self._evaluate_confidence(engine, seat)
        directives = engine.get_directives_for(seat)

        # Se o parceiro pediu "Não peça retruco sem consultar", bloqueia aumento de aposta
        if PartnerDirective.NO_RETRUCO in directives:
            can_raise = False

        # Quanto maior a aposta proposta, maior o rigor para aceitar/aumentar
        proposed = hand.challenge.proposed_value
        accept_threshold = 0.42 + (proposed - 3) * 0.04
        raise_threshold = 0.80 + (proposed - 3) * 0.02

        if can_raise and confidence >= raise_threshold:
            return AIDecision(
                action=ActionType.CALL_TRUCO,
                reasoning=f"Aumentando aposta (mão muito forte) | {detail}",
            )

        if confidence >= accept_threshold:
            note = " [retruco bloqueado pelo parceiro]" if PartnerDirective.NO_RETRUCO in directives else ""
            return AIDecision(
                action=ActionType.ACCEPT_TRUCO,
                reasoning=f"Aceitando pedido (limiar={accept_threshold:.2f}){note} | {detail}",
            )

        return AIDecision(
            action=ActionType.FOLD_TRUCO,
            reasoning=f"Correndo para preservar pontos (limiar={accept_threshold:.2f}) | {detail}",
        )

    def _maybe_call_truco(self, engine: GameEngine, seat: SeatPosition) -> AIDecision | None:
        hand = engine.state.hand
        assert hand is not None
        directives = engine.get_directives_for(seat)
        if PartnerDirective.NO_TRUCO in directives:
            return None
        # Se o pedido seria um aumento (já houve Truco aceito antes), respeita NO_RETRUCO
        if hand.hand_value >= 3 and PartnerDirective.NO_RETRUCO in directives:
            return None

        confidence, detail = self._evaluate_confidence(engine, seat)

        if confidence >= 0.74:
            return AIDecision(
                action=ActionType.CALL_TRUCO,
                reasoning=f"Pedindo Truco por força de mão/vaza | {detail}",
            )

        # Blefe controlado em situações não desesperadoras
        if hand.trick_number >= 2 and confidence >= 0.35 and self._rng.random() < self._bluff_rate:
            return AIDecision(
                action=ActionType.CALL_TRUCO,
                reasoning=f"Pedindo Truco (blefe tático controlado) | {detail}",
            )

        return None

    def _choose_card_to_play(self, engine: GameEngine, seat: SeatPosition) -> AIDecision:
        hand = engine.state.hand
        assert hand is not None
        player = engine.state.players[seat]
        manilha = hand.manilha_rank
        my_team = seat_team_id(seat)

        indexed = [
            (idx, card, card_strength(card, manilha))
            for idx, card in enumerate(player.hand)
        ]
        # Ordena da mais fraca para a mais forte
        indexed.sort(key=lambda item: item[2])
        weakest = indexed[0]
        strongest = indexed[-1]
        directives = engine.get_directives_for(seat)

        # Instruções explícitas do parceiro ("Jogue a mais forte" / "Segure")
        if PartnerDirective.PLAY_STRONGEST in directives:
            return AIDecision(
                action=ActionType.PLAY_CARD,
                card_index=strongest[0],
                reasoning=(
                    f"Obedecendo instrução do parceiro ('Jogue a mais forte'): "
                    f"jogando {strongest[1].short_name}(f={strongest[2]})."
                ),
            )
        if PartnerDirective.HOLD_BACK in directives:
            can_cover = hand.trick_number >= 2 and bool(hand.current_trick_cards)
            return AIDecision(
                action=ActionType.PLAY_CARD,
                card_index=weakest[0],
                covered=can_cover,
                reasoning=(
                    f"Obedecendo instrução do parceiro ('Segure'): "
                    f"segurando fortes e jogando {weakest[1].short_name}(f={weakest[2]})"
                    f"{' coberta' if can_cover else ''}."
                ),
            )

        played = hand.current_trick_cards
        if not played:
            # Abrindo a vaza: na 1ª tenta fazer a primeira sem queimar Zap se houver outra boa
            if hand.trick_number == 1 and len(indexed) >= 2 and strongest[2] == 13 and indexed[-2][2] >= 8:
                pick = indexed[-2]
                return AIDecision(
                    action=ActionType.PLAY_CARD,
                    card_index=pick[0],
                    reasoning=f"Abrindo 1ª vaza com {pick[1].short_name}(f={pick[2]}), guardando Zap.",
                )
            return AIDecision(
                action=ActionType.PLAY_CARD,
                card_index=strongest[0],
                reasoning=f"Abrindo vaza {hand.trick_number} com carta mais forte {strongest[1].short_name}(f={strongest[2]}).",
            )

        winning_team, best_str = self._current_table_leader(played, manilha)
        is_last_to_play = len(played) == 3
        is_penultimate = len(played) == 2

        # Caso 1: Parceiro já está ganhando a vaza com a maior carta da mesa
        # Regra tática: sendo o último OU o penúltimo a jogar, não cobre a carta do parceiro;
        # joga sempre a carta mais fraca para economizar cartas fortes.
        if winning_team == my_team:
            if is_last_to_play or is_penultimate or best_str >= 9:
                pos_label = "último" if is_last_to_play else ("penúltimo" if is_penultimate else "parceiro forte")
                return AIDecision(
                    action=ActionType.PLAY_CARD,
                    card_index=weakest[0],
                    reasoning=(
                        f"Parceiro já tem a maior carta da mesa (f={best_str}) e sou {pos_label}; "
                        f"não cubro o parceiro e descarto {weakest[1].short_name}(f={weakest[2]})."
                    ),
                )
            return AIDecision(
                action=ActionType.PLAY_CARD,
                card_index=weakest[0],
                reasoning=f"Confiando no parceiro (f={best_str}); jogando {weakest[1].short_name}(f={weakest[2]}).",
            )

        # Caso 2: Adversário está ganhando (ou empate na mesa) -> tenta matar na menor carta vencedora
        beating = [item for item in indexed if item[2] > best_str]
        if beating:
            pick = beating[0]
            return AIDecision(
                action=ActionType.PLAY_CARD,
                card_index=pick[0],
                reasoning=(
                    f"Matando mesa (f={best_str}) com a menor carta vencedora "
                    f"{pick[1].short_name}(f={pick[2]})."
                ),
            )

        # Caso 3: Não consegue matar -> verifica se empatar garante a mão (ex: já venceu a 1ª vaza)
        won_first = bool(hand.completed_tricks) and hand.completed_tricks[0].winner_team == my_team
        tying = [item for item in indexed if item[2] == best_str]
        if tying and won_first:
            pick = tying[0]
            return AIDecision(
                action=ActionType.PLAY_CARD,
                card_index=pick[0],
                reasoning=(
                    f"Empatando vaza propositalmente (já venceu a 1ª) com "
                    f"{pick[1].short_name}(f={pick[2]})."
                ),
            )

        # Caso 4: Sem como vencer a vaza -> descarta a mais fraca (coberta a partir da 2ª vaza)
        use_covered = hand.trick_number >= 2
        return AIDecision(
            action=ActionType.PLAY_CARD,
            card_index=weakest[0],
            covered=use_covered,
            reasoning=(
                f"Sem carta para superar f={best_str}; descartando "
                f"{weakest[1].short_name}(f={weakest[2]}){' coberta' if use_covered else ''}."
            ),
        )

    @staticmethod
    def _current_table_leader(
        played: dict[SeatPosition, object],
        manilha_rank: str,
    ) -> tuple[str, int]:
        best_str = -1
        best_teams: set[str] = set()
        for seat, card in played.items():
            s = card_strength(card, manilha_rank)  # type: ignore[arg-type]
            if s > best_str:
                best_str = s
                best_teams = {seat_team_id(seat)}
            elif s == best_str:
                best_teams.add(seat_team_id(seat))
        if len(best_teams) > 1:
            return ("tie", best_str)
        return (next(iter(best_teams)), best_str)
