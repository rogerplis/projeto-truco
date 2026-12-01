"""Regras puras do Truco Paulista (hierarquia de cartas, manilhas, vazas e apostas)."""

from __future__ import annotations

from truco.models.card import Card, Suit
from truco.models.player import SeatPosition

# Ordem crescente de força no baralho limpo de 40 cartas do Truco Paulista
BASE_RANKS: tuple[str, ...] = ("4", "5", "6", "7", "Q", "J", "K", "A", "2", "3")

# Ordem crescente de força dos naipes para manilhas: Ouros < Espadas < Copas < Paus (Zap)
SUIT_MANILHA_ORDER: tuple[Suit, ...] = (
    Suit.DIAMONDS,
    Suit.SPADES,
    Suit.HEARTS,
    Suit.CLUBS,
)

# Progressão oficial de apostas do Truco Paulista
TRUCO_STEPS: tuple[int, ...] = (1, 3, 6, 9, 12)

TRUCO_LABELS: dict[int, str] = {
    3: "Pedir Truco (3)",
    6: "Pedir Seis (6)",
    9: "Pedir Nove (9)",
    12: "Pedir Doze (12)",
}

TRUCO_CALL_NAMES: dict[int, str] = {
    3: "Truco",
    6: "Seis",
    9: "Nove",
    12: "Doze",
}


def get_manilha_rank(vira: Card) -> str:
    """Retorna o valor da manilha da mão (próxima carta no ciclo após a Vira)."""
    idx = BASE_RANKS.index(vira.rank)
    return BASE_RANKS[(idx + 1) % len(BASE_RANKS)]


def card_strength(card: Card, manilha_rank: str) -> int:
    """Calcula a força numérica absoluta de uma carta na mão atual.

    - Carta jogada coberta (escondida): -1 (perde para qualquer carta aberta)
    - Cartas comuns: 0..9 (4=0 até 3=9)
    - Manilhas: 10..13 (Ouros=10, Espadas=11, Copas=12, Paus/Zap=13)
    """
    if card.covered:
        return -1
    if card.rank == manilha_rank:
        return len(BASE_RANKS) + SUIT_MANILHA_ORDER.index(card.suit)
    return BASE_RANKS.index(card.rank)


def next_truco_value(current_value: int) -> int | None:
    """Retorna o próximo degrau de aposta ou None se já estiver no máximo (12)."""
    if current_value not in TRUCO_STEPS:
        return None
    idx = TRUCO_STEPS.index(current_value)
    if idx + 1 >= len(TRUCO_STEPS):
        return None
    return TRUCO_STEPS[idx + 1]


def truco_label_for_value(next_value: int | None) -> str:
    """Retorna o rótulo de botão correspondente ao próximo valor de aposta."""
    if next_value is None:
        return "Aposta Máxima"
    return TRUCO_LABELS.get(next_value, f"Pedir {next_value}")


def seat_team_id(seat: SeatPosition) -> str:
    """Mapeia assento lógico para sua dupla ('us' = Sul/Norte, 'them' = Oeste/Leste)."""
    if seat in (SeatPosition.SOUTH, SeatPosition.NORTH):
        return "us"
    return "them"


def evaluate_trick(
    played_cards: dict[SeatPosition, Card],
    manilha_rank: str,
) -> tuple[str, SeatPosition | None, int]:
    """Avalia uma vaza completa de 4 cartas.

    Retorna: (winner_team_id, winning_seat, best_strength)
    - Se houver empate entre cartas máximas de duplas opostas, retorna ('tie', None, best_strength).
    - Se o empate for entre parceiros da mesma dupla, a dupla vence (mantendo o primeiro assento vencedor).
    """
    if not played_cards:
        raise ValueError("Nenhuma carta jogada para avaliar a vaza.")

    scored = [
        (seat, card, card_strength(card, manilha_rank))
        for seat, card in played_cards.items()
    ]
    best_strength = max(strength for _, _, strength in scored)
    top_entries = [(seat, card) for seat, card, strength in scored if strength == best_strength]

    winning_teams = {seat_team_id(seat) for seat, _ in top_entries}
    if len(winning_teams) > 1:
        return ("tie", None, best_strength)

    winner_seat = top_entries[0][0]
    return (seat_team_id(winner_seat), winner_seat, best_strength)


def resolve_hand_winner(trick_winners: list[str]) -> str | None:
    """Determina o vencedor da mão segundo as regras de cangada do Truco Paulista.

    `trick_winners` contém elementos em {'us', 'them', 'tie'}.
    Retorna:
    - 'us' ou 'them' se a mão já tem vencedor definido
    - 'tie' se as 3 vazas empataram (ninguém pontua)
    - None se a mão ainda precisa continuar
    """
    n = len(trick_winners)
    if n < 2:
        return None

    r1, r2 = trick_winners[0], trick_winners[1]

    if n == 2:
        # 2 vitórias seguidas
        if r1 == r2 and r1 in ("us", "them"):
            return r1
        # Empate na 1ª: quem ganha a 2ª leva a mão
        if r1 == "tie" and r2 in ("us", "them"):
            return r2
        # Empate na 2ª: quem ganhou a 1ª leva a mão
        if r2 == "tie" and r1 in ("us", "them"):
            return r1
        # 1 vitória de cada lado OU empate duplo -> vai para a 3ª vaza
        return None

    # 3ª vaza decidida
    r3 = trick_winners[2]
    if r3 in ("us", "them"):
        return r3
    # Empate na 3ª vaza: ganha quem levou a 1ª; se todas empataram -> 'tie'
    if r1 in ("us", "them"):
        return r1
    return "tie"
