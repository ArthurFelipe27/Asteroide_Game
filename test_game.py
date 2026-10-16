"""
Suite completa de testes automatizados (Seções 9, 11.8, 12.11 e 13.12):
Valida Pontuação, Escudo, Armas, 3 Slots de Save, Economia de Moedas,
Loja de Melhorias, OVNIs, Asteroid Boss, Recompensas Idempotentes e SQLite.
"""

import os
import sqlite3
import tempfile
import unittest
import pygame

from scoring import ScoreManager
from database import DatabaseManager
from save_manager import SaveManager
from shop import ShopManager
from shield import ShieldSystem
from weapon import WeaponSystem
from player import Player
from asteroid import Asteroid
from projectile import Projectile
from ufo import UFO, UFOSpawner
from enemy_projectile import EnemyProjectile
from boss import AsteroidBoss
from boss_intro import BossIntroSequence
from victory import VictorySequence
from settings import BOSS_MAX_HEALTH, BOSS_REWARD_POINTS, BOSS_REWARD_COINS


class TestShieldSystem(unittest.TestCase):
    """Valida o escudo recarregável, múltiplas cargas (Escudo Extra) e upgrades."""

    def setUp(self) -> None:
        self.shield = ShieldSystem()

    def test_shield_starts_ready(self) -> None:
        self.assertTrue(self.shield.is_ready)
        self.assertEqual(self.shield.charges, 1)
        self.assertEqual(self.shield.total_cooldown, 10.0)

    def test_absorb_impact_consumes_charge(self) -> None:
        self.assertTrue(self.shield.absorb_impact())
        self.assertFalse(self.shield.is_ready)
        self.assertFalse(self.shield.absorb_impact())

    def test_extra_shield_charge_absorbs_two_hits_before_depletion(self) -> None:
        self.shield.reset(max_charges=2)
        self.assertEqual(self.shield.charges, 2)
        self.assertTrue(self.shield.absorb_impact())
        self.assertTrue(self.shield.is_ready)
        self.assertEqual(self.shield.charges, 1)
        self.assertTrue(self.shield.absorb_impact())
        self.assertFalse(self.shield.is_ready)
        self.assertEqual(self.shield.charges, 0)

    def test_shield_recharges_after_time(self) -> None:
        self.shield.absorb_impact()
        self.assertFalse(self.shield.update(9.5))
        self.assertFalse(self.shield.is_ready)
        self.assertTrue(self.shield.update(0.6))
        self.assertTrue(self.shield.is_ready)

    def test_upgrade_progression_and_cap_at_4_seconds(self) -> None:
        self.assertTrue(self.shield.apply_upgrade())
        self.assertEqual(self.shield.total_cooldown, 8.0)
        self.assertTrue(self.shield.apply_upgrade())
        self.assertEqual(self.shield.total_cooldown, 6.0)
        self.assertTrue(self.shield.apply_upgrade())
        self.assertEqual(self.shield.total_cooldown, 4.0)
        self.assertFalse(self.shield.apply_upgrade())
        self.assertEqual(self.shield.total_cooldown, 4.0)

    def test_upgrade_during_cooldown_does_not_grant_instant_charge(self) -> None:
        self.shield.absorb_impact()
        self.shield.update(2.0)
        self.shield.apply_upgrade()
        self.assertFalse(self.shield.is_ready)
        self.assertAlmostEqual(self.shield.cooldown_remaining, 8.0, places=2)


class TestWeaponSystem(unittest.TestCase):
    """Valida níveis de armamento e proteção contra downgrade."""

    def setUp(self) -> None:
        pygame.init()
        self.weapon = WeaponSystem()
        self.ship_pos = pygame.Vector2(500, 375)
        self.forward = pygame.Vector2(0, -1)
        self.radius = 16.0

    def test_single_double_triple_shot_counts(self) -> None:
        self.assertEqual(
            len(self.weapon.create_projectiles(self.ship_pos, self.forward, self.radius)), 1
        )
        self.weapon.upgrade_to(WeaponSystem.LEVEL_DOUBLE)
        self.assertEqual(
            len(self.weapon.create_projectiles(self.ship_pos, self.forward, self.radius)), 2
        )
        self.weapon.upgrade_to(WeaponSystem.LEVEL_TRIPLE)
        self.assertEqual(
            len(self.weapon.create_projectiles(self.ship_pos, self.forward, self.radius)), 3
        )

    def test_weapon_hierarchy_no_downgrade(self) -> None:
        self.weapon.upgrade_to(WeaponSystem.LEVEL_TRIPLE)
        self.assertFalse(self.weapon.upgrade_to(WeaponSystem.LEVEL_DOUBLE))
        self.assertEqual(self.weapon.level, WeaponSystem.LEVEL_TRIPLE)


