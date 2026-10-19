"""
Suite completa de testes automatizados para a Expansão (Seção 11):
- Isolamento de Conquistas, Estatísticas e Fragmentos por Save
- As 5 Conquistas: Primeiro Sangue Espacial, Caçador de Relíquias,
  Esquiva Mestra (escudo vs integridade), John Wick? (100 vs 101 OVNIs)
  e O Último Guerreiro
- Fragmentos Narrativos (Coleta física no espaço + Recompensas de Boss/Fase)
- Fluxo de navegação: Morte -> Loja -> Retorno sem slides vs Menu Principal -> Slides
- Reformulação do Lobby (Continuar Save condicional, Configuração, Créditos)
"""

import os
import tempfile
import unittest
import pygame

from asteroids.database.repository import DatabaseManager
from asteroids.systems.save_manager import SaveManager
from asteroids.systems.achievement_manager import AchievementAndLoreSystem
from asteroids.entities.lore_fragment import (
    get_fragments_by_sector,
    LoreFragmentItem,
    LoreFragmentSpawner
)
from asteroids.game.game import AsteroidsGame


class TestAchievementsFragmentsAndSaveIsolation(unittest.TestCase):
    def setUp(self) -> None:
        pygame.init()
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "test_expansion.db")
        self.db = DatabaseManager(self.db_path)
        self.saves = SaveManager(self.db)
        self.system = AchievementAndLoreSystem(self.db)

        self.saves.create_save(1, "SaveUm")
        self.saves.create_save(2, "SaveDois")
        self.s1_id = int(self.db.get_save_by_slot(1)["id"])
        self.s2_id = int(self.db.get_save_by_slot(2)["id"])

    def tearDown(self) -> None:
        try:
            self.temp_dir.cleanup()
        except PermissionError:
            pass

    def test_new_save_starts_empty_and_isolates_between_slots(self) -> None:
        self.assertEqual(self.db.get_unlocked_achievements(self.s1_id), {})
        self.assertEqual(self.db.get_collected_fragments(self.s1_id), {})
        self.assertEqual(self.db.get_total_ufos_destroyed(self.s1_id), 0)

        # Desbloqueia Primeiro Sangue e coleta 1 fragmento no Save 1
        unlocked = self.system.on_ufo_destroyed(self.s1_id, count=1)
        self.assertEqual(len(unlocked), 1)
        self.assertEqual(unlocked[0].key, "first_blood_space")

        frag, _ = self.system.collect_or_award_fragment(
            self.s1_id, "orion_frag_1_earth_echo", expected_method="space_pickup"
        )
        self.assertIsNotNone(frag)

        # Save 2 permanece 100% intocado
        self.assertEqual(self.db.get_unlocked_achievements(self.s2_id), {})
        self.assertEqual(self.db.get_collected_fragments(self.s2_id), {})
        self.assertEqual(self.db.get_total_ufos_destroyed(self.s2_id), 0)

        # Persistência após reabrir o banco SQLite
        reopened_db = DatabaseManager(self.db_path)
        self.assertIn("first_blood_space", reopened_db.get_unlocked_achievements(self.s1_id))
        self.assertIn("orion_frag_1_earth_echo", reopened_db.get_collected_fragments(self.s1_id))

    def test_first_blood_and_john_wick_100_vs_101_ufos_across_matches(self) -> None:
        # 1º OVNI -> desbloqueia Primeiro Sangue Espacial, mas não John Wick?
        u1 = self.system.on_ufo_destroyed(self.s1_id, count=1)
        self.assertEqual([a.key for a in u1], ["first_blood_space"])

        # Mais 99 OVNIs (total = 100 OVNIs) -> John Wick? deve continuar bloqueada!
        u100 = self.system.on_ufo_destroyed(self.s1_id, count=99)
        self.assertEqual(u100, [])
        self.assertEqual(self.db.get_total_ufos_destroyed(self.s1_id), 100)
        self.assertNotIn("john_wick", self.db.get_unlocked_achievements(self.s1_id))

        # 101º OVNI (> 100) -> desbloqueia John Wick?!
        u101 = self.system.on_ufo_destroyed(self.s1_id, count=1)
        self.assertEqual([a.key for a in u101], ["john_wick"])
        self.assertEqual(self.db.get_total_ufos_destroyed(self.s1_id), 101)

        # Destruições seguintes não duplicam o desbloqueio
        self.assertEqual(self.system.on_ufo_destroyed(self.s1_id, count=5), [])

    def test_relic_hunter_unlocks_only_when_all_orion_fragments_collected(self) -> None:
        orion_frags = get_fragments_by_sector("Setor Órion")
        self.assertEqual(len(orion_frags), 5)

        # Coleta os 4 primeiros -> ainda não desbloqueia Caçador de Relíquias
        for frag_def in orion_frags[:-1]:
            f_res, a_res = self.system.collect_or_award_fragment(self.s1_id, frag_def.key)
            self.assertIsNotNone(f_res)
            self.assertEqual(a_res, [])

        # Coleta o 5º e último fragmento do Setor Órion -> desbloqueia Caçador de Relíquias!
        last_def = orion_frags[-1]
        f_last, a_last = self.system.collect_or_award_fragment(self.s1_id, last_def.key)
        self.assertIsNotNone(f_last)
        self.assertEqual([a.key for a in a_last], ["relic_hunter"])

        # Tentar coletar novamente é idempotente e não duplica nada
        f_dup, a_dup = self.system.collect_or_award_fragment(self.s1_id, last_def.key)
        self.assertIsNone(f_dup)
        self.assertEqual(a_dup, [])

    def test_master_dodge_and_last_warrior_conditions(self) -> None:
        # 1ª tentativa contra o Boss: sofreu dano na integridade (hull_damage_taken=True)
        # Ganha o fragmento do Boss, mas NÃO ganha Esquiva Mestra
        frag1, achs1 = self.system.on_prologue_boss_defeated(
            self.s1_id, hull_damage_taken=True
        )
        self.assertIsNotNone(frag1)
        self.assertEqual(frag1.key, "orion_frag_4_boss_core")
        self.assertEqual(achs1, [])
        self.assertNotIn("master_dodge", self.db.get_unlocked_achievements(self.s1_id))

        # 2ª tentativa contra o Boss: sem dano na integridade (escudo absorveu ou desviou)
        # Ganha Esquiva Mestra e NÃO duplica o fragmento do Boss
        frag2, achs2 = self.system.on_prologue_boss_defeated(
            self.s1_id, hull_damage_taken=False
        )
        self.assertIsNone(frag2)
        self.assertEqual([a.key for a in achs2], ["master_dodge"])

        # Conclusão oficial da fase Prólogo -> desbloqueia O Último Guerreiro e o 5º fragmento
        frag_win, achs_win = self.system.on_phase_officially_completed(
            self.s1_id, phase_id="phase_1"
        )
        self.assertIsNotNone(frag_win)
        self.assertEqual(frag_win.key, "orion_frag_5_prologue_victory")
        self.assertEqual([a.key for a in achs_win], ["last_warrior"])

    def test_unknown_fragments_hide_narrative_text_and_spawner_skips_collected(self) -> None:
        view_before = self.system.get_fragments_view_for_save(self.s1_id)
        self.assertFalse(view_before[0]["is_collected"])
        self.assertIn("Desconhecido", view_before[0]["title"])
        self.assertNotIn("Comandante Vance", view_before[0]["narrative_text"])

        # Coleta os 3 fragmentos de espaço
        for key in ("orion_frag_1_earth_echo", "orion_frag_2_echo7_probe", "orion_frag_3_cryocenter_sos"):
            self.system.collect_or_award_fragment(self.s1_id, key, expected_method="space_pickup")

        view_after = self.system.get_fragments_view_for_save(self.s1_id)
        self.assertTrue(view_after[0]["is_collected"])
        self.assertIn("Comandante Vance", view_after[0]["narrative_text"])

        # Spawner não gera mais nenhum fragmento físico pois todos os 3 já foram coletados
        spawner = LoreFragmentSpawner(interval=2.0, chance=1.0)
        collected_keys = set(self.db.get_collected_fragments(self.s1_id).keys())
        item = spawner.try_spawn(
            dt=3.0,
            player_pos=pygame.Vector2(500, 375),
            phase_id="phase_1",
            collected_keys=collected_keys,
            active_fragment_keys=set()
        )
        self.assertIsNone(item)


