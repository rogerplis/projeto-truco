"""Sistema clássico de sinais (gestos) entre parceiros no Truco Paulista.

Suporta múltiplos sinais na mesma mão (ex: Manilha + Três) e o sinal de Mão Cheia (2+ manilhas).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from truco.engine.rules import card_strength
from truco.models.card import Card


class TrucoSignal(Enum):
    """Sinais tradicionais usados entre parceiros no Truco Paulista."""

    MAO_CHEIA = ("mao_cheia", "Mão cheia (2+ Manilhas)", "🤩", "Bochechas cheias", 14)
    ZAP = ("zap", "Zap (♣)", "😉", "Piscou o olho", 13)
    COPAS = ("copas", "Copas (♥)", "🤨", "Levantou a sobrancelha", 12)
    ESPADAS = ("espadas", "Espadas (♠)", "👅", "Mostrou a língua", 11)
    OUROS = ("ouros", "Ouros (♦)", "😗", "Fez bico", 10)
    TRES = ("tres", "Três (3)", "👂", "Mexeu a orelha", 9)
    DOIS = ("dois", "Dois (2)", "🤷", "Deu de ombros", 8)
    LIXO = ("lixo", "Mão fraca", "😑", "Fechou os olhos", 0)

    def __init__(
        self,
        code: str,
        label: str,
        icon: str,
        gesture: str,
        implied_strength: int,
    ) -> None:
        self.code = code
        self.label = label
        self.icon = icon
        self.gesture = gesture
        self.implied_strength = implied_strength

    @classmethod
    def from_code(cls, code: str) -> TrucoSignal:
        normalized = code.strip().lower()
        for sig in cls:
            if sig.code == normalized:
                return sig
        raise ValueError(f"Sinal desconhecido: '{code}'")

    def to_dict(self) -> dict[str, object]:
        return {
            "code": self.code,
            "label": self.label,
            "icon": self.icon,
            "gesture": self.gesture,
            "implied_strength": self.implied_strength,
        }


@dataclass(frozen=True)
class SignalEvent:
    """Sinal enviado por um jogador durante a mão atual."""

    sender_seat: str
    sender_name: str
    team_id: str
    signal: TrucoSignal

    def to_dict(self) -> dict[str, object]:
        return {
            "sender_seat": self.sender_seat,
            "sender_name": self.sender_name,
            "team_id": self.team_id,
            "code": self.signal.code,
            "label": self.signal.label,
            "icon": self.signal.icon,
            "gesture": self.signal.gesture,
            "implied_strength": self.signal.implied_strength,
        }


def _signal_for_manilha_strength(strength: int) -> TrucoSignal:
    if strength == 13:
        return TrucoSignal.ZAP
    if strength == 12:
        return TrucoSignal.COPAS
    if strength == 11:
        return TrucoSignal.ESPADAS
    return TrucoSignal.OUROS


def infer_honest_signals(hand: list[Card], manilha_rank: str) -> list[TrucoSignal]:
    """Infere um ou mais sinais honestos representando as cartas fortes da mão.

    Regras:
    - 2 ou mais manilhas -> `MAO_CHEIA` (+ `TRES` ou `DOIS` se a outra carta for forte).
    - 1 manilha -> sinal da manilha (`ZAP`/`COPAS`/`ESPADAS`/`OUROS`) + `TRES` (ou `DOIS`) se houver.
    - Sem manilha -> `TRES` (+ `DOIS` se tiver ambos), ou apenas `DOIS`, ou `LIXO`.
    """
    if not hand:
        return [TrucoSignal.LIXO]

    strengths = sorted((card_strength(c, manilha_rank) for c in hand), reverse=True)
    manilhas = [s for s in strengths if s >= 10]
    has_three = 9 in strengths
    has_two = 8 in strengths

    signals: list[TrucoSignal] = []

    if len(manilhas) >= 2:
        signals.append(TrucoSignal.MAO_CHEIA)
        if has_three:
            signals.append(TrucoSignal.TRES)
        elif has_two:
            signals.append(TrucoSignal.DOIS)
        return signals

    if len(manilhas) == 1:
        signals.append(_signal_for_manilha_strength(manilhas[0]))
        if has_three:
            signals.append(TrucoSignal.TRES)
        elif has_two:
            signals.append(TrucoSignal.DOIS)
        return signals

    if has_three:
        signals.append(TrucoSignal.TRES)
        if has_two:
            signals.append(TrucoSignal.DOIS)
        return signals

    if has_two:
        return [TrucoSignal.DOIS]

    return [TrucoSignal.LIXO]


def infer_honest_signal(hand: list[Card], manilha_rank: str) -> TrucoSignal:
    """Compatibilidade: retorna o sinal principal da mão."""
    return infer_honest_signals(hand, manilha_rank)[0]


class PartnerDirective(Enum):
    """Comandos de conversa tática enviados ao parceiro durante a mão."""

    PLAY_STRONGEST = (
        "play_strongest",
        "Jogue a mais forte",
        "⚡",
        "Beleza, vou descer minha carta mais forte!",
        True,
    )
    HOLD_BACK = (
        "hold_back",
        "Segure",
        "✋",
        "Pode deixar, vou segurar as cartas fortes!",
        True,
    )
    NO_TRUCO = (
        "no_truco",
        "Não truque",
        "🚫",
        "Combinado, não vou pedir Truco nesta mão.",
        False,
    )
    NO_RETRUCO = (
        "no_retruco",
        "Não peça retruco",
        "🤝",
        "Fechado, não peço retruco sem te consultar.",
        False,
    )

    def __init__(
        self,
        code: str,
        label: str,
        icon: str,
        reply: str,
        is_play_order: bool,
    ) -> None:
        self.code = code
        self.label = label
        self.icon = icon
        self.reply = reply
        self.is_play_order = is_play_order

    @classmethod
    def from_code(cls, code: str) -> PartnerDirective:
        normalized = code.strip().lower()
        for directive in cls:
            if directive.code == normalized:
                return directive
        raise ValueError(f"Comando ao parceiro desconhecido: '{code}'")

    def to_dict(self) -> dict[str, object]:
        return {
            "code": self.code,
            "label": self.label,
            "icon": self.icon,
            "reply": self.reply,
            "is_play_order": self.is_play_order,
        }

