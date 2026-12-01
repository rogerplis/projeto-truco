"""Painel de controles de interação do jogador humano."""

from __future__ import annotations

import tkinter as tk
from typing import Callable

from truco import theme
from truco.engine.signals import PartnerDirective, TrucoSignal


class _ActionButton(tk.Button):
    """Botão estilizado com estados visuais distintos para habilitado e desabilitado."""

    def __init__(
        self,
        master: tk.Misc,
        text: str,
        bg_color: str,
        hover_color: str,
        command: Callable[[], None],
    ) -> None:
        self._bg_color = bg_color
        self._hover_color = hover_color
        self._enabled = True

        super().__init__(
            master,
            text=text,
            command=command,
            bg=bg_color,
            fg=theme.BTN_TEXT_FG,
            activebackground=hover_color,
            activeforeground=theme.BTN_TEXT_FG,
            disabledforeground=theme.BTN_DISABLED_FG,
            font=(theme.FONT_FAMILY, 9, "bold"),
            relief="flat",
            bd=0,
            padx=10,
            pady=9,
            cursor="hand2",
            highlightthickness=1,
            highlightbackground=bg_color,
        )
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)

    def set_enabled(self, enabled: bool) -> None:
        self._enabled = enabled
        if enabled:
            self.configure(
                state="normal",
                bg=self._bg_color,
                fg=theme.BTN_TEXT_FG,
                highlightbackground=self._bg_color,
                cursor="hand2",
            )
        else:
            self.configure(
                state="disabled",
                bg=theme.BTN_DISABLED_BG,
                fg=theme.BTN_DISABLED_FG,
                highlightbackground=theme.PANEL_BORDER,
                cursor="",
            )

    def _on_enter(self, _event: tk.Event) -> None:
        if self._enabled:
            self.configure(bg=self._hover_color)

    def _on_leave(self, _event: tk.Event) -> None:
        if self._enabled:
            self.configure(bg=self._bg_color)


