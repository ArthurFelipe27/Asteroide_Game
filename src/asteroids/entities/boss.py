"""
Módulo da entidade AsteroidBoss (Chefe Especial aos 500m).
Renderiza o sprite em pixel art (Asteroide_Boss.jpg) preservando a entrada
cinematográfica, as 2 fases de combate, os ataques de detritos e o dano centralizado.
"""

import math
import random
from typing import List, Set, Optional
import pygame
from asteroids.core.settings import (
    SCREEN_WIDTH,
    BOSS_MAX_HEALTH,
    BOSS_PROJECTILE_DAMAGE,
    SONIC_BOSS_DAMAGE,
    BOSS_RADIUS,
    BOSS_TARGET_Y,
    BOSS_HORIZONTAL_SPEED,
    BOSS_PHASE2_SPEED_MULT,
    BOSS_PHASE1_ATTACK_INTERVAL,
    BOSS_PHASE1_DEBRIS_COUNT,
    BOSS_PHASE2_ATTACK_INTERVAL,
    BOSS_PHASE2_DEBRIS_COUNT,
    MAX_ACTIVE_BOSS_DEBRIS,
    COLOR_RED,
    COLOR_CRIMSON,
    COLOR_ORANGE,
    COLOR_YELLOW,
    COLOR_WHITE
)
from asteroids.core.asset_manager import AssetManager
from asteroids.entities.boss_debris import BossDebris


