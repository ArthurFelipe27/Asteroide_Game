"""
Testes de regressão para as correções da auditoria técnica:
- Destruição segura sem colisão por reciclagem de id()
- CCD em OVNIs, Boss e projéteis inimigos
- Invulnerabilidade pós-escudo (i-frames) contra dano duplo de fragmentos
- Clamp de posição na colisão com o Boss
- Decaimento de partículas independente de FPS e ciclo de vida de VFX
- Controle de volume em efeitos auxiliares e resolução de música em assets/music
"""

import os
import tempfile
import unittest
from pathlib import Path
import pygame

from asteroids.core.audio_settings import AudioSettings
from asteroids.core.audio_manager import AudioManager
from asteroids.core.settings import SCREEN_WIDTH, PLAYFIELD_HEIGHT
from asteroids.database.repository import DatabaseManager
from asteroids.systems.save_manager import SaveManager
from asteroids.entities.asteroid import Asteroid
from asteroids.entities.ufo import UFO
from asteroids.entities.boss import AsteroidBoss
from asteroids.entities.projectile import Projectile
from asteroids.entities.enemy_projectile import EnemyProjectile
from asteroids.entities.powerup import PowerUp
from asteroids.game.game import AsteroidsGame, Particle, ShockwaveRing, FloatingText