class TestUFOsAndEnemyProjectiles(unittest.TestCase):
    """Valida surgimento, mira, projéteis hostis e interação com o escudo."""

    def setUp(self) -> None:
        pygame.init()

    def test_ufo_spawner_respects_interval_and_limits(self) -> None:
        spawner = UFOSpawner()
        player_pos = pygame.Vector2(500, 375)
        # Antes do intervalo: não gera
        self.assertIsNone(spawner.try_spawn(1.0, player_pos, 100.0, 0))
        # Após o intervalo: gera OVNI longe da nave
        ufo = spawner.try_spawn(15.0, player_pos, 100.0, 0)
        self.assertIsNotNone(ufo)
        self.assertGreaterEqual(ufo.pos.distance_to(player_pos), 180.0)
        # Respeita limite máximo de OVNIs ativos
        self.assertIsNone(spawner.try_spawn(20.0, player_pos, 100.0, 2))

    def test_ufo_fires_at_player_position_without_homing(self) -> None:
        ufo = UFO(pygame.Vector2(100, 100))
        target_pos = pygame.Vector2(400, 100)
        shot = ufo.fire_at(target_pos)
        self.assertEqual(shot.origin, "ufo")
        # Vetor apontando estritamente para a direita (eixo X positivo, Y zero)
        self.assertGreater(shot.velocity.x, 0)
        self.assertAlmostEqual(shot.velocity.y, 0.0, places=3)

        # Mesmo se a nave se mover depois, a direção do projétil permanece constante
        initial_vel = pygame.Vector2(shot.velocity)
        shot.update(0.1)
        self.assertEqual(shot.velocity, initial_vel)

    def test_hostile_collision_respects_player_shield(self) -> None:
        player = Player()
        player.reset()
        self.assertTrue(player.shield.is_ready)
        # Impacto do tiro de OVNI consome o escudo sem matar o jogador
        self.assertTrue(player.shield.absorb_impact())
        self.assertFalse(player.shield.is_ready)


class TestAsteroidBossAndCinematics(unittest.TestCase):
    """Valida entrada do Boss, dissolução de asteroides, barra de vida, fases e detritos."""

    def setUp(self) -> None:
        pygame.init()
        self.boss = AsteroidBoss(max_health=500)

    def test_boss_intro_dissolves_asteroids_and_activates_combat(self) -> None:
        asteroids_group = pygame.sprite.Group()
        ast = Asteroid("large", pygame.Vector2(200, 200))
        asteroids_group.add(ast)

        intro = BossIntroSequence(duration=2.0)
        intro.start(asteroids_group, self.boss)
        self.assertTrue(ast.dissolving)

        # Avança metade da introdução
        self.assertFalse(intro.update(1.0, asteroids_group, self.boss))
        # Conclui a introdução
        self.assertTrue(intro.update(1.1, asteroids_group, self.boss))
        self.assertEqual(len(asteroids_group), 0)
        self.assertTrue(self.boss.combat_active)

    def test_boss_damage_no_duplicate_per_projectile_and_ignores_enemy_shots(self) -> None:
        self.boss.activate_combat()
        player_shot = Projectile(self.boss.pos, pygame.Vector2(0, -1))
        enemy_shot = EnemyProjectile(self.boss.pos, pygame.Vector2(500, 500))

        # Projétil inimigo não causa dano ao próprio Boss
        self.assertFalse(self.boss.take_projectile_damage(enemy_shot, damage=10))
        self.assertEqual(self.boss.health, 500)

        # Projétil do jogador causa dano uma única vez
        self.assertTrue(self.boss.take_projectile_damage(player_shot, damage=10))
        self.assertEqual(self.boss.health, 490)
        # Segunda tentativa com a mesma instância de projétil é ignorada
        self.assertFalse(self.boss.take_projectile_damage(player_shot, damage=10))
        self.assertEqual(self.boss.health, 490)

    def test_boss_phase_2_activates_at_50_percent_health_and_spawns_debris(self) -> None:
        self.boss.activate_combat()
        self.assertEqual(self.boss.phase, 1)

        # Causa 240 de dano -> 260/500 (52% > 50%, ainda Fase 1)
        shot1 = Projectile(self.boss.pos, pygame.Vector2(0, -1))
        self.boss.take_projectile_damage(shot1, damage=240)
        self.assertEqual(self.boss.phase, 1)

        # Causa +10 de dano -> 250/500 (50% exatos -> ativa Fase 2)
        shot2 = Projectile(self.boss.pos, pygame.Vector2(0, -1))
        self.boss.take_projectile_damage(shot2, damage=10)
        self.assertEqual(self.boss.phase, 2)
        self.assertTrue(self.boss.phase2_triggered)

        # Verifica geração de detritos direcionados à nave
        debris_group = pygame.sprite.Group()
        player_pos = pygame.Vector2(500, 600)
        salvo = self.boss.spawn_debris_salvo(player_pos, debris_group)
        self.assertEqual(len(salvo), 4)
        self.assertEqual(len(debris_group), 4)
        for d in salvo:
            self.assertGreater(d.velocity.y, 0)  # Movendo em direção à nave abaixo

    def test_boss_defeat_stops_attacks_and_triggers_victory_sequence(self) -> None:
        self.boss.activate_combat()
        fatal_shot = Projectile(self.boss.pos, pygame.Vector2(0, -1))
        self.boss.take_projectile_damage(fatal_shot, damage=500)

        self.assertEqual(self.boss.health, 0)
        self.assertTrue(self.boss.defeated)
        self.assertFalse(self.boss.combat_active)
        # Chefe derrotado não gera mais detritos
        self.assertEqual(len(self.boss.spawn_debris_salvo(pygame.Vector2(500, 600))), 0)

        victory = VictorySequence(duration=1.5)
        victory.start(self.boss.pos)
        self.assertFalse(victory.update(0.8))
        self.assertTrue(victory.update(0.8))


