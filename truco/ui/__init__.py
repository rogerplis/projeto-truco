"""Componentes visuais da interface Tkinter do Truco Paulista."""

from truco.ui.debug_console import DebugConsole
from truco.ui.game_controls import GameControls
from truco.ui.game_log import GameLog
from truco.ui.game_table import GameTable
from truco.ui.player_hand import PlayerHandRenderer
from truco.ui.player_seat import PlayerSeatRenderer
from truco.ui.playing_card import PlayingCard, PlayingCardWidget
from truco.ui.score_board import ScoreBoard

__all__ = [
    "DebugConsole",
    "GameControls",
    "GameLog",
    "GameTable",
    "PlayerHandRenderer",
    "PlayerSeatRenderer",
    "PlayingCard",
    "PlayingCardWidget",
    "ScoreBoard",
]