class TestAuditRegressionFixes(unittest.TestCase):
    def setUp(self) -> None:
        pygame.init()
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "test_audit.db")
        self.game = AsteroidsGame()
        self.game.db = DatabaseManager(self.db_path)
        self.game.save_manager = SaveManager(self.game.db)
        self.game.save_manager.create_save(1, "Auditor")
        self.game.start_new_game()

    def tearDown(self) -> None:
        try:
            self.temp_dir.cleanup()
        except PermissionError:
            pass

    def test_ccd_fast_projectile_hits_ufo_without_tunneling(self) -> None:
        ufo = UFO(pygame.Vector2(400, 300))
        self.game.ufos_group.add(ufo)

        # Projétil atravessou o OVNI em um único frame (prev_pos antes, pos depois)
        proj = Projectile(pygame.Vector2(360, 300), pygame.Vector2(1, 0))
        proj.prev_pos = pygame.Vector2(360, 300)
        proj.pos = pygame.Vector2(440, 300)
        self.game.projectiles_group.add(proj)

        self.game._check_collisions()

        self.assertTrue(ufo.is_destroyed)
        self.assertNotIn(ufo, self.game.ufos_group)
        self.assertTrue(proj.has_hit)
        self.assertEqual(self.game.scoring.ufos_destroyed, 1)

    def test_ccd_fast_enemy_projectile_hits_player(self) -> None:
        self.game.player.pos = pygame.Vector2(500, 400)
        self.game.player.shield.reset(max_charges=1)

        e_proj = EnemyProjectile(pygame.Vector2(450, 400), pygame.Vector2(550, 400))
        e_proj.prev_pos = pygame.Vector2(450, 400)
        e_proj.pos = pygame.Vector2(550, 400)
        self.game.enemy_projectiles_group.add(e_proj)

        self.game._check_collisions()

        self.assertTrue(e_proj.has_hit)
        self.assertEqual(self.game.player.shield.charges, 0)
        self.assertTrue(self.game.player.shield.is_post_impact_invulnerable)

    def test_shield_post_impact_iframes_prevent_double_hit(self) -> None:
        self.game.player.pos = pygame.Vector2(500, 400)
        self.game.player.shield.reset(max_charges=2)

        self.game._handle_hostile_hit_on_player("TESTE 1")
        self.assertEqual(self.game.player.shield.charges, 1)
        self.assertTrue(self.game.player.shield.is_post_impact_invulnerable)

        # Segundo impacto imediato durante i-frames não deve consumir a 2ª carga
        self.game._handle_hostile_hit_on_player("TESTE 2")
        self.assertEqual(self.game.player.shield.charges, 1)

        # Após expirar a janela de i-frames, o próximo impacto consome normalmente
        self.game.player.shield.update(0.70)
        self.assertFalse(self.game.player.shield.is_post_impact_invulnerable)
        self.game._handle_hostile_hit_on_player("TESTE 3")
        self.assertEqual(self.game.player.shield.charges, 0)

    def test_boss_projectile_uid_unique_and_damage_consistent(self) -> None:
        boss = AsteroidBoss(max_health=100)
        boss.activate_combat()
        p1 = Projectile(pygame.Vector2(500, 200), pygame.Vector2(0, -1))
        p2 = Projectile(pygame.Vector2(500, 200), pygame.Vector2(0, -1))
        self.assertNotEqual(p1.uid, p2.uid)

        self.assertTrue(boss.take_projectile_damage(p1, damage=10))
        self.assertFalse(boss.take_projectile_damage(p1, damage=10))
        self.assertTrue(boss.take_projectile_damage(p2, damage=10))
        self.assertEqual(boss.health, 80)

    def test_player_boss_collision_clamps_player_inside_arena(self) -> None:
        self.game.state = "BOSS_FIGHT"
        self.game.boss = AsteroidBoss()
        self.game.boss.activate_combat()
        self.game.boss.pos = pygame.Vector2(500, 60)
        self.game.player.pos = pygame.Vector2(500, 10)
        self.game.player.shield.reset(max_charges=1)

        self.game._check_collisions()

        self.assertGreaterEqual(self.game.player.pos.x, self.game.player.radius)
        self.assertLessEqual(self.game.player.pos.x, SCREEN_WIDTH - self.game.player.radius)
        self.assertGreaterEqual(self.game.player.pos.y, self.game.player.radius)
        self.assertLessEqual(self.game.player.pos.y, PLAYFIELD_HEIGHT - self.game.player.radius)

    def test_particle_dt_independence_and_vfx_render(self) -> None:
        p_60 = Particle(
            pygame.Vector2(100, 100), (255, 200, 0), velocity=pygame.Vector2(100, 0)
        )
        p_30 = Particle(
            pygame.Vector2(100, 100), (255, 200, 0), velocity=pygame.Vector2(100, 0)
        )
        for _ in range(6):
            p_60.update(1.0 / 60.0)
        for _ in range(3):
            p_30.update(1.0 / 30.0)
        self.assertAlmostEqual(p_60.velocity.x, p_30.velocity.x, places=2)

        surf = pygame.Surface((200, 200))
        sw = ShockwaveRing(pygame.Vector2(100, 100), 40.0, (0, 220, 255), duration=0.3)
        ft = FloatingText(
            pygame.Vector2(100, 100), "+50", (255, 215, 0), self.game.ui.font_small, duration=0.5
        )
        self.assertTrue(sw.update(0.1))
        self.assertTrue(ft.update(0.1))
        sw.draw(surf)
        ft.draw(surf)
        self.assertFalse(sw.update(0.3))
        self.assertFalse(ft.update(0.5))

    def test_powerup_renders_symbol_and_audio_resolves_music(self) -> None:
        pu = PowerUp("triple_shot", pygame.Vector2(300, 300))
        pu.update(0.1)
        self.assertIsNotNone(pu.image)

        pu_shield = PowerUp("shield_upgrade", pygame.Vector2(320, 320))
        pu_shield.update(0.1)
        self.assertIsNotNone(pu_shield.base_sprite)
        self.assertIsNotNone(pu_shield.image)

        json_path = Path(self.temp_dir.name) / "audio.json"
        settings = AudioSettings(config_path=json_path)
        manager = AudioManager(settings)
        resolved = manager.resolve_music_path("Waiting_for_the_Burn.mp3")
        self.assertIsNotNone(resolved)
        self.assertTrue(resolved.exists())

        manager.set_impact_volume_level(0)
        manager.play_coin()
        manager.play_powerup()
        manager.play_boss_alert()
        manager.play_extra_life()

    def test_story_intro_buttons_navigation_skip_and_return_to_menu(self) -> None:
        self.game.open_phase_select_screen("PLAY_MENU")
        self.assertTrue(self.game.select_phase_and_start_intro())
        self.assertEqual(self.game.state, "STORY_INTRO")
        self.game.render()

        rects = self.game.ui.get_story_intro_button_rects()
        self.assertEqual(len(rects), 4)

        # Botão 1: Próximo Slide (0 -> 1)
        self.game._execute_story_intro_button_action(1)
        self.assertEqual(self.game.story_intro.current_index, 1)

        # Botão 0: Slide Anterior (1 -> 0)
        self.game._execute_story_intro_button_action(0)
        self.assertEqual(self.game.story_intro.current_index, 0)

        # Botão 3: Voltar ao Menu cancela a intro e retorna ao MENU
        self.game._execute_story_intro_button_action(3)
        self.assertEqual(self.game.state, "MENU")
        self.assertFalse(self.game.story_intro.active)

        # Botão 2: Pular Slide inicia a partida diretamente
        self.game.open_phase_select_screen("PLAY_MENU")
        self.game.select_phase_and_start_intro()
        self.game._execute_story_intro_button_action(2)
        self.assertEqual(self.game.state, "PLAYING")


if __name__ == "__main__":
    unittest.main()
