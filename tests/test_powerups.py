"""Testes de Escudo, Armamentos, Poder Sônico e Coleta de Power-ups."""

import unittest
import pygame

from asteroids.entities.shield import ShieldSystem
from asteroids.entities.weapon import WeaponSystem
from asteroids.entities.sonic_power import SonicPowerSystem
from asteroids.entities.asteroid import Asteroid
from asteroids.entities.ufo import UFO
from asteroids.entities.enemy_projectile import EnemyProjectile
from asteroids.entities.boss import AsteroidBoss
from asteroids.entities.boss_debris import BossDebris
from asteroids.entities.powerup import PowerUp
from asteroids.game.game import AsteroidsGame


class TestPowerUpsWeaponsAndSonic(unittest.TestCase):
    def setUp(self) -> None:
        pygame.init()

    def test_shield_charges_and_cooldown_cap(self) -> None:
        shield = ShieldSystem()
        shield.reset(max_charges=2)
        self.assertTrue(shield.absorb_impact())
        self.assertEqual(shield.charges, 1)
        for _ in range(4):
            shield.apply_upgrade()
        self.assertEqual(shield.total_cooldown, 4.0)

    def test_weapon_levels_and_no_downgrade(self) -> None:
        weapon = WeaponSystem()
        pos = pygame.Vector2(500, 375)
        fwd = pygame.Vector2(0, -1)
        self.assertEqual(len(weapon.create_projectiles(pos, fwd, 16.0)), 1)
        weapon.upgrade_to(WeaponSystem.LEVEL_TRIPLE)
        self.assertEqual(len(weapon.create_projectiles(pos, fwd, 16.0)), 3)
        self.assertFalse(weapon.upgrade_to(WeaponSystem.LEVEL_DOUBLE))

    def test_sonic_power_range_cooldown_and_boss_damage(self) -> None:
        sonic = SonicPowerSystem(cooldown_duration=60.0, effect_radius=300.0, boss_damage=100)
        sonic.reset(unlocked=True)
        ship_pos = pygame.Vector2(500, 375)

        ast_group = pygame.sprite.Group()
        near_ast = Asteroid("small", pygame.Vector2(500, 275))
        far_ast = Asteroid("medium", pygame.Vector2(950, 375))
        ast_group.add(near_ast, far_ast)

        ufo_group = pygame.sprite.Group(UFO(pygame.Vector2(520, 375)))
        boss = AsteroidBoss(max_health=500)
        boss.activate_combat()

        out = sonic.activate(ship_pos, ast_group, boss=boss)
        self.assertTrue(out["activated"])
        self.assertIn(near_ast, out["hit_asteroids"])
        self.assertNotIn(far_ast, out["hit_asteroids"])
        self.assertEqual(boss.health, 400)
        self.assertEqual(len(ufo_group), 1)
        self.assertFalse(sonic.activate(ship_pos, ast_group)["activated"])

    def test_powerup_collection_integration_in_game(self) -> None:
        import os
        import tempfile
        from asteroids.database.repository import DatabaseManager
        from asteroids.systems.save_manager import SaveManager

        # Utiliza um banco temporário isolado para não sofrer interferência dos saves reais
        temp_dir = tempfile.TemporaryDirectory()
        try:
            temp_db_path = os.path.join(temp_dir.name, "test_isolated_powerups.db")
            game = AsteroidsGame()
            game.db = DatabaseManager(temp_db_path)
            game.save_manager = SaveManager(game.db)
            game.save_manager.create_save(1, "CleanTester")
            game.start_new_game()

            # Garante que a nave começa com arma Nível 1 padrão
            game.player.weapon.reset()
            self.assertEqual(game.player.weapon.level, WeaponSystem.LEVEL_SINGLE)

            # 1. Coleta de Disparo Duplo (Nível 1 -> Nível 2)
            p_double = PowerUp("double_shot", pygame.Vector2(game.player.pos))
            game.powerups_group.add(p_double)
            game._check_collectibles_only()

            self.assertTrue(p_double.collected)
            self.assertEqual(game.player.weapon.level, WeaponSystem.LEVEL_DOUBLE)

            # 2. Coleta de Disparo Triplo após pausar e retomar (Nível 2 -> Nível 3)
            game.state_before_pause = "PLAYING"
            game.state = "PAUSED"
            game.update_simulation(0.1)
            game.state = game.state_before_pause

            p_triple = PowerUp("triple_shot", pygame.Vector2(game.player.pos))
            game.powerups_group.add(p_triple)
            game._check_collectibles_only()

            self.assertTrue(p_triple.collected)
            self.assertEqual(game.player.weapon.level, WeaponSystem.LEVEL_TRIPLE)
        finally:
            try:
                temp_dir.cleanup()
            except PermissionError:
                pass