"""Mesa oval responsiva de Truco Paulista com feltro, jogadores, mãos e área central."""

from __future__ import annotations

import tkinter as tk
from typing import Callable

from truco import theme
from truco.models.card import Card
from truco.models.player import SeatPosition, TableState
from truco.ui.player_hand import PlayerHandRenderer
from truco.ui.player_seat import PlayerSeatRenderer
from truco.ui.playing_card import PlayingCard, draw_rounded_rect


class GameTable(tk.Canvas):
    """Canvas responsivo que desenha toda a mesa de carteado centralizada."""

    def __init__(
        self,
        master: tk.Misc,
        state: TableState,
        on_card_selected: Callable[[int | None, Card | None], None] | None = None,
    ) -> None:
        super().__init__(
            master,
            bg=theme.APP_BG,
            highlightthickness=0,
            bd=0,
        )
        self.state = state
        self.on_card_selected = on_card_selected

        self._selected_card_index: int | None = None
        self._hovered_card_index: int | None = None

        self.seat_renderer = PlayerSeatRenderer(self)
        self.hand_renderer = PlayerHandRenderer(
            self,
            on_human_card_click=self._on_human_card_click,
            on_human_card_hover=self._on_human_card_hover,
        )

        self.bind("<Configure>", self._on_resize)

    @property
    def selected_card_index(self) -> int | None:
        return self._selected_card_index

    def clear_selection(self) -> None:
        """Remove a seleção visual da carta atual."""
        self._selected_card_index = None
        self.redraw()

    def set_state(self, state: TableState) -> None:
        """Atualiza o estado visual da mesa e redesenha."""
        self.state = state
        self._selected_card_index = None
        self._hovered_card_index = None
        self.redraw()

    def _on_resize(self, _event: tk.Event) -> None:
        self.redraw()

    def _on_human_card_click(self, index: int, card: Card) -> None:
        if self._selected_card_index == index:
            self._selected_card_index = None
            selected_card = None
        else:
            self._selected_card_index = index
            selected_card = card

        self.redraw()
        if self.on_card_selected is not None:
            self.on_card_selected(self._selected_card_index, selected_card)

    def _on_human_card_hover(self, index: int | None) -> None:
        if self._hovered_card_index == index:
            return
        self._hovered_card_index = index
        self.configure(cursor="hand2" if index is not None else "")
        self.redraw()

    def redraw(self) -> None:
        """Redesenha todos os elementos da mesa de forma proporcional ao tamanho atual."""
        self.delete("all")

        w = max(self.winfo_width(), 640)
        h = max(self.winfo_height(), 480)
        cx = w / 2.0
        cy = h / 2.0

        # Dimensões proporcionais da mesa quadrada centralizada
        rx = min(w * 0.36, h * 0.45)
        ry = min(h * 0.39, rx * 0.92)
        rail = max(14.0, min(rx, ry) * 0.085)
        frx = rx - rail
        fry = ry - rail
        scale = max(0.76, min(1.18, min(w / 920.0, h / 680.0)))

        self._draw_square_table(cx, cy, rx, ry, rail)
        self._draw_central_area(cx, cy, frx, fry, scale)
        self._draw_players_and_hands(cx, cy, rx, ry, frx, fry, scale)

    def _draw_square_table(
        self,
        cx: float,
        cy: float,
        rx: float,
        ry: float,
        rail: float,
    ) -> None:
        outer_r = max(18.0, min(rx, ry) * 0.11)
        inner_r = max(12.0, outer_r - 6.0)

        # Sombra projetada da mesa no ambiente
        draw_rounded_rect(
            self,
            cx - rx - 8,
            cy - ry + 6,
            cx + rx + 8,
            cy + ry + 16,
            radius=outer_r + 4,
            fill="#070C0E",
            outline="",
        )

        # Borda externa de madeira escura
        draw_rounded_rect(
            self,
            cx - rx,
            cy - ry,
            cx + rx,
            cy + ry,
            radius=outer_r,
            fill=theme.WOOD_OUTER,
            outline="#1C1009",
            width=2.0,
        )

        # Corpo principal da borda de madeira
        draw_rounded_rect(
            self,
            cx - rx + 4,
            cy - ry + 4,
            cx + rx - 4,
            cy + ry - 4,
            radius=outer_r - 2,
            fill=theme.WOOD_MAIN,
            outline=theme.WOOD_HIGHLIGHT,
            width=1.5,
        )

        # Friso interno antes do feltro
        draw_rounded_rect(
            self,
            cx - rx + rail - 3,
            cy - ry + rail - 3,
            cx + rx - rail + 3,
            cy + ry - rail + 3,
            radius=inner_r + 2,
            fill=theme.WOOD_INNER_TRIM,
            outline="",
        )

        # Feltro verde em camadas concêntricas
        frx = rx - rail
        fry = ry - rail
        draw_rounded_rect(
            self,
            cx - frx,
            cy - fry,
            cx + frx,
            cy + fry,
            radius=inner_r,
            fill=theme.FELT_OUTER,
            outline="",
        )
        draw_rounded_rect(
            self,
            cx - frx * 0.92,
            cy - fry * 0.92,
            cx + frx * 0.92,
            cy + fry * 0.92,
            radius=inner_r,
            fill=theme.FELT_MAIN,
            outline="",
        )
        draw_rounded_rect(
            self,
            cx - frx * 0.68,
            cy - fry * 0.66,
            cx + frx * 0.68,
            cy + fry * 0.66,
            radius=inner_r,
            fill=theme.FELT_CENTER,
            outline="",
        )

        # Filete dourado clássico acompanhando a mesa quadrada
        draw_rounded_rect(
            self,
            cx - frx * 0.90,
            cy - fry * 0.90,
            cx + frx * 0.90,
            cy + fry * 0.90,
            radius=max(8.0, inner_r - 2),
            fill="",
            outline=theme.FELT_LINE,
            width=1.2,
            dash=(6, 4),
        )

    def _draw_central_area(
        self,
        cx: float,
        cy: float,
        frx: float,
        fry: float,
        scale: float,
    ) -> None:
        base_cw = max(48.0, min(74.0, min(frx * 0.21, fry * 0.30)))
        played_cw = base_cw * 0.84
        played_ch = played_cw * PlayingCard.ASPECT_RATIO

        # 1. Indicador da rodada atual (acima da zona de cartas jogadas)
        self._draw_round_indicator(cx, cy - fry * 0.48, scale)

        # 2. Zona retangular horizontal das 4 cartas jogadas (sem invadir mãos Norte e Sul)
        cross_x = cx
        cross_y = cy + fry * 0.03
        step_x = played_cw * 1.24
        offset_y = played_ch * 0.16

        # Retângulo horizontal de carteado
        box_half_w = step_x * 1.5 + played_cw * 0.68
        box_half_h = played_ch * 0.5 + offset_y + 10.0
        draw_rounded_rect(
            self,
            cross_x - box_half_w,
            cross_y - box_half_h,
            cross_x + box_half_w,
            cross_y + box_half_h,
            radius=16,
            fill="",
            outline="#298C5D",
            width=1.2,
        )

        played_slots: dict[SeatPosition, tuple[float, float]] = {
            SeatPosition.WEST: (cross_x - step_x * 1.5, cross_y),
            SeatPosition.NORTH: (cross_x - step_x * 0.5, cross_y - offset_y),
            SeatPosition.SOUTH: (cross_x + step_x * 0.5, cross_y + offset_y),
            SeatPosition.EAST: (cross_x + step_x * 1.5, cross_y),
        }

        for seat in (SeatPosition.NORTH, SeatPosition.WEST, SeatPosition.EAST, SeatPosition.SOUTH):
            sx, sy = played_slots[seat]
            card = self.state.played_card_at_visual_seat(seat)
            if card is not None:
                PlayingCard.draw_on_canvas(
                    self,
                    card,
                    cx=sx,
                    cy=sy,
                    width=played_cw,
                    shadow=True,
                    tags=("played_card", f"played_{seat.value}"),
                )
            else:
                # Espaço reservado caso o jogador ainda não tenha jogado
                draw_rounded_rect(
                    self,
                    sx - played_cw / 2.0,
                    sy - played_ch / 2.0,
                    sx + played_cw / 2.0,
                    sy + played_ch / 2.0,
                    radius=7,
                    fill="",
                    outline="#2D8B5E",
                    width=1.0,
                    dash=(3, 3),
                )

        # 3. Monte + Carta Vira + Manilha no canto superior direito da mesa quadrada
        vira_x = cx + frx * 0.66
        vira_y = cy - fry * 0.62
        self._draw_vira_and_manilha(vira_x, vira_y, base_cw * 0.68, scale * 0.88)

    def _draw_round_indicator(self, cx: float, cy: float, scale: float) -> None:
        pill_w = max(170.0, 206.0 * scale)
        pill_h = max(24.0, 28.0 * scale)
        draw_rounded_rect(
            self,
            cx - pill_w / 2.0,
            cy - pill_h / 2.0,
            cx + pill_w / 2.0,
            cy + pill_h / 2.0,
            radius=pill_h / 2.0,
            fill="#103E28",
            outline=theme.FELT_LINE,
            width=1.0,
        )

        font_size = max(8, int(9 * scale))
        self.create_text(
            cx - pill_w * 0.14,
            cy,
            text=f"RODADA {self.state.current_round}/{self.state.total_rounds}",
            fill=theme.TEXT_PRIMARY,
            font=(theme.FONT_FAMILY, font_size, "bold"),
            anchor="center",
        )

        # Marcadores visuais das 3 vazas da mão
        dot_r = max(3.5, 4.5 * scale)
        start_x = cx + pill_w * 0.18
        spacing = dot_r * 3.1
        color_map = {
            "us": theme.TEAM_US_COLOR,
            "them": theme.TEAM_THEM_COLOR,
            "tie": theme.GOLD,
            "pending": "#2E6A4C",
        }
        for idx, marker in enumerate(self.state.round_markers):
            dx = start_x + idx * spacing
            fill_color = color_map.get(marker, "#2E6A4C")
            self.create_oval(
                dx - dot_r,
                cy - dot_r,
                dx + dot_r,
                cy + dot_r,
                fill=fill_color,
                outline=theme.TEXT_PRIMARY if marker != "pending" else "#4C8C6B",
                width=1.0,
            )

    def _draw_vira_and_manilha(
        self,
        cx: float,
        cy: float,
        card_w: float,
        scale: float,
    ) -> None:
        card_h = card_w * PlayingCard.ASPECT_RATIO
        label_font = max(7, int(8 * scale))

        # Rótulo "VIRA" acima da carta
        self.create_text(
            cx,
            cy - card_h / 2.0 - 11,
            text="VIRA",
            fill=theme.GOLD_SOFT,
            font=(theme.FONT_FAMILY, label_font, "bold"),
            anchor="center",
        )

        # Monte de cartas virado para baixo sob a vira (efeito de baralho real)
        deck_card = Card(rank="?", suit=self.state.vira.suit, face_up=False)
        PlayingCard.draw_on_canvas(
            self,
            deck_card,
            cx=cx - card_w * 0.22,
            cy=cy + 4,
            width=card_w * 0.94,
            shadow=True,
            tags=("deck_stack",),
        )

        # Carta Vira exposta
        PlayingCard.draw_on_canvas(
            self,
            self.state.vira,
            cx=cx + card_w * 0.14,
            cy=cy,
            width=card_w,
            shadow=True,
            tags=("vira_card",),
        )

        # Badge de identificação da Manilha abaixo da Vira
        badge_w = max(92.0, 112.0 * scale)
        badge_h = max(32.0, 38.0 * scale)
        by = cy + card_h / 2.0 + badge_h / 2.0 + 10
        draw_rounded_rect(
            self,
            cx - badge_w / 2.0,
            by - badge_h / 2.0,
            cx + badge_w / 2.0,
            by + badge_h / 2.0,
            radius=8,
            fill="#113624",
            outline=theme.GOLD,
            width=1.2,
        )
        self.create_text(
            cx,
            by - badge_h * 0.20,
            text=f"★ MANILHA: {self.state.manilha_rank}",
            fill=theme.GOLD_SOFT,
            font=(theme.FONT_FAMILY, max(8, int(8.5 * scale)), "bold"),
            anchor="center",
        )
        self.create_text(
            cx,
            by + badge_h * 0.22,
            text="♣  ♥  ♠  ♦",
            fill=theme.TEXT_SECONDARY,
            font=(theme.FONT_FAMILY, max(7, int(8 * scale))),
            anchor="center",
        )

    def _draw_players_and_hands(
        self,
        cx: float,
        cy: float,
        rx: float,
        ry: float,
        frx: float,
        fry: float,
        scale: float,
    ) -> None:
        base_cw = max(50.0, min(76.0, min(frx * 0.22, fry * 0.31)))

        # Posições das mãos (dentro da área do feltro, relativas ao jogador humano no Sul)
        hand_positions: dict[SeatPosition, tuple[float, float]] = {
            SeatPosition.SOUTH: (cx, cy + fry * 0.72),
            SeatPosition.NORTH: (cx, cy - fry * 0.73),
            SeatPosition.WEST: (cx - frx * 0.77, cy),
            SeatPosition.EAST: (cx + frx * 0.77, cy),
        }

        # Posições das placas dos jogadores (adversários nas pontas esquerda e direita do oval)
        seat_positions: dict[SeatPosition, tuple[float, float]] = {
            SeatPosition.NORTH: (cx, cy - ry - 26 * scale),
            SeatPosition.SOUTH: (cx, cy + ry + 26 * scale),
            SeatPosition.WEST: (cx - rx - 18 * scale, cy),
            SeatPosition.EAST: (cx + rx + 18 * scale, cy),
        }

        for seat in SeatPosition.clockwise_order():
            player = self.state.player_at_visual_seat(seat)
            hx, hy = hand_positions[seat]
            self.hand_renderer.draw_hand(
                seat=seat,
                cards=player.hand,
                cx=hx,
                cy=hy,
                card_width=base_cw,
                selected_index=self._selected_card_index if seat == SeatPosition.SOUTH else None,
                hovered_index=self._hovered_card_index if seat == SeatPosition.SOUTH else None,
            )

            sx, sy = seat_positions[seat]
            # Garante que as placas laterais nunca saiam dos limites horizontais da janela
            w = max(self.winfo_width(), 640)
            margin_x = max(72.0, 92.0 * scale)
            sx = max(margin_x, min(w - margin_x, sx))
            self.seat_renderer.draw_seat(player, sx, sy, scale=scale)
