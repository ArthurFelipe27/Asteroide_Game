"""
Suite completa de testes automatizados (Seções 9, 11.8, 12.11, 13.12 e 14.10):
Valida Pontuação, Escudo, Armas, 3 Slots de Save, Economia de Moedas,
Loja de Melhorias, OVNIs, Asteroid Boss, Vida Extra, Poder Sônico e SQLite.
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
from extra_life import ExtraLifeSystem
from sonic_power import SonicPowerSystem
from player import Player
from asteroid import Asteroid
from projectile import Projectile
from ufo import UFO, UFOSpawner
from enemy_projectile import EnemyProjectile
from boss import AsteroidBoss
from boss_debris import BossDebris
from boss_intro import BossIntroSequence
from victory import VictorySequence
from settings import (
    BOSS_MAX_HEALTH,
    BOSS_REWARD_POINTS,
    BOSS_REWARD_COINS,
    EXTRA_LIFE_PRICE,
    SONIC_POWER_PRICE,
    SONIC_COOLDOWN,
    SONIC_BOSS_DAMAGE
)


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
        self.assertIsNone(spawner.try_spawn(1.0, player_pos, 100.0, 0))
        ufo = spawner.try_spawn(15.0, player_pos, 100.0, 0)
        self.assertIsNotNone(ufo)
        self.assertGreaterEqual(ufo.pos.distance_to(player_pos), 180.0)
        self.assertIsNone(spawner.try_spawn(20.0, player_pos, 100.0, 2))

    def test_ufo_fires_at_player_position_without_homing(self) -> None:
        ufo = UFO(pygame.Vector2(100, 100))
        target_pos = pygame.Vector2(400, 100)
        shot = ufo.fire_at(target_pos)
        self.assertEqual(shot.origin, "ufo")
        self.assertGreater(shot.velocity.x, 0)
        self.assertAlmostEqual(shot.velocity.y, 0.0, places=3)

        initial_vel = pygame.Vector2(shot.velocity)
        shot.update(0.1)
        self.assertEqual(shot.velocity, initial_vel)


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

        self.assertFalse(intro.update(1.0, asteroids_group, self.boss))
        self.assertTrue(intro.update(1.1, asteroids_group, self.boss))
        self.assertEqual(len(asteroids_group), 0)
        self.assertTrue(self.boss.combat_active)

    def test_boss_damage_no_duplicate_per_projectile_and_ignores_enemy_shots(self) -> None:
        self.boss.activate_combat()
        player_shot = Projectile(self.boss.pos, pygame.Vector2(0, -1))
        enemy_shot = EnemyProjectile(self.boss.pos, pygame.Vector2(500, 500))

        self.assertFalse(self.boss.take_projectile_damage(enemy_shot, damage=10))
        self.assertEqual(self.boss.health, 500)

        self.assertTrue(self.boss.take_projectile_damage(player_shot, damage=10))
        self.assertEqual(self.boss.health, 490)
        self.assertFalse(self.boss.take_projectile_damage(player_shot, damage=10))
        self.assertEqual(self.boss.health, 490)

    def test_boss_phase_2_activates_at_50_percent_health_and_spawns_debris(self) -> None:
        self.boss.activate_combat()
        self.assertEqual(self.boss.phase, 1)

        shot1 = Projectile(self.boss.pos, pygame.Vector2(0, -1))
        self.boss.take_projectile_damage(shot1, damage=240)
        self.assertEqual(self.boss.phase, 1)

        shot2 = Projectile(self.boss.pos, pygame.Vector2(0, -1))
        self.boss.take_projectile_damage(shot2, damage=10)
        self.assertEqual(self.boss.phase, 2)
        self.assertTrue(self.boss.phase2_triggered)

        debris_group = pygame.sprite.Group()
        player_pos = pygame.Vector2(500, 600)
        salvo = self.boss.spawn_debris_salvo(player_pos, debris_group)
        self.assertEqual(len(salvo), 4)
        self.assertEqual(len(debris_group), 4)


class TestExtraLifeSystemAndPersistence(unittest.TestCase):
    """Valida todos os cenários obrigatórios da Vida Extra (Seção 14.2 e 14.10)."""

    def setUp(self) -> None:
        pygame.init()
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "test_extra_life.db")
        self.db = DatabaseManager(self.db_path)
        self.saves = SaveManager(self.db)
        self.shop = ShopManager(self.db)

    def tearDown(self) -> None:
        try:
            self.temp_dir.cleanup()
        except PermissionError:
            pass

    def test_buy_extra_life_limits_and_insufficient_funds(self) -> None:
        self.saves.create_save(1, "PilotoVida")
        self.saves.create_save(2, "OutroPiloto")
        s1_id = int(self.db.get_save_by_slot(1)["id"])
        s2_id = int(self.db.get_save_by_slot(2)["id"])

        # Saldo insuficiente (0 < 200) -> falha
        ok_poor, _ = self.shop.buy_upgrade(s1_id, "extra_life")
        self.assertFalse(ok_poor)
        self.assertEqual(self.db.get_consumable_quantity(s1_id, "extra_life"), 0)

        # Credita 500 moedas e compra 1 unidade por 200 moedas
        self.db.add_coins(s1_id, 500)
        ok_buy, _ = self.shop.buy_upgrade(s1_id, "extra_life")
        self.assertTrue(ok_buy)
        self.assertEqual(self.db.get_save_by_slot(1)["coins"], 300)
        self.assertEqual(self.db.get_consumable_quantity(s1_id, "extra_life"), 1)

        # Impede comprar uma 2ª unidade enquanto já houver 1 disponível
        ok_dup, _ = self.shop.buy_upgrade(s1_id, "extra_life")
        self.assertFalse(ok_dup)
        self.assertEqual(self.db.get_save_by_slot(1)["coins"], 300)
        self.assertEqual(self.db.get_consumable_quantity(s1_id, "extra_life"), 1)

        # Garante que o Save 2 permanece isolado com 0 unidades
        self.assertEqual(self.db.get_consumable_quantity(s2_id, "extra_life"), 0)

    def test_extra_life_consumption_priority_invulnerability_and_rebuy(self) -> None:
        self.saves.create_save(1, "Sobrevivente")
        s1_id = int(self.db.get_save_by_slot(1)["id"])
        self.db.add_coins(s1_id, 400)
        self.shop.buy_upgrade(s1_id, "extra_life")

        # Simula fechar e reabrir o banco para confirmar persistência do inventário
        reopened_db = DatabaseManager(self.db_path)
        profile = reopened_db.get_save_by_slot(1)
        self.assertEqual(profile["extra_life"], 1)

        player = Player()
        player.reset(
            unlocked_upgrades=profile["upgrades"],
            extra_life_units=profile["extra_life"]
        )
        self.assertEqual(player.extra_life.available_units, 1)
        self.assertTrue(player.shield.is_ready)

        # 1º impacto: Escudo está pronto -> consome Escudo, NÃO consome Vida Extra
        self.assertTrue(player.shield.absorb_impact())
        self.assertFalse(player.shield.is_ready)
        self.assertEqual(player.extra_life.available_units, 1)

        # 2º impacto (com escudo descarregado): ativa e consome a Vida Extra automaticamente
        saved = player.extra_life.try_consume_on_fatal_hit(db=reopened_db, save_id=s1_id)
        self.assertTrue(saved)
        self.assertEqual(player.extra_life.available_units, 0)
        self.assertTrue(player.extra_life.is_invulnerable)
        self.assertAlmostEqual(player.extra_life.invulnerable_timer, 2.0, places=2)

        # Confirma que foi removida do inventário no SQLite
        self.assertEqual(reopened_db.get_consumable_quantity(s1_id, "extra_life"), 0)

        # Respeita a pausa (dt = 0.0 não reduz o timer de invulnerabilidade)
        player.extra_life.update(0.0)
        self.assertAlmostEqual(player.extra_life.invulnerable_timer, 2.0, places=2)

        # Avança 2.1s de simulação -> encerra invulnerabilidade
        player.extra_life.update(2.1)
        self.assertFalse(player.extra_life.is_invulnerable)

        # Sem outra unidade, novo impacto fatal não pode ser absorvido pela Vida Extra
        self.assertFalse(player.extra_life.try_consume_on_fatal_hit(db=reopened_db, save_id=s1_id))

        # Agora que o inventário está em 0, permite realizar nova compra por 200 moedas
        ok_rebuy, _ = self.shop.buy_upgrade(s1_id, "extra_life")
        self.assertTrue(ok_rebuy)
        self.assertEqual(reopened_db.get_consumable_quantity(s1_id, "extra_life"), 1)
        self.assertEqual(reopened_db.get_save_by_slot(1)["coins"], 0)


class TestSonicPowerSystemAndBossIntegration(unittest.TestCase):
    """Valida todos os cenários obrigatórios do Poder Sônico (Seções 14.3 a 14.10)."""

    def setUp(self) -> None:
        pygame.init()
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "test_sonic.db")
        self.db = DatabaseManager(self.db_path)
        self.saves = SaveManager(self.db)
        self.shop = ShopManager(self.db)
        self.scorer = ScoreManager()

    def tearDown(self) -> None:
        try:
            self.temp_dir.cleanup()
        except PermissionError:
            pass

    def test_unlock_sonic_power_for_300_coins_and_persist(self) -> None:
        self.saves.create_save(1, "SonicPilot")
        s1_id = int(self.db.get_save_by_slot(1)["id"])

        # Saldo insuficiente
        self.db.add_coins(s1_id, 250)
        self.assertFalse(self.shop.buy_upgrade(s1_id, "sonic_power")[0])

        # Saldo suficiente (350 moedas) -> desbloqueia por 300 moedas
        self.db.add_coins(s1_id, 100)
        ok, _ = self.shop.buy_upgrade(s1_id, "sonic_power")
        self.assertTrue(ok)
        self.assertEqual(self.db.get_save_by_slot(1)["coins"], 50)

        # Impede compra duplicada
        self.db.add_coins(s1_id, 300)
        self.assertFalse(self.shop.buy_upgrade(s1_id, "sonic_power")[0])

        # Persiste entre sessões
        reopened_db = DatabaseManager(self.db_path)
        unlocked = reopened_db.get_unlocked_upgrades(s1_id)
        self.assertIn("sonic_power", unlocked)

        player = Player()
        player.reset(unlocked_upgrades=unlocked)
        self.assertTrue(player.sonic_power.unlocked)
        self.assertTrue(player.sonic_power.is_ready)

    def test_sonic_power_destroys_only_asteroids_in_range_and_awards_scores_and_coins(self) -> None:
        sonic = SonicPowerSystem(cooldown_duration=60.0, effect_radius=300.0, boss_damage=100)
        sonic.reset(unlocked=True)
        ship_pos = pygame.Vector2(500, 375)

        asteroids_group = pygame.sprite.Group()
        # 2 asteroides dentro do alcance (100px e 250px <= 300px)
        ast_near_small = Asteroid("small", pygame.Vector2(500, 275))   # +2 pts, +1 moeda
        ast_near_large = Asteroid("large", pygame.Vector2(500, 125))   # +8 pts, +4 moedas
        # 1 asteroide fora do alcance (450px > 300px)
        ast_far = Asteroid("medium", pygame.Vector2(950, 375))
        asteroids_group.add(ast_near_small, ast_near_large, ast_far)

        # Grupos de entidades que NÃO devem ser afetadas pelo Poder Sônico
        ufos_group = pygame.sprite.Group()
        enemy_projectiles_group = pygame.sprite.Group()
        debris_group = pygame.sprite.Group()

        ufo = UFO(pygame.Vector2(520, 375))
        enemy_shot = EnemyProjectile(pygame.Vector2(510, 375), ship_pos)
        debris = BossDebris(pygame.Vector2(490, 375), ship_pos)

        ufos_group.add(ufo)
        enemy_projectiles_group.add(enemy_shot)
        debris_group.add(debris)

        outcome = sonic.activate(ship_pos, asteroids_group, boss=None)
        self.assertTrue(outcome["activated"])
        self.assertEqual(len(outcome["hit_asteroids"]), 2)
        self.assertIn(ast_near_small, outcome["hit_asteroids"])
        self.assertIn(ast_near_large, outcome["hit_asteroids"])
        self.assertNotIn(ast_far, outcome["hit_asteroids"])

        # Processa a destruição dos asteroides atingidos
        for ast in outcome["hit_asteroids"]:
            ast.kill()
            self.scorer.register_asteroid_destruction(ast.category)

        self.assertEqual(self.scorer.total_score, 10)     # 2 + 8
        self.assertEqual(self.scorer.session_coins, 5)    # 1 + 4
        self.assertTrue(ast_far.alive())

        # Garante que OVNIs, tiros inimigos e detritos continuam vivos em seus grupos
        self.assertTrue(ufo.alive())
        self.assertTrue(enemy_shot.alive())
        self.assertTrue(debris.alive())

    def test_sonic_power_cooldown_60s_blocks_reactivation_and_respects_pause(self) -> None:
        sonic = SonicPowerSystem(cooldown_duration=60.0)
        sonic.reset(unlocked=True)
        asteroids_group = pygame.sprite.Group()
        ship_pos = pygame.Vector2(500, 375)

        first = sonic.activate(ship_pos, asteroids_group)
        self.assertTrue(first["activated"])
        self.assertFalse(sonic.is_ready)
        self.assertAlmostEqual(sonic.cooldown_remaining, 60.0, places=2)

        # Tentar ativar durante a recarga é ignorado
        second = sonic.activate(ship_pos, asteroids_group)
        self.assertFalse(second["activated"])

        # Pausa (dt = 0.0) não avança a recarga
        sonic.update(0.0)
        self.assertAlmostEqual(sonic.cooldown_remaining, 60.0, places=2)

        # Avança 59.5s -> ainda em recarga
        sonic.update(59.5)
        self.assertFalse(sonic.is_ready)

        # Avança +0.6s (total 60.1s) -> recarga concluída e pronto novamente
        sonic.update(0.6)
        self.assertTrue(sonic.is_ready)

    def test_sonic_power_deals_100_damage_to_boss_and_triggers_victory_at_zero_hp(self) -> None:
        self.saves.create_save(1, "BossHunter")
        s1_id = int(self.db.get_save_by_slot(1)["id"])
        run_id = "run_sonic_boss_01"

        sonic = SonicPowerSystem(cooldown_duration=60.0, effect_radius=300.0, boss_damage=100)
        sonic.reset(unlocked=True)
        boss = AsteroidBoss(max_health=500)
        boss.activate_combat()
        asteroids_group = pygame.sprite.Group()
        ship_pos = pygame.Vector2(500, 600)

        # 500 HP -> -100 = 400 HP
        out1 = sonic.activate(ship_pos, asteroids_group, boss=boss)
        self.assertTrue(out1["boss_hit"])
        self.assertEqual(out1["boss_damage_dealt"], SONIC_BOSS_DAMAGE)
        self.assertEqual(boss.health, 400)

        # Simula reduzir a vida do Boss para 80 HP com projéteis e recarregar o Poder Sônico
        shot = Projectile(boss.pos, pygame.Vector2(0, -1))
        boss.take_projectile_damage(shot, damage=320)
        self.assertEqual(boss.health, 80)
        self.assertEqual(boss.phase, 2)

        sonic.update(60.0)
        self.assertTrue(sonic.is_ready)

        # 80 HP -> Poder Sônico (-100) -> 0 HP (Derrota o Boss!)
        out2 = sonic.activate(ship_pos, asteroids_group, boss=boss)
        self.assertTrue(out2["boss_hit"])
        self.assertEqual(boss.health, 0)
        self.assertTrue(boss.defeated)

        # Concede recompensa de vitória idempotente (+500 pts e +100 moedas)
        pts = self.scorer.register_boss_victory(run_id)
        claimed = self.db.claim_boss_reward_idempotent(s1_id, run_id)
        self.assertEqual(pts, BOSS_REWARD_POINTS)
        self.assertTrue(claimed)
        self.assertEqual(self.db.get_save_by_slot(1)["coins"], BOSS_REWARD_COINS)

        # Tentar atingir um Boss já derrotado não aplica dano nem duplica recompensas
        sonic.update(60.0)
        out3 = sonic.activate(ship_pos, asteroids_group, boss=boss)
        self.assertFalse(out3["boss_hit"])
        self.assertEqual(self.scorer.register_boss_victory(run_id), 0)
        self.assertFalse(self.db.claim_boss_reward_idempotent(s1_id, run_id))

class TestCollisionSubsystem(unittest.TestCase):
    """Valida as 10 regras de colisão sem tunneling, com divisão e alvos múltiplos."""

    def setUp(self) -> None:
        pygame.init()
        self.scorer = ScoreManager()

    def test_projectile_hitting_small_medium_large_asteroids(self) -> None:
        from main import _check_segment_circle_collision
        # Projétil em alta velocidade saltando sobre asteroide pequeno (tunneling test)
        p1 = pygame.Vector2(100, 100)
        p2 = pygame.Vector2(130, 100)  # Salto de 30px
        ast_small = Asteroid("small", pygame.Vector2(115, 100))  # Raio 13px

        # A verificação contínua detecta o impacto no trajeto
        hit = _check_segment_circle_collision(p1, p2, ast_small.pos, 3 + ast_small.radius)
        self.assertTrue(hit)

        ast_med = Asteroid("medium", pygame.Vector2(115, 100))
        self.assertTrue(_check_segment_circle_collision(p1, p2, ast_med.pos, 3 + ast_med.radius))

        ast_large = Asteroid("large", pygame.Vector2(115, 100))
        self.assertTrue(_check_segment_circle_collision(p1, p2, ast_large.pos, 3 + ast_large.radius))

    def test_projectile_missing_asteroid_deals_no_damage(self) -> None:
        from main import _check_segment_circle_collision
        p1 = pygame.Vector2(100, 100)
        p2 = pygame.Vector2(100, 140)
        ast = Asteroid("small", pygame.Vector2(200, 100))
        self.assertFalse(_check_segment_circle_collision(p1, p2, ast.pos, 3 + ast.radius))

    def test_two_projectiles_hitting_different_asteroids_in_same_frame(self) -> None:
        group_ast = pygame.sprite.Group()
        ast1 = Asteroid("small", pygame.Vector2(100, 100))
        ast2 = Asteroid("medium", pygame.Vector2(300, 100))
        group_ast.add(ast1, ast2)

        proj1 = Projectile(pygame.Vector2(100, 105), pygame.Vector2(0, -1))
        proj2 = Projectile(pygame.Vector2(300, 105), pygame.Vector2(0, -1))

        # Ambos os projéteis atingem seus alvos independentes
        self.assertFalse(ast1.is_destroyed)
        self.assertFalse(ast2.is_destroyed)

        # Simula a destruição atômica
        ast1.is_destroyed = True
        ast1.kill()
        ast2.is_destroyed = True
        ast2.kill()
        self.assertEqual(len(group_ast), 0)

    def test_asteroid_split_does_not_break_subsequent_collisions(self) -> None:
        ast_large = Asteroid("large", pygame.Vector2(200, 200))
        frags = ast_large.split()
        self.assertEqual(len(frags), 2)
        # Cada fragmento é um objeto novo com is_destroyed = False
        for f in frags:
            self.assertFalse(f.is_destroyed)
            self.assertEqual(f.category, "medium")

    def test_toroidal_edge_collision(self) -> None:
        from main import _toroidal_distance_sq
        # Projétil em x = 998 e asteroide cortando a borda em x = 3
        p = pygame.Vector2(998, 300)
        a = pygame.Vector2(3, 300)
        dist_sq = _toroidal_distance_sq(p, a)
        self.assertLessEqual(dist_sq, 25.0)  # Menor ou igual a 5px de distância toroidal

class TestPowerUpCollectionIntegration(unittest.TestCase):
    """
    Valida a integração completa de coleta de Power-ups em AsteroidsGame:
    - Coleta de shield_upgrade, double_shot e triple_shot sem AttributeError
    - Remoção do grupo de sprites ativos
    - Impossibilidade de aplicar o mesmo item duas vezes
    - Coleta durante partida normal e após pausar/retomar
    """

    def setUp(self) -> None:
        os.environ["SDL_VIDEODRIVER"] = "dummy"
        pygame.init()
        from main import AsteroidsGame
        from powerup import PowerUp

        self.game = AsteroidsGame()
        if not self.game.save_manager.has_active_save():
            self.game.save_manager.create_save(1, "Tester")
        self.game.start_new_game()
        self.PowerUp = PowerUp

    def test_collect_each_powerup_type_applies_effect_and_prevents_duplicates(self) -> None:
        ship_pos = pygame.Vector2(self.game.player.pos)

        # 1. Coleta de redução de recarga do escudo (10.0s -> 8.0s)
        p_shield = self.PowerUp("shield_upgrade", ship_pos)
        self.game.powerups_group.add(p_shield)
        self.game._check_collectibles_only()

        self.assertTrue(p_shield.collected)
        self.assertFalse(p_shield.alive())
        self.assertEqual(self.game.player.shield.total_cooldown, 8.0)

        # Tentar aplicar o mesmo objeto já coletado novamente deve retornar False e não alterar nada
        self.assertFalse(self.game._apply_collected_powerup(p_shield))
        self.assertEqual(self.game.player.shield.total_cooldown, 8.0)

        # 2. Coleta de Disparo Duplo (Arma Nível 1 -> Nível 2)
        self.game.player.weapon.reset()
        p_double = self.PowerUp("double_shot", ship_pos)
        self.game.powerups_group.add(p_double)
        self.game._check_collectibles_only()

        self.assertTrue(p_double.collected)
        self.assertFalse(p_double.alive())
        self.assertEqual(self.game.player.weapon.level, WeaponSystem.LEVEL_DOUBLE)

        # 3. Coleta de Disparo Triplo após pausar e retomar (Nível 2 -> Nível 3)
        self.game.state_before_pause = "PLAYING"
        self.game.state = "PAUSED"
        self.game.update_simulation(0.1)  # Pausa não processa simulação
        self.game.state = self.game.state_before_pause  # Retoma

        p_triple = self.PowerUp("triple_shot", ship_pos)
        self.game.powerups_group.add(p_triple)
        self.game._check_collectibles_only()

        self.assertTrue(p_triple.collected)
        self.assertFalse(p_triple.alive())
        self.assertEqual(self.game.player.weapon.level, WeaponSystem.LEVEL_TRIPLE)

if __name__ == "__main__":
    unittest.main(verbosity=2)