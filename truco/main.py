"""Ponto de entrada da aplicação de Truco Paulista com motor de regras, IA e console de depuração."""

from __future__ import annotations

import sys
import tkinter as tk
from pathlib import Path

# Permite executar tanto via `python -m truco.main` quanto `python truco/main.py`
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from truco import theme
from truco.ai import ActionType, AIPlayer, HeuristicTrucoAI
from truco.engine import GameEngine, GamePhase, PartnerDirective, RankingStore, TrucoSignal
from truco.engine.game_state import DebugEvent
from truco.models.card import Card
from truco.models.player import SeatPosition
from truco.ui import DebugConsole, GameControls, GameLog, GameTable, ScoreBoard


class TrucoApp(tk.Tk):
    """Janela principal integrando interface gráfica, motor de regras, IA e console debug."""

    SIGNALING_PAUSE_MS = 4500
    BOT_DELAY_MS = 1350
    TRICK_PAUSE_MS = 2200
    HAND_PAUSE_MS = 2400

    def __init__(
        self,
        *,
        seed: int | None = None,
        ranking_store: RankingStore | None = None,
    ) -> None:
        super().__init__()
        self.title("Truco Paulista — Jogo com IA e Console de Depuração")
        self.geometry("1240x840")
        self.minsize(980, 680)
        self.configure(bg=theme.APP_BG)

        self._selected_card_index: int | None = None
        self._reveal_all_cards = False
        self._debug_visible = True
        self._pending_after_id: str | None = None

        # Agentes de IA independentes para parceira e adversários
        self._ai_players: dict[SeatPosition, AIPlayer] = {
            SeatPosition.WEST: HeuristicTrucoAI(seed=None if seed is None else seed + 1),
            SeatPosition.NORTH: HeuristicTrucoAI(seed=None if seed is None else seed + 2),
            SeatPosition.EAST: HeuristicTrucoAI(seed=None if seed is None else seed + 3),
        }

        # Buffer inicial antes da criação dos widgets de log/console
        self._boot_logs: list[str] = []
        self._boot_debug: list[DebugEvent] = []
        self._ui_ready = False

        store = ranking_store if ranking_store is not None else RankingStore.default_project_store()
        self.engine = GameEngine(
            seed=seed,
            ranking_store=store,
            on_log=self._handle_engine_log,
            on_debug=self._handle_engine_debug,
        )

        self._build_layout()
        self._ui_ready = True

        # Descarrega logs iniciais gerados durante o boot da engine
        for msg in self._boot_logs:
            self.game_log.append_message(msg)
        for ev in self._boot_debug:
            self.debug_console.log_event(ev)
        self._boot_logs.clear()
        self._boot_debug.clear()

        self._refresh_ui()
        self._schedule_next_step()

    def _build_layout(self) -> None:
        # Barra superior
        top_bar = tk.Frame(
            self,
            bg=theme.SIDEBAR_BG,
            height=44,
            highlightbackground=theme.PANEL_BORDER,
            highlightthickness=1,
        )
        top_bar.pack(side="top", fill="x")
        top_bar.pack_propagate(False)

        tk.Label(
            top_bar,
            text="♣  TRUCO PAULISTA",
            bg=theme.SIDEBAR_BG,
            fg=theme.TEXT_PRIMARY,
            font=(theme.FONT_FAMILY, 12, "bold"),
            padx=16,
        ).pack(side="left", pady=8)

        self._btn_toggle_debug = tk.Button(
            top_bar,
            text="Ocultar Debug",
            command=self._toggle_debug_console,
            bg=theme.PANEL_ELEVATED,
            fg=theme.GOLD_SOFT,
            activebackground=theme.PANEL_BORDER,
            activeforeground=theme.GOLD_SOFT,
            font=(theme.FONT_FAMILY, 8, "bold"),
            relief="flat",
            bd=0,
            padx=10,
            pady=4,
            cursor="hand2",
        )
        self._btn_toggle_debug.pack(side="right", padx=(6, 14), pady=8)

        tk.Button(
            top_bar,
            text="Nova Partida",
            command=self._on_new_match,
            bg=theme.BTN_PRIMARY_BG,
            fg=theme.BTN_TEXT_FG,
            activebackground=theme.BTN_PRIMARY_HOVER,
            activeforeground=theme.BTN_TEXT_FG,
            font=(theme.FONT_FAMILY, 8, "bold"),
            relief="flat",
            bd=0,
            padx=10,
            pady=4,
            cursor="hand2",
        ).pack(side="right", padx=4, pady=8)

        # Console de depuração na base (recolhível)
        self.debug_console = DebugConsole(
            self,
            on_inspect_state=self.engine.inspect_state_summary,
            on_toggle_reveal=self._toggle_reveal_cards,
            on_new_match=self._on_new_match,
        )
        self.debug_console.pack(side="bottom", fill="x", padx=8, pady=(0, 8))

        # Corpo principal responsivo: mesa (esquerda) + painel lateral (direita)
        main_body = tk.Frame(self, bg=theme.APP_BG)
        main_body.pack(side="top", fill="both", expand=True)
        main_body.columnconfigure(0, weight=1)
        main_body.columnconfigure(1, weight=0, minsize=300)
        main_body.rowconfigure(0, weight=1)

        table_state = self.engine.state.to_table_state(reveal_all_cards=self._reveal_all_cards)
        self.table = GameTable(
            main_body,
            state=table_state,
            on_card_selected=self._on_card_selected,
        )
        self.table.grid(row=0, column=0, sticky="nsew", padx=(8, 4), pady=8)

        sidebar = tk.Frame(
            main_body,
            bg=theme.SIDEBAR_BG,
            width=300,
            padx=12,
            pady=12,
            highlightbackground=theme.PANEL_BORDER,
            highlightthickness=1,
        )
        sidebar.grid(row=0, column=1, sticky="nsew", padx=(4, 8), pady=8)
        sidebar.pack_propagate(False)

        self.score_board = ScoreBoard(
            sidebar,
            team_us=self.engine.state.team_us,
            team_them=self.engine.state.team_them,
            max_score=self.engine.state.max_score,
            hand_value_label=table_state.hand_value_label,
        )
        self.score_board.pack(fill="x", pady=(0, 10))

        self.controls = GameControls(
            sidebar,
            on_play_card=self._on_play_card,
            on_play_covered=self._on_play_covered,
            on_call_truco=self._on_call_truco,
            on_accept=self._on_accept,
            on_fold=self._on_fold,
            on_send_signal=self._on_send_signal,
            on_send_directive=self._on_send_directive,
            on_partner_advice=self._on_partner_advice,
        )
        self.controls.pack(fill="x", pady=(0, 10))

        self.game_log = GameLog(sidebar)
        self.game_log.pack(fill="both", expand=True)

    # --- Sincronização de UI e Loop de Turnos ---

    def _refresh_ui(self) -> None:
        table_state = self.engine.state.to_table_state(reveal_all_cards=self._reveal_all_cards)
        self.table.set_state(table_state)
        self.score_board.update_scores(
            self.engine.state.team_us.score,
            self.engine.state.team_them.score,
            hand_value_label=table_state.hand_value_label,
        )
        self.score_board.update_ranking(self.engine.ranking_store.stats)
        partner_sigs = self.engine.get_partner_signals(SeatPosition.SOUTH)
        if partner_sigs and not (self.engine.state.hand and self.engine.state.hand.is_mao_de_ferro):
            desc = " + ".join(ev.signal.label for ev in partner_sigs)
            self.controls.set_partner_signal_text(f"Parceira: {desc}")
        else:
            self.controls.set_partner_signal_text("Parceira: —")
        self._sync_controls()

    def _sync_controls(self) -> None:
        phase = self.engine.state.phase
        actions = self.engine.get_valid_actions(SeatPosition.SOUTH)
        self.controls.set_truco_label(actions.truco_label)

        has_selection = (
            self._selected_card_index is not None
            and self._selected_card_index < len(self.engine.state.players[SeatPosition.SOUTH].hand)
        )
        if not actions.can_play:
            self._selected_card_index = None
            has_selection = False

        self.controls.set_states(
            play=actions.can_play and has_selection,
            play_covered=actions.can_play_covered and has_selection,
            truco=actions.can_truco,
            accept=actions.can_accept,
            fold=actions.can_fold,
        )
        can_north_truco = self.engine._can_seat_call_truco(SeatPosition.NORTH)[0]
        self.controls.set_partner_consultation(
            active=(phase == GamePhase.WAITING_PARTNER_ADVICE),
            question=self.engine.state.hand.partner_question if self.engine.state.hand else None,
            can_truco=can_north_truco,
        )

        if phase == GamePhase.MATCH_OVER:
            winner = "Nós vencemos!" if self.engine.state.match_winner_team == "us" else "Eles venceram!"
            self.controls.set_hint(f"Fim de jogo: {winner} Clique em 'Nova Partida'.")
        elif phase == GamePhase.WAITING_PARTNER_ADVICE:
            self.controls.set_hint("Marina está aguardando sua resposta antes de jogar!")
        elif phase == GamePhase.SIGNALING:
            self.controls.set_hint(
                "Tempo de sinais! Veja os sinais da parceira e passe os seus antes da 1ª carta..."
            )
        elif phase == GamePhase.WAITING_MAO_DE_ONZE and actions.can_accept:
            self.controls.set_hint(
                "Mão de 11! Veja as cartas da parceira (Norte): Aceitar (vale 3 pts) ou Correr (adversários +1 pt)."
            )
        elif phase == GamePhase.WAITING_TRUCO_RESPONSE and actions.can_accept:
            ch = self.engine.state.hand.challenge if self.engine.state.hand else None
            val = ch.proposed_value if ch else 3
            self.controls.set_hint(f"Responder pedido de {val} pontos: Aceitar, Aumentar ou Correr.")
        elif actions.can_play:
            if has_selection and self._selected_card_index is not None:
                card = self.engine.state.players[SeatPosition.SOUTH].hand[self._selected_card_index]
                label = "carta oculta" if self.engine.state.hand and self.engine.state.hand.is_mao_de_ferro else card.short_name
                self.controls.set_hint(f"Selecionada: {label}. Clique em 'Jogar carta'.")
            else:
                self.controls.set_hint("Sua vez! Selecione uma carta na sua mão ou peça Truco.")
        else:
            active = self.engine.active_seat
            if active is not None:
                name = self.engine.state.players[active].name
                self.controls.set_hint(f"Aguardando ação de {name}...")
            else:
                self.controls.set_hint("Resolvendo rodada...")

    def _cancel_pending(self) -> None:
        if self._pending_after_id is not None:
            try:
                self.after_cancel(self._pending_after_id)
            except tk.TclError:
                pass
            self._pending_after_id = None

    def _schedule_next_step(self) -> None:
        self._cancel_pending()
        phase = self.engine.state.phase

        if phase in (GamePhase.MATCH_OVER, GamePhase.WAITING_PARTNER_ADVICE):
            return

        if phase == GamePhase.SIGNALING:
            self._pending_after_id = self.after(self.SIGNALING_PAUSE_MS, self._step_finish_signaling)
            return

        if phase == GamePhase.TRICK_OVER:
            self._pending_after_id = self.after(self.TRICK_PAUSE_MS, self._step_after_trick)
            return

        if phase == GamePhase.HAND_OVER:
            self._pending_after_id = self.after(self.HAND_PAUSE_MS, self._step_next_hand)
            return

        active = self.engine.active_seat
        if active is not None and active in self._ai_players:
            self._pending_after_id = self.after(self.BOT_DELAY_MS, lambda s=active: self._run_ai_turn(s))

    def _step_finish_signaling(self) -> None:
        self._pending_after_id = None
        self.engine.finish_signaling()
        self._refresh_ui()
        self._schedule_next_step()

    def _step_after_trick(self) -> None:
        self._pending_after_id = None
        self.engine.advance_after_trick()
        self._refresh_ui()
        self._schedule_next_step()

    def _step_next_hand(self) -> None:
        self._pending_after_id = None
        self.engine.start_new_hand()
        self._refresh_ui()
        self._schedule_next_step()

    def _run_ai_turn(self, seat: SeatPosition) -> None:
        self._pending_after_id = None
        if self.engine.active_seat != seat:
            return

        ai = self._ai_players[seat]
        decision = ai.choose_action(self.engine, seat)
        player_name = self.engine.state.players[seat].name

        self._handle_engine_debug(
            DebugEvent.create(
                "AI",
                f"{player_name} ({seat.value}) -> {decision.action.value} | {decision.reasoning}",
            )
        )

        if decision.action == ActionType.PLAY_CARD:
            assert decision.card_index is not None
            self.engine.play_card(seat, decision.card_index, covered=decision.covered)
        elif decision.action == ActionType.CALL_TRUCO:
            self.engine.call_truco(seat)
        elif decision.action == ActionType.ACCEPT_TRUCO:
            self.engine.accept_truco(seat)
        elif decision.action == ActionType.FOLD_TRUCO:
            self.engine.fold_truco(seat)

        self._refresh_ui()
        self._schedule_next_step()

    # --- Handlers do Jogador Humano ---

    def _on_card_selected(self, index: int | None, card: Card | None) -> None:
        actions = self.engine.get_valid_actions(SeatPosition.SOUTH)
        if not actions.can_play:
            self.table.clear_selection()
            self._selected_card_index = None
            return

        self._selected_card_index = index
        self._sync_controls()
        if card is not None:
            self._handle_engine_debug(
                DebugEvent.create("UI", f"Jogador humano selecionou índice={index} ({card.short_name}).")
            )

    def _on_play_card(self, *, covered: bool = False) -> None:
        if self._selected_card_index is None:
            return
        actions = self.engine.get_valid_actions(SeatPosition.SOUTH)
        if covered and not actions.can_play_covered:
            return
        if not covered and not actions.can_play:
            return

        idx = self._selected_card_index
        self._selected_card_index = None
        self.engine.play_card(SeatPosition.SOUTH, idx, covered=covered)
        self._refresh_ui()
        self._schedule_next_step()

    def _on_play_covered(self) -> None:
        self._on_play_card(covered=True)

    def _on_call_truco(self) -> None:
        actions = self.engine.get_valid_actions(SeatPosition.SOUTH)
        if not actions.can_truco:
            return
        self._selected_card_index = None
        self.engine.call_truco(SeatPosition.SOUTH)
        self._refresh_ui()
        self._schedule_next_step()

    def _on_accept(self) -> None:
        actions = self.engine.get_valid_actions(SeatPosition.SOUTH)
        if not actions.can_accept:
            return
        self.engine.accept_truco(SeatPosition.SOUTH)
        self._refresh_ui()
        self._schedule_next_step()

    def _on_fold(self) -> None:
        actions = self.engine.get_valid_actions(SeatPosition.SOUTH)
        if not actions.can_fold:
            return
        self.engine.fold_truco(SeatPosition.SOUTH)
        self._refresh_ui()
        self._schedule_next_step()

    def _on_send_signal(self, signal: TrucoSignal) -> None:
        if self.engine.state.hand is None or self.engine.state.hand.is_mao_de_ferro:
            return
        self.engine.send_signal(SeatPosition.SOUTH, signal)
        self._refresh_ui()

    def _on_send_directive(self, directive: PartnerDirective) -> None:
        if self.engine.state.hand is None:
            return
        self.engine.send_partner_directive(SeatPosition.SOUTH, directive)
        self._refresh_ui()

    def _on_partner_advice(self, choice: str) -> None:
        if self.engine.state.phase != GamePhase.WAITING_PARTNER_ADVICE:
            return
        self.engine.respond_partner_advice(choice)
        self._refresh_ui()
        self._schedule_next_step()

    # --- Controles de Depuração e Partida ---

    def _on_new_match(self) -> None:
        self._cancel_pending()
        self._selected_card_index = None
        self.engine.reset_match()
        self._refresh_ui()
        self._schedule_next_step()

    def _toggle_reveal_cards(self) -> bool:
        self._reveal_all_cards = not self._reveal_all_cards
        self._refresh_ui()
        return self._reveal_all_cards

    def _toggle_debug_console(self) -> None:
        self._debug_visible = not self._debug_visible
        if self._debug_visible:
            self.debug_console.pack(side="bottom", fill="x", padx=8, pady=(0, 8))
            self._btn_toggle_debug.configure(text="Ocultar Debug")
        else:
            self.debug_console.pack_forget()
            self._btn_toggle_debug.configure(text="Mostrar Debug")

    def _handle_engine_log(self, message: str) -> None:
        if self._ui_ready:
            self.game_log.append_message(message)
        else:
            self._boot_logs.append(message)

    def _handle_engine_debug(self, event: DebugEvent) -> None:
        if self._ui_ready:
            self.debug_console.log_event(event)
        else:
            self._boot_debug.append(event)

    def destroy(self) -> None:
        self._cancel_pending()
        super().destroy()


def main() -> None:
    app = TrucoApp()
    app.mainloop()


if __name__ == "__main__":
    main()
