"""Testes de Escudo, Armas, Superaquecimento, Poder Sônico, Coleta e Tela de Controles."""

import os
import tempfile
import unittest
import pygame

from asteroids.database.repository import DatabaseManager
from asteroids.systems.save_manager import SaveManager
from asteroids.entities.shield import ShieldSystem
from asteroids.entities.weapon import WeaponSystem
from asteroids.entities.sonic_power import SonicPowerSystem
from asteroids.entities.asteroid import Asteroid
from asteroids.entities.ufo import UFO
from asteroids.entities.boss import AsteroidBoss
from asteroids.entities.powerup import PowerUp
from asteroids.entities.player import Player
from asteroids.game.game import AsteroidsGame


class TestPowerUpsWeaponsAndOverheat(unittest.TestCase):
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

    def test_weapon_overheat_lockout_cooling_and_multi_shot_parity(self) -> None:
        player = Player()
        player.reset()
        # Equipa disparo triplo para provar que 3 projéteis contam como 1 única ação (+8% e não +24%)
        player.weapon.upgrade_to(WeaponSystem.LEVEL_TRIPLE)

        # 1º disparo válido: gera 3 projéteis e aumenta o calor em exatos 8%
        shots = player.try_shoot()
        self.assertEqual(len(shots), 3)
        self.assertAlmostEqual(player.weapon.heat, 8.0, places=2)

        # Mais 11 disparos consecutivos (total 12 disparos = 96% de calor < 100%)
        for _ in range(11):
            player.shoot_timer = 0.0
            self.assertEqual(len(player.try_shoot()), 3)
        self.assertAlmostEqual(player.weapon.heat, 96.0, places=2)
        self.assertFalse(player.weapon.overheated)

        # 13º disparo: atinge o limite de 100% (nunca passa de 100%) e bloqueia a arma
        player.shoot_timer = 0.0
        self.assertEqual(len(player.try_shoot()), 3)
        self.assertAlmostEqual(player.weapon.heat, 100.0, places=2)
        self.assertTrue(player.weapon.overheated)
        self.assertAlmostEqual(player.weapon.overheat_timer, 2.5, places=2)

        # Enquanto bloqueada, tentar atirar não produz projéteis
        player.shoot_timer = 0.0
        self.assertEqual(len(player.try_shoot()), 0)

        # Pausa (dt = 0.0) congela o temporizador do bloqueio
        player.weapon.update(0.0)
        self.assertAlmostEqual(player.weapon.overheat_timer, 2.5, places=2)

        # Avança 2.4s -> ainda bloqueada
        player.weapon.update(2.4)
        self.assertTrue(player.weapon.overheated)

        # Avança +0.2s (total 2.6s >= 2.5s) -> desbloqueia e zera o calor
        player.weapon.update(0.2)
        self.assertFalse(player.weapon.overheated)
        self.assertAlmostEqual(player.weapon.heat, 0.0, places=2)

        # Verifica resfriamento gradual em repouso (-25%/s)
        player.shoot_timer = 0.0
        player.try_shoot()  # +8%
        player.shoot_timer = 0.0
        player.try_shoot()  # +8% = 16%
        player.weapon.update(0.4, is_firing_this_frame=False)  # -10% -> resta 6%
        self.assertAlmostEqual(player.weapon.heat, 6.0, places=2)

    def test_weapon_cooling_upgrades_level_1_and_level_2(self) -> None:
        w = WeaponSystem()
        # Nível 1 (-25%): 8% -> 6% por disparo
        w.reset(cooling_level=1)
        self.assertAlmostEqual(w.heat_per_shot, 6.0, places=2)
        w.register_shot_heat()
        self.assertAlmostEqual(w.heat, 6.0, places=2)

        # Nível 2 (-50%): 8% -> 4% por disparo
        w.reset(cooling_level=2)
        self.assertAlmostEqual(w.heat_per_shot, 4.0, places=2)
        w.register_shot_heat()
        self.assertAlmostEqual(w.heat, 4.0, places=2)

    def test_sonic_power_range_cooldown_and_100_boss_damage_on_1500_hp(self) -> None:
        sonic = SonicPowerSystem(cooldown_duration=60.0, effect_radius=300.0, boss_damage=100)
        sonic.reset(unlocked=True)
        ship_pos = pygame.Vector2(500, 375)

        ast_group = pygame.sprite.Group()
        near_ast = Asteroid("small", pygame.Vector2(500, 275))
        far_ast = Asteroid("medium", pygame.Vector2(950, 375))
        ast_group.add(near_ast, far_ast)

        ufo_group = pygame.sprite.Group(UFO(pygame.Vector2(520, 375)))
        boss = AsteroidBoss()  # 1500 HP padrão
        boss.activate_combat()

        out = sonic.activate(ship_pos, ast_group, boss=boss)
        self.assertTrue(out["activated"])
        self.assertIn(near_ast, out["hit_asteroids"])
        self.assertNotIn(far_ast, out["hit_asteroids"])
        self.assertEqual(boss.health, 1400)  # 1500 - 100 = 1400 HP
        self.assertEqual(len(ufo_group), 1)
        self.assertFalse(sonic.activate(ship_pos, ast_group)["activated"])

    def test_powerup_collection_and_controls_screen_navigation(self) -> None:
        temp_dir = tempfile.TemporaryDirectory()
        try:
            temp_db_path = os.path.join(temp_dir.name, "test_isolated_powerups.db")
            game = AsteroidsGame()
            game.db = DatabaseManager(temp_db_path)
            game.save_manager = SaveManager(game.db)
            game.save_manager.create_save(1, "CleanTester")

            # Testa abertura e fechamento da tela de Controles no Lobby sem iniciar partida
            game.open_controls_screen()
            self.assertEqual(game.state, "CONTROLS")
            game.render()  # Garante que renderiza sem exceções
            game.close_controls_screen()
            self.assertEqual(game.state, "MENU")

            game.start_new_game()
            self.assertEqual(game.player.weapon.level, WeaponSystem.LEVEL_SINGLE)

            p_double = PowerUp("double_shot", pygame.Vector2(game.player.pos))
            game.powerups_group.add(p_double)
            game._check_collectibles_only()

            self.assertTrue(p_double.collected)
            self.assertEqual(game.player.weapon.level, WeaponSystem.LEVEL_DOUBLE)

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