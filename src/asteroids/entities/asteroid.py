"""
Módulo da entidade Asteroid e lógica de geração/fragmentação.
Renderiza os sprites em pixel art correspondentes às categorias Grande, Médio e Pequeno,
mantendo hitboxes circulares exatas, cache de rotação, dissolução suave e flag 'is_destroyed'.
"""

import math
import random
from typing import List, Optional
import pygame
from asteroids.core.settings import (
    SCREEN_WIDTH,
    SCREEN_HEIGHT,
    ASTEROID_CATEGORIES,
    SAFE_SPAWN_RADIUS
)
from asteroids.core.asset_manager import AssetManager


class Asteroid(pygame.sprite.Sprite):
    """
    Representa um asteroide com sprite em pixel art correspondente à sua categoria,
    rotação cacheada sem suavização, divisão em fragmentos e dissolução cinematográfica.
    """

    CATEGORY_SPRITE_KEY = {
        "large": "asteroid_large",
        "medium": "asteroid_medium",
        "small": "asteroid_small"
    }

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
        self.rotation_speed = random.uniform(-85.0, 85.0)
        self._last_snapped_angle: Optional[int] = None

        self.assets = AssetManager.get_instance()
        base_key = self.CATEGORY_SPRITE_KEY.get(category, "asteroid_large")
        variant = random.choice(("a", "b", "c"))
        self.sprite_key = f"{base_key}_{variant}"
        self.base_sprite = self.assets.get_sprite(
            self.sprite_key, target_diameter=self.radius * 2, keep_aspect=True
        )
        if self.base_sprite is None:
            self.sprite_key = base_key
            self.base_sprite = self.assets.get_sprite(
                self.sprite_key, target_diameter=self.radius * 2, keep_aspect=True
            )
        self.local_polygon = self._generate_irregular_polygon()

        self.dissolving = False
        self.dissolve_progress = 0.0
        self.dissolve_duration = 1.2

        surface_size = int(self.radius * 2.8)
        self.image = pygame.Surface((surface_size, surface_size), pygame.SRCALPHA)
        self.rect = self.image.get_rect(center=(round(self.pos.x), round(self.pos.y)))
        self._render_asteroid(force=True)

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

    def _render_asteroid(self, force: bool = False) -> None:
        """Renderiza o sprite pixel art rotacionado usando cache quando não está dissolvendo."""
        snapped_angle = int(round(self.angle / 3.0) * 3) % 360
        if not force and not self.dissolving and snapped_angle == self._last_snapped_angle:
            return

        self._last_snapped_angle = snapped_angle
        scale = max(0.10, 1.0 - self.dissolve_progress) if self.dissolving else 1.0
        alpha = max(0, int(255 * scale))

        if self.base_sprite is not None:
            if not self.dissolving:
                cached_rot = self.assets.get_rotated_sprite(
                    self.sprite_key, self.radius * 2, snapped_angle
                )
                if cached_rot is not None:
                    self.image = cached_rot
                    return

            working_sprite = self.base_sprite
            if self.dissolving:
                sw = max(4, int(working_sprite.get_width() * scale))
                sh = max(4, int(working_sprite.get_height() * scale))
                working_sprite = pygame.transform.scale(working_sprite, (sw, sh))

            rotated = pygame.transform.rotate(working_sprite, -snapped_angle)
            if self.dissolving:
                rotated.set_alpha(alpha)

            self.image = rotated
            return

        # Fallback poligonal caso a imagem não esteja disponível
        surface_size = int(self.radius * 2.8)
        if self.image.get_width() != surface_size:
            self.image = pygame.Surface((surface_size, surface_size), pygame.SRCALPHA)
        else:
            self.image.fill((0, 0, 0, 0))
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

        self.prev_pos.x = self.pos.x
        self.prev_pos.y = self.pos.y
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

        self._render_asteroid()
        self.rect = self.image.get_rect(center=(round(self.pos.x), round(self.pos.y)))

    def split(self, avoid_pos: Optional[pygame.Vector2] = None) -> List["Asteroid"]:
        next_cat = self.config["next_category"]
        split_count = int(self.config["split_count"])
        if not next_cat or split_count <= 0:
            return []

        fragments: List[Asteroid] = []
        if avoid_pos is not None:
            away = self.pos - avoid_pos
            if away.length_squared() > 0:
                base_direction = away.normalize()
            else:
                base_direction = (
                    self.velocity.normalize()
                    if self.velocity.length_squared() > 0
                    else pygame.Vector2(1, 0)
                )
        else:
            base_direction = (
                self.velocity.normalize()
                if self.velocity.length_squared() > 0
                else pygame.Vector2(1, 0)
            )

        next_cfg = ASTEROID_CATEGORIES[next_cat]
        offset_dist = self.radius * (0.65 if avoid_pos is not None else 0.35)
        for i in range(split_count):
            deflection = random.uniform(22.0, 55.0) * (1 if i % 2 == 0 else -1)
            new_dir = base_direction.rotate(deflection)
            new_speed = random.uniform(next_cfg["min_speed"], next_cfg["max_speed"])
            offset = new_dir * offset_dist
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