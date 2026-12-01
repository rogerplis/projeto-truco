"""Armazenamento e cálculo do ranking de partidas jogadas e vitórias por dupla."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class MatchHistoryEntry:
    """Resumo de uma partida finalizada."""

    timestamp: str
    winner_team: str  # 'us' ou 'them'
    winner_name: str
    score_us: int
    score_them: int
    hands_played: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "timestamp": self.timestamp,
            "winner_team": self.winner_team,
            "winner_name": self.winner_name,
            "score_us": self.score_us,
            "score_them": self.score_them,
            "hands_played": self.hands_played,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> MatchHistoryEntry:
        return cls(
            timestamp=str(data.get("timestamp", "")),
            winner_team=str(data.get("winner_team", "us")),
            winner_name=str(data.get("winner_name", "Nós")),
            score_us=int(data.get("score_us", 0)),
            score_them=int(data.get("score_them", 0)),
            hands_played=int(data.get("hands_played", 0)),
        )


@dataclass
class RankingStats:
    """Estatísticas agregadas de partidas e vitórias por dupla."""

    matches_played: int = 0
    wins_us: int = 0
    wins_them: int = 0
    recent_matches: list[MatchHistoryEntry] = field(default_factory=list)

    def standings(self) -> list[dict[str, Any]]:
        """Retorna as duplas ordenadas por número de vitórias (ranking)."""
        total = self.matches_played
        entries = [
            {
                "team_id": "us",
                "name": "Nós",
                "wins": self.wins_us,
                "losses": self.wins_them,
                "win_rate": round((self.wins_us / total) * 100, 1) if total > 0 else 0.0,
            },
            {
                "team_id": "them",
                "name": "Eles",
                "wins": self.wins_them,
                "losses": self.wins_us,
                "win_rate": round((self.wins_them / total) * 100, 1) if total > 0 else 0.0,
            },
        ]
        entries.sort(key=lambda item: (-item["wins"], 0 if item["team_id"] == "us" else 1))
        for idx, item in enumerate(entries, start=1):
            item["position"] = idx
        return entries

    def to_dict(self) -> dict[str, Any]:
        return {
            "matches_played": self.matches_played,
            "wins_us": self.wins_us,
            "wins_them": self.wins_them,
            "standings": self.standings(),
            "recent_matches": [m.to_dict() for m in self.recent_matches],
        }


class RankingStore:
    """Gerencia o ranking de partidas com persistência opcional em JSON."""

    MAX_RECENT = 10

    def __init__(self, storage_path: Path | None = None) -> None:
        self._storage_path = storage_path
        self.stats = RankingStats()
        if self._storage_path is not None:
            self.load()

    @classmethod
    def default_project_store(cls) -> RankingStore:
        """Retorna o store padrão persistido em `data/ranking.json` na raiz do projeto."""
        root = Path(__file__).resolve().parent.parent.parent
        return cls(storage_path=root / "data" / "ranking.json")

    def load(self) -> RankingStats:
        """Carrega o ranking do arquivo JSON caso exista."""
        if self._storage_path is None or not self._storage_path.is_file():
            return self.stats
        try:
            raw = json.loads(self._storage_path.read_text(encoding="utf-8"))
            recent = [
                MatchHistoryEntry.from_dict(item)
                for item in raw.get("recent_matches", [])
                if isinstance(item, dict)
            ]
            self.stats = RankingStats(
                matches_played=int(raw.get("matches_played", 0)),
                wins_us=int(raw.get("wins_us", 0)),
                wins_them=int(raw.get("wins_them", 0)),
                recent_matches=recent[: self.MAX_RECENT],
            )
        except (OSError, ValueError, TypeError):
            self.stats = RankingStats()
        return self.stats

    def save(self) -> None:
        """Persiste o ranking no disco quando um caminho está configurado."""
        if self._storage_path is None:
            return
        self._storage_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "matches_played": self.stats.matches_played,
            "wins_us": self.stats.wins_us,
            "wins_them": self.stats.wins_them,
            "recent_matches": [m.to_dict() for m in self.stats.recent_matches],
        }
        self._storage_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def record_match(
        self,
        *,
        winner_team: str,
        score_us: int,
        score_them: int,
        hands_played: int,
    ) -> RankingStats:
        """Registra uma partida finalizada e atualiza o placar de vitórias."""
        self.stats.matches_played += 1
        if winner_team == "us":
            self.stats.wins_us += 1
            winner_name = "Nós"
        else:
            self.stats.wins_them += 1
            winner_name = "Eles"

        entry = MatchHistoryEntry(
            timestamp=datetime.now().strftime("%d/%m %H:%M"),
            winner_team=winner_team,
            winner_name=winner_name,
            score_us=score_us,
            score_them=score_them,
            hands_played=hands_played,
        )
        self.stats.recent_matches.insert(0, entry)
        self.stats.recent_matches = self.stats.recent_matches[: self.MAX_RECENT]
        self.save()
        return self.stats

    def reset(self) -> RankingStats:
        """Zera todas as estatísticas do ranking."""
        self.stats = RankingStats()
        self.save()
        return self.stats

    def to_dict(self) -> dict[str, Any]:
        return self.stats.to_dict()
