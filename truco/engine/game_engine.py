"""Motor principal do jogo de Truco Paulista (sem dependência de interface gráfica)."""

from __future__ import annotations

from typing import Callable

from truco.engine.deck import Deck
from truco.engine.game_state import (
    DebugEvent,
    GamePhase,
    HandState,
    MatchState,
    TrickRecord,
    TrucoChallenge,
    ValidActions,
)
from truco.engine.ranking import RankingStore
from truco.engine.rules import (
    TRUCO_CALL_NAMES,
    card_strength,
    evaluate_trick,
    get_manilha_rank,
    next_truco_value,
    resolve_hand_winner,
    seat_team_id,
    truco_label_for_value,
)
from truco.engine.signals import PartnerDirective, SignalEvent, TrucoSignal, infer_honest_signals
from truco.models.card import Card
from truco.models.player import Player, SeatPosition, Team


class GameEngine:
    """Controla o fluxo completo de uma partida de Truco Paulista até 12 pontos."""

    def __init__(
        self,
        *,
        seed: int | None = None,
        max_score: int = 12,
        enable_signaling_phase: bool = True,
        enable_partner_consultation: bool = True,
        ranking_store: RankingStore | None = None,
        on_log: Callable[[str], None] | None = None,
        on_debug: Callable[[DebugEvent], None] | None = None,
    ) -> None:
        self._deck = Deck(seed=seed)
        self._max_score = max_score
        self._enable_signaling_phase = enable_signaling_phase
        self._enable_partner_consultation = enable_partner_consultation
        self.ranking_store = ranking_store if ranking_store is not None else RankingStore()
        self._on_log = on_log
        self._on_debug = on_debug
        self._hand_counter = 0

        self.state = self._create_initial_match_state()
        self.start_new_hand()

    def _create_initial_match_state(self) -> MatchState:
        team_us = Team(team_id="us", name="Nós", score=0, is_human_team=True)
        team_them = Team(team_id="them", name="Eles", score=0, is_human_team=False)

        players: dict[SeatPosition, Player] = {
            SeatPosition.SOUTH: Player("p1", "Você", team_us, SeatPosition.SOUTH, is_human=True),
            SeatPosition.WEST: Player("p2", "Bruno", team_them, SeatPosition.WEST, is_human=False),
            SeatPosition.NORTH: Player("p3", "Marina (Parceira)", team_us, SeatPosition.NORTH, is_human=False),
            SeatPosition.EAST: Player("p4", "Carlos", team_them, SeatPosition.EAST, is_human=False),
        }
        return MatchState(
            team_us=team_us,
            team_them=team_them,
            players=players,
            max_score=self._max_score,
            dealer_seat=SeatPosition.NORTH,
            phase=GamePhase.WAITING_PLAY,
        )

    def reset_match(self, seed: int | None = None) -> None:
        """Reinicia toda a partida para 0 × 0."""
        self._deck = Deck(seed=seed)
        self._hand_counter = 0
        self.state = self._create_initial_match_state()
        self._emit_debug("ENGINE", "Partida reiniciada do zero (0 x 0).")
        self._emit_log("Nova partida iniciada (meta: 12 pontos).")
        self.start_new_hand()

    def start_new_hand(self) -> None:
        """Embaralha, distribui 3 cartas por jogador e revela a Vira."""
        if self.state.phase == GamePhase.MATCH_OVER:
            return

        self._hand_counter += 1
        self._deck.reset()

        # Rotaciona o carteador no sentido anti-horário (Sul -> Leste -> Norte -> Oeste)
        self.state.dealer_seat = self.state.dealer_seat.next_counter_clockwise()
        starter = self.state.dealer_seat.next_counter_clockwise()

        vira = self._deck.draw(face_up=True)
        manilha_rank = get_manilha_rank(vira)

        for seat in SeatPosition.counter_clockwise_order():
            player = self.state.players[seat]
            player.hand = [
                self._deck.draw(face_up=player.is_human, manilha_rank=manilha_rank)
                for _ in range(3)
            ]

        us_score = self.state.team_us.score
        them_score = self.state.team_them.score
        is_mao_de_ferro = us_score == 11 and them_score == 11
        mao_de_onze_team: str | None = None
        if us_score == 11 and them_score < 11:
            mao_de_onze_team = "us"
        elif them_score == 11 and us_score < 11:
            mao_de_onze_team = "them"

        is_mao_de_onze = mao_de_onze_team is not None
        mao_de_onze_decider: SeatPosition | None = None
        if mao_de_onze_team == "us":
            mao_de_onze_decider = SeatPosition.SOUTH
        elif mao_de_onze_team == "them":
            mao_de_onze_decider = SeatPosition.EAST

        self.state.hand = HandState(
            hand_number=self._hand_counter,
            vira=vira,
            manilha_rank=manilha_rank,
            starter_seat=starter,
            trick_leader_seat=starter,
            current_turn=starter,
            hand_value=1,
            is_mao_de_onze=is_mao_de_onze,
            mao_de_onze_team=mao_de_onze_team,
            mao_de_onze_decider=mao_de_onze_decider,
            is_mao_de_ferro=is_mao_de_ferro,
        )
        if is_mao_de_onze:
            self.state.phase = GamePhase.WAITING_MAO_DE_ONZE
        elif not is_mao_de_ferro and self._enable_signaling_phase:
            self.state.phase = GamePhase.SIGNALING
        else:
            self.state.phase = GamePhase.WAITING_PLAY

        starter_name = self.state.players[starter].name
        self._emit_log(
            f"--- Mão #{self._hand_counter} | Vira: {vira.short_name} (Manilha: {manilha_rank}) ---"
        )
        if is_mao_de_ferro:
            self._emit_log("Mão de Ferro (11 × 11)! Todos jogam às cegas.")
            self._emit_log(f"{starter_name} inicia a 1ª vaza.")
        elif is_mao_de_onze and mao_de_onze_team is not None:
            team_name = self.state.get_team(mao_de_onze_team).name
            if mao_de_onze_team == "us":
                self._emit_log(
                    f"Mão de 11 para {team_name}! Cartas da parceira reveladas: "
                    "decida Aceitar (vale 3 pts) ou Correr (adversários ganham 1 pt)."
                )
            else:
                self._emit_log(
                    f"Mão de 11 para {team_name}! Eles estão olhando as cartas da dupla para decidir."
                )
        elif self.state.phase == GamePhase.SIGNALING:
            self._emit_log("Tempo de troca de sinais entre as duplas antes da 1ª carta...")
        else:
            self._emit_log(f"{starter_name} inicia a 1ª vaza.")

        self._emit_debug(
            "STATE",
            f"Mão #{self._hand_counter} iniciada | Dealer={self.state.dealer_seat.value} | "
            f"Mão={starter.value} | Vira={vira.short_name} | Manilha={manilha_rank} | "
            f"Mão11={mao_de_onze_team or 'não'} | Fase={self.state.phase.value}",
        )

        # Em mãos normais (não Mão de Ferro), os bots passam todos os sinais relevantes para seus parceiros
        if not is_mao_de_ferro:
            for bot_seat in (SeatPosition.NORTH, SeatPosition.EAST, SeatPosition.WEST):
                bot_hand = self.state.players[bot_seat].hand
                for sig in infer_honest_signals(bot_hand, manilha_rank):
                    self.send_signal(bot_seat, sig)

        if self.state.phase == GamePhase.WAITING_PLAY:
            self._maybe_request_partner_advice()

    def finish_signaling(self) -> None:
        """Encerra a janela de troca de sinais e libera o início da 1ª vaza."""
        hand = self.state.hand
        if hand is None or self.state.phase != GamePhase.SIGNALING:
            return
        self.state.phase = GamePhase.WAITING_PLAY
        starter_name = self.state.players[hand.starter_seat].name
        self._emit_log(f"Sinais trocados! {starter_name} inicia a 1ª vaza.")
        self._emit_debug(
            "STATE",
            f"Fase de sinais encerrada; iniciando jogadas com {hand.starter_seat.value}.",
        )
        self._maybe_request_partner_advice()

    def _maybe_request_partner_advice(self) -> bool:
        """Quando chega a vez da parceira (Norte), pausa e pergunta ao humano o que fazer."""
        hand = self.state.hand
        if (
            not self._enable_partner_consultation
            or hand is None
            or self.state.phase != GamePhase.WAITING_PLAY
            or hand.current_turn != SeatPosition.NORTH
            or not self.state.players[SeatPosition.NORTH].hand
        ):
            return False

        turn_key = (hand.trick_number, len(hand.current_trick_cards))
        if hand.partner_consulted_turn_key == turn_key:
            return False

        partner_name = self.state.players[SeatPosition.NORTH].name
        question = "E aí, o que eu faço agora?"
        hand.partner_question = question
        self.state.phase = GamePhase.WAITING_PARTNER_ADVICE
        self._emit_log(f'{partner_name}: "{question}"')
        self._emit_debug(
            "SIGNAL",
            f"PARTNER_CONSULTATION waiting human response for trick={hand.trick_number} played={len(hand.current_trick_cards)}",
        )
        return True

    def respond_partner_advice(self, choice: str) -> None:
        """Processa a resposta do jogador humano à pergunta da parceira e libera a jogada dela."""
        hand = self.state.hand
        if hand is None or self.state.phase != GamePhase.WAITING_PARTNER_ADVICE:
            raise ValueError("A parceira não está aguardando orientação neste momento.")

        normalized = choice.strip().lower()
        partner_name = self.state.players[SeatPosition.NORTH].name
        hand.partner_consulted_turn_key = (hand.trick_number, len(hand.current_trick_cards))
        hand.partner_question = None
        self.state.phase = GamePhase.WAITING_PLAY

        if normalized == "play_strongest":
            directives = hand.partner_directives.setdefault(SeatPosition.NORTH, set())
            directives.discard(PartnerDirective.HOLD_BACK)
            directives.add(PartnerDirective.PLAY_STRONGEST)
            hand.last_partner_reply = f"{partner_name}: {PartnerDirective.PLAY_STRONGEST.reply}"
            self._emit_log(f'Você → {partner_name}: "Jogue a mais forte!"')
            self._emit_log(f'{partner_name}: "{PartnerDirective.PLAY_STRONGEST.reply}"')
        elif normalized == "hold_back":
            directives = hand.partner_directives.setdefault(SeatPosition.NORTH, set())
            directives.discard(PartnerDirective.PLAY_STRONGEST)
            directives.add(PartnerDirective.HOLD_BACK)
            hand.last_partner_reply = f"{partner_name}: {PartnerDirective.HOLD_BACK.reply}"
            self._emit_log(f'Você → {partner_name}: "Segure!"')
            self._emit_log(f'{partner_name}: "{PartnerDirective.HOLD_BACK.reply}"')
        elif normalized == "auto":
            directives = hand.partner_directives.get(SeatPosition.NORTH)
            if directives:
                directives.discard(PartnerDirective.PLAY_STRONGEST)
                directives.discard(PartnerDirective.HOLD_BACK)
            hand.last_partner_reply = f"{partner_name}: Deixa comigo, vou no meu jogo!"
            self._emit_log(f'Você → {partner_name}: "Você decide!"')
            self._emit_log(f'{partner_name}: "Deixa comigo, vou no meu jogo!"')
        elif normalized == "call_truco":
            self._emit_log(f'Você → {partner_name}: "Pede Truco!"')
            self.call_truco(SeatPosition.NORTH)
        else:
            raise ValueError(f"Resposta inválida para orientação da parceira: '{choice}'")

        self._emit_debug("SIGNAL", f"PARTNER_ADVICE_RESPONSE choice={normalized}")

    def send_signal(self, seat: SeatPosition, signal: TrucoSignal) -> SignalEvent:
        """Envia (ou acumula) um sinal de Truco Paulista para o parceiro da mesma dupla."""
        hand = self.state.hand
        if hand is None:
            raise ValueError("Não há mão ativa para enviar sinal.")
        if hand.is_mao_de_ferro:
            raise ValueError("Na Mão de Ferro (às cegas) não é possível passar sinais.")

        player = self.state.players[seat]
        event = SignalEvent(
            sender_seat=seat.value,
            sender_name=player.name,
            team_id=seat_team_id(seat),
            signal=signal,
        )

        current_list = hand.signals.setdefault(seat, [])
        if signal == TrucoSignal.LIXO:
            current_list[:] = [event]
        else:
            # Remove LIXO anterior se passar sinal forte e evita duplicar o mesmo sinal
            current_list[:] = [ev for ev in current_list if ev.signal not in (TrucoSignal.LIXO, signal)]
            current_list.append(event)

        if seat == SeatPosition.SOUTH:
            self._emit_log(f"Sinal enviado à parceira: {signal.icon} {signal.gesture} ({signal.label}).")
        elif seat == SeatPosition.NORTH:
            self._emit_log(f"{player.name} fez sinal: {signal.icon} {signal.gesture} ({signal.label}).")

        self._emit_debug(
            "SIGNAL",
            f"{player.name} ({seat.value}/{event.team_id}) -> {signal.icon} {signal.gesture} "
            f"[{signal.label}, f~={signal.implied_strength}]",
        )
        return event

    def get_partner_signals(self, seat: SeatPosition) -> list[SignalEvent]:
        """Retorna todos os sinais enviados pelo parceiro de `seat` na mão atual."""
        hand = self.state.hand
        if hand is None:
            return []
        partner_seat = seat.rotated(2)
        return list(hand.signals.get(partner_seat, []))

    def get_partner_signal(self, seat: SeatPosition) -> SignalEvent | None:
        """Retorna o sinal principal (primeiro) do parceiro de `seat`, se houver."""
        sigs = self.get_partner_signals(seat)
        return sigs[0] if sigs else None

    def send_partner_directive(self, sender_seat: SeatPosition, directive: PartnerDirective) -> bool:
        """Envia ou alterna uma instrução tática para o parceiro na mão atual.

        Retorna True se a instrução ficou ativa, False se foi desativada.
        """
        hand = self.state.hand
        if hand is None:
            raise ValueError("Não há mão ativa para conversar com o parceiro.")

        partner_seat = sender_seat.rotated(2)
        directives = hand.partner_directives.setdefault(partner_seat, set())
        sender_name = self.state.players[sender_seat].name
        partner_name = self.state.players[partner_seat].name

        if directive in directives:
            directives.remove(directive)
            active = False
            hand.last_partner_reply = f"{partner_name}: Certo, cancelei '{directive.label}'."
            self._emit_log(f"{sender_name} cancelou instrução para {partner_name}: '{directive.label}'.")
        else:
            if directive.is_play_order:
                directives.discard(PartnerDirective.PLAY_STRONGEST)
                directives.discard(PartnerDirective.HOLD_BACK)
            directives.add(directive)
            active = True
            hand.last_partner_reply = f"{partner_name}: {directive.reply}"
            self._emit_log(f"{sender_name} → {partner_name}: \"{directive.label}!\"")
            self._emit_log(f"{partner_name}: \"{directive.reply}\"")

        self._emit_debug(
            "SIGNAL",
            f"DIRECTIVE {sender_seat.value}->{partner_seat.value} {directive.code} active={active}",
        )
        return active

    def get_directives_for(self, seat: SeatPosition) -> set[PartnerDirective]:
        """Retorna o conjunto de instruções táticas ativas direcionadas a `seat`."""
        hand = self.state.hand
        if hand is None:
            return set()
        return set(hand.partner_directives.get(seat, set()))

    def _consume_play_directives(self, seat: SeatPosition) -> None:
        hand = self.state.hand
        if hand is None:
            return
        directives = hand.partner_directives.get(seat)
        if directives:
            directives.discard(PartnerDirective.PLAY_STRONGEST)
            directives.discard(PartnerDirective.HOLD_BACK)

    @property
    def active_seat(self) -> SeatPosition | None:
        """Retorna o assento que precisa agir neste momento."""
        if self.state.hand is None:
            return None
        if self.state.phase == GamePhase.WAITING_MAO_DE_ONZE:
            return self.state.hand.mao_de_onze_decider
        if self.state.phase == GamePhase.WAITING_PARTNER_ADVICE:
            return SeatPosition.SOUTH
        if self.state.phase == GamePhase.WAITING_PLAY:
            return self.state.hand.current_turn
        if self.state.phase == GamePhase.WAITING_TRUCO_RESPONSE and self.state.hand.challenge:
            return self.state.hand.challenge.responder_seat
        return None

    def get_valid_actions(self, seat: SeatPosition) -> ValidActions:
        """Retorna as ações válidas para `seat` conforme as regras do Truco Paulista."""
        hand = self.state.hand
        if hand is None:
            return ValidActions()

        if self.state.phase == GamePhase.WAITING_MAO_DE_ONZE:
            if hand.mao_de_onze_decider != seat:
                return ValidActions()
            return ValidActions(
                can_play=False,
                can_truco=False,
                truco_label="Mão de 11",
                next_truco_value=None,
                can_accept=True,
                can_fold=True,
            )

        if self.state.phase == GamePhase.WAITING_PLAY:
            if hand.current_turn != seat:
                return ValidActions()
            can_play = len(self.state.players[seat].hand) > 0
            can_play_covered = can_play and hand.trick_number >= 2
            can_truco, nxt = self._can_seat_call_truco(seat)
            return ValidActions(
                can_play=can_play,
                can_play_covered=can_play_covered,
                can_truco=can_truco,
                truco_label=truco_label_for_value(nxt),
                next_truco_value=nxt,
                can_accept=False,
                can_fold=False,
            )

        if self.state.phase == GamePhase.WAITING_TRUCO_RESPONSE and hand.challenge is not None:
            if hand.challenge.responder_seat != seat:
                return ValidActions()
            nxt = next_truco_value(hand.challenge.proposed_value)
            can_raise = nxt is not None and not hand.is_mao_de_onze and not hand.is_mao_de_ferro
            return ValidActions(
                can_play=False,
                can_truco=can_raise,
                truco_label=truco_label_for_value(nxt),
                next_truco_value=nxt,
                can_accept=True,
                can_fold=True,
            )

        return ValidActions()

    def _can_seat_call_truco(self, seat: SeatPosition) -> tuple[bool, int | None]:
        hand = self.state.hand
        if hand is None or hand.is_mao_de_onze or hand.is_mao_de_ferro:
            return (False, None)
        nxt = next_truco_value(hand.hand_value)
        if nxt is None:
            return (False, None)
        team_id = seat_team_id(seat)
        if hand.last_truco_team == team_id:
            return (False, nxt)
        return (True, nxt)

    def play_card(self, seat: SeatPosition, card_index: int, *, covered: bool = False) -> Card:
        """Executa a jogada de uma carta da mão de `seat` (aberta ou coberta a partir da 2ª vaza)."""
        hand = self.state.hand
        if hand is None or self.state.phase != GamePhase.WAITING_PLAY:
            raise ValueError("Não é possível jogar carta nesta fase.")
        if hand.current_turn != seat:
            raise ValueError(f"Não é a vez de {seat.value}.")
        if covered and hand.trick_number < 2:
            raise ValueError("Jogar carta coberta (sem revelar) só é permitido a partir da 2ª vaza.")

        player = self.state.players[seat]
        if not (0 <= card_index < len(player.hand)):
            raise IndexError(f"Índice de carta inválido: {card_index}")

        card = player.hand.pop(card_index)
        played_card = Card(
            rank=card.rank,
            suit=card.suit,
            face_up=not covered,
            is_manilha=card.is_manilha and not covered,
            covered=covered,
        )
        hand.current_trick_cards[seat] = played_card
        self._consume_play_directives(seat)

        strength = card_strength(played_card, hand.manilha_rank)
        if covered:
            self._emit_log(f"{player.name} jogou uma carta coberta (escondida).")
            self._emit_debug(
                "ENGINE",
                f"PLAY seat={seat.value} player={player.name} card=COBERTA(real={card.rank}{card.suit.symbol}) "
                f"strength={strength} trick={hand.trick_number}",
            )
        else:
            manilha_tag = " [MANILHA]" if played_card.is_manilha else ""
            self._emit_log(f"{player.name} jogou {played_card.short_name}{manilha_tag}.")
            self._emit_debug(
                "ENGINE",
                f"PLAY seat={seat.value} player={player.name} card={played_card.short_name} "
                f"strength={strength} trick={hand.trick_number}",
            )

        if len(hand.current_trick_cards) == 4:
            self._finish_current_trick()
        else:
            hand.current_turn = seat.next_counter_clockwise()
            self._maybe_request_partner_advice()

        return played_card

    def _finish_current_trick(self) -> None:
        hand = self.state.hand
        assert hand is not None

        winner_team, winner_seat, best_strength = evaluate_trick(
            hand.current_trick_cards,
            hand.manilha_rank,
        )
        record = TrickRecord(
            trick_number=hand.trick_number,
            cards=dict(hand.current_trick_cards),
            winner_team=winner_team,
            winner_seat=winner_seat,
        )
        hand.completed_tricks.append(record)
        self.state.phase = GamePhase.TRICK_OVER

        if winner_team == "tie":
            self._emit_log(f"Vaza {hand.trick_number} empatada (cangada)!")
            self._emit_debug(
                "RULE",
                f"Vaza {hand.trick_number} empatada com força={best_strength}.",
            )
        else:
            team_name = self.state.get_team(winner_team).name
            winner_name = self.state.players[winner_seat].name if winner_seat else team_name
            self._emit_log(f"Vaza {hand.trick_number}: ponto para {team_name} ({winner_name}).")
            self._emit_debug(
                "RULE",
                f"Vaza {hand.trick_number} vencida por team={winner_team} "
                f"seat={winner_seat.value if winner_seat else 'none'} strength={best_strength}.",
            )

    def advance_after_trick(self) -> None:
        """Avança após a pausa visual de uma vaza completa (próxima vaza ou fim da mão)."""
        hand = self.state.hand
        if hand is None or self.state.phase != GamePhase.TRICK_OVER:
            return

        trick_winners = [t.winner_team for t in hand.completed_tricks]
        hand_winner = resolve_hand_winner(trick_winners)

        if hand_winner is not None:
            self._conclude_hand(hand_winner, reason="disputa de vazas")
            return

        # Prepara a próxima vaza
        last_trick = hand.completed_tricks[-1]
        next_leader = last_trick.winner_seat if last_trick.winner_seat is not None else hand.trick_leader_seat
        hand.trick_number += 1
        hand.trick_leader_seat = next_leader
        hand.current_turn = next_leader
        hand.current_trick_cards.clear()
        self.state.phase = GamePhase.WAITING_PLAY

        self._emit_debug(
            "STATE",
            f"Iniciando vaza {hand.trick_number}/3 | Líder={next_leader.value}",
        )
        self._maybe_request_partner_advice()

    def call_truco(self, seat: SeatPosition) -> int:
        """Solicita Truco (3) ou aumenta a aposta para Seis (6), Nove (9) ou Doze (12)."""
        hand = self.state.hand
        actions = self.get_valid_actions(seat)
        if hand is None or not actions.can_truco or actions.next_truco_value is None:
            raise ValueError(f"Pedido de Truco/aumento não permitido para {seat.value}.")

        caller_team = seat_team_id(seat)
        proposed = actions.next_truco_value
        call_name = TRUCO_CALL_NAMES.get(proposed, str(proposed))

        if self.state.phase == GamePhase.WAITING_PLAY:
            previous_val = hand.hand_value
            return_turn = hand.current_turn
        else:
            # Aumento (resposta com Seis/Nove/Doze): aceita tacitamente o nível anterior
            assert hand.challenge is not None
            previous_val = hand.challenge.proposed_value
            hand.hand_value = previous_val
            return_turn = hand.challenge.return_turn_seat

        responder = self._pick_responder_seat(seat, caller_team)
        hand.challenge = TrucoChallenge(
            caller_seat=seat,
            calling_team=caller_team,
            responder_seat=responder,
            previous_value=previous_val,
            proposed_value=proposed,
            return_turn_seat=return_turn,
        )
        self.state.phase = GamePhase.WAITING_TRUCO_RESPONSE

        caller_name = self.state.players[seat].name
        responder_name = self.state.players[responder].name
        self._emit_log(f"{caller_name} pediu {call_name.upper()}! ({proposed} pts) — aguardando {responder_name}.")
        self._emit_debug(
            "RULE",
            f"TRUCO_CALL caller={seat.value} team={caller_team} prev={previous_val} "
            f"proposed={proposed} responder={responder.value}",
        )
        return proposed

    def accept_mao_de_onze(self, seat: SeatPosition) -> None:
        """Dupla com 11 pontos decide jogar a mão (passa a valer 3 pontos)."""
        hand = self.state.hand
        if (
            hand is None
            or self.state.phase != GamePhase.WAITING_MAO_DE_ONZE
            or hand.mao_de_onze_decider != seat
        ):
            raise ValueError(f"{seat.value} não pode aceitar Mão de 11 agora.")

        hand.hand_value = 3
        self.state.phase = GamePhase.WAITING_PLAY
        team_name = self.state.get_team(hand.mao_de_onze_team or "us").name
        starter_name = self.state.players[hand.starter_seat].name

        self._emit_log(
            f"{team_name} aceitaram jogar a Mão de 11! A mão vale 3 pontos. {starter_name} inicia."
        )
        self._emit_debug(
            "RULE",
            f"MAO_DE_ONZE_ACCEPT decider={seat.value} team={hand.mao_de_onze_team} hand_value=3",
        )
        self._maybe_request_partner_advice()

    def fold_mao_de_onze(self, seat: SeatPosition) -> None:
        """Dupla com 11 pontos decide correr (adversários ganham 1 ponto)."""
        hand = self.state.hand
        if (
            hand is None
            or self.state.phase != GamePhase.WAITING_MAO_DE_ONZE
            or hand.mao_de_onze_decider != seat
        ):
            raise ValueError(f"{seat.value} não pode correr da Mão de 11 agora.")

        hand.hand_value = 1
        team_name = self.state.get_team(hand.mao_de_onze_team or "us").name
        opponent_team = "them" if hand.mao_de_onze_team == "us" else "us"

        self._emit_log(f"{team_name} correram na Mão de 11 (adversários ganham 1 ponto).")
        self._emit_debug(
            "RULE",
            f"MAO_DE_ONZE_FOLD decider={seat.value} team={hand.mao_de_onze_team} "
            f"winner={opponent_team} points=1",
        )
        self._conclude_hand(opponent_team, reason="correu na Mão de 11")

    def accept_truco(self, seat: SeatPosition) -> None:
        """Aceita o pedido de Truco/aumento atual ou decide jogar a Mão de 11."""
        if self.state.phase == GamePhase.WAITING_MAO_DE_ONZE:
            self.accept_mao_de_onze(seat)
            return

        hand = self.state.hand
        if (
            hand is None
            or self.state.phase != GamePhase.WAITING_TRUCO_RESPONSE
            or hand.challenge is None
            or hand.challenge.responder_seat != seat
        ):
            raise ValueError(f"{seat.value} não pode aceitar Truco agora.")

        challenge = hand.challenge
        hand.hand_value = challenge.proposed_value
        hand.last_truco_team = challenge.calling_team
        hand.current_turn = challenge.return_turn_seat
        hand.challenge = None
        self.state.phase = GamePhase.WAITING_PLAY

        responder_name = self.state.players[seat].name
        self._emit_log(f"{responder_name} ACEITOU! A mão agora vale {hand.hand_value} pontos.")
        self._emit_debug(
            "RULE",
            f"TRUCO_ACCEPT responder={seat.value} new_value={hand.hand_value} "
            f"return_turn={hand.current_turn.value}",
        )
        self._maybe_request_partner_advice()

    def fold_truco(self, seat: SeatPosition) -> None:
        """Corre do pedido de Truco ou decide correr na Mão de 11."""
        if self.state.phase == GamePhase.WAITING_MAO_DE_ONZE:
            self.fold_mao_de_onze(seat)
            return

        hand = self.state.hand
        if (
            hand is None
            or self.state.phase != GamePhase.WAITING_TRUCO_RESPONSE
            or hand.challenge is None
            or hand.challenge.responder_seat != seat
        ):
            raise ValueError(f"{seat.value} não pode correr agora.")

        challenge = hand.challenge
        responder_name = self.state.players[seat].name
        hand.hand_value = challenge.previous_value
        hand.challenge = None

        self._emit_log(f"{responder_name} CORREU do pedido!")
        self._emit_debug(
            "RULE",
            f"TRUCO_FOLD responder={seat.value} winner_team={challenge.calling_team} "
            f"points={challenge.previous_value}",
        )
        self._conclude_hand(challenge.calling_team, reason="adversário correu")

    def _pick_responder_seat(self, caller_seat: SeatPosition, caller_team: str) -> SeatPosition:
        """Escolhe o respondedor na dupla adversária (priorizando o jogador humano se for da dupla)."""
        opponent_team = "them" if caller_team == "us" else "us"
        if seat_team_id(SeatPosition.SOUTH) == opponent_team:
            return SeatPosition.SOUTH
        candidate = caller_seat.next_counter_clockwise()
        if seat_team_id(candidate) == opponent_team:
            return candidate
        return caller_seat.next_counter_clockwise(3)

    def _conclude_hand(self, winner_team: str, *, reason: str) -> None:
        hand = self.state.hand
        assert hand is not None

        hand.hand_winner_team = winner_team
        if winner_team == "tie":
            self._emit_log("Mão empatada nas 3 vazas! Ninguém pontua.")
            self._emit_debug("RULE", f"Mão #{hand.hand_number} empatada (0 pontos).")
        else:
            pts = hand.hand_value
            if winner_team == "us":
                new_score = min(self.state.max_score, self.state.team_us.score + pts)
                self.state.team_us = Team(
                    team_id=self.state.team_us.team_id,
                    name=self.state.team_us.name,
                    score=new_score,
                    is_human_team=True,
                )
            else:
                new_score = min(self.state.max_score, self.state.team_them.score + pts)
                self.state.team_them = Team(
                    team_id=self.state.team_them.team_id,
                    name=self.state.team_them.name,
                    score=new_score,
                    is_human_team=False,
                )

            winner_name = self.state.get_team(winner_team).name
            self._emit_log(
                f"{winner_name} venceram a mão (+{pts} {'pt' if pts == 1 else 'pts'} — {reason}). "
                f"Placar: {self.state.team_us.score} × {self.state.team_them.score}."
            )
            self._emit_debug(
                "STATE",
                f"HAND_OVER winner={winner_team} +{pts}pts reason='{reason}' "
                f"score={self.state.team_us.score}x{self.state.team_them.score}",
            )

        if self.state.team_us.score >= self.state.max_score:
            self.state.match_winner_team = "us"
            self.state.phase = GamePhase.MATCH_OVER
            self._record_match_result("us")
            self._emit_log("🏆 FIM DE JOGO! Nós vencemos a partida!")
            self._emit_debug("ENGINE", "MATCH_OVER winner=us")
        elif self.state.team_them.score >= self.state.max_score:
            self.state.match_winner_team = "them"
            self.state.phase = GamePhase.MATCH_OVER
            self._record_match_result("them")
            self._emit_log("🏆 FIM DE JOGO! Eles venceram a partida!")
            self._emit_debug("ENGINE", "MATCH_OVER winner=them")
        else:
            self.state.phase = GamePhase.HAND_OVER

    def _record_match_result(self, winner_team: str) -> None:
        stats = self.ranking_store.record_match(
            winner_team=winner_team,
            score_us=self.state.team_us.score,
            score_them=self.state.team_them.score,
            hands_played=self._hand_counter,
        )
        self._emit_debug(
            "STATE",
            f"RANKING_UPDATED partidas={stats.matches_played} "
            f"vitorias_nos={stats.wins_us} vitorias_eles={stats.wins_them}",
        )

    def inspect_state_summary(self) -> str:
        """Gera um relatório detalhado do estado atual para o console de depuração."""
        hand = self.state.hand
        lines = [
            f"=== ESTADO DA PARTIDA ===",
            f"Fase: {self.state.phase.value} | Placar: Nós {self.state.team_us.score} × {self.state.team_them.score} Eles",
        ]
        if hand is not None:
            tricks_str = ", ".join(t.winner_team for t in hand.completed_tricks) or "nenhuma"
            lines.append(
                f"Mão #{hand.hand_number} | Vira: {hand.vira.short_name} | Manilha: {hand.manilha_rank} | "
                f"Valor: {hand.hand_value} | Vaza: {hand.trick_number}/3 | Vazas: [{tricks_str}]"
            )
            lines.append(
                f"Turno: {hand.current_turn.value} | Ativo: {self.active_seat.value if self.active_seat else 'none'}"
            )
            if hand.challenge:
                ch = hand.challenge
                lines.append(
                    f"Truco pendente: {ch.caller_seat.value} pediu {ch.proposed_value} "
                    f"(anterior={ch.previous_value}), aguardando {ch.responder_seat.value}"
                )
            lines.append("Mãos dos jogadores:")
            for seat in SeatPosition.clockwise_order():
                p = self.state.players[seat]
                cards_desc = ", ".join(
                    f"{c.short_name}(f={card_strength(c, hand.manilha_rank)})" for c in p.hand
                ) or "(vazia)"
                lines.append(f"  - {seat.value.upper():5s} | {p.name:18s}: {cards_desc}")
        return "\n".join(lines)

    def _emit_log(self, message: str) -> None:
        if self._on_log is not None:
            self._on_log(message)

    def _emit_debug(self, category: str, message: str) -> None:
        if self._on_debug is not None:
            self._on_debug(DebugEvent.create(category, message))
