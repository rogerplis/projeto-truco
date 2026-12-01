"""Painel de histórico de acontecimentos da partida."""

from __future__ import annotations

import tkinter as tk

from truco import theme


class GameLog(tk.Frame):
    """Área de histórico com rolagem para registrar eventos demonstrativos."""

    def __init__(self, master: tk.Misc, initial_messages: list[str] | None = None) -> None:
        super().__init__(
            master,
            bg=theme.PANEL_BG,
            highlightbackground=theme.PANEL_BORDER,
            highlightthickness=1,
            padx=12,
            pady=10,
        )

        tk.Label(
            self,
            text="HISTÓRICO",
            bg=theme.PANEL_BG,
            fg=theme.TEXT_SECONDARY,
            font=(theme.FONT_FAMILY, 9, "bold"),
            anchor="w",
        ).pack(fill="x", pady=(0, 6))

        body = tk.Frame(self, bg=theme.PANEL_BG)
        body.pack(fill="both", expand=True)

        self._text = tk.Text(
            body,
            bg=theme.APP_BG,
            fg=theme.TEXT_PRIMARY,
            font=(theme.FONT_FAMILY, 8),
            relief="flat",
            bd=0,
            wrap="word",
            state="disabled",
            padx=8,
            pady=6,
            width=30,
            height=8,
            highlightthickness=1,
            highlightbackground=theme.PANEL_BORDER,
            insertbackground=theme.TEXT_PRIMARY,
        )
        scrollbar = tk.Scrollbar(body, orient="vertical", command=self._text.yview)
        self._text.configure(yscrollcommand=scrollbar.set)

        self._text.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        self._text.tag_configure("bullet", foreground=theme.GOLD)
        self._text.tag_configure("msg", foreground=theme.TEXT_PRIMARY)

        if initial_messages:
            for msg in initial_messages:
                self.append_message(msg)

    def append_message(self, message: str) -> None:
        """Adiciona uma nova linha ao histórico e rola até o final."""
        self._text.configure(state="normal")
        self._text.insert("end", "› ", "bullet")
        self._text.insert("end", f"{message}\n", "msg")
        self._text.configure(state="disabled")
        self._text.see("end")
