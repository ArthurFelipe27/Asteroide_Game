"""
Módulo da entidade EnemyProjectile (Projéteis hostis disparados pelos OVNIs).
Possui aparência distinta, mira travada no instante do tiro e origem identificada.
"""

import pygame
from asteroids.core.settings import (
    SCREEN_WIDTH, SCREEN_HEIGHT, ENEMY_PROJECTILE_SPEED,
    ENEMY_PROJECTILE_RADIUS, ENEMY_PROJECTILE_LIFETIME,
    COLOR_PURPLE, COLOR_WHITE
)


class EnemyProjectile(pygame.sprite.Sprite):
    """
    Projétil plasmático hostil disparado por um OVNI na direção da nave.
    Segue trajetória retilínea fixa calculada no instante do disparo.
    """

    def __init__(
        self,
        origin_pos: pygame.Vector2,
        target_pos: pygame.Vector2,
        speed: float = ENEMY_PROJECTILE_SPEED
    ) -> None:
        super().__init__()
        self.origin = "ufo"
        self.pos = pygame.Vector2(origin_pos)
        self.prev_pos = pygame.Vector2(origin_pos)
        self.radius = ENEMY_PROJECTILE_RADIUS
        self.lifetime = ENEMY_PROJECTILE_LIFETIME
        self.age = 0.0
        self.has_hit = False
        self.trail: list[tuple[float, float]] = []

        direction = target_pos - self.pos
        if direction.length_squared() > 0:
            self.velocity = direction.normalize() * speed
        else:
            self.velocity = pygame.Vector2(0, speed)

        size = self.radius * 4
        self.image = pygame.Surface((size, size), pygame.SRCALPHA)
        center = (size // 2, size // 2)
        # Visual plasmático roxo distinto do tiro azul do jogador
        pygame.draw.circle(self.image, COLOR_PURPLE, center, self.radius + 2)
        pygame.draw.circle(self.image, (215, 130, 255), center, self.radius)
        pygame.draw.circle(self.image, COLOR_WHITE, center, max(1, self.radius - 3))
        self.rect = self.image.get_rect(center=(round(self.pos.x), round(self.pos.y)))

    def update(self, dt: float) -> None:
        """Move o projétil hostil e o remove ao sair da tela ou expirar."""
        self.age += dt
        if self.age >= self.lifetime:
            self.kill()
            return

        self.trail.append((self.pos.x, self.pos.y))
        if len(self.trail) > 4:
            self.trail.pop(0)

        self.prev_pos.x = self.pos.x
        self.prev_pos.y = self.pos.y
        self.pos += self.velocity * dt
        self.rect.center = (round(self.pos.x), round(self.pos.y))

        margin = 25
        if (
            self.pos.x < -margin
            or self.pos.x > SCREEN_WIDTH + margin
            or self.pos.y < -margin
            or self.pos.y > SCREEN_HEIGHT + margin
        ):
            self.kill()