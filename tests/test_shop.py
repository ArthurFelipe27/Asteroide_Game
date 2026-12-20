"""Testes dos 7 Preços da Loja, Pré-requisito Nível 1 -> Nível 2, Vida Extra e Isolamento."""

import os
import tempfile
import unittest
import pygame

from asteroids.core.settings import SHOP_CATALOG
from asteroids.database.repository import DatabaseManager
from asteroids.systems.save_manager import SaveManager
from asteroids.ui.shop import ShopManager
from asteroids.entities.player import Player


class TestShopAndExtraLife(unittest.TestCase):
    def setUp(self) -> None:
        pygame.init()
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "test_shop.db")
        self.db = DatabaseManager(self.db_path)
        self.saves = SaveManager(self.db)
        self.shop = ShopManager(self.db)

    def tearDown(self) -> None:
        try:
            self.temp_dir.cleanup()
        except PermissionError:
            pass

    def test_all_seven_shop_prices_match_specification(self) -> None:
        expected_prices = {
            "extra_shield": 100,
            "starter_double_shot": 430,
            "starter_triple_shot": 835,
            "extra_life": 600,
            "sonic_power": 1000,
            "cooling_level_1": 500,
            "cooling_level_2": 1355,
            "ship_skin_usa": 10000,
            "ship_skin_china": 10000
        }
        self.assertEqual(len(SHOP_CATALOG), 9)
        for key, expected_val in expected_prices.items():
            self.assertEqual(SHOP_CATALOG[key]["price"], expected_val)

    def test_cooling_upgrade_prerequisite_and_slot_isolation(self) -> None:
        self.saves.create_save(1, "Slot1")
        self.saves.create_save(2, "Slot2")
        s1_id = int(self.db.get_save_by_slot(1)["id"])
        s2_id = int(self.db.get_save_by_slot(2)["id"])

        # Adiciona 3000 moedas no Slot 1
        self.db.add_coins(s1_id, 3000)

        # Tentar comprar Nível 2 (1355 moedas) antes do Nível 1 deve falhar e não descontar moedas
        ok_lvl2_early, _ = self.shop.buy_upgrade(s1_id, "cooling_level_2")
        self.assertFalse(ok_lvl2_early)
        self.assertEqual(self.db.get_save_by_slot(1)["coins"], 3000)

        # Compra Nível 1 (500 moedas) -> Saldo vai para 2500
        ok_lvl1, _ = self.shop.buy_upgrade(s1_id, "cooling_level_1")
        self.assertTrue(ok_lvl1)
        self.assertEqual(self.db.get_save_by_slot(1)["coins"], 2500)

        # Impede comprar Nível 1 novamente
        self.assertFalse(self.shop.buy_upgrade(s1_id, "cooling_level_1")[0])
        self.assertEqual(self.db.get_save_by_slot(1)["coins"], 2500)

        # Verifica que o jogador no Slot 1 agora tem 6% de aquecimento por tiro (-25%)
        p1 = Player()
        p1.reset(unlocked_upgrades=self.db.get_unlocked_upgrades(s1_id))
        self.assertAlmostEqual(p1.weapon.heat_per_shot, 6.0, places=2)

        # Agora com Nível 1 desbloqueado, permite comprar o Nível 2 (1355 moedas) -> Saldo 1145
        ok_lvl2, _ = self.shop.buy_upgrade(s1_id, "cooling_level_2")
        self.assertTrue(ok_lvl2)
        self.assertEqual(self.db.get_save_by_slot(1)["coins"], 1145)

        p1.reset(unlocked_upgrades=self.db.get_unlocked_upgrades(s1_id))
        self.assertAlmostEqual(p1.weapon.heat_per_shot, 4.0, places=2)

        # Verifica isolamento: Slot 2 continua com aquecimento base de 8%
        p2 = Player()
        p2.reset(unlocked_upgrades=self.db.get_unlocked_upgrades(s2_id))
        self.assertAlmostEqual(p2.weapon.heat_per_shot, 8.0, places=2)

    def test_buy_permanent_upgrades_and_extra_life_lifecycle_with_new_prices(self) -> None:
        self.saves.create_save(1, "Buyer")
        s1_id = int(self.db.get_save_by_slot(1)["id"])

        # Com 500 moedas, não consegue comprar Vida Extra (600 moedas)
        self.db.add_coins(s1_id, 500)
        self.assertFalse(self.shop.buy_upgrade(s1_id, "extra_life")[0])
        self.assertEqual(self.db.get_save_by_slot(1)["coins"], 500)

        # Adiciona +1100 moedas (total 1600) e compra Vida Extra (600) + Poder Sônico (1000)
        self.db.add_coins(s1_id, 1100)
        self.assertTrue(self.shop.buy_upgrade(s1_id, "extra_life")[0])
        self.assertFalse(self.shop.buy_upgrade(s1_id, "extra_life")[0])  # Limite de 1 no inventário
        self.assertTrue(self.shop.buy_upgrade(s1_id, "sonic_power")[0])
        self.assertEqual(self.db.get_save_by_slot(1)["coins"], 0)

        profile = self.db.get_save_by_slot(1)
        player = Player()
        player.reset(unlocked_upgrades=profile["upgrades"], extra_life_units=profile["extra_life"])
        self.assertEqual(player.extra_life.available_units, 1)
        self.assertTrue(player.sonic_power.unlocked)

        self.assertTrue(player.extra_life.try_consume_on_fatal_hit(db=self.db, save_id=s1_id))
        self.assertEqual(self.db.get_consumable_quantity(s1_id, "extra_life"), 0)
        self.assertTrue(player.extra_life.is_invulnerable)