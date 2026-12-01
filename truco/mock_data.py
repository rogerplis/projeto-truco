"""Dados fictícios para demonstração do protótipo visual de Truco Paulista.

Separados da camada de interface para facilitar a futura substituição pelo motor de jogo.
"""

from __future__ import annotations

from truco.models import Card, Player, SeatPosition, Suit, TableState, Team


def create_demo_table_state() -> TableState:
    """Cria um cenário inicial fictício e visualmente rico para a mesa."""
    team_us = Team(
        team_id="us",
        name="Nós",
        score=0,
        is_human_team=True,
    )
    team_them = Team(
        team_id="them",
        name="Eles",
        score=0,
        is_human_team=False,
    )

    # Vira fictícia: 4 de Copas -> Manilha demonstrativa: 5
    vira_card = Card(rank="4", suit=Suit.HEARTS, face_up=True)
    manilha_rank = "5"

    human_hand = [
        Card(rank="5", suit=Suit.CLUBS, face_up=True, is_manilha=True),   # Zap (demonstrativo)
        Card(rank="3", suit=Suit.SPADES, face_up=True),
        Card(rank="A", suit=Suit.DIAMONDS, face_up=True),
    ]

    hidden_hand_3 = [
        Card(rank="?", suit=Suit.SPADES, face_up=False),
        Card(rank="?", suit=Suit.HEARTS, face_up=False),
        Card(rank="?", suit=Suit.DIAMONDS, face_up=False),
    ]

    hidden_hand_2 = [
        Card(rank="?", suit=Suit.CLUBS, face_up=False),
        Card(rank="?", suit=Suit.HEARTS, face_up=False),
    ]

    players: dict[SeatPosition, Player] = {
        SeatPosition.SOUTH: Player(
            player_id="p1",
            name="Você",
            team=team_us,
            seat=SeatPosition.SOUTH,
            is_human=True,
            is_active=True,
            hand=human_hand,
        ),
        SeatPosition.WEST: Player(
            player_id="p2",
            name="Bruno",
            team=team_them,
            seat=SeatPosition.WEST,
            is_human=False,
            is_active=False,
            hand=list(hidden_hand_3),
        ),
        SeatPosition.NORTH: Player(
            player_id="p3",
            name="Marina (Parceira)",
            team=team_us,
            seat=SeatPosition.NORTH,
            is_human=False,
            is_active=False,
            hand=list(hidden_hand_3),
        ),
        SeatPosition.EAST: Player(
            player_id="p4",
            name="Carlos",
            team=team_them,
            seat=SeatPosition.EAST,
            is_human=False,
            is_active=False,
            hand=list(hidden_hand_3),
        ),
    }

    # Cartas jogadas na mesa (4 posições demonstrativas para validar ausência de sobreposição)
    played_cards: dict[SeatPosition, Card] = {
        SeatPosition.NORTH: Card(rank="2", suit=Suit.HEARTS, face_up=True),
        SeatPosition.WEST: Card(rank="K", suit=Suit.SPADES, face_up=True),
        SeatPosition.EAST: Card(rank="5", suit=Suit.DIAMONDS, face_up=True, is_manilha=True),
        SeatPosition.SOUTH: Card(rank="Q", suit=Suit.CLUBS, face_up=True),
    }

    initial_log = [
        "Partida iniciada (limite: 12 pontos).",
        "Vira revelada: 4♥ — Manilha da mão: 5.",
        "Marina jogou 2♥.",
        "Carlos jogou 5♦ (Manilha).",
        "Bruno jogou K♠.",
        "Adversário pediu Truco! (estado demonstrativo)",
        "Sua vez de agir.",
    ]

    return TableState(
        teams=(team_us, team_them),
        players=players,
        vira=vira_card,
        manilha_rank=manilha_rank,
        current_round=1,
        total_rounds=3,
        max_score=12,
        hand_value_label="Vale 1 ponto",
        played_cards=played_cards,
        round_markers=("us", "pending", "pending"),
        initial_log=initial_log,
    )