class TestLobbyNavigationAndSessionShopFlow(unittest.TestCase):
    def setUp(self) -> None:
        pygame.init()
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "test_nav.db")
        self.game = AsteroidsGame()
        self.game.db = DatabaseManager(self.db_path)
        self.game.save_manager = SaveManager(self.game.db)
        self.game.achievement_system = AchievementAndLoreSystem(self.game.db)

    def tearDown(self) -> None:
        try:
            self.temp_dir.cleanup()
        except PermissionError:
            pass

    def test_conditional_continue_save_and_new_lobby_sections(self) -> None:
        # Save recém-criado sem progresso: 'Continuar Save' NÃO deve aparecer no menu
        self.game.save_manager.create_save(1, "Novato")
        self.game.save_manager.refresh_active_profile()
        keys_initial = [k for k, _ in self.game.get_main_menu_items()]
        self.assertNotIn("continue_save", keys_initial)

        # Após iniciar uma fase da campanha: 'Continuar Save' passa a aparecer
        self.game.open_phase_select_screen()
        self.game.select_phase_and_start_intro()
        keys_after = [k for k, _ in self.game.get_main_menu_items()]
        self.assertIn("continue_save", keys_after)

        # Verifica abertura e renderização de Fragmentos & Conquistas e Créditos
        self.game.open_collection_screen()
        self.assertEqual(self.game.state, "COLLECTION")
        self.game.render()

        self.game.open_credits_screen()
        self.assertEqual(self.game.state, "CREDITS")
        self.game.render()

    def test_situation_a_shop_return_skips_slides_vs_situation_b_menu_shows_slides(self) -> None:
        self.game.save_manager.create_save(1, "Veterano")
        self.game.start_new_game()
        self.assertEqual(self.game.state, "PLAYING")

        # Jogador morre -> vai para GAME_OVER e abre a Loja (Situação A)
        self.game._trigger_game_over()
        self.assertEqual(self.game.state, "GAME_OVER")

        self.game.open_shop_from_session()
        self.assertEqual(self.game.state, "SHOP")
        self.assertTrue(self.game.shop_opened_from_session)

        # Retornar da loja para a partida vai direto para PLAYING sem rever os slides
        self.game.resume_match_from_session_shop()
        self.assertEqual(self.game.state, "PLAYING")

        # Situação B: Jogador sai para o Menu Principal -> encerra sessão
        self.game.return_to_lobby()
        self.assertEqual(self.game.state, "MENU")
        self.assertFalse(self.game.in_campaign_session)

        # Ao escolher Jogar/Continuar pelo Lobby, passa pela Seleção de Fase e pelos Slides
        self.game.open_phase_select_screen()
        self.assertEqual(self.game.state, "PHASE_SELECT")
        self.game.select_phase_and_start_intro()
        self.assertEqual(self.game.state, "STORY_INTRO")