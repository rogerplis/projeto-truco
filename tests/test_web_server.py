"""Testes automatizados para o servidor HTTP e sessão web do Truco Paulista."""

from __future__ import annotations

import json
import threading
import unittest
from urllib import request

from truco.engine import RankingStore
from truco.web.server import TrucoHTTPServer


class TestTrucoWebServer(unittest.TestCase):
    def setUp(self) -> None:
        self.server = TrucoHTTPServer(("127.0.0.1", 0), seed=15, ranking_store=RankingStore())
        self.port = self.server.server_address[1]
        self.base_url = f"http://127.0.0.1:{self.port}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def _get(self, path: str) -> tuple[int, str]:
        with request.urlopen(f"{self.base_url}{path}") as resp:
            return resp.status, resp.read().decode("utf-8")

    def _post_json(self, path: str, payload: dict | None = None) -> tuple[int, dict]:
        data = json.dumps(payload or {}).encode("utf-8")
        req = request.Request(
            f"{self.base_url}{path}",
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with request.urlopen(req) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))

    def test_static_assets_served(self) -> None:
        status, html = self._get("/")
        self.assertEqual(status, 200)
        self.assertIn("TRUCO PAULISTA", html)

        status_css, css = self._get("/static/styles.css")
        self.assertEqual(status_css, 200)
        self.assertIn(".oval-table", css)

        status_js, js = self._get("/static/app.js")
        self.assertEqual(status_js, 200)
        self.assertIn("/api/state", js)

    def test_api_state_play_and_bot_step_counter_clockwise(self) -> None:
        status, state = self._get("/api/state")
        self.assertEqual(status, 200)
        data = json.loads(state)
        # Inicia na fase de troca de sinais antes da 1ª jogada
        self.assertEqual(data["phase"], "signaling")
        self.assertFalse(data["valid_actions"]["can_play"])
        self.assertEqual(len(data["players"]["south"]["hand"]), 3)

        # Encerra a janela de sinais via /api/step -> libera turno de 'south'
        status, ready = self._post_json("/api/step")
        self.assertEqual(status, 200)
        self.assertEqual(ready["phase"], "waiting_play")
        self.assertEqual(ready["active_seat"], "south")
        self.assertFalse(ready["active_is_bot"])

        # Humano joga carta 0 -> próximo turno anti-horário é 'east' (Carlos, direita)
        status, after_play = self._post_json("/api/play", {"card_index": 0})
        self.assertEqual(status, 200)
        self.assertEqual(after_play["active_seat"], "east")
        self.assertTrue(after_play["active_is_bot"])
        self.assertIn("south", after_play["played_cards"])

        # Bot 'east' executa ação (joga carta ou pede truco)
        status, after_bot = self._post_json("/api/step")
        self.assertEqual(status, 200)
        self.assertTrue(len(after_bot["debug_events"]) > 0)

        # Se a vez chegou na parceira (Marina), ela pergunta antes de jogar e /api/partner-advice responde
        if after_bot["phase"] == "waiting_partner_advice":
            self.assertIsNotNone(after_bot["partner_question"])
            status, after_adv = self._post_json("/api/partner-advice", {"choice": "auto"})
            self.assertEqual(status, 200)
            self.assertEqual(after_adv["phase"], "waiting_play")
            self.assertEqual(after_adv["active_seat"], "north")

    def test_debug_endpoints_and_new_match(self) -> None:
        status, inspected = self._post_json("/api/debug/inspect")
        self.assertEqual(status, 200)
        self.assertTrue(any("ESTADO DA PARTIDA" in ev["message"] for ev in inspected["debug_events"]))

        status, revealed = self._post_json("/api/debug/toggle-reveal")
        self.assertEqual(status, 200)
        self.assertTrue(revealed["reveal_all_cards"])
        self.assertTrue(all(c["face_up"] for c in revealed["players"]["east"]["hand"]))

        status, reset = self._post_json("/api/new-match")
        self.assertEqual(status, 200)
        self.assertEqual(reset["teams"]["us"]["score"], 0)
        self.assertEqual(reset["teams"]["them"]["score"], 0)
        self.assertIn("ranking", reset)
        self.assertEqual(reset["ranking"]["matches_played"], 0)

        # Registra uma partida no store da sessão e valida reset pelo endpoint
        self.server.session.engine.ranking_store.record_match(
            winner_team="us", score_us=12, score_them=6, hands_played=5
        )
        status, state_raw = self._get("/api/state")
        state = json.loads(state_raw)
        self.assertEqual(state["ranking"]["matches_played"], 1)
        self.assertEqual(state["ranking"]["wins_us"], 1)

        status, after_reset = self._post_json("/api/ranking/reset")
        self.assertEqual(status, 200)
        self.assertEqual(after_reset["ranking"]["matches_played"], 0)

        # Testa envio de múltiplos sinais do jogador humano para a parceira (Zap + Três)
        status, after_sig1 = self._post_json("/api/signal", {"signal": "zap"})
        self.assertEqual(status, 200)
        status, after_sig2 = self._post_json("/api/signal", {"signal": "tres"})
        self.assertEqual(status, 200)
        my_codes = [s["code"] for s in after_sig2["my_signals"]]
        self.assertEqual(my_codes, ["zap", "tres"])
        self.assertTrue(len(after_sig2["partner_signals"]) >= 1)

        # Testa conversa tática com a parceira via /api/directive
        status, after_dir = self._post_json("/api/directive", {"directive": "no_truco"})
        self.assertEqual(status, 200)
        self.assertIn("no_truco", after_dir["active_directives"])
        self.assertTrue(bool(after_dir["last_partner_reply"]))


if __name__ == "__main__":
    unittest.main()
