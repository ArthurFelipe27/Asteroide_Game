"""
Módulo da entidade UFO (OVNIs Inimigos) e seu gerador UFOSpawner.
Implementa IA com alternância de estados de movimento e disparos contra a nave.
"""

import math
import random
from typing import Optional
import pygame
from settings import (
    SCREEN_WIDTH,
    SCREEN_HEIGHT,
    SAFE_SPAWN_RADIUS,
    UFO_RADIUS,
    UFO_SPEED,
    UFO_MAX_LIFETIME,
    UFO_SPAWN_MIN_INTERVAL,
    UFO_SPAWN_MAX_INTERVAL,
    MAX_ACTIVE_UFOS,
    UFO_SHOOT_BASE_INTERVAL,
    UFO_SHOOT_MIN_INTERVAL,
    UFO_POINTS_REWARD,
    UFO_COINS_REWARD,
    MAX_ENEMY_PROJECTILES,
    COLOR_PURPLE,
    COLOR_CYAN,
    COLOR_GREEN,
    COLOR_RED,
    COLOR_WHITE
)
from enemy_projectile import EnemyProjectile


class UFO(pygame.sprite.Sprite):
    """
    Disco voador hostil controlado por IA.
    Alterna entre patrulha lateral, perseguição moderada e posicionamento de tiro.
    """

    AI_STATES = ("patrol", "pursue", "strafe")

    def __init__(
        self,
        position: pygame.Vector2,
        difficulty_factor: float = 0.0
    ) -> None:
        super().__init__()
        self.pos = pygame.Vector2(position)
        self.radius = UFO_RADIUS
        self.speed = UFO_SPEED * (1.0 + min(0.35, difficulty_factor * 0.1))
        self.points_value = UFO_POINTS_REWARD
        self.coins_value = UFO_COINS_REWARD

        self.age = 0.0
        self.max_lifetime = UFO_MAX_LIFETIME
        self.ai_state = "patrol"
        self.ai_timer = random.uniform(1.8, 3.4)
        self.light_phase = 0.0

        # Define direção inicial apontando para dentro da área de jogo
        center_target = pygame.Vector2(
            random.uniform(SCREEN_WIDTH * 0.25, SCREEN_WIDTH * 0.75),
            random.uniform(SCREEN_HEIGHT * 0.20, SCREEN_HEIGHT * 0.75)
        )
        initial_dir = center_target - self.pos
        if initial_dir.length_squared() > 0:
            self.velocity = initial_dir.normalize() * self.speed
        else:
            self.velocity = pygame.Vector2(self.speed, 0)

        # Frequência de disparos reduz conforme a dificuldade aumenta
        self.shoot_interval = max(
            UFO_SHOOT_MIN_INTERVAL,
            UFO_SHOOT_BASE_INTERVAL - (difficulty_factor * 0.25)
        )
        self.shoot_timer = random.uniform(0.7, self.shoot_interval)

        self.image = pygame.Surface((64, 44), pygame.SRCALPHA)
        self.rect = self.image.get_rect(center=(round(self.pos.x), round(self.pos.y)))
        self._render_ufo()

    def _update_ai_movement(self, dt: float, player_pos: pygame.Vector2) -> None:
        """Alterna o comportamento tático do OVNI."""
        self.ai_timer -= dt
        if self.ai_timer <= 0.0:
            self.ai_state = random.choice(self.AI_STATES)
            self.ai_timer = random.uniform(1.6, 3.2)

            to_player = player_pos - self.pos
            dist = to_player.length()
            direction = to_player.normalize() if dist > 0 else pygame.Vector2(1, 0)

            if self.ai_state == "pursue":
                # Perseguição moderada mantendo distância de segurança
                if dist > 220.0:
                    self.velocity = direction.rotate(random.uniform(-20, 20)) * self.speed
                else:
                    self.velocity = direction.rotate(95) * self.speed
            elif self.ai_state == "strafe":
                # Movimentação lateral ao jogador para disparo
                side_angle = 85 if random.random() < 0.5 else -85
                self.velocity = direction.rotate(side_angle) * self.speed
            else:
                # Patrulha lateral senoidal pelo cenário
                horiz = 1.0 if self.pos.x < SCREEN_WIDTH / 2 else -1.0
                vert = random.uniform(-0.45, 0.45)
                self.velocity = pygame.Vector2(horiz, vert).normalize() * self.speed

    def update(
        self,
        dt: float,
        player_pos: Optional[pygame.Vector2] = None,
        enemy_projectiles_group: Optional[pygame.sprite.Group] = None
    ) -> Optional[EnemyProjectile]:
        """
        Atualiza movimento, animação de luzes e verifica disparo contra o jogador.
        """
        self.age += dt
        if self.age >= self.max_lifetime:
            self.kill()
            return None

        self.light_phase = (self.light_phase + dt * 8.0) % (math.pi * 2)

        if player_pos is not None:
            self._update_ai_movement(dt, player_pos)

        # Oscilação vertical suave característica de disco voador
        wave_vy = math.sin(self.age * 4.5) * 28.0
        effective_vel = pygame.Vector2(self.velocity.x, self.velocity.y + wave_vy)
        self.pos += effective_vel * dt

        # Remove se sair muito além da área útil após já ter entrado em cena
        margin = 65
        if self.age > 3.0 and (
            self.pos.x < -margin
            or self.pos.x > SCREEN_WIDTH + margin
            or self.pos.y < -margin
            or self.pos.y > SCREEN_HEIGHT + margin
        ):
            self.kill()
            return None

        self._render_ufo()
        self.rect.center = (round(self.pos.x), round(self.pos.y))

        # Controle de disparo contra a posição atual da nave
        self.shoot_timer -= dt
        if self.shoot_timer <= 0.0 and player_pos is not None:
            self.shoot_timer = self.shoot_interval
            if (
                enemy_projectiles_group is None
                or len(enemy_projectiles_group) < MAX_ENEMY_PROJECTILES
            ):
                shot = self.fire_at(player_pos)
                if enemy_projectiles_group is not None:
                    enemy_projectiles_group.add(shot)
                return shot

        return None

    def fire_at(self, target_pos: pygame.Vector2) -> EnemyProjectile:
        """Cria um projétil hostil direcionado à posição atual do jogador."""
        return EnemyProjectile(origin_pos=self.pos, target_pos=target_pos)

    def _render_ufo(self) -> None:
        """Desenha o disco voador com cúpula energética e luzes sinalizadoras."""
        self.image.fill((0, 0, 0, 0))
        cx, cy = 32, 24

        # Cúpula superior translúcida
        dome_rect = pygame.Rect(cx - 13, cy - 14, 26, 16)
        pygame.draw.ellipse(self.image, (0, 210, 255, 160), dome_rect)
        pygame.draw.ellipse(self.image, COLOR_WHITE, dome_rect, 1)

        # Casco principal em formato de disco
        saucer_pts = [
            (cx - 26, cy),
            (cx - 14, cy - 6),
            (cx + 14, cy - 6),
            (cx + 26, cy),
            (cx + 15, cy + 7),
            (cx - 15, cy + 7)
        ]
        pygame.draw.polygon(self.image, (65, 30, 95), saucer_pts)
        pygame.draw.polygon(self.image, COLOR_PURPLE, saucer_pts, 2)

        # Luzes pulsantes ao longo do disco
        light_offsets = [-15, -5, 5, 15]
        active_idx = int((self.light_phase / (math.pi * 2)) * len(light_offsets)) % len(light_offsets)
        for idx, ox in enumerate(light_offsets):
            l_color = COLOR_GREEN if idx == active_idx else COLOR_RED
            pygame.draw.circle(self.image, l_color, (cx + ox, cy + 1), 2)


