"""
Módulo principal de execução do jogo Asteroids 2D.
Integra Escudo, Armamento, Power-ups e persistência SQLite.
"""

import array
import math
import random
import sys
from typing import List
import pygame

from settings import (
    SCREEN_WIDTH,
    SCREEN_HEIGHT,
    FPS,
    TITLE,
    INITIAL_SPAWN_INTERVAL,
    MIN_SPAWN_INTERVAL,
    MAX_ACTIVE_ASTEROIDS,
    POWERUP_SPAWN_INTERVAL,
    POWERUP_SPAWN_CHANCE,
    COLOR_ORANGE,
    COLOR_YELLOW,
    COLOR_WHITE,
    COLOR_RED,
    COLOR_CYAN,
    COLOR_GREEN,
    COLOR_PURPLE
)
from database import DatabaseManager
from scoring import ScoreManager
from player import Player
from asteroid import Asteroid, spawn_edge_asteroid
from projectile import Projectile
from powerup import PowerUp, PowerUpSpawner
from weapon import WeaponSystem
from ui import UIManager


class Particle:
    """Partícula visual para explosões e escudos."""

    def __init__(self, pos: pygame.Vector2, color: tuple, speed_max: float = 240.0) -> None:
        self.pos = pygame.Vector2(pos)
        angle = random.uniform(0, 360)
        speed = random.uniform(40.0, speed_max)
        self.velocity = pygame.Vector2(1, 0).rotate(angle) * speed
        self.lifetime = random.uniform(0.35, 0.85)
        self.age = 0.0
        self.color = color
        self.radius = random.randint(2, 4)

    def update(self, dt: float) -> bool:
        self.age += dt
        self.pos += self.velocity * dt
        self.velocity *= 0.96
        return self.age < self.lifetime

    def draw(self, surface: pygame.Surface) -> None:
        pygame.draw.circle(
            surface, self.color, (round(self.pos.x), round(self.pos.y)), self.radius
        )


class SoundEffects:
    """Sintetiza efeitos sonoros em memória (laser, explosão, coleta e absorção)."""

    def __init__(self) -> None:
        self.enabled = False
        try:
            pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
            self.laser = self._tone(780, 180, 0.08)
            self.explosion = self._noise(0.22)
            self.powerup = self._tone(350, 880, 0.16)
            self.shield_hit = self._tone(160, 60, 0.28)
            self.enabled = True
        except pygame.error:
            self.enabled = False

    def _tone(self, f_start: float, f_end: float, dur: float):
        n = int(22050 * dur)
        buf = array.array("h")
        for i in range(n):
            t = i / 22050
            f = f_start + (f_end - f_start) * (i / n)
            val = int(8500 * math.sin(2.0 * math.pi * f * t))
            buf.append(val)
        return pygame.mixer.Sound(buffer=buf)

    def _noise(self, dur: float):
        n = int(22050 * dur)
        buf = array.array("h")
        for i in range(n):
            envelope = 1.0 - (i / n)
            val = int(random.uniform(-11000, 11000) * envelope)
            buf.append(val)
        return pygame.mixer.Sound(buffer=buf)

    def play_laser(self):
        if self.enabled: self.laser.play()
    def play_explosion(self):
        if self.enabled: self.explosion.play()
    def play_powerup(self):
        if self.enabled: self.powerup.play()
    def play_shield_hit(self):
        if self.enabled: self.shield_hit.play()


