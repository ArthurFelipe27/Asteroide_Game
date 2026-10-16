"""
Módulo da entidade BossDebris (Detritos lançados pelo Asteroid Boss).
"""

import math
import random
from typing import List
import pygame
from settings import (
    SCREEN_WIDTH,
    SCREEN_HEIGHT,
    BOSS_DEBRIS_RADIUS,
    BOSS_DEBRIS_SPEED_MIN,
    BOSS_DEBRIS_SPEED_MAX,
    COLOR_ORANGE,
    COLOR_RED,
    COLOR_YELLOW
)


class BossDebris(pygame.sprite.Sprite):
    """
    Fragmento vulcânico lançado pelo Asteroid Boss na direção da nave.
    Possui formato poligonal irregular, rotação própria e rastro incandescente.
    """

    def __init__(
        self,
        origin_pos: pygame.Vector2,
        target_pos: pygame.Vector2,
        spread_angle_deg: float = 0.0,
        speed_multiplier: float = 1.0
    ) -> None:
        super().__init__()
        self.origin = "boss_debris"
        self.pos = pygame.Vector2(origin_pos)
        self.radius = BOSS_DEBRIS_RADIUS
        self.has_hit = False

        direction = target_pos - self.pos
        if direction.length_squared() > 0:
            base_dir = direction.normalize()
        else:
            base_dir = pygame.Vector2(0, 1)

        jitter_angle = spread_angle_deg + random.uniform(-6.0, 6.0)
        final_dir = base_dir.rotate(jitter_angle)
        speed = random.uniform(BOSS_DEBRIS_SPEED_MIN, BOSS_DEBRIS_SPEED_MAX) * speed_multiplier
        self.velocity = final_dir * speed

        self.angle = random.uniform(0, 360)
        self.rotation_speed = random.uniform(-180.0, 180.0)
        self.local_vertices = self._create_polygon()
        self.trail: List[pygame.Vector2] = []

        size = self.radius * 3
        self.image = pygame.Surface((size, size), pygame.SRCALPHA)
        self.rect = self.image.get_rect(center=(round(self.pos.x), round(self.pos.y)))
        self._render_debris()

    def _create_polygon(self) -> List[pygame.Vector2]:
        pts: List[pygame.Vector2] = []
        n = 6
        for i in range(n):
            ang = (i / n) * math.pi * 2
            r = self.radius * random.uniform(0.72, 1.18)
            pts.append(pygame.Vector2(math.cos(ang) * r, math.sin(ang) * r))
        return pts

    def _render_debris(self) -> None:
        self.image.fill((0, 0, 0, 0))
        center = pygame.Vector2(self.image.get_width() / 2, self.image.get_height() / 2)
        pts = [center + v.rotate(self.angle) for v in self.local_vertices]

        pygame.draw.polygon(self.image, (85, 35, 25), pts)
        pygame.draw.polygon(self.image, COLOR_ORANGE, pts, 2)
        pygame.draw.circle(
            self.image, COLOR_YELLOW, (round(center.x), round(center.y)), 2
        )

    def update(self, dt: float) -> None:
        self.trail.append(pygame.Vector2(self.pos))
        if len(self.trail) > 5:
            self.trail.pop(0)

        self.pos += self.velocity * dt
        self.angle = (self.angle + self.rotation_speed * dt) % 360.0

        margin = 30
        if (
            self.pos.x < -margin
            or self.pos.x > SCREEN_WIDTH + margin
            or self.pos.y < -margin
            or self.pos.y > SCREEN_HEIGHT + margin
        ):
            self.kill()
            return

        self._render_debris()
        self.rect.center = (round(self.pos.x), round(self.pos.y))