class UFOSpawner:
    """Controla o surgimento periódico de OVNIs com escalonamento de dificuldade."""

    def __init__(self) -> None:
        self.timer = 0.0
        self.next_interval = random.uniform(UFO_SPAWN_MIN_INTERVAL, UFO_SPAWN_MAX_INTERVAL)

    def reset(self) -> None:
        self.timer = 0.0
        self.next_interval = random.uniform(UFO_SPAWN_MIN_INTERVAL, UFO_SPAWN_MAX_INTERVAL)

    def try_spawn(
        self,
        dt: float,
        player_pos: pygame.Vector2,
        distance_meters: float,
        active_ufo_count: int
    ) -> Optional[UFO]:
        """Gera um OVNI nas bordas da tela respeitando o limite simultâneo e distância segura."""
        if active_ufo_count >= MAX_ACTIVE_UFOS:
            return None

        self.timer += dt
        if self.timer < self.next_interval:
            return None

        self.timer = 0.0
        difficulty = distance_meters / 250.0
        min_int = max(4.2, UFO_SPAWN_MIN_INTERVAL - difficulty * 0.6)
        max_int = max(min_int + 1.5, UFO_SPAWN_MAX_INTERVAL - difficulty * 0.9)
        self.next_interval = random.uniform(min_int, max_int)

        margin = UFO_RADIUS + 12
        spawn_pos = pygame.Vector2(0, 0)
        for _ in range(15):
            side = random.choice(["left", "right", "top"])
            if side == "left":
                spawn_pos.update(-margin, random.uniform(70, SCREEN_HEIGHT - 120))
            elif side == "right":
                spawn_pos.update(SCREEN_WIDTH + margin, random.uniform(70, SCREEN_HEIGHT - 120))
            else:
                spawn_pos.update(random.uniform(80, SCREEN_WIDTH - 80), -margin)

            if spawn_pos.distance_to(player_pos) >= SAFE_SPAWN_RADIUS:
                break

        return UFO(position=spawn_pos, difficulty_factor=difficulty)