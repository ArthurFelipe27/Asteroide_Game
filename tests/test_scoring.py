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
        self.assertEqual(self.scorer.register_asteroid_destruction("small"), 2)
        self.assertEqual(self.scorer.register_asteroid_destruction("medium"), 4)
        self.assertEqual(self.scorer.register_asteroid_destruction("large"), 8)
        self.assertEqual(self.scorer.session_coins, 7)

        self.scorer.add_distance_meters(50.0)
        self.assertEqual(self.scorer.distance_points, 3)
        self.scorer.add_distance_meters(50.0)
        self.assertEqual(self.scorer.distance_points, 6)
        self.assertEqual(self.scorer.session_coins, 9)

    def test_idempotent_boss_victory_reward(self) -> None:
        temp_dir = tempfile.TemporaryDirectory()
        try:
            db = DatabaseManager(os.path.join(temp_dir.name, "test_boss.db"))
            saves = SaveManager(db)
            saves.create_save(1, "Hunter")
            s_id = int(db.get_save_by_slot(1)["id"])

            self.assertEqual(self.scorer.register_boss_victory("run_01"), 500)
            self.assertTrue(db.claim_boss_reward_idempotent(s_id, "run_01"))
            self.assertEqual(self.scorer.register_boss_victory("run_01"), 0)
            self.assertFalse(db.claim_boss_reward_idempotent(s_id, "run_01"))
            self.assertEqual(db.get_save_by_slot(1)["coins"], 100)
        finally:
            try:
                temp_dir.cleanup()
            except PermissionError:
                pass