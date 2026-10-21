"""
Suite de testes automatizados para a Campanha por Fases (O Cerco de Pedra)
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

        phase_1 = self.campaign.get_phase_by_id("phase_1")
        self.assertIsNotNone(phase_1)
        self.assertEqual(phase_1.title, "O Cerco de Pedra")
        self.assertEqual(
            phase_1.cover_image_path,
            "assets/sprites/campaign/phase_1/Fase-1.jpg"
        )
        self.assertEqual(len(phase_1.slides), 7)

        for idx in range(1, 8):
            slide = phase_1.slides[idx - 1]
            self.assertEqual(slide.index, idx)
            self.assertEqual(
                slide.image_path,
                f"assets/sprites/campaign/phase_1/Slide-{idx}_Fase-1.jpg"
            )

    def test_all_seven_slide_texts_preserved_verbatim(self) -> None:
        phase_1 = self.campaign.get_phase_by_id("phase_1")
        expected_texts = [
            "O avanço da exploração espacial não foi suficiente para salvar a humanidade de si mesma. O esgotamento predatório de recursos culminou em uma guerra nuclear devastadora, transformando a Terra em uma carcaça radioativa estéril.",
            "Das cinzas do velho mundo, as nações sobreviventes forjaram a Frota de Colonização. O destino: Echo-7, um exoplaneta habitável e intocado, porém localizado nos confins do espaço profundo.",
            "Para cruzar essa distância colossal, a engenharia humana deu vida a três supernaves colossais — as Arcas: Santa Maria, Pandora e Yggdrasil. Todas impulsionadas e blindadas por Neocromo, um metal denso e prateado extraído até a última gota das profundezas de Marte.",
            "O trajeto obrigatório exigia cruzar o denso Cinturão de Asteroides, entre as órbitas de Marte e Júpiter. Um território caótico de silêncio e rochas milenares... e o esconderijo ideal para abutres espaciais.",
            "Sabendo que as Arcas carregavam as últimas reservas de Neocromo da humanidade, clãs de Piratas Cibernéticos montaram uma emboscada silenciosa, infiltrando-se camuflados entre as rochas do cinturão.",
            "O massacre foi fulminante. A Santa Maria e a Pandora foram partidas ao meio e abatidas no vácuo. A capitânia Yggdrasil sofreu danos catastróficos em seus escudos e propulsores. Na retaguarda, o esquadrão de escolta humana foi quase inteiramente obliterado pelo fogo pesado de uma monstruosa nave-capitânia pirata, disfarçada sob a casca de um asteroide escarlate.",
            "Um único piloto conseguiu manobrar através da tempestade de fogo e estilhaços: Tadano Silva. Sozinho nos controles de sua nave de assalto, sua missão não é mais apenas sobreviver — é aniquilar a fortaleza escarlate e impedir a aniquilação da última esperança da Terra."
        ]
        for i, expected in enumerate(expected_texts):
            self.assertEqual(phase_1.slides[i].text, expected)

    def test_story_navigation_advance_back_and_finish_on_7th_slide(self) -> None:
        phase_1 = self.campaign.get_phase_by_id("phase_1")
        self.controller.start(phase_1)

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
        phase_1 = self.campaign.get_phase_by_id("phase_1")
        self.controller.start(phase_1)
        self.assertTrue(self.controller.skip_to_gameplay())
        self.assertTrue(self.controller.skipped)
        self.assertTrue(self.controller.finished)
        self.assertFalse(self.controller.active)

        font = pygame.font.SysFont("consolas", 18, bold=True)
        for slide in phase_1.slides:
            lines = wrap_text_lines(slide.text, font, 824)
            self.assertGreaterEqual(len(lines), 2)
            self.assertLessEqual(len(lines), 5)
            for line in lines:
                self.assertLessEqual(font.size(line)[0], 824)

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

            # 3. Seleciona O Cerco de Pedra -> inicia a introdução narrativa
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