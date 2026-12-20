"""
Módulo de Power-ups coletáveis no cenário espacial.
Gerencia tipos, renderização visual com pulsação, controle de coleta única e tempo de vida.
"""

import math
import random
from typing import Optional
import pygame
from asteroids.core.asset_manager import AssetManager
from asteroids.core.settings import (
    SCREEN_WIDTH,
    SCREEN_HEIGHT,
    POWERUP_RADIUS,
    POWERUP_LIFETIME,
    POWERUP_TYPES,
    POWERUP_WEIGHTS,
    COLOR_CYAN,
    COLOR_YELLOW,
    COLOR_PURPLE,
    COLOR_WHITE
)


class PowerUp(pygame.sprite.Sprite):
    """Representa um item coletável com geometria e animação orbital."""

    TYPE_DETAILS = {
        "shield_upgrade": {
            "name": "Recarga de Escudo (-2s)",
            "color": COLOR_CYAN,
            "symbol": "S"
        },
        "double_shot": {
            "name": "Disparo Duplo (Arma II)",
            "color": COLOR_YELLOW,
            "symbol": "II"
        },
        "triple_shot": {
            "name": "Disparo Triplo (Arma III)",
            "color": COLOR_PURPLE,
            "symbol": "III"
        }
    }

    def __init__(self, powerup_type: str, position: pygame.Vector2) -> None:
        super().__init__()
        if powerup_type not in self.TYPE_DETAILS:
            raise ValueError(f"Tipo de Power-up inválido: {powerup_type}")

        self.powerup_type = powerup_type
        self.info = self.TYPE_DETAILS[powerup_type]
        self.pos = pygame.Vector2(position)
        self.radius = POWERUP_RADIUS
        self.lifetime = POWERUP_LIFETIME
        self.age = 0.0
        self.angle = 0.0
        self.collected: bool = False

        size = self.radius * 3 + 6
        self.image = pygame.Surface((size, size), pygame.SRCALPHA)
        self.rect = self.image.get_rect(center=(round(self.pos.x), round(self.pos.y)))
        self.base_sprite: Optional[pygame.Surface] = None
        if powerup_type in ("double_shot", "triple_shot"):
            self.base_sprite = AssetManager.get_instance().get_sprite(
                "item_weapon_upgrade", target_diameter=30, keep_aspect=True
            )
        elif powerup_type == "shield_upgrade":
            self.base_sprite = AssetManager.get_instance().get_sprite(
                "item_shield_boost", target_diameter=32, keep_aspect=True
            )
        self._symbol_surf: Optional[pygame.Surface] = None
        if pygame.font.get_init():
            font = pygame.font.SysFont("consolas", 13, bold=True)
            self._symbol_surf = font.render(self.info["symbol"], True, COLOR_WHITE)
        self._render_art()

    def _render_art(self) -> None:
        """Desenha o ícone do power-up com aura pulsante, losango e símbolo identificador."""
        self.image.fill((0, 0, 0, 0))
        center = (self.image.get_width() // 2, self.image.get_height() // 2)
        color = self.info["color"]

        alpha_mult = 1.0
        if self.lifetime - self.age < 3.0:
            alpha_mult = max(0.2, (math.sin(self.age * 12.0) + 1.0) / 2.0)

        pulse = 1.0 + 0.08 * math.sin(self.age * 7.0)
        eff_r = self.radius * pulse
        pts = []
        for i in range(4):
            th = math.radians(self.angle + i * 90)
            pts.append(
                (
                    center[0] + math.cos(th) * eff_r,
                    center[1] + math.sin(th) * eff_r
                )
            )

        aura_r = int(self.radius + 3 + 2 * math.sin(self.age * 6.0))
        pygame.draw.circle(
            self.image,
            (color[0], color[1], color[2], int(48 * alpha_mult)),
            center,
            aura_r
        )
        pygame.draw.circle(
            self.image,
            (color[0], color[1], color[2], int(200 * alpha_mult)),
            center,
            aura_r,
            1
        )

        if self.base_sprite is not None:
            spr = self.base_sprite
            if alpha_mult < 0.99:
                spr = spr.copy()
                spr.set_alpha(int(255 * alpha_mult))
            self.image.blit(spr, spr.get_rect(center=center))
            if self.powerup_type in ("double_shot", "triple_shot") and self._symbol_surf is not None:
                sym = self._symbol_surf
                if alpha_mult < 0.99:
                    sym = sym.copy()
                    sym.set_alpha(int(255 * alpha_mult))
                self.image.blit(sym, sym.get_rect(center=(center[0], center[1] + 10)))
            return

        c_fill = (color[0], color[1], color[2], int(75 * alpha_mult))
        c_stroke = (color[0], color[1], color[2], int(255 * alpha_mult))

        pygame.draw.polygon(self.image, c_fill, pts)
        pygame.draw.polygon(self.image, c_stroke, pts, 2)

        if self._symbol_surf is not None:
            sym = self._symbol_surf
            if alpha_mult < 0.99:
                sym = sym.copy()
                sym.set_alpha(int(255 * alpha_mult))
            self.image.blit(sym, sym.get_rect(center=center))
        else:
            pygame.draw.circle(self.image, COLOR_WHITE, center, 3)

    def update(self, dt: float) -> None:
        """Atualiza a rotação, envelhece o item e remove-o ao expirar."""
        if self.collected:
            self.kill()
            return

        self.age += dt
        if self.age >= self.lifetime:
            self.kill()
            return

        self.angle = (self.angle + 75.0 * dt) % 360.0
        self._render_art()
        self.rect.center = (round(self.pos.x), round(self.pos.y))


class PowerUpSpawner:
    """Controla o sorteio, temporizador e geração espaçada dos power-ups."""

    def __init__(self, interval: float, chance: float) -> None:
        self.interval = interval
        self.chance = chance
        self.timer = 0.0

    def reset(self) -> None:
        self.timer = 0.0

    def try_spawn(
        self,
        dt: float,
        player_pos: pygame.Vector2,
        current_active_count: int
    ) -> Optional[PowerUp]:
        """
        Gera um item coletável em posição segura do mapa se o timer disparar
        e a chance for satisfeita.
        """
        self.timer += dt
        if self.timer < self.interval:
            return None

        self.timer = 0.0
        if current_active_count >= 3 or random.random() > self.chance:
            return None

        chosen_type = random.choices(POWERUP_TYPES, weights=POWERUP_WEIGHTS, k=1)[0]

        spawn_pos = pygame.Vector2(SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2)
        for _ in range(10):
            rx = random.uniform(80, SCREEN_WIDTH - 80)
            ry = random.uniform(80, SCREEN_HEIGHT - 80)
            candidate = pygame.Vector2(rx, ry)
            if candidate.distance_to(player_pos) >= 120.0:
                spawn_pos = candidate
                break

        return PowerUp(chosen_type, spawn_pos)