class AsteroidBoss(pygame.sprite.Sprite):
    """
    Chefe colossal com 500 HP renderizado a partir de Asteroide_Boss.jpg,
    com duas fases de combate e lançamento de detritos contra o jogador.
    """

    def __init__(self, max_health: int = BOSS_MAX_HEALTH) -> None:
        super().__init__()
        self.name = "ASTEROID BOSS"
        self.max_health = max(1, int(max_health))
        self.health = self.max_health
        self.radius = BOSS_RADIUS

        self.pos = pygame.Vector2(SCREEN_WIDTH / 2, -self.radius - 40)
        self.target_y = BOSS_TARGET_Y
        self.horizontal_dir = 1.0
        self.oscillation_time = 0.0

        self.phase = 1
        self.phase2_triggered = False
        self.combat_active = False
        self.defeated = False

        self.visual_scale = 0.35
        self.angle = 0.0
        self.rotation_speed = 20.0
        self.damage_flash_timer = 0.0
        self.attack_timer = BOSS_PHASE1_ATTACK_INTERVAL

        self.processed_projectile_ids: Set[int] = set()
        self.processed_sonic_tokens: Set[str] = set()

        assets = AssetManager.get_instance()
        self.base_diameter = self.radius * 2 + 8  # 184px
        self.base_sprite = assets.get_sprite(
            "boss", target_diameter=self.base_diameter, keep_aspect=True
        )
        self._rot_cache: dict[tuple[str, int], pygame.Surface] = {}
        self._last_render_key: Optional[tuple[str, int, int]] = None
        self.flash_sprite = (
            AssetManager.create_color_flash_surface(self.base_sprite, (255, 235, 200), 155)
            if self.base_sprite is not None
            else None
        )
        self.phase2_sprite = (
            AssetManager.create_color_flash_surface(self.base_sprite, (255, 40, 40), 75)
            if self.base_sprite is not None
            else None
        )

        self.local_vertices = self._generate_boss_geometry()
        self.surface_size = int(self.radius * 2.8)
        self.image = pygame.Surface((self.surface_size, self.surface_size), pygame.SRCALPHA)
        self._render_boss()
        self.rect = self.image.get_rect(center=(round(self.pos.x), round(self.pos.y)))

    def _generate_boss_geometry(self) -> List[pygame.Vector2]:
        vertices: List[pygame.Vector2] = []
        n_points = 18
        for i in range(n_points):
            ang = (i / n_points) * math.pi * 2
            factor = random.uniform(0.82, 1.05) if i % 2 == 0 else random.uniform(1.06, 1.20)
            dist = self.radius * factor
            vertices.append(pygame.Vector2(math.cos(ang) * dist, math.sin(ang) * dist))
        return vertices

    @property
    def health_ratio(self) -> float:
        return max(0.0, self.health / float(self.max_health))

    @property
    def is_charging_attack(self) -> bool:
        """Indica que o Boss está prestes a lançar uma rajada de detritos (aviso visual)."""
        return self.combat_active and not self.defeated and 0.0 < self.attack_timer <= 0.40

    def activate_combat(self) -> None:
        """Posiciona o Boss para o início efetivo da batalha."""
        self.pos.y = self.target_y
        self.visual_scale = 1.0
        self.combat_active = True
        self.attack_timer = 1.1
        self._render_boss()
        self.rect = self.image.get_rect(center=(round(self.pos.x), round(self.pos.y)))

    def _apply_raw_damage(self, damage_amount: int, flash_duration: float = 0.12) -> bool:
        if self.defeated or not self.combat_active:
            return False

        self.health = max(0, self.health - max(1, int(damage_amount)))
        self.damage_flash_timer = max(self.damage_flash_timer, flash_duration)

        if not self.phase2_triggered and self.health > 0 and self.health_ratio <= 0.50:
            self.phase = 2
            self.phase2_triggered = True
            self.rotation_speed = 40.0

        if self.health <= 0:
            self.defeated = True
            self.combat_active = False

        return True

    def take_projectile_damage(
        self, projectile_obj: object, damage: int = BOSS_PROJECTILE_DAMAGE
    ) -> bool:
        if self.defeated or not self.combat_active:
            return False

        if getattr(projectile_obj, "origin", "player") != "player":
            return False

        if getattr(projectile_obj, "boss_damage_applied", False):
            return False

        proj_uid = getattr(projectile_obj, "uid", None)
        if proj_uid is not None:
            if proj_uid in self.processed_projectile_ids:
                return False
            self.processed_projectile_ids.add(proj_uid)
        else:
            proj_id = id(projectile_obj)
            if proj_id in self.processed_projectile_ids:
                return False
            self.processed_projectile_ids.add(proj_id)

        try:
            setattr(projectile_obj, "boss_damage_applied", True)
        except AttributeError:
            pass

        return self._apply_raw_damage(damage, flash_duration=0.12)

    def take_sonic_damage(
        self, activation_token: str, damage: int = SONIC_BOSS_DAMAGE
    ) -> bool:
        if self.defeated or not self.combat_active or not activation_token:
            return False

        if activation_token in self.processed_sonic_tokens:
            return False

        self.processed_sonic_tokens.add(activation_token)
        return self._apply_raw_damage(damage, flash_duration=0.35)

    def update(
        self,
        dt: float,
        player_pos: Optional[pygame.Vector2] = None,
        debris_group: Optional[pygame.sprite.Group] = None
    ) -> List[BossDebris]:
        if self.damage_flash_timer > 0.0:
            self.damage_flash_timer = max(0.0, self.damage_flash_timer - dt)

        self.angle = (self.angle + self.rotation_speed * dt) % 360.0

        if not self.combat_active or self.defeated:
            self._render_boss()
            self.rect = self.image.get_rect(center=(round(self.pos.x), round(self.pos.y)))
            return []

        self.oscillation_time += dt
        speed_mult = BOSS_PHASE2_SPEED_MULT if self.phase == 2 else 1.0
        horiz_speed = BOSS_HORIZONTAL_SPEED * speed_mult

        self.pos.x += self.horizontal_dir * horiz_speed * dt
        margin_x = self.radius + 55
        if self.pos.x <= margin_x:
            self.pos.x = margin_x
            self.horizontal_dir = 1.0
        elif self.pos.x >= SCREEN_WIDTH - margin_x:
            self.pos.x = SCREEN_WIDTH - margin_x
            self.horizontal_dir = -1.0

        vert_amp = 26.0 if self.phase == 2 else 15.0
        self.pos.y = self.target_y + math.sin(self.oscillation_time * 2.1) * vert_amp

        self._render_boss()
        self.rect = self.image.get_rect(center=(round(self.pos.x), round(self.pos.y)))

        spawned_debris: List[BossDebris] = []
        self.attack_timer -= dt
        if self.attack_timer <= 0.0 and player_pos is not None:
            interval = (
                BOSS_PHASE2_ATTACK_INTERVAL
                if self.phase == 2
                else BOSS_PHASE1_ATTACK_INTERVAL
            )
            self.attack_timer = interval
            spawned_debris = self.spawn_debris_salvo(player_pos, debris_group)

        return spawned_debris

    def spawn_debris_salvo(
        self,
        player_pos: pygame.Vector2,
        debris_group: Optional[pygame.sprite.Group] = None
    ) -> List[BossDebris]:
        if self.defeated or not self.combat_active:
            return []

        current_count = len(debris_group) if debris_group is not None else 0
        available_slots = MAX_ACTIVE_BOSS_DEBRIS - current_count
        if available_slots <= 0:
            return []

        desired = (
            BOSS_PHASE2_DEBRIS_COUNT if self.phase == 2 else BOSS_PHASE1_DEBRIS_COUNT
        )
        count = min(desired, available_slots)
        speed_mult = 1.22 if self.phase == 2 else 1.0

        to_player = player_pos - self.pos
        base_dir = to_player.normalize() if to_player.length_squared() > 0 else pygame.Vector2(0, 1)

        salvo: List[BossDebris] = []
        for i in range(count):
            spread = (i - (count - 1) / 2.0) * 14.0
            spawn_dir = base_dir.rotate(spread)
            surface_pos = self.pos + spawn_dir * (self.radius * 0.85)
            debris = BossDebris(
                origin_pos=surface_pos,
                target_pos=player_pos,
                spread_angle_deg=spread,
                speed_multiplier=speed_mult
            )
            salvo.append(debris)
            if debris_group is not None:
                debris_group.add(debris)

        return salvo

    def _render_boss(self) -> None:
        """Renderiza o sprite em pixel art Asteroide_Boss.jpg com escala, rotação em cache e fases."""
        scale = max(0.20, self.visual_scale)

        if self.base_sprite is not None:
            if self.damage_flash_timer > 0.0 and self.flash_sprite is not None:
                variant = "flash"
                source = self.flash_sprite
            elif self.phase == 2 and self.phase2_sprite is not None:
                variant = "phase2"
                source = self.phase2_sprite
            else:
                variant = "base"
                source = self.base_sprite

            snapped_angle = int(round(self.angle / 3.0) * 3) % 360
            scale_bucket = int(round(scale * 50))
            render_key = (variant, snapped_angle, scale_bucket)
            if render_key == self._last_render_key:
                return
            self._last_render_key = render_key

            if abs(scale - 1.0) <= 0.02:
                rot_key = (variant, snapped_angle)
                cached = self._rot_cache.get(rot_key)
                if cached is None:
                    cached = pygame.transform.rotate(source, -snapped_angle)
                    self._rot_cache[rot_key] = cached
                self.image = cached
                return

            sw = max(16, int(source.get_width() * scale))
            sh = max(16, int(source.get_height() * scale))
            scaled_source = pygame.transform.scale(source, (sw, sh))
            self.image = pygame.transform.rotate(scaled_source, -snapped_angle)
            return

        # Fallback poligonal caso o ficheiro não esteja presente
        self.image = pygame.Surface((self.surface_size, self.surface_size), pygame.SRCALPHA)
        center = pygame.Vector2(self.surface_size / 2, self.surface_size / 2)
        pts = [center + (v * scale).rotate(self.angle) for v in self.local_vertices]
        hull_color = (230, 190, 190) if self.damage_flash_timer > 0.0 else (75, 22, 32)
        border_color = COLOR_WHITE if self.damage_flash_timer > 0.0 else COLOR_RED
        pygame.draw.polygon(self.image, hull_color, pts)
        pygame.draw.polygon(self.image, border_color, pts, 3)