class AsteroidsGame:
    """Classe controladora principal com suporte a escudos e power-ups."""

    def __init__(self) -> None:
        pygame.init()
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        pygame.display.set_caption(TITLE)
        self.clock = pygame.time.Clock()

        self.db = DatabaseManager()
        self.scoring = ScoreManager()
        self.ui = UIManager()
        self.sfx = SoundEffects()

        self.state = "MENU"
        self.player_name = "Piloto"
        self.menu_index = 0
        self.high_score = self.db.get_high_score()
        self.top_scores_cache = self.db.get_top_scores(10)
        self.is_new_record = False

        self.player = Player()
        self.asteroids_group = pygame.sprite.Group()
        self.projectiles_group = pygame.sprite.Group()
        self.powerups_group = pygame.sprite.Group()
        self.powerup_spawner = PowerUpSpawner(POWERUP_SPAWN_INTERVAL, POWERUP_SPAWN_CHANCE)
        self.particles: List[Particle] = []

        self.spawn_timer = 0.0

    def start_new_game(self) -> None:
        self.scoring.reset()
        self.player.reset()
        self.asteroids_group.empty()
        self.projectiles_group.empty()
        self.powerups_group.empty()
        self.powerup_spawner.reset()
        self.particles.clear()

        self.high_score = self.db.get_high_score()
        self.is_new_record = False
        self.spawn_timer = 0.0

        for _ in range(4):
            self.asteroids_group.add(spawn_edge_asteroid(self.player.pos, 0.0))

        self.state = "PLAYING"

    def _spawn_explosion(self, pos: pygame.Vector2, count: int, colors: list, speed: float = 240.0) -> None:
        for _ in range(count):
            self.particles.append(Particle(pos, random.choice(colors), speed))

    def handle_events(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.quit_game()

            if event.type != pygame.KEYDOWN:
                continue

            if self.state == "MENU":
                if event.key == pygame.K_UP:
                    self.menu_index = (self.menu_index - 1) % 3
                elif event.key == pygame.K_DOWN:
                    self.menu_index = (self.menu_index + 1) % 3
                elif event.key == pygame.K_RETURN:
                    if self.menu_index == 0:
                        self.start_new_game()
                    elif self.menu_index == 1:
                        self.top_scores_cache = self.db.get_top_scores(10)
                        self.state = "HIGH_SCORES"
                    elif self.menu_index == 2:
                        self.quit_game()
                elif event.key == pygame.K_BACKSPACE:
                    self.player_name = self.player_name[:-1]
                else:
                    if len(self.player_name) < 15 and event.unicode.isprintable():
                        self.player_name += event.unicode

            elif self.state == "PLAYING":
                if event.key in (pygame.K_ESCAPE, pygame.K_p):
                    self.state = "PAUSED"
                elif event.key == pygame.K_SPACE:
                    projectiles = self.player.try_shoot()
                    if projectiles:
                        for p in projectiles:
                            self.projectiles_group.add(p)
                        self.sfx.play_laser()

            elif self.state == "PAUSED":
                if event.key in (pygame.K_ESCAPE, pygame.K_p):
                    self.state = "PLAYING"
                elif event.key == pygame.K_r:
                    self.start_new_game()
                elif event.key == pygame.K_m:
                    self.state = "MENU"

            elif self.state == "GAME_OVER":
                if event.key in (pygame.K_RETURN, pygame.K_r):
                    self.start_new_game()
                elif event.key == pygame.K_h:
                    self.top_scores_cache = self.db.get_top_scores(10)
                    self.state = "HIGH_SCORES"
                elif event.key == pygame.K_m:
                    self.state = "MENU"
                elif event.key == pygame.K_ESCAPE:
                    self.quit_game()

            elif self.state == "HIGH_SCORES":
                if event.key in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_m):
                    self.state = "MENU"

    def update_simulation(self, dt: float) -> None:
        self.particles = [p for p in self.particles if p.update(dt)]
        self.ui.update_notifications(dt)

        if self.state != "PLAYING":
            return

        keys = pygame.key.get_pressed()
        if keys[pygame.K_SPACE]:
            projectiles = self.player.try_shoot()
            if projectiles:
                for p in projectiles:
                    self.projectiles_group.add(p)
                self.sfx.play_laser()

        if self.player.alive_status:
            pixels_moved = self.player.handle_Update(dt, keys)
            self.scoring.update_from_movement(pixels_moved, dt)

        self.projectiles_group.update(dt)
        self.asteroids_group.update(dt)
        self.powerups_group.update(dt)

        # Geração procedural de Power-ups no espaço
        new_powerup = self.powerup_spawner.try_spawn(
            dt, self.player.pos, len(self.powerups_group)
        )
        if new_powerup:
            self.powerups_group.add(new_powerup)

        # Geração de Asteroides
        self.spawn_timer += dt
        dynamic_interval = max(
            MIN_SPAWN_INTERVAL,
            INITIAL_SPAWN_INTERVAL - (self.scoring.distance_meters / 350.0)
        )
        if (
            self.spawn_timer >= dynamic_interval
            and len(self.asteroids_group) < MAX_ACTIVE_ASTEROIDS
        ):
            self.spawn_timer = 0.0
            self.asteroids_group.add(
                spawn_edge_asteroid(self.player.pos, self.scoring.distance_meters)
            )

        self._check_collisions()

    def _check_collisions(self) -> None:
        # 1. Projéteis vs Asteroides
        for proj in list(self.projectiles_group):
            for ast in list(self.asteroids_group):
                if proj.pos.distance_to(ast.pos) <= proj.radius + ast.radius:
                    proj.kill()
                    ast.kill()
                    self.scoring.register_asteroid_destruction(ast.category)
                    self.sfx.play_explosion()
                    self._spawn_explosion(ast.pos, 14, [COLOR_ORANGE, COLOR_YELLOW, COLOR_WHITE])
                    for frag in ast.split():
                        self.asteroids_group.add(frag)
                    break

        if not self.player.alive_status:
            return

        # 2. Nave vs Power-ups (Coleta imediata sem duplicidade)
        for p_item in list(self.powerups_group):
            if self.player.pos.distance_to(p_item.pos) <= self.player.radius + p_item.radius:
                self._apply_collected_powerup(p_item)
                p_item.kill()
                break

        # 3. Nave vs Asteroides (Avalia Escudo Recarregável)
        for ast in list(self.asteroids_group):
            collision_dist = (self.player.radius + ast.radius) * 0.85
            if self.player.pos.distance_to(ast.pos) <= collision_dist:
                # Tenta absorver o impacto através do escudo
                if self.player.shield.absorb_impact():
                    self.sfx.play_shield_hit()
                    self._spawn_explosion(self.player.pos, 22, [COLOR_CYAN, COLOR_WHITE, COLOR_YELLOW], 320.0)
                    self.ui.notify("ESCUDO ABSORVEU O IMPACTO!", COLOR_YELLOW, 2.5)
                    # Destrói o asteroide que colidiu no escudo para não causar dano consecutivo
                    ast.kill()
                    for frag in ast.split():
                        self.asteroids_group.add(frag)
                else:
                    # Escudo estava recarregando -> Destruição fatal da nave
                    self._trigger_game_over()
                break

    def _apply_collected_powerup(self, item: PowerUp) -> None:
        """Aplica o efeito do item e exibe feedback sonoro e textual."""
        self.sfx.play_powerup()
        self._spawn_explosion(item.pos, 18, [item.info["color"], COLOR_WHITE], 160.0)

        if item.powerup_type == "shield_upgrade":
            if self.player.shield.apply_upgrade():
                msg = f"ESCUDO APRIMORADO! Recarga reduzida para {self.player.shield.total_cooldown:0.1f}s"
                self.ui.notify(msg, COLOR_CYAN)
            else:
                self.ui.notify("ESCUDO NO NÍVEL MÁXIMO (4.0s)!", COLOR_WHITE)

        elif item.powerup_type == "double_shot":
            if self.player.weapon.upgrade_to(WeaponSystem.LEVEL_DOUBLE):
                self.ui.notify("DISPARO DUPLO EQUIPADO!", COLOR_YELLOW)
            else:
                self.ui.notify("ARMA JÁ ESTÁ EM NÍVEL SUPERIOR!", COLOR_WHITE)

        elif item.powerup_type == "triple_shot":
            if self.player.weapon.upgrade_to(WeaponSystem.LEVEL_TRIPLE):
                self.ui.notify("DISPARO TRIPLO EQUIPADO!", COLOR_PURPLE)
            else:
                self.ui.notify("DISPARO TRIPLO RECARREGADO!", COLOR_WHITE)

    def _trigger_game_over(self) -> None:
        self.player.alive_status = False
        self.sfx.play_explosion()
        self._spawn_explosion(
            self.player.pos, 38, [COLOR_RED, COLOR_ORANGE, COLOR_YELLOW, COLOR_WHITE]
        )

        final_score = self.scoring.total_score
        self.is_new_record = final_score > self.high_score

        self.db.save_score(
            player_name=self.player_name,
            score=final_score,
            distance=self.scoring.distance_meters,
            asteroids_destroyed=self.scoring.asteroids_destroyed
        )

        if self.is_new_record:
            self.high_score = final_score

        self.state = "GAME_OVER"

    def render(self) -> None:
        self.ui.draw_background(self.screen)

        if self.state == "MENU":
            self.ui.draw_main_menu(
                self.screen, self.player_name, self.menu_index, self.high_score
            )

        elif self.state in ("PLAYING", "PAUSED", "GAME_OVER"):
            self.asteroids_group.draw(self.screen)
            self.powerups_group.draw(self.screen)
            self.projectiles_group.draw(self.screen)

            if self.player.alive_status:
                self.screen.blit(self.player.image, self.player.rect)
                self.player.draw_shield(self.screen)

            for p in self.particles:
                p.draw(self.screen)

            self.ui.draw_hud(
                self.screen,
                score=self.scoring.total_score,
                distance=self.scoring.distance_meters,
                high_score=self.high_score,
                player_name=self.player_name or "Piloto",
                shield=self.player.shield,
                weapon=self.player.weapon
            )

            if self.state == "PAUSED":
                self.ui.draw_pause_overlay(self.screen)
            elif self.state == "GAME_OVER":
                self.ui.draw_game_over(
                    self.screen,
                    score=self.scoring.total_score,
                    distance=self.scoring.distance_meters,
                    asteroids_destroyed=self.scoring.asteroids_destroyed,
                    high_score=self.high_score,
                    is_new_record=self.is_new_record
                )

        elif self.state == "HIGH_SCORES":
            self.ui.draw_high_scores(self.screen, self.top_scores_cache)

        pygame.display.flip()

    def run(self) -> None:
        while True:
            dt = self.clock.tick(FPS) / 1000.0
            dt = min(dt, 0.05)
            self.handle_events()
            self.update_simulation(dt)
            self.render()

    @staticmethod
    def quit_game() -> None:
        pygame.quit()
        sys.exit(0)


if __name__ == "__main__":
    game = AsteroidsGame()
    game.run()