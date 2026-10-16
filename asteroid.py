"""
Módulo da entidade Asteroid e lógica de geração/fragmentação.
Inclui animação de dissolução suave e flag 'is_destroyed' para colisões atômicas.
"""

import math
import random
from typing import List, Optional
import pygame
from settings import (
    SCREEN_WIDTH,
    SCREEN_HEIGHT,
    ASTEROID_CATEGORIES,
    SAFE_SPAWN_RADIUS
)


class Asteroid(pygame.sprite.Sprite):
    """
    Representa um asteroide com formato poligonal único, categoria de tamanho,
    velocidade independente, divisão e dissolução cinematográfica.
    """

    def __init__(
        self,
        category: str,
        position: Optional[pygame.Vector2] = None,
        velocity: Optional[pygame.Vector2] = None
    ) -> None:
        super().__init__()
        if category not in ASTEROID_CATEGORIES:
            raise ValueError(f"Categoria desconhecida: {category}")

        self.category = category
        self.config = ASTEROID_CATEGORIES[category]
        self.radius: int = int(self.config["radius"])
        self.points_value: int = int(self.config["points"])
        self.color = self.config["color"]
        self.is_destroyed: bool = False

        self.pos = pygame.Vector2(position) if position is not None else pygame.Vector2(0, 0)
        self.prev_pos = pygame.Vector2(self.pos)

        if velocity is not None:
            self.velocity = pygame.Vector2(velocity)
        else:
            speed = random.uniform(self.config["min_speed"], self.config["max_speed"])
            angle = random.uniform(0, 360)
            self.velocity = pygame.Vector2(1, 0).rotate(angle) * speed

        self.angle = random.uniform(0, 360)
        self.rotation_speed = random.uniform(-95.0, 95.0)
        self.local_polygon = self._generate_irregular_polygon()

        self.dissolving = False
        self.dissolve_progress = 0.0
        self.dissolve_duration = 1.2

        surface_size = int(self.radius * 2.8)
        self.image = pygame.Surface((surface_size, surface_size), pygame.SRCALPHA)
        self.rect = self.image.get_rect(center=(round(self.pos.x), round(self.pos.y)))
        self._render_polygon()

    def start_dissolve(self, duration: float = 1.2) -> None:
        """Inicia a animação de desaparecimento suave do asteroide."""
        if not self.dissolving:
            self.dissolving = True
            self.dissolve_progress = 0.0
            self.dissolve_duration = max(0.2, duration)

    def _generate_irregular_polygon(self) -> List[pygame.Vector2]:
        num_vertices = int(self.config["vertices"])
        vertices: List[pygame.Vector2] = []
        for i in range(num_vertices):
            base_angle = (i / num_vertices) * 2 * math.pi
            jitter = random.uniform(0.76, 1.18)
            dist = self.radius * jitter
            vx = math.cos(base_angle) * dist
            vy = math.sin(base_angle) * dist
            vertices.append(pygame.Vector2(vx, vy))
        return vertices

    def _render_polygon(self) -> None:
        self.image.fill((0, 0, 0, 0))
        scale = max(0.08, 1.0 - self.dissolve_progress) if self.dissolving else 1.0
        alpha = max(0, int(255 * scale))

        center = pygame.Vector2(self.image.get_width() / 2, self.image.get_height() / 2)
        transformed_points = [
            center + (vertex * scale).rotate(self.angle) for vertex in self.local_polygon
        ]

        fill_color = (
            max(20, self.color[0] // 4),
            max(20, self.color[1] // 4),
            max(25, self.color[2] // 4),
            int(210 * scale)
        )
        stroke_color = (self.color[0], self.color[1], self.color[2], alpha)

        pygame.draw.polygon(self.image, fill_color, transformed_points)
        pygame.draw.polygon(self.image, stroke_color, transformed_points, 2)

    def update(self, dt: float) -> None:
        if self.dissolving:
            self.dissolve_progress += dt / self.dissolve_duration
            if self.dissolve_progress >= 1.0:
                self.kill()
                return

        self.prev_pos = pygame.Vector2(self.pos)
        self.pos += self.velocity * dt
        self.angle = (self.angle + self.rotation_speed * dt) % 360.0

        margin = self.radius + 12
        if self.pos.x < -margin:
            self.pos.x = SCREEN_WIDTH + margin
            self.prev_pos.x = self.pos.x
        elif self.pos.x > SCREEN_WIDTH + margin:
            self.pos.x = -margin
            self.prev_pos.x = self.pos.x

        if self.pos.y < -margin:
            self.pos.y = SCREEN_HEIGHT + margin
            self.prev_pos.y = self.pos.y
        elif self.pos.y > SCREEN_HEIGHT + margin:
            self.pos.y = -margin
            self.prev_pos.y = self.pos.y

        self._render_polygon()
        self.rect.center = (round(self.pos.x), round(self.pos.y))

    def split(self) -> List["Asteroid"]:
        next_cat = self.config["next_category"]
        split_count = int(self.config["split_count"])
        if not next_cat or split_count <= 0:
            return []

        fragments: List[Asteroid] = []
        base_direction = (
            self.velocity.normalize()
            if self.velocity.length_squared() > 0
            else pygame.Vector2(1, 0)
        )

        next_cfg = ASTEROID_CATEGORIES[next_cat]
        for i in range(split_count):
            deflection = random.uniform(22.0, 55.0) * (1 if i % 2 == 0 else -1)
            new_dir = base_direction.rotate(deflection)
            new_speed = random.uniform(next_cfg["min_speed"], next_cfg["max_speed"])
            offset = new_dir * (self.radius * 0.35)
            fragment = Asteroid(
                category=next_cat,
                position=self.pos + offset,
                velocity=new_dir * new_speed
            )
            fragments.append(fragment)

        return fragments


def spawn_edge_asteroid(player_pos: pygame.Vector2, distance_meters: float) -> Asteroid:
    if distance_meters < 150:
        weights = [0.40, 0.38, 0.22]
    elif distance_meters < 450:
        weights = [0.48, 0.32, 0.20]
    else:
        weights = [0.55, 0.28, 0.17]

    category = random.choices(["large", "medium", "small"], weights=weights, k=1)[0]
    radius = ASTEROID_CATEGORIES[category]["radius"]
    margin = radius + 8

    spawn_pos = pygame.Vector2(0, 0)
    for _ in range(15):
        edge = random.choice(["top", "bottom", "left", "right"])
        if edge == "top":
            spawn_pos.update(random.uniform(0, SCREEN_WIDTH), -margin)
        elif edge == "bottom":
            spawn_pos.update(random.uniform(0, SCREEN_WIDTH), SCREEN_HEIGHT + margin)
        elif edge == "left":
            spawn_pos.update(-margin, random.uniform(0, SCREEN_HEIGHT))
        else:
            spawn_pos.update(SCREEN_WIDTH + margin, random.uniform(0, SCREEN_HEIGHT))

        if spawn_pos.distance_to(player_pos) >= SAFE_SPAWN_RADIUS:
            break

    target_x = random.uniform(SCREEN_WIDTH * 0.2, SCREEN_WIDTH * 0.8)
    target_y = random.uniform(SCREEN_HEIGHT * 0.2, SCREEN_HEIGHT * 0.8)
    direction = (pygame.Vector2(target_x, target_y) - spawn_pos).normalize()

    cfg = ASTEROID_CATEGORIES[category]
    speed = random.uniform(cfg["min_speed"], cfg["max_speed"])
    return Asteroid(category=category, position=spawn_pos, velocity=direction * speed)