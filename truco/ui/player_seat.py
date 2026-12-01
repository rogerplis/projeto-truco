"""Componente visual da placa/assento de cada jogador na mesa."""

from __future__ import annotations

import tkinter as tk

from truco import theme
from truco.models.player import Player
from truco.ui.playing_card import draw_rounded_rect


class PlayerSeatRenderer:
    """Desenha a placa de identificação do jogador (nome, dupla, turno ativo e cartas)."""

    def __init__(self, canvas: tk.Canvas) -> None:
        self.canvas = canvas

    def draw_seat(
        self,
        player: Player,
        cx: float,
        cy: float,
        scale: float = 1.0,
    ) -> None:
        """Renderiza a placa do jogador centralizada em (cx, cy)."""
        w = max(124.0, min(176.0, 158.0 * scale))
        h = max(44.0, min(58.0, 52.0 * scale))
        x1 = cx - w / 2.0
        y1 = cy - h / 2.0
        x2 = cx + w / 2.0
        y2 = cy + h / 2.0

        team_color = theme.TEAM_US_COLOR if player.team.is_human_team else theme.TEAM_THEM_COLOR
        team_bg = theme.TEAM_US_BG if player.team.is_human_team else theme.TEAM_THEM_BG

        # Aura externa quando o jogador está ativo na rodada
        if player.is_active:
            draw_rounded_rect(
                self.canvas,
                x1 - 3,
                y1 - 3,
                x2 + 3,
                y2 + 3,
                radius=13,
                fill="",
                outline=theme.ACTIVE_GLOW,
                width=2.2,
                tags=("seat", f"seat_{player.player_id}"),
            )

        # Cartão principal da placa
        border_color = theme.ACTIVE_GLOW if player.is_active else theme.PANEL_BORDER
        draw_rounded_rect(
            self.canvas,
            x1,
            y1,
            x2,
            y2,
            radius=10,
            fill=theme.PANEL_BG,
            outline=border_color,
            width=1.6 if player.is_active else 1.1,
            tags=("seat", f"seat_{player.player_id}"),
        )

        # Faixa lateral com a cor da dupla
        draw_rounded_rect(
            self.canvas,
            x1 + 4,
            y1 + 6,
            x1 + 9,
            y2 - 6,
            radius=3,
            fill=team_color,
            outline="",
            tags=("seat", f"seat_{player.player_id}"),
        )

        name_font = max(9, int(10 * scale))
        meta_font = max(7, int(8 * scale))

        # Nome do jogador
        self.canvas.create_text(
            x1 + 16,
            y1 + h * 0.32,
            text=player.name,
            fill=theme.TEXT_PRIMARY,
            font=(theme.FONT_FAMILY, name_font, "bold"),
            anchor="w",
            tags=("seat", f"seat_{player.player_id}"),
        )

        # Tag da dupla (Nós / Eles)
        badge_x1 = x1 + 16
        badge_y1 = y1 + h * 0.56
        badge_x2 = badge_x1 + max(36.0, 40.0 * scale)
        badge_y2 = y2 - 6
        draw_rounded_rect(
            self.canvas,
            badge_x1,
            badge_y1,
            badge_x2,
            badge_y2,
            radius=5,
            fill=team_bg,
            outline=team_color,
            width=0.9,
            tags=("seat", f"seat_{player.player_id}"),
        )
        self.canvas.create_text(
            (badge_x1 + badge_x2) / 2.0,
            (badge_y1 + badge_y2) / 2.0,
            text=player.team.name,
            fill=team_color,
            font=(theme.FONT_FAMILY, meta_font, "bold"),
            anchor="center",
            tags=("seat", f"seat_{player.player_id}"),
        )

        # Indicador visual da quantidade de cartas na mão
        cards_label = f"▯ {player.card_count}"
        self.canvas.create_text(
            x2 - 10,
            (badge_y1 + badge_y2) / 2.0,
            text=cards_label,
            fill=theme.TEXT_SECONDARY,
            font=(theme.FONT_FAMILY, meta_font, "bold"),
            anchor="e",
            tags=("seat", f"seat_{player.player_id}"),
        )

        # Indicador de jogador ativo no canto superior direito da placa
        if player.is_active:
            self.canvas.create_text(
                x2 - 10,
                y1 + h * 0.30,
                text="● VEZ",
                fill=theme.ACTIVE_GLOW,
                font=(theme.FONT_FAMILY, meta_font, "bold"),
                anchor="e",
                tags=("seat", f"seat_{player.player_id}"),
            )
