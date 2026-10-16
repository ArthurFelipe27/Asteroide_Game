"""Testes da Loja de Melhorias, Vida Extra Consumível e Desbloqueio do Poder Sônico."""

import os
import tempfile
import unittest
import pygame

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

    def test_buy_permanent_upgrades_and_extra_life_lifecycle(self) -> None:
        self.saves.create_save(1, "Buyer")
        s1_id = int(self.db.get_save_by_slot(1)["id"])
        self.db.add_coins(s1_id, 600)

        self.assertTrue(self.shop.buy_upgrade(s1_id, "extra_life")[0])
        self.assertFalse(self.shop.buy_upgrade(s1_id, "extra_life")[0])
        self.assertTrue(self.shop.buy_upgrade(s1_id, "sonic_power")[0])

        profile = self.db.get_save_by_slot(1)
        player = Player()
        player.reset(unlocked_upgrades=profile["upgrades"], extra_life_units=profile["extra_life"])
        self.assertEqual(player.extra_life.available_units, 1)
        self.assertTrue(player.sonic_power.unlocked)

        self.assertTrue(player.extra_life.try_consume_on_fatal_hit(db=self.db, save_id=s1_id))
        self.assertEqual(self.db.get_consumable_quantity(s1_id, "extra_life"), 0)
        self.assertTrue(player.extra_life.is_invulnerable)