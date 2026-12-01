"""Painel de placar da partida de Truco Paulista."""

from __future__ import annotations

import tkinter as tk

from truco import theme
from truco.engine.ranking import RankingStats
from truco.models.player import Team


class ScoreBoard(tk.Frame):
    """Exibe nomes das duplas, pontuação atual e limite de 12 pontos."""

    def __init__(
        self,
        master: tk.Misc,
        team_us: Team,
        team_them: Team,
        max_score: int = 12,
        hand_value_label: str = "Vale 1 ponto",
    ) -> None:
        super().__init__(
            master,
            bg=theme.PANEL_BG,
            highlightbackground=theme.PANEL_BORDER,
            highlightthickness=1,
            padx=14,
            pady=12,
        )
        self._max_score = max_score
        self._build_ui(team_us, team_them, hand_value_label)

    def _build_ui(self, team_us: Team, team_them: Team, hand_value_label: str) -> None:
        # Cabeçalho
        header = tk.Frame(self, bg=theme.PANEL_BG)
        header.pack(fill="x", pady=(0, 10))

        tk.Label(
            header,
            text="PLACAR",
            bg=theme.PANEL_BG,
            fg=theme.TEXT_SECONDARY,
            font=(theme.FONT_FAMILY, 9, "bold"),
        ).pack(side="left")

        tk.Label(
            header,
            text=f"Limite: {self._max_score} pts",
            bg=theme.PANEL_ELEVATED,
            fg=theme.GOLD_SOFT,
            font=(theme.FONT_FAMILY, 8, "bold"),
            padx=8,
            pady=2,
        ).pack(side="right")

        # Grade de pontuação (Nós x Eles)
        scores_row = tk.Frame(self, bg=theme.PANEL_BG)
        scores_row.pack(fill="x")
        scores_row.columnconfigure(0, weight=1)
        scores_row.columnconfigure(1, weight=0)
        scores_row.columnconfigure(2, weight=1)

        self._us_score_var = tk.StringVar(value=str(team_us.score))
        self._them_score_var = tk.StringVar(value=str(team_them.score))

        self._us_card = self._create_team_box(
            scores_row,
            team_name=team_us.name,
            subtitle="Sua dupla",
            score_var=self._us_score_var,
            accent=theme.TEAM_US_COLOR,
            bg=theme.TEAM_US_BG,
        )
        self._us_card.grid(row=0, column=0, sticky="nsew")

        tk.Label(
            scores_row,
            text="×",
            bg=theme.PANEL_BG,
            fg=theme.TEXT_MUTED,
            font=(theme.FONT_FAMILY, 16, "bold"),
            padx=8,
        ).grid(row=0, column=1)

        self._them_card = self._create_team_box(
            scores_row,
            team_name=team_them.name,
            subtitle="Adversários",
            score_var=self._them_score_var,
            accent=theme.TEAM_THEM_COLOR,
            bg=theme.TEAM_THEM_BG,
        )
        self._them_card.grid(row=0, column=2, sticky="nsew")

        # Rodapé informativo do valor da mão (demonstrativo)
        footer = tk.Frame(self, bg=theme.PANEL_BG)
        footer.pack(fill="x", pady=(10, 0))

        self._hand_value_label = tk.Label(
            footer,
            text=f"Mão atual: {hand_value_label}",
            bg=theme.PANEL_BG,
            fg=theme.TEXT_SECONDARY,
            font=(theme.FONT_FAMILY, 8),
        )
        self._hand_value_label.pack(side="left")

        tk.Label(
            footer,
            text="Meta: 12",
            bg=theme.PANEL_BG,
            fg=theme.TEXT_MUTED,
            font=(theme.FONT_FAMILY, 8),
        ).pack(side="right")

        # Separador e resumo do Ranking de Partidas
        tk.Frame(self, bg=theme.PANEL_BORDER, height=1).pack(fill="x", pady=(8, 6))

        ranking_header = tk.Frame(self, bg=theme.PANEL_BG)
        ranking_header.pack(fill="x")
        tk.Label(
            ranking_header,
            text="RANKING DE PARTIDAS",
            bg=theme.PANEL_BG,
            fg=theme.TEXT_SECONDARY,
            font=(theme.FONT_FAMILY, 8, "bold"),
        ).pack(side="left")

        self._matches_var = tk.StringVar(value="0 partidas")
        tk.Label(
            ranking_header,
            textvariable=self._matches_var,
            bg=theme.PANEL_ELEVATED,
            fg=theme.GOLD_SOFT,
            font=(theme.FONT_FAMILY, 7, "bold"),
            padx=6,
            pady=1,
        ).pack(side="right")

        self._ranking_var = tk.StringVar(value="1º Nós: 0 vit (0%)  |  2º Eles: 0 vit (0%)")
        tk.Label(
            self,
            textvariable=self._ranking_var,
            bg=theme.PANEL_BG,
            fg=theme.TEXT_PRIMARY,
            font=(theme.FONT_FAMILY, 8),
            anchor="w",
        ).pack(fill="x", pady=(4, 0))

    def _create_team_box(
        self,
        parent: tk.Misc,
        *,
        team_name: str,
        subtitle: str,
        score_var: tk.StringVar,
        accent: str,
        bg: str,
    ) -> tk.Frame:
        box = tk.Frame(
            parent,
            bg=bg,
            highlightbackground=accent,
            highlightthickness=1,
            padx=8,
            pady=8,
        )
        tk.Label(
            box,
            text=team_name.upper(),
            bg=bg,
            fg=accent,
            font=(theme.FONT_FAMILY, 9, "bold"),
        ).pack()

        tk.Label(
            box,
            text=subtitle,
            bg=bg,
            fg=theme.TEXT_SECONDARY,
            font=(theme.FONT_FAMILY, 7),
        ).pack()

        tk.Label(
            box,
            textvariable=score_var,
            bg=bg,
            fg=theme.TEXT_PRIMARY,
            font=(theme.FONT_FAMILY, 24, "bold"),
        ).pack(pady=(2, 0))

        tk.Label(
            box,
            text=f"/ {self._max_score}",
            bg=bg,
            fg=theme.TEXT_MUTED,
            font=(theme.FONT_FAMILY, 8),
        ).pack()
        return box

    def update_scores(self, us_score: int, them_score: int, hand_value_label: str | None = None) -> None:
        """Atualiza visualmente os valores do placar (para futura integração)."""
        self._us_score_var.set(str(us_score))
        self._them_score_var.set(str(them_score))
        if hand_value_label is not None:
            self._hand_value_label.configure(text=f"Mão atual: {hand_value_label}")

    def update_ranking(self, stats: RankingStats) -> None:
        """Atualiza o resumo de partidas jogadas e vitórias por dupla."""
        total = stats.matches_played
        self._matches_var.set(f"{total} {'partida' if total == 1 else 'partidas'}")
        standings = stats.standings()
        parts = [
            f"{row['position']}º {row['name']}: {row['wins']} vit ({row['win_rate']:.0f}%)"
            for row in standings
        ]
        self._ranking_var.set("  |  ".join(parts))