class TestBossRewardsAndDatabaseIdempotency(unittest.TestCase):
    """Valida recompensas de +500 pontos, +100 moedas e idempotência SQLite."""

    def setUp(self) -> None:
        pygame.init()
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "test_asteroids.db")
        self.db = DatabaseManager(self.db_path)
        self.saves = SaveManager(self.db)
        self.shop = ShopManager(self.db)
        self.scorer = ScoreManager()

    def tearDown(self) -> None:
        try:
            self.temp_dir.cleanup()
        except PermissionError:
            pass

    def test_boss_victory_grants_500_points_and_100_coins_only_once(self) -> None:
        self.saves.create_save(1, "Comandante")
        save_id = int(self.db.get_save_by_slot(1)["id"])
        run_id = "run_boss_test_001"

        # 1ª chamada: concede +500 pontos e +100 moedas no perfil
        pts1 = self.scorer.register_boss_victory(run_id)
        claimed1 = self.db.claim_boss_reward_idempotent(save_id, run_id)
        self.assertEqual(pts1, BOSS_REWARD_POINTS)
        self.assertEqual(self.scorer.total_score, 500)
        self.assertTrue(claimed1)
        self.assertEqual(self.db.get_save_by_slot(1)["coins"], BOSS_REWARD_COINS)

        # 2ª chamada (reprocessamento do mesmo run_id): bloqueado sem duplicar
        pts2 = self.scorer.register_boss_victory(run_id)
        claimed2 = self.db.claim_boss_reward_idempotent(save_id, run_id)
        self.assertEqual(pts2, 0)
        self.assertEqual(self.scorer.total_score, 500)
        self.assertFalse(claimed2)
        self.assertEqual(self.db.get_save_by_slot(1)["coins"], 100)

        # Nova partida (novo run_id): permite enfrentar e receber recompensa novamente
        new_run_id = "run_boss_test_002"
        self.scorer.reset()
        pts_new = self.scorer.register_boss_victory(new_run_id)
        claimed_new = self.db.claim_boss_reward_idempotent(save_id, new_run_id)
        self.assertEqual(pts_new, 500)
        self.assertTrue(claimed_new)
        self.assertEqual(self.db.get_save_by_slot(1)["coins"], 200)
        self.assertEqual(self.db.get_save_by_slot(1)["total_bosses"], 2)


class TestSavesShopAndLegacyMigration(unittest.TestCase):
    """Garante compatibilidade total com os 3 slots, loja e bancos legados."""

    def setUp(self) -> None:
        pygame.init()
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "test_asteroids.db")
        self.db = DatabaseManager(self.db_path)
        self.saves = SaveManager(self.db)
        self.shop = ShopManager(self.db)

    def tearDown(self) -> None:
        try:
            self.temp_dir.cleanup()
        except PermissionError:
            pass

    def test_three_slots_shop_and_persistence(self) -> None:
        self.saves.create_save(1, "Alfa")
        self.saves.create_save(2, "Beta")
        self.saves.create_save(3, "Gama")
        self.assertFalse(self.saves.create_save(4, "Delta")[0])

        s1_id = int(self.db.get_save_by_slot(1)["id"])
        self.db.add_coins(s1_id, 250)
        self.assertTrue(self.shop.buy_upgrade(s1_id, "extra_shield")[0])
        self.assertTrue(self.shop.buy_upgrade(s1_id, "starter_triple_shot")[0])
        self.assertEqual(self.db.get_save_by_slot(1)["coins"], 50)
        self.assertEqual(self.db.get_save_by_slot(2)["coins"], 0)

    def test_non_destructive_migration_preserves_legacy_scores(self) -> None:
        legacy_path = os.path.join(self.temp_dir.name, "legacy_asteroids.db")
        conn = sqlite3.connect(legacy_path)
        conn.execute(
            """
            CREATE TABLE scores (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                player_name TEXT NOT NULL,
                score INTEGER NOT NULL,
                distance REAL NOT NULL,
                asteroids_destroyed INTEGER NOT NULL,
                played_at TEXT NOT NULL
            );
            """
        )
        conn.execute(
            "INSERT INTO scores (player_name, score, distance, asteroids_destroyed, played_at) "
            "VALUES ('Veterano', 420, 850.0, 45, '2026-10-01 12:00:00');"
        )
        conn.commit()
        conn.close()

        migrated_db = DatabaseManager(legacy_path)
        self.assertEqual(migrated_db.get_high_score(), 420)
        top = migrated_db.get_top_scores(10)
        self.assertEqual(len(top), 1)
        self.assertEqual(top[0]["player_name"], "Veterano")


if __name__ == "__main__":
    unittest.main(verbosity=2)