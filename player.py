"""
Módulo da entidade Player (Nave Espacial controlada pelo jogador).
Integrada com os sistemas de Escudo e Armamento.
"""

import math
import random
from typing import List, Optional
import pygame
from settings import (
    SCREEN_WIDTH,
    SCREEN_HEIGHT,
    PLAYER_RADIUS,
    PLAYER_ROTATION_SPEED,
    PLAYER_ACCELERATION,
    PLAYER_FRICTION,
    PLAYER_MAX_SPEED,
    PLAYER_SHOOT_COOLDOWN,
    COLOR_CYAN,
    COLOR_WHITE,
    COLOR_ORANGE,
    COLOR_YELLOW
)
from projectile import Projectile
from shield import ShieldSystem
from weapon import WeaponSystem


class Player(pygame.sprite.Sprite):
    """Representa a nave do jogador com propulsão inercial, escudo e armamento."""

    def __init__(self) -> None:
        super().__init__()
        self.radius = PLAYER_RADIUS
        self.pos = pygame.Vector2(SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2)
        self.velocity = pygame.Vector2(0, 0)
        self.angle = -90.0  # Aponta para o topo
        self.shoot_timer = 0.0
        self.is_thrusting = False
        self.alive_status = True

        # Subsistemas defensivos e ofensivos
        self.shield = ShieldSystem()
        self.weapon = WeaponSystem()

        surface_size = 64
        self.image = pygame.Surface((surface_size, surface_size), pygame.SRCALPHA)
        self.rect = self.image.get_rect(center=(round(self.pos.x), round(self.pos.y)))
        self._render_ship()

    def reset(self) -> None:
        """Reinicia posição, velocidade, escudo e armas da nave."""
        self.pos.update(SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2)
        self.velocity.update(0, 0)
        self.angle = -90.0
        self.shoot_timer = 0.0
        self.is_thrusting = False
        self.alive_status = True
        self.shield.reset()
        self.weapon.reset()
        self._render_ship()
        self.rect.center = (round(self.pos.x), round(self.pos.y))

    @property
    def forward_vector(self) -> pygame.Vector2:
        """Retorna o vetor unitário na direção frontal do bico da nave."""
        rad = math.radians(self.angle)
        return pygame.Vector2(math.cos(rad), math.sin(rad))

    def handle_Update(self, dt: float, keys: pygame.key.ScancodeWrapper) -> float:
        """
        Processa rotação, aceleração, amortecimento inercial e screen-wrap.
        Atualiza também o relógio de recarga do escudo.
        """
        if not self.alive_status:
            return 0.0

        # Atualiza subsistema do escudo
        self.shield.update(dt)

        if self.shoot_timer > 0.0:
            self.shoot_timer = max(0.0, self.shoot_timer - dt)

        # Rotação (A/D ou Setas)
        if keys[pygame.K_a] or keys[pygame.K_LEFT]:
            self.angle = (self.angle - PLAYER_ROTATION_SPEED * dt) % 360.0
        if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
            self.angle = (self.angle + PLAYER_ROTATION_SPEED * dt) % 360.0

        # Propulsão e ré suave (W/S ou Setas)
        self.is_thrusting = False
        if keys[pygame.K_w] or keys[pygame.K_UP]:
            self.velocity += self.forward_vector * (PLAYER_ACCELERATION * dt)
            self.is_thrusting = True
        elif keys[pygame.K_s] or keys[pygame.K_DOWN]:
            self.velocity -= self.forward_vector * (PLAYER_ACCELERATION * 0.55 * dt)

        if self.velocity.length() > PLAYER_MAX_SPEED:
            self.velocity.scale_to_length(PLAYER_MAX_SPEED)

        # Fricção inercial estável no vácuo
        friction_factor = math.pow(PLAYER_FRICTION, dt * 60.0)
        self.velocity *= friction_factor
        if self.velocity.length_squared() < 0.5:
            self.velocity.update(0, 0)

        displacement = self.velocity * dt
        pixels_moved = displacement.length()
        self.pos += displacement

        # Screen-wrap
        if self.pos.x < 0:
            self.pos.x = SCREEN_WIDTH
        elif self.pos.x > SCREEN_WIDTH:
            self.pos.x = 0

        if self.pos.y < 0:
            self.pos.y = SCREEN_HEIGHT
        elif self.pos.y > SCREEN_HEIGHT:
            self.pos.y = 0

        self._render_ship()
        self.rect.center = (round(self.pos.x), round(self.pos.y))
        return pixels_moved

    def try_shoot(self) -> List[Projectile]:
        """
        Dispara rajadas baseadas no armamento equipado caso o cooldown tenha expirado.
        Retorna a lista de projéteis criados (1, 2 ou 3).
        """
        if not self.alive_status or self.shoot_timer > 0.0:
            return []

        self.shoot_timer = PLAYER_SHOOT_COOLDOWN
        return self.weapon.create_projectiles(
            ship_pos=self.pos,
            forward=self.forward_vector,
            ship_radius=self.radius
        )

    def draw_shield(self, surface: pygame.Surface) -> None:
        """Renderiza a camada visual do escudo na tela ao redor da nave."""
        if self.alive_status:
            self.shield.draw(surface, self.pos, self.radius)

    def _render_ship(self) -> None:
        """Desenha a geometria da nave com asas adaptadas ao nível da arma."""
        self.image.fill((0, 0, 0, 0))
        if not self.alive_status:
            return

        center = pygame.Vector2(self.image.get_width() / 2, self.image.get_height() / 2)
        forward = self.forward_vector
        right = forward.rotate(90)

        nose = center + forward * 20
        rear_left = center - forward * 15 - right * 13
        rear_center = center - forward * 9
        rear_right = center - forward * 15 + right * 13

        # Propulsor
        if self.is_thrusting:
            flame_len = random.uniform(18.0, 27.0)
            flame_tip = center - forward * flame_len
            f_left = center - forward * 12 - right * 6
            f_right = center - forward * 12 + right * 6
            pygame.draw.polygon(self.image, COLOR_ORANGE, [f_left, flame_tip, f_right])
            pygame.draw.polygon(self.image, COLOR_YELLOW, [f_left, center - forward * (flame_len * 0.6), f_right])

        # Corpo principal
        hull_pts = [nose, rear_left, rear_center, rear_right]
        pygame.draw.polygon(self.image, (15, 45, 70), hull_pts)

        # Contorno visual reflete o armamento
        ship_color = COLOR_CYAN
        if self.weapon.level == WeaponSystem.LEVEL_DOUBLE:
            ship_color = COLOR_YELLOW
        elif self.weapon.level == WeaponSystem.LEVEL_TRIPLE:
            ship_color = (200, 100, 255)

        pygame.draw.polygon(self.image, ship_color, hull_pts, 2)
        pygame.draw.circle(
            self.image, COLOR_WHITE,
            (round(center.x + forward.x * 4), round(center.y + forward.y * 4)), 3
        )