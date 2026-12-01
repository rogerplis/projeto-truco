"""Componente visual para renderizar a mão de cartas de cada jogador na mesa."""

from __future__ import annotations

import tkinter as tk
from typing import Callable

from truco.models.card import Card
from truco.models.player import SeatPosition
from truco.ui.playing_card import PlayingCard


class PlayerHandRenderer:
    """Desenha mãos de cartas no Canvas da mesa conforme a posição do jogador."""

    def __init__(
        self,
        canvas: tk.Canvas,
        on_human_card_click: Callable[[int, Card], None] | None = None,
        on_human_card_hover: Callable[[int | None], None] | None = None,
    ) -> None:
        self.canvas = canvas
        self.on_human_card_click = on_human_card_click
        self.on_human_card_hover = on_human_card_hover

    def draw_hand(
        self,
        seat: SeatPosition,
        cards: list[Card],
        cx: float,
        cy: float,
        card_width: float,
        *,
        selected_index: int | None = None,
        hovered_index: int | None = None,
    ) -> None:
        """Renderiza a mão do jogador na posição visual especificada."""
        if not cards:
            return

        if seat == SeatPosition.SOUTH:
            self._draw_human_hand(
                cards,
                cx,
                cy,
                card_width,
                selected_index=selected_index,
                hovered_index=hovered_index,
            )
        elif seat == SeatPosition.NORTH:
            self._draw_north_hand(cards, cx, cy, card_width * 0.72)
        else:
            self._draw_side_hand(cards, cx, cy, card_width * 0.68)

    def _draw_human_hand(
        self,
        cards: list[Card],
        cx: float,
        cy: float,
        card_width: float,
        *,
        selected_index: int | None,
        hovered_index: int | None,
    ) -> None:
        count = len(cards)
        # Leve sobreposição elegante entre cartas para parecer um leque real
        step = card_width * 0.86
        total_span = step * (count - 1)
        start_x = cx - total_span / 2.0
        mid = (count - 1) / 2.0

        for idx, card in enumerate(cards):
            x = start_x + idx * step
            # Arco bem sutil para dar naturalidade de cartas na mão
            arch_offset = abs(idx - mid) * 4.0
            is_selected = idx == selected_index
            is_hovered = idx == hovered_index
            lift = 16.0 if is_selected else (7.0 if is_hovered else 0.0)
            y = cy + arch_offset - lift

            tag = f"human_card_{idx}"
            PlayingCard.draw_on_canvas(
                self.canvas,
                card,
                cx=x,
                cy=y,
                width=card_width,
                selected=is_selected,
                hovered=is_hovered,
                shadow=True,
                tags=("human_card", tag),
            )

            self.canvas.tag_bind(
                tag,
                "<Button-1>",
                lambda _e, i=idx, c=card: self._handle_click(i, c),
            )
            self.canvas.tag_bind(
                tag,
                "<Enter>",
                lambda _e, i=idx: self._handle_hover(i),
            )
            self.canvas.tag_bind(
                tag,
                "<Leave>",
                lambda _e: self._handle_hover(None),
            )

    def _draw_north_hand(
        self,
        cards: list[Card],
        cx: float,
        cy: float,
        card_width: float,
    ) -> None:
        count = len(cards)
        any_face_up = any(c.face_up for c in cards)
        # Quando reveladas (Mão de 11 ou modo debug), espalha mais para leitura clara
        step = card_width * (1.08 if any_face_up else 0.58)
        total_span = step * (count - 1)
        start_x = cx - total_span / 2.0

        for idx, card in enumerate(cards):
            x = start_x + idx * step
            PlayingCard.draw_on_canvas(
                self.canvas,
                card,
                cx=x,
                cy=cy,
                width=card_width,
                horizontal=False,
                shadow=True,
                tags=("opponent_card", f"north_card_{idx}"),
            )

    def _draw_side_hand(
        self,
        cards: list[Card],
        cx: float,
        cy: float,
        card_width: float,
    ) -> None:
        count = len(cards)
        step = card_width * 0.52
        total_span = step * (count - 1)
        start_y = cy - total_span / 2.0

        for idx, card in enumerate(cards):
            y = start_y + idx * step
            PlayingCard.draw_on_canvas(
                self.canvas,
                card,
                cx=cx,
                cy=y,
                width=card_width,
                horizontal=True,
                shadow=True,
                tags=("opponent_card", f"side_card_{idx}"),
            )

    def _handle_click(self, index: int, card: Card) -> None:
        if self.on_human_card_click is not None:
            self.on_human_card_click(index, card)

    def _handle_hover(self, index: int | None) -> None:
        if self.on_human_card_hover is not None:
            self.on_human_card_hover(index)