class GameControls(tk.Frame):
    """Área de botões para ações do jogador (Jogar carta, Pedir Truco, Aceitar, Correr)."""

    def __init__(
        self,
        master: tk.Misc,
        on_play_card: Callable[[], None],
        on_call_truco: Callable[[], None],
        on_accept: Callable[[], None],
        on_fold: Callable[[], None],
        on_play_covered: Callable[[], None] | None = None,
        on_send_signal: Callable[[TrucoSignal], None] | None = None,
        on_send_directive: Callable[[PartnerDirective], None] | None = None,
        on_partner_advice: Callable[[str], None] | None = None,
    ) -> None:
        super().__init__(
            master,
            bg=theme.PANEL_BG,
            highlightbackground=theme.PANEL_BORDER,
            highlightthickness=1,
            padx=14,
            pady=12,
        )

        tk.Label(
            self,
            text="AÇÕES",
            bg=theme.PANEL_BG,
            fg=theme.TEXT_SECONDARY,
            font=(theme.FONT_FAMILY, 9, "bold"),
            anchor="w",
        ).pack(fill="x", pady=(0, 8))

        grid = tk.Frame(self, bg=theme.PANEL_BG)
        grid.pack(fill="x")
        grid.columnconfigure(0, weight=1)
        grid.columnconfigure(1, weight=1)

        self.btn_play = _ActionButton(
            grid,
            text="Jogar carta",
            bg_color=theme.BTN_PRIMARY_BG,
            hover_color=theme.BTN_PRIMARY_HOVER,
            command=on_play_card,
        )
        self.btn_play.grid(row=0, column=0, sticky="ew", padx=(0, 3), pady=(0, 6))

        self.btn_play_covered = _ActionButton(
            grid,
            text="Jogar coberta",
            bg_color="#334155",
            hover_color="#475569",
            command=on_play_covered if on_play_covered is not None else (lambda: None),
        )
        self.btn_play_covered.grid(row=0, column=1, sticky="ew", padx=(3, 0), pady=(0, 6))

        self.btn_truco = _ActionButton(
            grid,
            text="Pedir Truco",
            bg_color=theme.BTN_TRUCO_BG,
            hover_color=theme.BTN_TRUCO_HOVER,
            command=on_call_truco,
        )
        self.btn_truco.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 6))

        self.btn_accept = _ActionButton(
            grid,
            text="Aceitar",
            bg_color=theme.BTN_ACCEPT_BG,
            hover_color=theme.BTN_ACCEPT_HOVER,
            command=on_accept,
        )
        self.btn_accept.grid(row=2, column=0, sticky="ew", padx=(0, 3))

        self.btn_fold = _ActionButton(
            grid,
            text="Correr",
            bg_color=theme.BTN_FOLD_BG,
            hover_color=theme.BTN_FOLD_HOVER,
            command=on_fold,
        )
        self.btn_fold.grid(row=2, column=1, sticky="ew", padx=(3, 0))

        self._status_var = tk.StringVar(value="Clique em uma carta na sua mão para selecioná-la.")
        tk.Label(
            self,
            textvariable=self._status_var,
            bg=theme.PANEL_BG,
            fg=theme.TEXT_MUTED,
            font=(theme.FONT_FAMILY, 8),
            wraplength=240,
            justify="left",
            anchor="w",
        ).pack(fill="x", pady=(8, 0))

        # Estados iniciais demonstrativos (evidenciam botões habilitados e desabilitados)
        self.set_states(play=False, play_covered=False, truco=True, accept=False, fold=False)

        # Painel de consulta interativa da parceira (aparece quando ela pergunta "E aí, o que eu faço?")
        self._consult_frame = tk.Frame(
            self,
            bg="#12362A",
            highlightbackground=theme.GOLD_SOFT,
            highlightthickness=1,
            padx=6,
            pady=6,
        )
        self._consult_label = tk.Label(
            self._consult_frame,
            text='Marina: "E aí, o que eu faço agora?"',
            bg="#12362A",
            fg=theme.GOLD_SOFT,
            font=(theme.FONT_FAMILY, 8, "bold"),
            anchor="w",
        )
        self._consult_label.pack(fill="x", pady=(0, 4))

        if on_partner_advice is not None:
            consult_grid = tk.Frame(self._consult_frame, bg="#12362A")
            consult_grid.pack(fill="x")
            options = [
                ("Joga a mais forte", "play_strongest"),
                ("Segura", "hold_back"),
                ("Você decide", "auto"),
                ("Pede Truco!", "call_truco"),
            ]
            self._consult_truco_btn: tk.Button | None = None
            for idx, (lbl, choice) in enumerate(options):
                btn = tk.Button(
                    consult_grid,
                    text=lbl,
                    command=lambda c=choice: on_partner_advice(c),
                    bg=theme.TEAM_US_BG if choice != "call_truco" else "#45260B",
                    fg=theme.GOLD_SOFT if choice == "call_truco" else theme.TEXT_PRIMARY,
                    font=(theme.FONT_FAMILY, 7, "bold"),
                    relief="flat",
                    bd=0,
                    padx=4,
                    pady=4,
                    cursor="hand2",
                )
                btn.grid(row=idx // 2, column=idx % 2, sticky="ew", padx=2, pady=2)
                if choice == "call_truco":
                    self._consult_truco_btn = btn
            consult_grid.columnconfigure(0, weight=1)
            consult_grid.columnconfigure(1, weight=1)

        # Conversa rápida com a parceira
        if on_send_directive is not None:
            tk.Frame(self, bg=theme.PANEL_BORDER, height=1).pack(fill="x", pady=(6, 4))
            dir_row = tk.Frame(self, bg=theme.PANEL_BG)
            dir_row.pack(fill="x")
            for idx, directive in enumerate(PartnerDirective):
                tk.Button(
                    dir_row,
                    text=directive.label,
                    command=lambda d=directive: on_send_directive(d),
                    bg=theme.APP_BG,
                    fg=theme.TEXT_PRIMARY,
                    activebackground=theme.TEAM_US_BG,
                    activeforeground=theme.TEAM_US_COLOR,
                    font=(theme.FONT_FAMILY, 7, "bold"),
                    relief="flat",
                    bd=0,
                    padx=4,
                    pady=3,
                    cursor="hand2",
                ).grid(row=idx // 2, column=idx % 2, sticky="ew", padx=2, pady=2)
            dir_row.columnconfigure(0, weight=1)
            dir_row.columnconfigure(1, weight=1)

        # Barra compacta de sinais para a parceira
        self._partner_sig_var = tk.StringVar(value="Parceira: —")
        tk.Frame(self, bg=theme.PANEL_BORDER, height=1).pack(fill="x", pady=(8, 6))
        tk.Label(
            self,
            textvariable=self._partner_sig_var,
            bg=theme.PANEL_BG,
            fg=theme.TEAM_US_COLOR,
            font=(theme.FONT_FAMILY, 8, "bold"),
            anchor="w",
        ).pack(fill="x", pady=(0, 4))

        if on_send_signal is not None:
            sig_row = tk.Frame(self, bg=theme.PANEL_BG)
            sig_row.pack(fill="x")
            for idx, sig in enumerate((
                TrucoSignal.MAO_CHEIA,
                TrucoSignal.ZAP,
                TrucoSignal.COPAS,
                TrucoSignal.ESPADAS,
                TrucoSignal.OUROS,
                TrucoSignal.TRES,
                TrucoSignal.DOIS,
                TrucoSignal.LIXO,
            )):
                short_lbl = "Mão Cheia" if sig == TrucoSignal.MAO_CHEIA else sig.label.split(" ")[0]
                tk.Button(
                    sig_row,
                    text=short_lbl,
                    command=lambda s=sig: on_send_signal(s),
                    bg=theme.APP_BG,
                    fg=theme.TEXT_PRIMARY,
                    activebackground=theme.TEAM_US_BG,
                    activeforeground=theme.TEAM_US_COLOR,
                    font=(theme.FONT_FAMILY, 7, "bold"),
                    relief="flat",
                    bd=0,
                    padx=4,
                    pady=3,
                    cursor="hand2",
                ).grid(row=idx // 4, column=idx % 4, sticky="ew", padx=2, pady=2)
            for col in range(4):
                sig_row.columnconfigure(col, weight=1)

    def set_partner_signal_text(self, text: str) -> None:
        self._partner_sig_var.set(text)

    def set_partner_consultation(self, active: bool, question: str | None = None, can_truco: bool = False) -> None:
        """Exibe ou oculta o painel de resposta quando a parceira consulta o jogador."""
        if active:
            self._consult_label.configure(text=f'Marina: "{question or "E aí, o que eu faço?"}"')
            if hasattr(self, "_consult_truco_btn") and self._consult_truco_btn is not None:
                self._consult_truco_btn.configure(state="normal" if can_truco else "disabled")
            if not self._consult_frame.winfo_ismapped():
                self._consult_frame.pack(fill="x", pady=(6, 2))
        else:
            if self._consult_frame.winfo_ismapped():
                self._consult_frame.pack_forget()

    def set_states(
        self,
        *,
        play: bool | None = None,
        play_covered: bool | None = None,
        truco: bool | None = None,
        accept: bool | None = None,
        fold: bool | None = None,
    ) -> None:
        """Atualiza o estado visual habilitado/desabilitado de cada controle."""
        if play is not None:
            self.btn_play.set_enabled(play)
        if play_covered is not None:
            self.btn_play_covered.set_enabled(play_covered)
        if truco is not None:
            self.btn_truco.set_enabled(truco)
        if accept is not None:
            self.btn_accept.set_enabled(accept)
        if fold is not None:
            self.btn_fold.set_enabled(fold)

    def set_hint(self, text: str) -> None:
        self._status_var.set(text)

    def set_truco_label(self, label: str) -> None:
        """Atualiza dinamicamente o rótulo do botão de Truco (Truco/Seis/Nove/Doze)."""
        self.btn_truco.configure(text=label)
