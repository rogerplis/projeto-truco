"""Testes automatizados para regras do Truco Paulista, engine, IA e integração de UI."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from truco.ai import ActionType, HeuristicTrucoAI
from truco.engine import (
    GameEngine,
    GamePhase,
    PartnerDirective,
    RankingStore,
    TrucoSignal,
    card_strength,
    evaluate_trick,
    get_manilha_rank,
    infer_honest_signals,
    resolve_hand_winner,
)
from truco.models.card import Card, Suit
from truco.models.player import SeatPosition, Team


class TestTrucoRules(unittest.TestCase):
    def test_manilha_cycle(self) -> None:
        self.assertEqual(get_manilha_rank(Card("4", Suit.HEARTS)), "5")
        self.assertEqual(get_manilha_rank(Card("7", Suit.CLUBS)), "Q")
        self.assertEqual(get_manilha_rank(Card("A", Suit.SPADES)), "2")
        self.assertEqual(get_manilha_rank(Card("3", Suit.DIAMONDS)), "4")

    def test_card_strength_and_manilha_suits(self) -> None:
        manilha = "5"
        c4 = card_strength(Card("4", Suit.CLUBS), manilha)
        c3 = card_strength(Card("3", Suit.DIAMONDS), manilha)
        m_ouros = card_strength(Card("5", Suit.DIAMONDS), manilha)
        m_espadas = card_strength(Card("5", Suit.SPADES), manilha)
        m_copas = card_strength(Card("5", Suit.HEARTS), manilha)
        m_paus = card_strength(Card("5", Suit.CLUBS), manilha)

        self.assertLess(c4, c3)
        self.assertLess(c3, m_ouros)
        self.assertLess(m_ouros, m_espadas)
        self.assertLess(m_espadas, m_copas)
        self.assertLess(m_copas, m_paus)

    def test_evaluate_trick_winner_and_ties(self) -> None:
        # Adversário vence com Zap
        cards = {
            SeatPosition.SOUTH: Card("3", Suit.HEARTS),
            SeatPosition.WEST: Card("5", Suit.CLUBS),
            SeatPosition.NORTH: Card("5", Suit.HEARTS),
            SeatPosition.EAST: Card("4", Suit.SPADES),
        }
        team, seat, _ = evaluate_trick(cards, "5")
        self.assertEqual(team, "them")
        self.assertEqual(seat, SeatPosition.WEST)

        # Empate entre adversários (3 vs 3) -> tie
        tie_cards = {
            SeatPosition.SOUTH: Card("3", Suit.HEARTS),
            SeatPosition.WEST: Card("3", Suit.SPADES),
            SeatPosition.NORTH: Card("2", Suit.CLUBS),
            SeatPosition.EAST: Card("A", Suit.DIAMONDS),
        }
        team, seat, _ = evaluate_trick(tie_cards, "5")
        self.assertEqual(team, "tie")
        self.assertIsNone(seat)

        # Empate entre parceiros (Sul e Norte empatam no topo) -> 'us' vence
        partner_tie = {
            SeatPosition.SOUTH: Card("3", Suit.HEARTS),
            SeatPosition.WEST: Card("2", Suit.SPADES),
            SeatPosition.NORTH: Card("3", Suit.CLUBS),
            SeatPosition.EAST: Card("A", Suit.DIAMONDS),
        }
        team, seat, _ = evaluate_trick(partner_tie, "5")
        self.assertEqual(team, "us")
        self.assertEqual(seat, SeatPosition.SOUTH)

    def test_resolve_hand_winner_cangada_rules(self) -> None:
        self.assertIsNone(resolve_hand_winner(["us"]))
        self.assertEqual(resolve_hand_winner(["us", "us"]), "us")
        self.assertEqual(resolve_hand_winner(["tie", "them"]), "them")
        self.assertEqual(resolve_hand_winner(["us", "tie"]), "us")
        self.assertIsNone(resolve_hand_winner(["us", "them"]))
        self.assertIsNone(resolve_hand_winner(["tie", "tie"]))
        self.assertEqual(resolve_hand_winner(["us", "them", "tie"]), "us")
        self.assertEqual(resolve_hand_winner(["them", "us", "tie"]), "them")
        self.assertEqual(resolve_hand_winner(["tie", "tie", "us"]), "us")
        self.assertEqual(resolve_hand_winner(["tie", "tie", "tie"]), "tie")


class TestEngineAndTrucoFlow(unittest.TestCase):
    def test_signaling_phase_before_first_card_and_multi_signals(self) -> None:
        # Testa inferência de Mão Cheia (2+ manilhas) e múltiplos sinais (Manilha + Três)
        manilha = "5"
        hand_mao_cheia = [
            Card("5", Suit.CLUBS, is_manilha=True),
            Card("5", Suit.HEARTS, is_manilha=True),
            Card("3", Suit.SPADES),
        ]
        self.assertEqual(
            infer_honest_signals(hand_mao_cheia, manilha),
            [TrucoSignal.MAO_CHEIA, TrucoSignal.TRES],
        )

        hand_manilha_e_tres = [
            Card("5", Suit.CLUBS, is_manilha=True),
            Card("3", Suit.DIAMONDS),
            Card("4", Suit.SPADES),
        ]
        self.assertEqual(
            infer_honest_signals(hand_manilha_e_tres, manilha),
            [TrucoSignal.ZAP, TrucoSignal.TRES],
        )

        # Ao distribuir as cartas, inicia na fase SIGNALING antes de jogar
        engine = GameEngine(seed=15)
        self.assertEqual(engine.state.phase, GamePhase.SIGNALING)
        self.assertFalse(engine.get_valid_actions(SeatPosition.SOUTH).can_play)

        # Jogador pode enviar múltiplos sinais durante a janela (Zap + Três)
        engine.send_signal(SeatPosition.SOUTH, TrucoSignal.ZAP)
        engine.send_signal(SeatPosition.SOUTH, TrucoSignal.TRES)
        sigs = [ev.signal for ev in engine.get_partner_signals(SeatPosition.NORTH)]
        self.assertEqual(sigs, [TrucoSignal.ZAP, TrucoSignal.TRES])

        # Ao encerrar o tempo de sinais, libera a 1ª vaza
        engine.finish_signaling()
        self.assertEqual(engine.state.phase, GamePhase.WAITING_PLAY)
        self.assertEqual(engine.active_seat, SeatPosition.SOUTH)

    def test_partner_asks_before_playing_and_waits_human_response(self) -> None:
        engine = GameEngine(seed=15, enable_signaling_phase=False, enable_partner_consultation=True)
        # Sul e Leste jogam -> chega a vez da parceira (Norte)
        engine.play_card(SeatPosition.SOUTH, 0)
        engine.play_card(SeatPosition.EAST, 0)

        # Deve pausar aguardando resposta do jogador humano
        self.assertEqual(engine.state.phase, GamePhase.WAITING_PARTNER_ADVICE)
        self.assertIsNotNone(engine.state.hand.partner_question)
        with self.assertRaises(ValueError):
            engine.play_card(SeatPosition.NORTH, 0)

        # Jogador responde -> libera a vez da parceira com a instrução escolhida
        engine.respond_partner_advice("play_strongest")
        self.assertEqual(engine.state.phase, GamePhase.WAITING_PLAY)
        self.assertEqual(engine.active_seat, SeatPosition.NORTH)
        self.assertIn(PartnerDirective.PLAY_STRONGEST, engine.get_directives_for(SeatPosition.NORTH))
        engine.play_card(SeatPosition.NORTH, 0)
        self.assertEqual(engine.active_seat, SeatPosition.WEST)

    def test_counter_clockwise_turn_and_dealer_order(self) -> None:
        engine = GameEngine(seed=15, enable_signaling_phase=False, enable_partner_consultation=False)
        # Na 1ª mão: dealer=WEST, quem inicia é SOUTH (Você)
        self.assertEqual(engine.state.dealer_seat, SeatPosition.WEST)
        self.assertEqual(engine.active_seat, SeatPosition.SOUTH)

        # Sequência anti-horária na vaza: SOUTH -> EAST (direita) -> NORTH -> WEST
        expected_order = [
            SeatPosition.SOUTH,
            SeatPosition.EAST,
            SeatPosition.NORTH,
            SeatPosition.WEST,
        ]
        for expected_seat in expected_order:
            self.assertEqual(engine.active_seat, expected_seat)
            engine.play_card(expected_seat, 0)

        self.assertEqual(engine.state.phase, GamePhase.TRICK_OVER)

        # Na 2ª mão, o carteador rotaciona anti-horário: WEST -> SOUTH, iniciando por EAST (direita)
        engine.start_new_hand()
        self.assertEqual(engine.state.dealer_seat, SeatPosition.SOUTH)
        self.assertEqual(engine.active_seat, SeatPosition.EAST)

    def test_truco_call_raise_accept_and_no_consecutive_call(self) -> None:
        engine = GameEngine(seed=10, enable_signaling_phase=False)
        starter = engine.active_seat
        assert starter is not None

        # Starter pede Truco (3)
        proposed = engine.call_truco(starter)
        self.assertEqual(proposed, 3)
        self.assertEqual(engine.state.phase, GamePhase.WAITING_TRUCO_RESPONSE)

        responder = engine.active_seat
        assert responder is not None

        # Responder aumenta para Seis (6)
        proposed = engine.call_truco(responder)
        self.assertEqual(proposed, 6)
        self.assertEqual(engine.state.hand.hand_value, 3)

        # Novo respondedor aceita Seis (6)
        second_responder = engine.active_seat
        assert second_responder is not None
        engine.accept_truco(second_responder)
        self.assertEqual(engine.state.phase, GamePhase.WAITING_PLAY)
        self.assertEqual(engine.state.hand.hand_value, 6)

        # Quem pediu por último (equipe do responder) não pode pedir 9 imediatamente
        self.assertEqual(engine.state.hand.last_truco_team, "them" if starter in (SeatPosition.SOUTH, SeatPosition.NORTH) else "us")

    def test_truco_fold_awards_previous_value(self) -> None:
        engine = GameEngine(seed=7, enable_signaling_phase=False)
        starter = engine.active_seat
        assert starter is not None
        engine.call_truco(starter)
        responder = engine.active_seat
        assert responder is not None
        engine.fold_truco(responder)

        self.assertEqual(engine.state.phase, GamePhase.HAND_OVER)
        total_points = engine.state.team_us.score + engine.state.team_them.score
        self.assertEqual(total_points, 1)

    def test_mao_de_onze_human_sees_partner_and_can_fold_for_one_point(self) -> None:
        engine = GameEngine(seed=21)
        engine.state.team_us = Team("us", "Nós", score=11, is_human_team=True)
        engine.state.team_them = Team("them", "Eles", score=5, is_human_team=False)
        engine.start_new_hand()

        self.assertEqual(engine.state.phase, GamePhase.WAITING_MAO_DE_ONZE)
        self.assertEqual(engine.active_seat, SeatPosition.SOUTH)

        # Durante decisão da Mão de 11 da dupla humana, cartas da parceira (Norte) ficam visíveis
        table_state = engine.state.to_table_state()
        self.assertTrue(all(c.face_up for c in table_state.players[SeatPosition.NORTH].hand))
        self.assertTrue(all(not c.face_up for c in table_state.players[SeatPosition.EAST].hand))
        self.assertTrue(all(not c.face_up for c in table_state.players[SeatPosition.WEST].hand))

        actions = engine.get_valid_actions(SeatPosition.SOUTH)
        self.assertTrue(actions.can_accept)
        self.assertTrue(actions.can_fold)
        self.assertFalse(actions.can_play)
        self.assertFalse(actions.can_truco)

        # Se correr, adversários ganham 1 ponto (5 -> 6)
        engine.fold_truco(SeatPosition.SOUTH)
        self.assertEqual(engine.state.phase, GamePhase.HAND_OVER)
        self.assertEqual(engine.state.team_them.score, 6)
        self.assertEqual(engine.state.team_us.score, 11)

    def test_mao_de_onze_accept_plays_for_three_points_and_ai_decides_when_them(self) -> None:
        engine = GameEngine(seed=22)
        engine.state.team_us = Team("us", "Nós", score=11, is_human_team=True)
        engine.state.team_them = Team("them", "Eles", score=5, is_human_team=False)
        engine.start_new_hand()

        engine.accept_truco(SeatPosition.SOUTH)
        self.assertEqual(engine.state.phase, GamePhase.WAITING_PLAY)
        self.assertEqual(engine.state.hand.hand_value, 3)

        # Após aceitar, cartas da parceira voltam a ficar ocultas e Truco segue bloqueado
        table_state = engine.state.to_table_state()
        self.assertTrue(all(not c.face_up for c in table_state.players[SeatPosition.NORTH].hand))
        self.assertFalse(engine.get_valid_actions(engine.active_seat).can_truco)

        # Se a dupla com 11 perder a mão de 3 pontos, adversários ganham +3 (5 -> 8)
        engine._conclude_hand("them", reason="teste derrota na mão de 11")
        self.assertEqual(engine.state.team_them.score, 8)

        # Agora testa Mão de 11 para a dupla adversária (IA avalia 6 cartas)
        engine.state.team_us = Team("us", "Nós", score=6, is_human_team=True)
        engine.state.team_them = Team("them", "Eles", score=11, is_human_team=False)
        engine.state.phase = GamePhase.HAND_OVER
        engine.start_new_hand()

        self.assertEqual(engine.state.phase, GamePhase.WAITING_MAO_DE_ONZE)
        self.assertEqual(engine.active_seat, SeatPosition.EAST)
        ai = HeuristicTrucoAI(seed=99)
        decision = ai.choose_action(engine, SeatPosition.EAST)
        self.assertIn(decision.action, (ActionType.ACCEPT_TRUCO, ActionType.FOLD_TRUCO))
        self.assertIn("6 cartas=", decision.reasoning)


class TestFullAISimulation(unittest.TestCase):
    def test_penultimate_ai_does_not_beat_partner_winning_card(self) -> None:
        engine = GameEngine(seed=1)
        hand = engine.state.hand
        assert hand is not None
        hand.manilha_rank = "5"
        hand.current_turn = SeatPosition.NORTH
        hand.current_trick_cards = {
            SeatPosition.SOUTH: Card("A", Suit.SPADES),   # Parceiro vencendo (força 7)
            SeatPosition.EAST: Card("K", Suit.DIAMONDS),  # Adversário perdendo (força 6)
        }
        # Norte é o penúltimo a jogar (3º de 4) e tem cartas maiores (3 e Zap) e uma fraca (4)
        engine.state.players[SeatPosition.NORTH].hand = [
            Card("4", Suit.CLUBS),
            Card("3", Suit.DIAMONDS),
            Card("5", Suit.CLUBS, is_manilha=True),
        ]

        ai = HeuristicTrucoAI(seed=5, bluff_rate=0.0)
        decision = ai._choose_card_to_play(engine, SeatPosition.NORTH)
        self.assertEqual(decision.action, ActionType.PLAY_CARD)
        self.assertEqual(decision.card_index, 0)  # Deve jogar 4♣, não cobrir o A♠ do parceiro

    def test_partner_signals_affect_ai_confidence(self) -> None:
        engine = GameEngine(seed=12)
        # No início da mão normal, parceira Norte já enviou sinal automático
        self.assertIsNotNone(engine.get_partner_signal(SeatPosition.SOUTH))

        ai = HeuristicTrucoAI(seed=12, bluff_rate=0.0)
        engine.send_signal(SeatPosition.SOUTH, TrucoSignal.LIXO)
        conf_lixo, _ = ai._evaluate_confidence(engine, SeatPosition.NORTH)

        engine.send_signal(SeatPosition.SOUTH, TrucoSignal.ZAP)
        conf_zap, _ = ai._evaluate_confidence(engine, SeatPosition.NORTH)

        self.assertGreater(conf_zap, conf_lixo)

    def test_partner_directives_control_ai_behavior(self) -> None:
        engine = GameEngine(seed=3, enable_signaling_phase=False)
        hand = engine.state.hand
        assert hand is not None
        hand.manilha_rank = "5"
        hand.current_turn = SeatPosition.NORTH
        engine.state.players[SeatPosition.NORTH].hand = [
            Card("4", Suit.CLUBS),
            Card("5", Suit.HEARTS, is_manilha=True),
            Card("5", Suit.CLUBS, is_manilha=True),
        ]
        ai = HeuristicTrucoAI(seed=3, bluff_rate=0.0)

        # Sem instrução, com Zap + Copas, Norte pediria Truco
        self.assertEqual(ai.choose_action(engine, SeatPosition.NORTH).action, ActionType.CALL_TRUCO)

        # Com "Não truque", Norte não pede Truco
        engine.send_partner_directive(SeatPosition.SOUTH, PartnerDirective.NO_TRUCO)
        self.assertIsNotNone(hand.last_partner_reply)
        self.assertEqual(ai.choose_action(engine, SeatPosition.NORTH).action, ActionType.PLAY_CARD)

        # Com "Segure", Norte joga a carta mais fraca (4♣, índice 0)
        engine.send_partner_directive(SeatPosition.SOUTH, PartnerDirective.HOLD_BACK)
        dec_hold = ai._choose_card_to_play(engine, SeatPosition.NORTH)
        self.assertEqual(dec_hold.card_index, 0)

        # Com "Jogue a mais forte", substitui "Segure" e joga o Zap (índice 2)
        engine.send_partner_directive(SeatPosition.SOUTH, PartnerDirective.PLAY_STRONGEST)
        self.assertNotIn(PartnerDirective.HOLD_BACK, engine.get_directives_for(SeatPosition.NORTH))
        dec_strong = ai._choose_card_to_play(engine, SeatPosition.NORTH)
        self.assertEqual(dec_strong.card_index, 2)

        # Com "Não peça retruco", não aumenta aposta diante de Truco
        engine.send_partner_directive(SeatPosition.SOUTH, PartnerDirective.NO_RETRUCO)
        engine.state.phase = GamePhase.WAITING_TRUCO_RESPONSE
        from truco.engine.game_state import TrucoChallenge

        hand.challenge = TrucoChallenge(
            caller_seat=SeatPosition.EAST,
            calling_team="them",
            responder_seat=SeatPosition.NORTH,
            previous_value=1,
            proposed_value=3,
            return_turn_seat=SeatPosition.EAST,
        )
        dec_resp = ai.choose_action(engine, SeatPosition.NORTH)
        self.assertEqual(dec_resp.action, ActionType.ACCEPT_TRUCO)

    def test_covered_card_only_allowed_from_second_trick(self) -> None:
        engine = GameEngine(seed=15, enable_signaling_phase=False, enable_partner_consultation=False)
        # Na 1ª vaza não pode jogar coberta
        self.assertFalse(engine.get_valid_actions(SeatPosition.SOUTH).can_play_covered)
        with self.assertRaises(ValueError):
            engine.play_card(SeatPosition.SOUTH, 0, covered=True)

        # Completa a 1ª vaza
        for seat in (SeatPosition.SOUTH, SeatPosition.EAST, SeatPosition.NORTH, SeatPosition.WEST):
            engine.play_card(seat, 0)
        engine.advance_after_trick()

        # Na 2ª vaza, o jogador da vez pode jogar coberta (força = -1, face_up = False)
        leader = engine.active_seat
        assert leader is not None
        self.assertTrue(engine.get_valid_actions(leader).can_play_covered)
        played = engine.play_card(leader, 0, covered=True)
        self.assertTrue(played.covered)
        self.assertFalse(played.face_up)
        self.assertEqual(card_strength(played, engine.state.hand.manilha_rank), -1)

    def test_twenty_full_ai_matches_complete_cleanly(self) -> None:
        for seed in range(1, 21):
            engine = GameEngine(seed=seed, enable_partner_consultation=False)
            ais = {
                seat: HeuristicTrucoAI(seed=seed * 10 + i)
                for i, seat in enumerate(SeatPosition.clockwise_order())
            }

            steps = 0
            while engine.state.phase != GamePhase.MATCH_OVER:
                steps += 1
                self.assertLess(steps, 2000, f"Partida com seed={seed} entrou em loop.")

                if engine.state.phase == GamePhase.SIGNALING:
                    engine.finish_signaling()
                    continue
                if engine.state.phase == GamePhase.TRICK_OVER:
                    engine.advance_after_trick()
                    continue
                if engine.state.phase == GamePhase.HAND_OVER:
                    engine.start_new_hand()
                    continue

                seat = engine.active_seat
                assert seat is not None
                decision = ais[seat].choose_action(engine, seat)
                if decision.action == ActionType.PLAY_CARD:
                    assert decision.card_index is not None
                    engine.play_card(seat, decision.card_index)
                elif decision.action == ActionType.CALL_TRUCO:
                    engine.call_truco(seat)
                elif decision.action == ActionType.ACCEPT_TRUCO:
                    engine.accept_truco(seat)
                elif decision.action == ActionType.FOLD_TRUCO:
                    engine.fold_truco(seat)

            self.assertIn(engine.state.match_winner_team, ("us", "them"))
            self.assertGreaterEqual(
                max(engine.state.team_us.score, engine.state.team_them.score),
                12,
            )


class TestUIIntegrationSmoke(unittest.TestCase):
    def test_ranking_store_persistence_and_engine_recording(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "ranking.json"
            store = RankingStore(storage_path=path)
            engine = GameEngine(seed=33, ranking_store=store)

            # Simula vitória da dupla "Eles"
            engine.state.team_them = Team("them", "Eles", score=11, is_human_team=False)
            engine._conclude_hand("them", reason="teste")
            self.assertEqual(engine.state.phase, GamePhase.MATCH_OVER)

            # Recarrega do disco para validar persistência
            reloaded = RankingStore(storage_path=path)
            self.assertEqual(reloaded.stats.matches_played, 1)
            self.assertEqual(reloaded.stats.wins_them, 1)
            self.assertEqual(reloaded.stats.wins_us, 0)
            self.assertEqual(reloaded.stats.standings()[0]["team_id"], "them")

            reloaded.reset()
            self.assertEqual(reloaded.stats.matches_played, 0)

    def test_app_boots_with_debug_console(self) -> None:
        import gc
        from truco.main import TrucoApp

        app = TrucoApp(seed=42, ranking_store=RankingStore())
        app.update()
        summary = app.engine.inspect_state_summary()
        self.assertIn("ESTADO DA PARTIDA", summary)
        self.assertTrue(app._toggle_reveal_cards())
        self.assertFalse(app._toggle_reveal_cards())
        app._toggle_debug_console()
        app._toggle_debug_console()
        app.destroy()
        del app
        gc.collect()


if __name__ == "__main__":
    unittest.main()
