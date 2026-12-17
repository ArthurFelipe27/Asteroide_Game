"""
Módulo da entidade Projectile (Projéteis disparados pela nave do jogador).
Possui identificação explícita de origem ('player') e rastreamento de trajeto anterior.
"""

import itertools
import pygame
from asteroids.core.settings import (
    SCREEN_WIDTH, SCREEN_HEIGHT, PROJECTILE_SPEED,
    PROJECTILE_RADIUS, PROJECTILE_LIFETIME, COLOR_BLUE, COLOR_CYAN, COLOR_WHITE
)


class Projectile(pygame.sprite.Sprite):
    """Representa um disparo energético originado pela nave do jogador."""

    _uid_counter = itertools.count(1)

    def __init__(self, position: pygame.Vector2, direction: pygame.Vector2) -> None:
        super().__init__()
        self.uid: int = next(self._uid_counter)
        self.origin = "player"
        self.pos = pygame.Vector2(position)
        self.prev_pos = pygame.Vector2(position)
        self.radius = PROJECTILE_RADIUS
        self.lifetime = PROJECTILE_LIFETIME
        self.age = 0.0
        self.has_hit = False
        self.boss_damage_applied = False
        self.trail: list[tuple[float, float]] = []

        if direction.length_squared() > 0:
            self.velocity = direction.normalize() * PROJECTILE_SPEED
        else:
            self.velocity = pygame.Vector2(0, -PROJECTILE_SPEED)

        diameter = self.radius * 4
        self.image = pygame.Surface((diameter, diameter), pygame.SRCALPHA)
        center = (diameter // 2, diameter // 2)
        # Visual energético azul da nave do jogador
        pygame.draw.circle(self.image, COLOR_BLUE, center, self.radius + 2)
        pygame.draw.circle(self.image, COLOR_CYAN, center, self.radius)
        pygame.draw.circle(self.image, COLOR_WHITE, center, max(1, self.radius - 2))
        self.rect = self.image.get_rect(center=(round(self.pos.x), round(self.pos.y)))

    def update(self, dt: float) -> None:
        """Atualiza a posição pelo tempo transcorrido preservando o ponto anterior."""
        self.age += dt
        if self.age >= self.lifetime:
            self.kill()
            return

        self.trail.append((self.pos.x, self.pos.y))
        if len(self.trail) > 4:
            self.trail.pop(0)

        self.prev_pos = pygame.Vector2(self.pos)
        self.pos += self.velocity * dt
        self.rect.center = (round(self.pos.x), round(self.pos.y))

        margin = 20
        if (
            self.pos.x < -margin
            or self.pos.x > SCREEN_WIDTH + margin
            or self.pos.y < -margin
            or self.pos.y > SCREEN_HEIGHT + margin
        ):
            self.kill()