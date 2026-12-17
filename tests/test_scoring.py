"""Testes de pontuação, marcos de distância (50m/100m) e idempotência do Boss."""

import os
import tempfile
import unittest

from asteroids.systems.scoring import ScoreManager
from asteroids.database.repository import DatabaseManager
from asteroids.systems.save_manager import SaveManager


class TestScoringAndMilestones(unittest.TestCase):
    def setUp(self) -> None:
        self.scorer = ScoreManager()

    def test_asteroid_points_and_distance_milestones(self) -> None:
        self.assertEqual(self.scorer.register_asteroid_destruction("small"), 3)
        self.assertEqual(self.scorer.register_asteroid_destruction("medium"), 9)
        self.assertEqual(self.scorer.register_asteroid_destruction("large"), 15)
        # Moedas por asteroides: 1 (pequeno) + 5 (médio) + 8 (grande) = 14
        self.assertEqual(self.scorer.session_coins, 14)

        # Coleta de moeda (+50) e destruição de OVNI (+50 pts, +20 moedas)
        self.assertEqual(self.scorer.register_coin_pickup(50), 50)
        self.assertEqual(self.scorer.register_ufo_destruction(), 50)
        self.assertEqual(self.scorer.session_coins, 84)

        self.scorer.add_distance_meters(50.0)
        self.assertEqual(self.scorer.distance_points, 3)
        self.scorer.add_distance_meters(50.0)
        self.assertEqual(self.scorer.distance_points, 6)
        self.assertEqual(self.scorer.session_coins, 86)

    def test_idempotent_boss_victory_reward(self) -> None:
        temp_dir = tempfile.TemporaryDirectory()
        try:
            db = DatabaseManager(os.path.join(temp_dir.name, "test_boss.db"))
            saves = SaveManager(db)
            saves.create_save(1, "Hunter")
            s_id = int(db.get_save_by_slot(1)["id"])

            self.assertEqual(self.scorer.register_boss_victory("run_01"), 850)
            self.assertTrue(db.claim_boss_reward_idempotent(s_id, "run_01"))
            self.assertEqual(self.scorer.register_boss_victory("run_01"), 0)
            self.assertFalse(db.claim_boss_reward_idempotent(s_id, "run_01"))
            self.assertEqual(db.get_save_by_slot(1)["coins"], 500)
        finally:
            try:
                temp_dir.cleanup()
            except PermissionError:
                pass