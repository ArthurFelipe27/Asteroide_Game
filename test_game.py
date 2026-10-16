"""
Suite completa de testes automatizados (Seções 9, 11.8 e 12.11):
Valida Pontuação, Escudo, Armas, 3 Slots de Save, Economia de Moedas,
Loja de Melhorias Permanentes e Migração Não-Destrutiva do SQLite.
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
        # 1º impacto: consome a carga extra, mas ainda resta 1 carga ativa
        self.assertTrue(self.shield.absorb_impact())
        self.assertTrue(self.shield.is_ready)
        self.assertEqual(self.shield.charges, 1)
        # 2º impacto consecutivo: consome a última carga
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


class TestCoinsAndScoring(unittest.TestCase):
    """Valida recompensas de moedas por coleta, asteroides e distância sem duplicação."""

    def setUp(self) -> None:
        self.scorer = ScoreManager()

    def test_coin_rewards_by_asteroid_distance_and_pickup(self) -> None:
        # Coleta moeda comum: +1
        self.scorer.register_coin_pickup(1)
        self.assertEqual(self.scorer.session_coins, 1)

        # Asteroides: pequeno (+1), médio (+2), grande (+4) -> +7 moedas
        self.scorer.register_asteroid_destruction("small")
        self.scorer.register_asteroid_destruction("medium")
        self.scorer.register_asteroid_destruction("large")
        self.assertEqual(self.scorer.session_coins, 8)
        self.assertEqual(self.scorer.total_score, 14)

        # 50m -> +3 pontos de distância, mas 0 moedas (marco de moeda é 100m)
        self.scorer.add_distance_meters(50.0)
        self.assertEqual(self.scorer.total_score, 17)
        self.assertEqual(self.scorer.session_coins, 8)

        # 100m -> +3 pontos e +2 moedas
        self.scorer.add_distance_meters(50.0)
        self.assertEqual(self.scorer.total_score, 20)
        self.assertEqual(self.scorer.session_coins, 10)

        # Permanecer entre 100m e 199m não duplica moedas
        self.scorer.add_distance_meters(40.0)
        self.assertEqual(self.scorer.session_coins, 10)

    def test_prevent_duplicate_session_commit(self) -> None:
        self.scorer.register_coin_pickup(5)
        first_commit = self.scorer.coin_tracker.mark_committed()
        second_commit = self.scorer.coin_tracker.mark_committed()
        self.assertEqual(first_commit, 5)
        self.assertEqual(second_commit, 0)


class TestSavesShopAndIntegration(unittest.TestCase):
    """Valida 3 Slots de Save, Loja de Melhorias, Preparação de Partida e Migração."""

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

    def test_create_up_to_three_saves_and_block_fourth_or_occupied(self) -> None:
        ok1, _ = self.saves.create_save(1, "Alfa")
        ok2, _ = self.saves.create_save(2, "Beta")
        ok3, _ = self.saves.create_save(3, "Gama")
        self.assertTrue(ok1 and ok2 and ok3)

        # Impede criar um quarto slot
        ok4, _ = self.saves.create_save(4, "Delta")
        self.assertFalse(ok4)

        # Impede sobrescrever slot já ocupado
        ok_dup, _ = self.saves.create_save(1, "Outro")
        self.assertFalse(ok_dup)

    def test_delete_requires_confirmation_and_keeps_other_slots_intact(self) -> None:
        self.saves.create_save(1, "Alfa")
        self.saves.create_save(2, "Beta")

        # Sem confirmação explícita: não exclui
        ok_no_confirm, _ = self.saves.delete_slot(1, confirmed=False)
        self.assertFalse(ok_no_confirm)
        self.assertIsNotNone(self.db.get_save_by_slot(1))

        # Com confirmação explícita: exclui apenas o slot 1
        ok_confirm, _ = self.saves.delete_slot(1, confirmed=True)
        self.assertTrue(ok_confirm)
        self.assertIsNone(self.db.get_save_by_slot(1))
        self.assertIsNotNone(self.db.get_save_by_slot(2))

    def test_shop_purchases_balance_validation_and_slot_isolation(self) -> None:
        self.saves.create_save(1, "Piloto1")
        self.saves.create_save(2, "Piloto2")
        s1_id = int(self.db.get_save_by_slot(1)["id"])
        s2_id = int(self.db.get_save_by_slot(2)["id"])

        # Tenta comprar Escudo Extra (50 moedas) com 0 moedas -> falha
        ok_poor, _ = self.shop.buy_upgrade(s1_id, "extra_shield")
        self.assertFalse(ok_poor)

        # Credita 100 moedas no Save 1
        self.db.add_coins(s1_id, 100)
        ok_buy, _ = self.shop.buy_upgrade(s1_id, "extra_shield")
        self.assertTrue(ok_buy)

        # Verifica desconto único (100 - 50 = 50 moedas)
        self.assertEqual(self.db.get_save_by_slot(1)["coins"], 50)

        # Impede compra duplicada da mesma melhoria permanente
        ok_dup, _ = self.shop.buy_upgrade(s1_id, "extra_shield")
        self.assertFalse(ok_dup)
        self.assertEqual(self.db.get_save_by_slot(1)["coins"], 50)

        # Garante que o Save 2 não foi afetado
        self.assertEqual(self.db.get_save_by_slot(2)["coins"], 0)
        self.assertEqual(self.db.get_unlocked_upgrades(s2_id), [])

    def test_permanent_upgrades_applied_on_player_start_and_persisted_on_reopen(self) -> None:
        self.saves.create_save(1, "Ace")
        s1_id = int(self.db.get_save_by_slot(1)["id"])
        self.db.add_coins(s1_id, 300)

        # Compra Escudo Extra (50) e Disparo Duplo Inicial (75)
        self.shop.buy_upgrade(s1_id, "extra_shield")
        self.shop.buy_upgrade(s1_id, "starter_double_shot")

        player = Player()
        player.reset(unlocked_upgrades=self.db.get_unlocked_upgrades(s1_id))
        self.assertEqual(player.shield.max_charges, 2)
        self.assertEqual(player.shield.charges, 2)
        self.assertEqual(player.weapon.level, WeaponSystem.LEVEL_DOUBLE)

        # Compra Disparo Triplo Inicial (150) -> substitui o Duplo
        self.shop.buy_upgrade(s1_id, "starter_triple_shot")

        # Simula fechar e reabrir o jogo conectando novamente ao arquivo SQLite
        reopened_db = DatabaseManager(self.db_path)
        reopened_saves = SaveManager(reopened_db)
        reopened_saves.select_slot(1)
        unlocked = reopened_saves.active_profile["upgrades"]

        player.reset(unlocked_upgrades=unlocked)
        self.assertEqual(player.shield.charges, 2)
        self.assertEqual(player.weapon.level, WeaponSystem.LEVEL_TRIPLE)
        self.assertEqual(len(player.try_shoot()), 3)
        self.assertEqual(reopened_saves.active_profile["coins"], 25)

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

        # Inicializa o DatabaseManager sobre o banco legado
        migrated_db = DatabaseManager(legacy_path)
        self.assertEqual(migrated_db.get_high_score(), 420)
        top = migrated_db.get_top_scores(10)
        self.assertEqual(len(top), 1)
        self.assertEqual(top[0]["player_name"], "Veterano")


if __name__ == "__main__":
    unittest.main(verbosity=2)