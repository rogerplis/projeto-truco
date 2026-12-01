"""Console de depuração interativo integrado à interface Tkinter."""

from __future__ import annotations

import tkinter as tk
from typing import Callable

from truco import theme
from truco.engine.game_state import DebugEvent


class DebugConsole(tk.Frame):
    """Painel de console para acompanhar eventos da engine, regras e decisões da IA."""

    CATEGORY_COLORS: dict[str, str] = {
        "ENGINE": "#38BDF8",
        "RULE": "#FBBF24",
        "AI": "#C084FC",
        "SIGNAL": "#F472B6",
        "STATE": "#34D399",
        "UI": "#94A3B8",
        "CMD": "#F8FAFC",
    }

    def __init__(
        self,
        master: tk.Misc,
        *,
        on_inspect_state: Callable[[], str],
        on_toggle_reveal: Callable[[], bool],
        on_new_match: Callable[[], None],
    ) -> None:
        super().__init__(
            master,
            bg="#0B1114",
            highlightbackground=theme.PANEL_BORDER,
            highlightthickness=1,
            height=175,
        )
        self.pack_propagate(False)

        self._on_inspect_state = on_inspect_state
        self._on_toggle_reveal = on_toggle_reveal
        self._on_new_match = on_new_match

        self._events: list[DebugEvent] = []
        self._active_filter = "ALL"
        self._reveal_active = False

        self._build_ui()

    def _build_ui(self) -> None:
        # Barra de ferramentas do console
        toolbar = tk.Frame(self, bg=theme.SIDEBAR_BG, padx=8, pady=4)
        toolbar.pack(side="top", fill="x")

        tk.Label(
            toolbar,
            text=">_ CONSOLE DE DEPURAÇÃO",
            bg=theme.SIDEBAR_BG,
            fg=theme.GOLD_SOFT,
            font=(theme.FONT_MONO, 9, "bold"),
        ).pack(side="left", padx=(0, 12))

        # Filtros por categoria
        self._filter_buttons: dict[str, tk.Button] = {}
        for cat in ("ALL", "ENGINE", "RULE", "AI", "SIGNAL", "STATE", "UI"):
            btn = tk.Button(
                toolbar,
                text=cat,
                command=lambda c=cat: self.set_filter(c),
                bg=theme.PANEL_ELEVATED if cat == "ALL" else theme.PANEL_BG,
                fg=theme.TEXT_PRIMARY if cat == "ALL" else theme.TEXT_SECONDARY,
                activebackground=theme.PANEL_ELEVATED,
                activeforeground=theme.TEXT_PRIMARY,
                font=(theme.FONT_MONO, 8, "bold"),
                relief="flat",
                bd=0,
                padx=7,
                pady=2,
                cursor="hand2",
            )
            btn.pack(side="left", padx=2)
            self._filter_buttons[cat] = btn

        # Ações rápidas à direita
        self._btn_clear = self._toolbar_action(toolbar, "Limpar", self.clear)
        self._btn_clear.pack(side="right", padx=2)

        self._btn_reveal = self._toolbar_action(toolbar, "Revelar Mãos", self._handle_toggle_reveal)
        self._btn_reveal.pack(side="right", padx=2)

        self._btn_inspect = self._toolbar_action(toolbar, "Inspecionar Estado", self._handle_inspect)
        self._btn_inspect.pack(side="right", padx=2)

        # Área de texto rolável do console
        text_wrap = tk.Frame(self, bg="#0B1114")
        text_wrap.pack(side="top", fill="both", expand=True)

        self._text = tk.Text(
            text_wrap,
            bg="#0B1114",
            fg=theme.TEXT_PRIMARY,
            font=(theme.FONT_MONO, 8),
            relief="flat",
            bd=0,
            wrap="word",
            state="disabled",
            padx=8,
            pady=4,
            highlightthickness=0,
        )
        scrollbar = tk.Scrollbar(text_wrap, orient="vertical", command=self._text.yview)
        self._text.configure(yscrollcommand=scrollbar.set)
        self._text.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        self._text.tag_configure("ts", foreground=theme.TEXT_MUTED)
        for cat, color in self.CATEGORY_COLORS.items():
            self._text.tag_configure(f"cat_{cat}", foreground=color, font=(theme.FONT_MONO, 8, "bold"))
        self._text.tag_configure("body", foreground=theme.TEXT_PRIMARY)

        # Linha de comando interativa
        cmd_bar = tk.Frame(self, bg=theme.PANEL_BG, padx=8, pady=3)
        cmd_bar.pack(side="bottom", fill="x")

        tk.Label(
            cmd_bar,
            text="debug>",
            bg=theme.PANEL_BG,
            fg=theme.GOLD,
            font=(theme.FONT_MONO, 8, "bold"),
        ).pack(side="left", padx=(0, 6))

        self._cmd_var = tk.StringVar()
        entry = tk.Entry(
            cmd_bar,
            textvariable=self._cmd_var,
            bg="#0B1114",
            fg=theme.TEXT_PRIMARY,
            insertbackground=theme.GOLD,
            font=(theme.FONT_MONO, 8),
            relief="flat",
            bd=0,
            highlightthickness=1,
            highlightbackground=theme.PANEL_BORDER,
        )
        entry.pack(side="left", fill="x", expand=True, ipady=2)
        entry.bind("<Return>", self._on_command_submit)

        tk.Label(
            cmd_bar,
            text="comandos: help | state | reveal | new | clear",
            bg=theme.PANEL_BG,
            fg=theme.TEXT_MUTED,
            font=(theme.FONT_MONO, 7),
        ).pack(side="right", padx=(8, 0))

    def _toolbar_action(
        self,
        parent: tk.Misc,
        text: str,
        command: Callable[[], None],
    ) -> tk.Button:
        return tk.Button(
            parent,
            text=text,
            command=command,
            bg=theme.PANEL_ELEVATED,
            fg=theme.TEXT_PRIMARY,
            activebackground=theme.PANEL_BORDER,
            activeforeground=theme.TEXT_PRIMARY,
            font=(theme.FONT_FAMILY, 8, "bold"),
            relief="flat",
            bd=0,
            padx=8,
            pady=2,
            cursor="hand2",
        )

    def log_event(self, event: DebugEvent) -> None:
        """Armazena e exibe um evento estruturado de depuração."""
        self._events.append(event)
        if len(self._events) > 500:
            self._events = self._events[-400:]
        if self._active_filter in ("ALL", event.category):
            self._append_rendered(event)

    def set_filter(self, category: str) -> None:
        """Filtra a visualização por categoria e re-renderiza o buffer."""
        self._active_filter = category
        for cat, btn in self._filter_buttons.items():
            is_sel = cat == category
            btn.configure(
                bg=theme.PANEL_ELEVATED if is_sel else theme.PANEL_BG,
                fg=theme.GOLD_SOFT if is_sel else theme.TEXT_SECONDARY,
            )
        self._rerender_all()

    def clear(self) -> None:
        self._events.clear()
        self._text.configure(state="normal")
        self._text.delete("1.0", "end")
        self._text.configure(state="disabled")

    def _rerender_all(self) -> None:
        self._text.configure(state="normal")
        self._text.delete("1.0", "end")
        self._text.configure(state="disabled")
        for ev in self._events:
            if self._active_filter in ("ALL", ev.category):
                self._append_rendered(ev)

    def _append_rendered(self, event: DebugEvent) -> None:
        self._text.configure(state="normal")
        cat_tag = f"cat_{event.category}" if event.category in self.CATEGORY_COLORS else "body"
        self._text.insert("end", f"[{event.timestamp}] ", "ts")
        self._text.insert("end", f"[{event.category:6s}] ", cat_tag)
        self._text.insert("end", f"{event.message}\n", "body")
        self._text.configure(state="disabled")
        self._text.see("end")

    def _handle_inspect(self) -> None:
        summary = self._on_inspect_state()
        for line in summary.splitlines():
            self.log_event(DebugEvent.create("STATE", line))

    def _handle_toggle_reveal(self) -> None:
        self._reveal_active = self._on_toggle_reveal()
        self._btn_reveal.configure(
            text="Ocultar Mãos" if self._reveal_active else "Revelar Mãos",
            fg=theme.GOLD_SOFT if self._reveal_active else theme.TEXT_PRIMARY,
        )
        self.log_event(
            DebugEvent.create(
                "UI",
                f"Modo depuração: cartas dos bots {'REVELADAS' if self._reveal_active else 'OCULTAS'}.",
            )
        )

    def _on_command_submit(self, _event: tk.Event) -> None:
        raw = self._cmd_var.get().strip()
        self._cmd_var.set("")
        if not raw:
            return
        cmd = raw.lower()
        self.log_event(DebugEvent.create("CMD", f"> {raw}"))

        if cmd == "help":
            self.log_event(
                DebugEvent.create(
                    "CMD",
                    "Comandos: state/hands (inspecionar estado), reveal (mostrar/ocultar cartas), "
                    "new (nova partida), clear (limpar console).",
                )
            )
        elif cmd in ("state", "hands"):
            self._handle_inspect()
        elif cmd == "reveal":
            self._handle_toggle_reveal()
        elif cmd == "new":
            self._on_new_match()
        elif cmd == "clear":
            self.clear()
        else:
            self.log_event(DebugEvent.create("CMD", f"Comando desconhecido: '{raw}'. Digite 'help'."))
