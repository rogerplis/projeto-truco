"""Componente reutilizável de carta de baralho em Tkinter.

Oferece:
- `draw_rounded_rect`: utilitário para formas com cantos arredondados no Canvas.
- `PlayingCard`: renderizador reutilizável de frente/verso (vertical e horizontal) no Canvas.
- `PlayingCardWidget`: widget Tkinter independente encapsulando uma carta.
"""

from __future__ import annotations

import tkinter as tk
from typing import Any

from truco import theme
from truco.models.card import Card


def draw_rounded_rect(
    canvas: tk.Canvas,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    radius: float = 10,
    **kwargs: Any,
) -> int:
    """Desenha um retângulo com cantos arredondados suaves em um Canvas Tkinter."""
    r = max(2.0, min(radius, (x2 - x1) / 2.0, (y2 - y1) / 2.0))
    points = [
        x1 + r, y1,
        x2 - r, y1,
        x2, y1,
        x2, y1 + r,
        x2, y2 - r,
        x2, y2,
        x2 - r, y2,
        x1 + r, y2,
        x1, y2,
        x1, y2 - r,
        x1, y1 + r,
        x1, y1,
    ]
    return canvas.create_polygon(points, smooth=True, splinesteps=16, **kwargs)


class PlayingCard:
    """Renderizador reutilizável de cartas de baralho com proporção real (5:7)."""

    ASPECT_RATIO = 1.4  # height / width

    def __init__(self, card: Card) -> None:
        self.card = card

    @classmethod
    def draw_on_canvas(
        cls,
        canvas: tk.Canvas,
        card: Card,
        cx: float,
        cy: float,
        width: float,
        height: float | None = None,
        *,
        horizontal: bool = False,
        selected: bool = False,
        hovered: bool = False,
        shadow: bool = True,
        tags: tuple[str, ...] | str = (),
    ) -> list[int]:
        """Desenha a carta centralizada em (cx, cy) no canvas informado."""
        if height is None:
            height = width * cls.ASPECT_RATIO

        draw_w, draw_h = (height, width) if horizontal else (width, height)
        x1 = cx - draw_w / 2.0
        y1 = cy - draw_h / 2.0
        x2 = cx + draw_w / 2.0
        y2 = cy + draw_h / 2.0
        radius = max(5.0, min(draw_w, draw_h) * 0.13)

        tag_tuple = (tags,) if isinstance(tags, str) else tuple(tags)
        items: list[int] = []

        # Sombra projetada sobre o feltro
        if shadow:
            offset_y = 6 if (selected or hovered) else 3
            offset_x = 3 if (selected or hovered) else 2
            items.append(
                draw_rounded_rect(
                    canvas,
                    x1 + offset_x,
                    y1 + offset_y,
                    x2 + offset_x,
                    y2 + offset_y,
                    radius=radius,
                    fill=theme.CARD_SHADOW,
                    outline="",
                    tags=tag_tuple,
                )
            )

        if not card.face_up:
            items.extend(
                cls._draw_back(
                    canvas,
                    x1,
                    y1,
                    x2,
                    y2,
                    radius=radius,
                    horizontal=horizontal,
                    tags=tag_tuple,
                )
            )
            return items

        items.extend(
            cls._draw_face(
                canvas,
                card,
                x1,
                y1,
                x2,
                y2,
                radius=radius,
                selected=selected,
                hovered=hovered,
                tags=tag_tuple,
            )
        )
        return items

    @classmethod
    def _draw_face(
        cls,
        canvas: tk.Canvas,
        card: Card,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        *,
        radius: float,
        selected: bool,
        hovered: bool,
        tags: tuple[str, ...],
    ) -> list[int]:
        items: list[int] = []
        w = x2 - x1
        h = y2 - y1

        if selected:
            outline_color = theme.CARD_SELECTED_BORDER
            outline_width = 2.8
        elif hovered:
            outline_color = theme.GOLD_SOFT
            outline_width = 2.0
        elif card.is_manilha:
            outline_color = theme.CARD_MANILHA_BORDER
            outline_width = 2.2
        else:
            outline_color = theme.CARD_FACE_BORDER
            outline_width = 1.2

        # Corpo da carta
        items.append(
            draw_rounded_rect(
                canvas,
                x1,
                y1,
                x2,
                y2,
                radius=radius,
                fill=theme.CARD_FACE_BG,
                outline=outline_color,
                width=outline_width,
                tags=tags,
            )
        )

        # Moldura interna sutil para cartas de manilha
        if card.is_manilha:
            pad = max(3.0, w * 0.06)
            items.append(
                draw_rounded_rect(
                    canvas,
                    x1 + pad,
                    y1 + pad,
                    x2 - pad,
                    y2 - pad,
                    radius=max(3.0, radius * 0.7),
                    fill="",
                    outline="#FDE68A",
                    width=1.0,
                    tags=tags,
                )
            )

        ink = theme.CARD_RED if card.suit.is_red else theme.CARD_BLACK

        rank_font_size = max(9, int(w * 0.22))
        corner_suit_size = max(8, int(w * 0.19))
        center_suit_size = max(18, int(w * 0.48))

        pad_x = max(6.0, w * 0.16)
        pad_y = max(7.0, h * 0.12)

        # Índice superior esquerdo
        items.append(
            canvas.create_text(
                x1 + pad_x,
                y1 + pad_y,
                text=card.rank,
                fill=ink,
                font=(theme.FONT_FAMILY, rank_font_size, "bold"),
                anchor="center",
                tags=tags,
            )
        )
        items.append(
            canvas.create_text(
                x1 + pad_x,
                y1 + pad_y + rank_font_size * 1.12,
                text=card.suit.symbol,
                fill=ink,
                font=(theme.FONT_FAMILY, corner_suit_size),
                anchor="center",
                tags=tags,
            )
        )

        # Índice inferior direito
        items.append(
            canvas.create_text(
                x2 - pad_x,
                y2 - pad_y,
                text=card.rank,
                fill=ink,
                font=(theme.FONT_FAMILY, rank_font_size, "bold"),
                anchor="center",
                tags=tags,
            )
        )
        items.append(
            canvas.create_text(
                x2 - pad_x,
                y2 - pad_y - rank_font_size * 1.12,
                text=card.suit.symbol,
                fill=ink,
                font=(theme.FONT_FAMILY, corner_suit_size),
                anchor="center",
                tags=tags,
            )
        )

        # Naipe central em destaque
        cx = (x1 + x2) / 2.0
        cy = (y1 + y2) / 2.0
        items.append(
            canvas.create_text(
                cx,
                cy,
                text=card.suit.symbol,
                fill=ink,
                font=(theme.FONT_FAMILY, center_suit_size),
                anchor="center",
                tags=tags,
            )
        )

        # Selo discreto de manilha no canto superior direito
        if card.is_manilha:
            badge_size = max(7, int(w * 0.15))
            items.append(
                canvas.create_text(
                    x2 - pad_x * 0.85,
                    y1 + pad_y * 0.95,
                    text="★",
                    fill=theme.CARD_MANILHA_BORDER,
                    font=(theme.FONT_FAMILY, badge_size, "bold"),
                    anchor="center",
                    tags=tags,
                )
            )

        return items

    @classmethod
    def _draw_back(
        cls,
        canvas: tk.Canvas,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        *,
        radius: float,
        horizontal: bool,
        tags: tuple[str, ...],
    ) -> list[int]:
        items: list[int] = []
        w = x2 - x1
        h = y2 - y1

        # Borda externa branca (como baralho clássico)
        items.append(
            draw_rounded_rect(
                canvas,
                x1,
                y1,
                x2,
                y2,
                radius=radius,
                fill=theme.CARD_BACK_OUTER,
                outline="#CBD5E1",
                width=1.0,
                tags=tags,
            )
        )

        margin = max(3.0, min(w, h) * 0.08)
        ix1, iy1, ix2, iy2 = x1 + margin, y1 + margin, x2 - margin, y2 - margin

        # Fundo azul-marinho ornamental
        items.append(
            draw_rounded_rect(
                canvas,
                ix1,
                iy1,
                ix2,
                iy2,
                radius=max(3.0, radius * 0.65),
                fill=theme.CARD_BACK_PRIMARY,
                outline=theme.CARD_BACK_ACCENT,
                width=1.0,
                tags=tags,
            )
        )

        # Moldura interna fina
        inner_pad = max(2.5, min(w, h) * 0.06)
        fx1, fy1, fx2, fy2 = ix1 + inner_pad, iy1 + inner_pad, ix2 - inner_pad, iy2 - inner_pad
        if fx2 > fx1 + 6 and fy2 > fy1 + 6:
            items.append(
                canvas.create_rectangle(
                    fx1,
                    fy1,
                    fx2,
                    fy2,
                    outline=theme.CARD_BACK_PATTERN,
                    width=1.0,
                    tags=tags,
                )
            )

            # Padrão geométrico em losango central
            cx = (fx1 + fx2) / 2.0
            cy = (fy1 + fy2) / 2.0
            dx = (fx2 - fx1) * 0.34
            dy = (fy2 - fy1) * 0.34
            items.append(
                canvas.create_polygon(
                    cx, cy - dy,
                    cx + dx, cy,
                    cx, cy + dy,
                    cx - dx, cy,
                    fill=theme.CARD_BACK_ACCENT,
                    outline=theme.CARD_BACK_PATTERN,
                    width=1.0,
                    tags=tags,
                )
            )
            emblem_size = max(7, int(min(w, h) * 0.22))
            items.append(
                canvas.create_text(
                    cx,
                    cy,
                    text="♦" if not horizontal else "◆",
                    fill=theme.GOLD,
                    font=(theme.FONT_FAMILY, emblem_size),
                    anchor="center",
                    tags=tags,
                )
            )

        return items


class PlayingCardWidget(tk.Canvas):
    """Widget independente para exibir uma única carta fora do Canvas principal."""

    def __init__(
        self,
        master: tk.Misc,
        card: Card,
        card_width: int = 72,
        bg: str = theme.PANEL_BG,
        **kwargs: Any,
    ) -> None:
        card_height = int(card_width * PlayingCard.ASPECT_RATIO)
        pad = 8
        super().__init__(
            master,
            width=card_width + pad * 2,
            height=card_height + pad * 2,
            bg=bg,
            highlightthickness=0,
            bd=0,
            **kwargs,
        )
        self._card = card
        self._card_width = card_width
        self._selected = False
        self.redraw()

    def set_card(self, card: Card, selected: bool = False) -> None:
        self._card = card
        self._selected = selected
        self.redraw()

    def redraw(self) -> None:
        self.delete("all")
        w = int(self["width"])
        h = int(self["height"])
        PlayingCard.draw_on_canvas(
            self,
            self._card,
            cx=w / 2.0,
            cy=h / 2.0,
            width=self._card_width,
            selected=self._selected,
        )
