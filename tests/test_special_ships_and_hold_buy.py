"""
Testes automatizados para as 6 Naves Especiais (Japão, EUA, China, Brasil, Rússia, UE),
persistência dos requisitos de desbloqueio e Modal de Confirmação Hold-to-Buy na Loja.
"""

import os
import tempfile
import unittest
import pygame

from asteroids.core.asset_manager import AssetManager
from asteroids.database.repository import DatabaseManager
from asteroids.systems.save_manager import SaveManager
from asteroids.systems.achievement_manager import AchievementAndLoreSystem
from asteroids.entities.lore_fragment import get_all_fragments
from asteroids.ui.shop import ShopManager
from asteroids.game.game import AsteroidsGame


class TestSpecialShipsAndHoldToBuyModal(unittest.TestCase):
    def setUp(self) -> None:
        pygame.init()
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "test_special_ships.db")
        self.game = AsteroidsGame()
        self.game.db = DatabaseManager(self.db_path)
        self.game.save_manager = SaveManager(self.game.db)
        self.game.shop_manager = ShopManager(self.game.db)
        self.game.achievement_system = AchievementAndLoreSystem(self.game.db)
        self.game.save_manager.create_save(1, "Commander")
        self.save_id = int(self.game.save_manager.active_profile["id"])

    def tearDown(self) -> None:
        try:
            self.temp_dir.cleanup()
        except PermissionError:
            pass

    def test_all_six_special_ship_sprites_load_cleanly(self) -> None:
        assets = AssetManager.get_instance()
        special_keys = [
            "ship_vanguard_japan.png",
            "ship_vanguard_usa.png",
            "ship_vanguard_china.png",
            "ship_vanguard_russia.png",
            "ship_vanguard_eu.png",
            "ship_vanguard_brazil.png",
        ]
        for key in special_keys:
            surf = assets.get_ship_sprite(key, target_diameter=62)
            self.assertIsNotNone(surf, f"Falha ao carregar sprite {key}")
            self.assertGreater(surf.get_width(), 0)
            self.assertGreater(surf.get_height(), 0)

    def test_locked_special_ships_cannot_be_equipped_until_unlocked(self) -> None:
        # Nenhuma das 6 naves especiais começa desbloqueada em um save novo
        for key in (
            "ship_vanguard_japan.png",
            "ship_vanguard_usa.png",
            "ship_vanguard_china.png",
            "ship_vanguard_russia.png",
            "ship_vanguard_eu.png",
            "ship_vanguard_brazil.png",
        ):
            ok, _ = self.game.save_manager.set_active_ship_color(key)
            self.assertFalse(ok, f"Nave {key} não deveria equipar enquanto bloqueada")

    def test_japan_cumulative_5000_points_and_russia_1500m_and_brazil_boss_and_eu_5_fragments(self) -> None:
        # 1. Japão: soma acumulada entre múltiplas partidas (2200 + 2900 = 5100 >= 5000)
        self.game.db.record_match_result(self.save_id, "Commander", score=2200, distance=400.0, asteroids_destroyed=10)
        self.game.db.sync_special_ship_unlocks(self.save_id)
        self.game.save_manager.refresh_active_profile()
        self.assertFalse(self.game.save_manager.is_ship_unlocked("ship_vanguard_japan.png"))

        self.game.db.record_match_result(self.save_id, "Commander", score=2900, distance=600.0, asteroids_destroyed=12)
        newly_jp = self.game.db.sync_special_ship_unlocks(self.save_id)
        self.assertIn("ship_vanguard_japan.png", newly_jp)

        # 2. Rússia: atingir 1500m de distância
        self.assertFalse(self.game.save_manager.is_ship_unlocked("ship_vanguard_russia.png"))
        self.game.db.record_match_result(self.save_id, "Commander", score=100, distance=1520.5, asteroids_destroyed=5)
        newly_ru = self.game.db.sync_special_ship_unlocks(self.save_id)
        self.assertIn("ship_vanguard_russia.png", newly_ru)

        # 3. Brasil: derrotar o Asteroid Boss
        self.assertFalse(self.game.save_manager.is_ship_unlocked("ship_vanguard_brazil.png"))
        self.game.db.claim_boss_reward_idempotent(self.save_id, "run_boss_01", coin_amount=500)
        newly_br = self.game.db.sync_special_ship_unlocks(self.save_id)
        self.assertIn("ship_vanguard_brazil.png", newly_br)

        # 4. União Europeia: coletar todos os 5 fragmentos (sem duplicar o mesmo fragmento)
        frags = get_all_fragments()
        self.assertEqual(len(frags), 5)
        # Coleta o mesmo fragmento 5 vezes -> não deve desbloquear!
        for _ in range(5):
            self.game.db.collect_fragment(self.save_id, frags[0].key)
        self.game.db.sync_special_ship_unlocks(self.save_id)
        self.game.save_manager.refresh_active_profile()
        self.assertFalse(self.game.save_manager.is_ship_unlocked("ship_vanguard_eu.png"))

        # Coleta os outros 4 fragmentos distintos -> desbloqueia União Europeia!
        for f in frags[1:]:
            self.game.db.collect_fragment(self.save_id, f.key)
        newly_eu = self.game.db.sync_special_ship_unlocks(self.save_id)
        self.assertIn("ship_vanguard_eu.png", newly_eu)

        # Verifica persistência ao reabrir o banco e equipar uma nave desbloqueada
        reopened = DatabaseManager(self.db_path)
        unlocked_persisted = reopened.get_unlocked_ship_skins(self.save_id)
        for key in (
            "ship_vanguard_japan.png",
            "ship_vanguard_russia.png",
            "ship_vanguard_brazil.png",
            "ship_vanguard_eu.png",
        ):
            self.assertIn(key, unlocked_persisted)

        ok_equip, equipped_key = self.game.save_manager.set_active_ship_color("ship_vanguard_brazil.png")
        self.assertTrue(ok_equip)
        self.assertEqual(equipped_key, "ship_vanguard_brazil.png")

    def test_shop_hold_to_buy_modal_cancel_partial_release_and_atomic_complete(self) -> None:
        # Dá 20.000 moedas para testar compra de EUA (10.000) e China (10.000)
        self.game.db.add_coins(self.save_id, 20000)
        self.game.save_manager.refresh_active_profile()
        self.game.state = "SHOP"
        self.game._invalidate_ui_caches()

        items = self.game._get_cached_shop_items(self.save_id)
        usa_idx = next(i for i, it in enumerate(items) if it["key"] == "ship_skin_usa")
        china_idx = next(i for i, it in enumerate(items) if it["key"] == "ship_skin_china")

        # 1. Abre modal para Estados Unidos e clica em Cancelar -> nada alterado
        self.assertTrue(self.game._open_shop_confirm_modal(items[usa_idx]))
        self.assertIsNotNone(self.game.shop_confirm_item)
        self.game.render()

        self.game.shop_hold_mouse_active = True
        self.game.update_simulation(0.4)
        self.assertGreater(self.game.shop_hold_progress, 0.0)
        self.assertLess(self.game.shop_hold_progress, 1.0)

        self.game._close_shop_confirm_modal()
        self.assertIsNone(self.game.shop_confirm_item)
        self.assertEqual(self.game.shop_hold_progress, 0.0)
        self.assertEqual(self.game.db.get_save_coins(self.save_id), 20000)
        self.assertFalse(self.game.save_manager.is_ship_unlocked("ship_vanguard_usa.png"))

        # 2. Abre modal, segura parcialmente e solta -> reseta suavemente sem comprar
        self.assertTrue(self.game._open_shop_confirm_modal(items[usa_idx]))
        self.game.shop_hold_key_active = True
        self.game.update_simulation(0.6)
        prog_mid = self.game.shop_hold_progress
        self.assertGreater(prog_mid, 0.3)

        self.game.shop_hold_key_active = False
        self.game.update_simulation(0.5)
        self.assertEqual(self.game.shop_hold_progress, 0.0)
        self.assertIsNotNone(self.game.shop_confirm_item)
        self.assertEqual(self.game.db.get_save_coins(self.save_id), 20000)

        # 3. Segura até 100% -> conclui compra atomicamente, desconta 10.000 e fecha modal
        self.game.shop_hold_mouse_active = True
        self.game.update_simulation(self.game.shop_hold_duration + 0.1)
        self.assertIsNone(self.game.shop_confirm_item)
        self.assertEqual(self.game.db.get_save_coins(self.save_id), 10000)
        self.assertTrue(self.game.save_manager.is_ship_unlocked("ship_vanguard_usa.png"))

        # 4. Compra China (10.000) -> saldo zera (0) e impede compra dupla/saldo negativo
        items_after = self.game._get_cached_shop_items(self.save_id)
        self.assertFalse(self.game._open_shop_confirm_modal(items_after[usa_idx]))
        self.assertTrue(self.game._open_shop_confirm_modal(items_after[china_idx]))
        self.game.shop_hold_key_active = True
        self.game.update_simulation(self.game.shop_hold_duration + 0.1)
        self.assertEqual(self.game.db.get_save_coins(self.save_id), 0)
        self.assertTrue(self.game.save_manager.is_ship_unlocked("ship_vanguard_china.png"))

        # Garante que Hangar renderiza todas as 12 naves sem erros
        self.game.open_ship_customization_screen("SETTINGS_MENU")
        self.game.render()


if __name__ == "__main__":
    unittest.main()
