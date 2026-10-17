"""
Suite de testes automatizados para a Campanha por Fases (Prólogo)
e Introdução Narrativa de 7 Slides (Seção 11).
"""

import os
import tempfile
import unittest
import pygame

from asteroids.database.repository import DatabaseManager
from asteroids.systems.save_manager import SaveManager
from asteroids.systems.campaign_manager import CampaignManager
from asteroids.ui.story_intro import StoryIntroController, wrap_text_lines
from asteroids.game.game import AsteroidsGame


class TestCampaignPrologueAndStoryIntro(unittest.TestCase):
    def setUp(self) -> None:
        pygame.init()
        self.campaign = CampaignManager()
        self.controller = StoryIntroController()

    def test_prologue_phase_metadata_and_exact_8_image_paths(self) -> None:
        phases = self.campaign.get_available_phases()
        self.assertGreaterEqual(len(phases), 1)

        prologue = self.campaign.get_phase_by_id("phase_1")
        self.assertIsNotNone(prologue)
        self.assertEqual(prologue.title, "PRÓLOGO")
        self.assertEqual(
            prologue.cover_image_path,
            "assets/sprites/campaign/phase_1/Fase-1.jpg"
        )
        self.assertEqual(len(prologue.slides), 7)

        for idx in range(1, 8):
            slide = prologue.slides[idx - 1]
            self.assertEqual(slide.index, idx)
            self.assertEqual(
                slide.image_path,
                f"assets/sprites/campaign/phase_1/Slide-{idx}_Fase-1.jpg"
            )

    def test_all_seven_slide_texts_preserved_verbatim(self) -> None:
        prologue = self.campaign.get_phase_by_id("phase_1")
        expected_texts = [
            "Ano 2184. A Terra não passa de um eco cinzento, esgotada após décadas de colapso total. A única esperança da humanidade restou na Frota de Colonização",
            "Um comboio massivo transportando os últimos sobreviventes rumo ao Echo-7, um novo mundo fértil com gravidade e atmosfera idênticas às da antiga Terra.",
            "Mas a liberdade tem um preço alto no espaço profundo.",
            "Na altura do Cinturão de Órion, a frota foi cercada. O que parecia ser apenas uma colisão natural com rochas espaciais era, na verdade, uma emboscada tramada por piratas cibernéticos.",
            "Usando cascos de asteroides gigantes como camuflagem para esconder seus armamentos e naves (os OVNIs), eles destruíram o comboio principal para saquear os recursos e os criocentros.",
            "Você estava na escolta da retaguarda. Sua nave foi danificada, seus aliados estão em menor número, e os piratas controlam o setor.",
            "Recupere sucata, atualize seus sistemas na rede clandestina, destrua as patrulhas inimigas e faça picadinho do líder deles antes que fechem o cerco sobre a Frota de Colonização. Sua missão de sobrevivência começa agora."
        ]
        for i, expected in enumerate(expected_texts):
            self.assertEqual(prologue.slides[i].text, expected)

    def test_story_navigation_advance_back_and_finish_on_7th_slide(self) -> None:
        prologue = self.campaign.get_phase_by_id("phase_1")
        self.controller.start(prologue)

        self.assertTrue(self.controller.active)
        self.assertEqual(self.controller.progress_label, "01/07")
        # No primeiro slide, voltar não altera o índice
        self.assertFalse(self.controller.previous_slide())
        self.assertEqual(self.controller.current_index, 0)

        # Avança para o Slide 2
        self.assertFalse(self.controller.next_slide_or_finish())
        self.assertEqual(self.controller.progress_label, "02/07")

        # Retorna para o Slide 1
        self.assertTrue(self.controller.previous_slide())
        self.assertEqual(self.controller.progress_label, "01/07")

        # Avança pelos slides 1 -> 2 -> 3 -> 4 -> 5 -> 6 -> 7
        for expected_idx in range(1, 7):
            finished = self.controller.next_slide_or_finish()
            self.assertFalse(finished)
            self.assertEqual(self.controller.current_index, expected_idx)

        self.assertEqual(self.controller.progress_label, "07/07")
        # Pressionar avanço no 7º slide conclui a narrativa e sinaliza início do gameplay
        self.assertTrue(self.controller.next_slide_or_finish())
        self.assertTrue(self.controller.finished)
        self.assertFalse(self.controller.active)

    def test_story_skip_with_esc_and_word_wrap(self) -> None:
        prologue = self.campaign.get_phase_by_id("phase_1")
        self.controller.start(prologue)
        self.assertTrue(self.controller.skip_to_gameplay())
        self.assertTrue(self.controller.skipped)
        self.assertTrue(self.controller.finished)
        self.assertFalse(self.controller.active)

        font = pygame.font.SysFont("consolas", 19, bold=True)
        lines = wrap_text_lines(prologue.slides[6].text, font, 700)
        self.assertGreaterEqual(len(lines), 2)
        for line in lines:
            self.assertLessEqual(font.size(line)[0], 700)

    def test_full_navigation_flow_save_to_phase_select_to_story_to_gameplay(self) -> None:
        temp_dir = tempfile.TemporaryDirectory()
        try:
            temp_db_path = os.path.join(temp_dir.name, "test_campaign_flow.db")
            game = AsteroidsGame()
            game.db = DatabaseManager(temp_db_path)
            game.save_manager = SaveManager(game.db)

            # 1. Cria um slot de salvamento (não deve iniciar a partida direto)
            ok, _ = game.save_manager.create_save(1, "Colonizador")
            self.assertTrue(ok)
            game.state = "MENU"

            # 2. Escolhe jogar -> vai para a seleção de fases
            game.open_phase_select_screen()
            self.assertEqual(game.state, "PHASE_SELECT")
            game.render()

            # 3. Seleciona o Prólogo -> inicia a introdução narrativa
            self.assertTrue(game.select_phase_and_start_intro())
            self.assertEqual(game.state, "STORY_INTRO")

            # 4. Durante a narrativa, o gameplay não avança distância nem altera moedas/pontos
            game.update_simulation(1.0)
            self.assertEqual(game.scoring.distance_meters, 0.0)
            self.assertEqual(game.scoring.total_score, 0)
            game.render()

            # 5. Concluir ou pular a história inicia a partida preservando o save ativo
            if game.story_intro.skip_to_gameplay():
                game.start_new_game()

            self.assertEqual(game.state, "PLAYING")
            self.assertEqual(game.save_manager.active_slot_number, 1)
            self.assertEqual(game.save_manager.active_profile["player_name"], "Colonizador")
        finally:
            try:
                temp_dir.cleanup()
            except PermissionError:
                pass