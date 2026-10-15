"""
Suite de testes unitários automatizados para validação das regras de negócio:
Pontuação, Banco de Dados, Escudo Recarregável e Progressão de Armamento.
"""

import os
import tempfile
import unittest
import pygame
from scoring import ScoreManager
from database import DatabaseManager
from shield import ShieldSystem
from weapon import WeaponSystem


class TestShieldSystem(unittest.TestCase):
    """Valida o ciclo de vida do escudo, absorção e progressão de recarga."""

    def setUp(self) -> None:
        self.shield = ShieldSystem()

    def test_shield_starts_ready(self) -> None:
        self.assertTrue(self.shield.is_ready)
        self.assertEqual(self.shield.total_cooldown, 10.0)

    def test_absorb_impact_consumes_charge(self) -> None:
        # Primeiro impacto consome a carga e não permite segunda absorção imediata
        self.assertTrue(self.shield.absorb_impact())
        self.assertFalse(self.shield.is_ready)
        self.assertFalse(self.shield.absorb_impact())  # Já sem carga

    def test_shield_recharges_after_time(self) -> None:
        self.shield.absorb_impact()
        # Avança 9.5s (ainda recarregando)
        just_recharged = self.shield.update(9.5)
        self.assertFalse(just_recharged)
        self.assertFalse(self.shield.is_ready)

        # Avança mais 0.6s (completa 10.1s -> recarga concluída)
        just_recharged = self.shield.update(0.6)
        self.assertTrue(just_recharged)
        self.assertTrue(self.shield.is_ready)

    def test_upgrade_progression_and_cap_at_4_seconds(self) -> None:
        # Padrão: 10s
        self.assertEqual(self.shield.total_cooldown, 10.0)

        # 1ª melhoria: 8s
        self.assertTrue(self.shield.apply_upgrade())
        self.assertEqual(self.shield.total_cooldown, 8.0)

        # 2ª melhoria: 6s
        self.assertTrue(self.shield.apply_upgrade())
        self.assertEqual(self.shield.total_cooldown, 6.0)

        # 3ª melhoria: 4s (teto mínimo)
        self.assertTrue(self.shield.apply_upgrade())
        self.assertEqual(self.shield.total_cooldown, 4.0)

        # 4ª melhoria: não reduz além de 4s
        self.assertFalse(self.shield.apply_upgrade())
        self.assertEqual(self.shield.total_cooldown, 4.0)

    def test_upgrade_during_cooldown_does_not_grant_instant_charge(self) -> None:
        self.shield.absorb_impact()  # cooldown = 10.0s
        self.shield.update(2.0)      # restam 8.0s

        # Aplica melhoria (novo total = 8.0s)
        self.shield.apply_upgrade()
        self.assertFalse(self.shield.is_ready)
        self.assertAlmostEqual(self.shield.cooldown_remaining, 8.0, places=2)


class TestWeaponSystem(unittest.TestCase):
    """Valida disparos múltiplos e hierarquia de armamentos."""

    def setUp(self) -> None:
        pygame.init()
        self.weapon = WeaponSystem()
        self.ship_pos = pygame.Vector2(500, 375)
        self.forward = pygame.Vector2(0, -1)
        self.radius = 16.0

    def test_single_shot_creates_one_projectile(self) -> None:
        self.assertEqual(self.weapon.level, WeaponSystem.LEVEL_SINGLE)
        projectiles = self.weapon.create_projectiles(self.ship_pos, self.forward, self.radius)
        self.assertEqual(len(projectiles), 1)

    def test_double_shot_creates_two_projectiles(self) -> None:
        self.weapon.upgrade_to(WeaponSystem.LEVEL_DOUBLE)
        projectiles = self.weapon.create_projectiles(self.ship_pos, self.forward, self.radius)
        self.assertEqual(len(projectiles), 2)

    def test_triple_shot_creates_three_projectiles(self) -> None:
        self.weapon.upgrade_to(WeaponSystem.LEVEL_TRIPLE)
        projectiles = self.weapon.create_projectiles(self.ship_pos, self.forward, self.radius)
        self.assertEqual(len(projectiles), 3)

    def test_weapon_hierarchy_no_downgrade(self) -> None:
        self.weapon.upgrade_to(WeaponSystem.LEVEL_TRIPLE)
        # Tentar coletar disparo duplo não pode rebaixar nível 3 para 2
        downgraded = self.weapon.upgrade_to(WeaponSystem.LEVEL_DOUBLE)
        self.assertFalse(downgraded)
        self.assertEqual(self.weapon.level, WeaponSystem.LEVEL_TRIPLE)


class TestScoring(unittest.TestCase):
    """Valida a regra de pontuação pura e marcos acumulativos de distância."""

    def setUp(self) -> None:
        self.scorer = ScoreManager()

    def test_score_and_milestones(self) -> None:
        self.scorer.register_asteroid_destruction("large")  # +8
        self.scorer.add_distance_meters(50.0)               # +3
        self.assertEqual(self.scorer.total_score, 11)


class TestDatabase(unittest.TestCase):
    """Valida a camada de persistência SQLite com diretório temporário limpo."""

    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "test.db")
        self.db = DatabaseManager(self.db_path)

    def tearDown(self) -> None:
        try:
            self.temp_dir.cleanup()
        except PermissionError:
            pass  # Previne lock residual no garbage collection do Windows

    def test_persistence_integrity(self) -> None:
        self.db.save_score("Comandante", score=150, distance=320.5, asteroids_destroyed=12)
        top = self.db.get_top_scores(1)
        self.assertEqual(len(top), 1)
        self.assertEqual(top[0]["player_name"], "Comandante")
        self.assertEqual(top[0]["score"], 150)


if __name__ == "__main__":
    unittest.main(verbosity=2)