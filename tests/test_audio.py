"""
Suite de testes automatizados para Configurações de Áudio, Volumes Independentes,
Persistência JSON, Modal de Créditos Musicais e Transições de Trilha (Seção 12).
"""

import os
import tempfile
import unittest
from pathlib import Path
import pygame

from asteroids.core.audio_settings import AudioSettings, level_to_float_volume
from asteroids.core.audio_manager import AudioManager
from asteroids.ui.music_notification import MusicCreditModal
from asteroids.database.repository import DatabaseManager
from asteroids.systems.save_manager import SaveManager
from asteroids.game.game import AsteroidsGame


class TestAudioSettingsAndVolumeConversion(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.json_path = Path(self.temp_dir.name) / "config" / "audio_settings.json"

    def tearDown(self) -> None:
        try:
            self.temp_dir.cleanup()
        except PermissionError:
            pass

    def test_defaults_11_discrete_levels_and_conversion_formula(self) -> None:
        settings = AudioSettings(config_path=self.json_path)
        self.assertEqual(settings.music_volume, 7)
        self.assertEqual(settings.shot_volume, 8)
        self.assertEqual(settings.impact_volume, 8)

        # Verifica os 11 níveis discretos (0 a 10) e a regra volume_real = nivel / 10
        expected_pairs = [
            (0, 0.0), (1, 0.1), (2, 0.2), (3, 0.3), (4, 0.4),
            (5, 0.5), (6, 0.6), (7, 0.7), (8, 0.8), (9, 0.9), (10, 1.0)
        ]
        for lvl, expected_float in expected_pairs:
            self.assertAlmostEqual(level_to_float_volume(lvl), expected_float, places=2)

        # Clamping fora do intervalo [0, 10]
        settings.set_music_volume(-5)
        self.assertEqual(settings.music_volume, 0)
        settings.set_music_volume(15)
        self.assertEqual(settings.music_volume, 10)

    def test_independent_controls_and_json_persistence_across_restarts(self) -> None:
        settings = AudioSettings(config_path=self.json_path)
        settings.set_music_volume(3)
        self.assertEqual(settings.music_volume, 3)
        self.assertEqual(settings.shot_volume, 8)
        self.assertEqual(settings.impact_volume, 8)

        settings.set_shot_volume(0)
        self.assertEqual(settings.music_volume, 3)
        self.assertEqual(settings.shot_volume, 0)
        self.assertEqual(settings.impact_volume, 8)

        settings.set_impact_volume(10)
        self.assertEqual(settings.music_volume, 3)
        self.assertEqual(settings.shot_volume, 0)
        self.assertEqual(settings.impact_volume, 10)

        # Reabre outra instância lendo o mesmo arquivo JSON
        reloaded = AudioSettings(config_path=self.json_path)
        self.assertEqual(reloaded.music_volume, 3)
        self.assertEqual(reloaded.shot_volume, 0)
        self.assertEqual(reloaded.impact_volume, 10)

    def test_corrupted_json_falls_back_gracefully_to_defaults(self) -> None:
        self.json_path.parent.mkdir(parents=True, exist_ok=True)
        self.json_path.write_text("{corrupted_json_syntax", encoding="utf-8")

        recovered = AudioSettings(config_path=self.json_path)
        self.assertEqual(recovered.music_volume, 7)
        self.assertEqual(recovered.shot_volume, 8)
        self.assertEqual(recovered.impact_volume, 8)


class TestMusicCreditModalAndAudioTransitions(unittest.TestCase):
    def setUp(self) -> None:
        pygame.init()
        self.temp_dir = tempfile.TemporaryDirectory()
        self.json_path = Path(self.temp_dir.name) / "audio_settings.json"

    def tearDown(self) -> None:
        try:
            self.temp_dir.cleanup()
        except PermissionError:
            pass

    def test_music_credit_modal_4_seconds_lifecycle(self) -> None:
        modal = MusicCreditModal(duration=4.0)
        self.assertFalse(modal.active)

        modal.trigger("WAITING FOR THE BURN", "Tutu")
        self.assertTrue(modal.active)
        self.assertEqual(modal.track_title, "WAITING FOR THE BURN")
        self.assertEqual(modal.track_author, "Tutu")

        # Após 3.5s ainda está visível
        self.assertTrue(modal.update(3.5))
        self.assertTrue(modal.active)

        # Após +0.6s (4.1s total) desaparece automaticamente
        self.assertFalse(modal.update(0.6))
        self.assertFalse(modal.active)

    def test_audio_settings_screen_and_campaign_music_state_transitions(self) -> None:
        db_path = os.path.join(self.temp_dir.name, "test_audio_game.db")
        game = AsteroidsGame()
        game.db = DatabaseManager(db_path)
        game.save_manager = SaveManager(game.db)
        game.audio_settings = AudioSettings(config_path=self.json_path)
        game.audio_manager = AudioManager(game.audio_settings)
        game.sfx = game.audio_manager
        game.save_manager.create_save(1, "AudioTester")

        # 1. Abre e fecha a tela de Configurações de Áudio
        game.open_audio_settings_screen("MENU")
        self.assertEqual(game.state, "AUDIO_SETTINGS")
        game.render()

        # Ajusta volume de música pelo controle 0 (-1 -> de 7 para 6)
        game.audio_cursor_index = 0
        game._adjust_selected_audio_control(-1)
        self.assertEqual(game.audio_settings.music_volume, 6)

        game.close_audio_settings_screen()
        self.assertEqual(game.state, "MENU")

        # 2. Durante a seleção de fases e nos slides narrativos, a música da fase NÃO inicia
        game.open_phase_select_screen()
        self.assertEqual(game.state, "PHASE_SELECT")
        game.select_phase_and_start_intro()
        self.assertEqual(game.state, "STORY_INTRO")
        self.assertIsNone(game.audio_manager.current_track_key)
        self.assertFalse(game.music_modal.active)

        # 3. Ao iniciar o gameplay do Prólogo, o jogo continua funcional mesmo se o .mp3 não existir
        game.start_new_game()
        self.assertEqual(game.state, "PLAYING")

        # 4. Nível 0 silencia tiros e impactos sem lançar exceções
        game.audio_manager.set_shot_volume_level(0)
        game.audio_manager.set_impact_volume_level(0)
        game.sfx.play_laser()
        game.sfx.play_explosion()