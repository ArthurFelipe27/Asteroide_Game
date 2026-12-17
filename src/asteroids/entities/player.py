"""
Módulo da entidade Player (Nave Espacial controlada pelo jogador).
Renderiza o sprite em pixel art correspondente à cor selecionada pelo jogador,
mantendo física inercial, rotação sem suavização, escudo, armas com superaquecimento,
vida extra, poder sônico e suporte híbrido a Teclado e Mouse.
"""

import math
import random
from typing import List, Optional, Tuple
import pygame
from asteroids.core.settings import (
    SCREEN_WIDTH,
    SCREEN_HEIGHT,
    PLAYER_RADIUS,
    PLAYER_ROTATION_SPEED,
    PLAYER_ACCELERATION,
    PLAYER_FRICTION,
    PLAYER_MAX_SPEED,
    PLAYER_SHOOT_COOLDOWN,
    DEFAULT_SHIP_COLOR_KEY,
    VALID_SHIP_COLOR_KEYS,
    COLOR_ORANGE,
    COLOR_YELLOW,
    COLOR_PURPLE
)
from asteroids.core.asset_manager import AssetManager
from asteroids.entities.projectile import Projectile
from asteroids.entities.shield import ShieldSystem
from asteroids.entities.weapon import WeaponSystem
from asteroids.entities.extra_life import ExtraLifeSystem
from asteroids.entities.sonic_power import SonicPowerSystem
from asteroids.ui.shop import ShopManager


class Player(pygame.sprite.Sprite):
    """Representa a nave do jogador com sprite em pixel art customizável e subsistemas integrados."""

    MOUSE_DEADZONE_RADIUS = 28.0
    MOUSE_SLOWDOWN_RADIUS = 110.0
    MOUSE_ALIGN_TOLERANCE_DEG = 55.0

    def __init__(self, ship_color: str = DEFAULT_SHIP_COLOR_KEY) -> None:
        super().__init__()
        self.radius = PLAYER_RADIUS
        self.pos = pygame.Vector2(SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2)
        self.velocity = pygame.Vector2(0, 0)
        self.angle = -90.0
        self.shoot_timer = 0.0
        self.is_thrusting = False
        self.alive_status = True
        self._fired_since_last_update = False

        self.shield = ShieldSystem()
        self.weapon = WeaponSystem()
        self.extra_life = ExtraLifeSystem()
        self.sonic_power = SonicPowerSystem()

        self.assets = AssetManager.get_instance()
        self.ship_color: str = (
            ship_color if ship_color in VALID_SHIP_COLOR_KEYS else DEFAULT_SHIP_COLOR_KEY
        )
        self.base_sprite = self.assets.get_ship_sprite(self.ship_color, target_diameter=46)
        self._last_render_state: Optional[Tuple[int, bool, int, str]] = None

        surface_size = 68
        self.image = pygame.Surface((surface_size, surface_size), pygame.SRCALPHA)
        self.rect = self.image.get_rect(center=(round(self.pos.x), round(self.pos.y)))
        self._render_ship()

    def set_ship_color(self, ship_color: Optional[str]) -> str:
        """
        Atualiza imediatamente a cor/aparência da nave sem alterar nenhum atributo
        físico ou de combate. Faz fallback seguro para 'Nave.png'.
        """
        safe_color = (
            ship_color if ship_color in VALID_SHIP_COLOR_KEYS else DEFAULT_SHIP_COLOR_KEY
        )
        self.ship_color = safe_color
        self.base_sprite = self.assets.get_ship_sprite(self.ship_color, target_diameter=46)
        self._last_render_state = None
        self._render_ship()
        return self.ship_color

    def reset(
        self,
        unlocked_upgrades: Optional[List[str]] = None,
        extra_life_units: int = 0,
        ship_color: Optional[str] = None
    ) -> None:
        """
        Reinicia a nave aplicando automaticamente as melhorias permanentes,
        a Vida Extra e a cor de nave associada ao perfil ativo.
        """
        self.pos.update(SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2)
        self.velocity.update(0, 0)
        self.angle = -90.0
        self.shoot_timer = 0.0
        self.is_thrusting = False
        self.alive_status = True
        self._fired_since_last_update = False

        if ship_color is not None:
            self.ship_color = (
                ship_color if ship_color in VALID_SHIP_COLOR_KEYS else DEFAULT_SHIP_COLOR_KEY
            )
        self.base_sprite = self.assets.get_ship_sprite(self.ship_color, target_diameter=46)

        loadout = ShopManager.resolve_starting_loadout(
            unlocked_upgrades or [], extra_life_units=extra_life_units
        )
        self.shield.reset(max_charges=loadout["max_shield_charges"])
        self.weapon.reset(cooling_level=loadout["cooling_level"])
        if loadout["starting_weapon_level"] > WeaponSystem.LEVEL_SINGLE:
            self.weapon.upgrade_to(loadout["starting_weapon_level"])

        self.extra_life.reset(available_units=loadout["extra_life_units"])
        self.sonic_power.reset(unlocked=loadout["sonic_unlocked"])

        self._last_render_state = None
        self._render_ship()
        self.rect = self.image.get_rect(center=(round(self.pos.x), round(self.pos.y)))

    @property
    def forward_vector(self) -> pygame.Vector2:
        rad = math.radians(self.angle)
        return pygame.Vector2(math.cos(rad), math.sin(rad))

    def _apply_mouse_guidance(
        self,
        dt: float,
        mouse_target: Tuple[float, float]
    ) -> None:
        """
        Orienta suavemente o ângulo da nave para o cursor (respeitando PLAYER_ROTATION_SPEED)
        e aplica propulsão gradual (respeitando PLAYER_ACCELERATION e PLAYER_MAX_SPEED)
        sem teletransporte e sem oscilações quando próxima ao cursor.
        """
        tx = max(0.0, min(float(SCREEN_WIDTH), float(mouse_target[0])))
        ty = max(0.0, min(float(SCREEN_HEIGHT), float(mouse_target[1])))
        to_cursor = pygame.Vector2(tx - self.pos.x, ty - self.pos.y)
        dist = to_cursor.length()

        if dist < 4.0:
            return

        target_angle = math.degrees(math.atan2(to_cursor.y, to_cursor.x)) % 360.0
        angle_diff = (target_angle - self.angle + 180.0) % 360.0 - 180.0
        max_rot_step = PLAYER_ROTATION_SPEED * dt

        if abs(angle_diff) <= max_rot_step:
            self.angle = target_angle
        elif angle_diff > 0.0:
            self.angle = (self.angle + max_rot_step) % 360.0
        else:
            self.angle = (self.angle - max_rot_step) % 360.0

        # Aciona propulsão quando fora da zona morta e razoavelmente alinhado ao cursor
        if dist > self.MOUSE_DEADZONE_RADIUS and abs(angle_diff) <= self.MOUSE_ALIGN_TOLERANCE_DEG:
            thrust_scale = min(1.0, (dist - self.MOUSE_DEADZONE_RADIUS) / self.MOUSE_SLOWDOWN_RADIUS)
            thrust_scale = max(0.35, thrust_scale)
            self.velocity += self.forward_vector * (PLAYER_ACCELERATION * thrust_scale * dt)
            self.is_thrusting = True

    def handle_Update(
        self,
        dt: float,
        keys: pygame.key.ScancodeWrapper,
        mouse_target: Optional[Tuple[float, float]] = None,
        mouse_control_active: bool = False
    ) -> float:
        if not self.alive_status:
            return 0.0

        self.shield.update(dt)
        self.extra_life.update(dt)
        self.sonic_power.update(dt)
        self.weapon.update(dt, is_firing_this_frame=self._fired_since_last_update)
        self._fired_since_last_update = False

        if self.shoot_timer > 0.0:
            self.shoot_timer = max(0.0, self.shoot_timer - dt)

        kb_left = bool(keys[pygame.K_a] or keys[pygame.K_LEFT])
        kb_right = bool(keys[pygame.K_d] or keys[pygame.K_RIGHT])
        kb_up = bool(keys[pygame.K_w] or keys[pygame.K_UP])
        kb_down = bool(keys[pygame.K_s] or keys[pygame.K_DOWN])
        using_keyboard_now = kb_left or kb_right or kb_up or kb_down

        if kb_left:
            self.angle = (self.angle - PLAYER_ROTATION_SPEED * dt) % 360.0
        if kb_right:
            self.angle = (self.angle + PLAYER_ROTATION_SPEED * dt) % 360.0

        self.is_thrusting = False
        if kb_up:
            self.velocity += self.forward_vector * (PLAYER_ACCELERATION * dt)
            self.is_thrusting = True
        elif kb_down:
            self.velocity -= self.forward_vector * (PLAYER_ACCELERATION * 0.55 * dt)
        elif mouse_control_active and not using_keyboard_now and mouse_target is not None:
            self._apply_mouse_guidance(dt, mouse_target)

        if self.velocity.length() > PLAYER_MAX_SPEED:
            self.velocity.scale_to_length(PLAYER_MAX_SPEED)

        friction_factor = math.pow(PLAYER_FRICTION, dt * 60.0)
        self.velocity *= friction_factor
        if self.velocity.length_squared() < 0.5:
            self.velocity.update(0, 0)

        displacement = self.velocity * dt
        pixels_moved = displacement.length()
        self.pos += displacement

        if self.pos.x < 0:
            self.pos.x = SCREEN_WIDTH
        elif self.pos.x > SCREEN_WIDTH:
            self.pos.x = 0

        if self.pos.y < 0:
            self.pos.y = SCREEN_HEIGHT
        elif self.pos.y > SCREEN_HEIGHT:
            self.pos.y = 0

        self._render_ship()
        self.rect = self.image.get_rect(center=(round(self.pos.x), round(self.pos.y)))
        return pixels_moved

    def try_shoot(self) -> List[Projectile]:
        """
        Tenta disparar a arma principal:
        - Respeita estado de vida, cooldown entre tiros e bloqueio por superaquecimento.
        - Aumenta a temperatura apenas quando um disparo válido é efetivamente realizado.
        """
        if not self.alive_status or self.shoot_timer > 0.0 or self.weapon.overheated:
            return []

        projectiles = self.weapon.create_projectiles(
            ship_pos=self.pos,
            forward=self.forward_vector,
            ship_radius=self.radius
        )
        if not projectiles:
            return []

        self.shoot_timer = PLAYER_SHOOT_COOLDOWN
        self._fired_since_last_update = True
        self.weapon.register_shot_heat()
        return projectiles

    def draw_shield(self, surface: pygame.Surface) -> None:
        """Renderiza escudo, halo de invulnerabilidade da Vida Extra e ondas sônicas."""
        self.sonic_power.draw(surface)
        if self.alive_status:
            self.shield.draw(surface, self.pos, self.radius)
            self.extra_life.draw_invulnerability_effect(surface, self.pos, self.radius)

    def _render_ship(self) -> None:
        if not self.alive_status:
            self.image.fill((0, 0, 0, 0))
            return

        if self.base_sprite is not None:
            snapped_angle = int(round(self.angle / 2.0) * 2) % 360
            # Sprites ship_vanguard_*.png são desenhados apontando para cima (-90°);
            # somar +90° alinha o nariz da nave exatamente com forward_vector.
            visual_angle = (snapped_angle + 90) % 360
            render_state = (visual_angle, self.is_thrusting, self.weapon.level, self.ship_color)
            if not self.is_thrusting and render_state == self._last_render_state:
                return
            self._last_render_state = render_state

            rotated_ship = self.assets.get_rotated_sprite(
                f"ship_{self.ship_color}", 46, visual_angle
            )
            if rotated_ship is None:
                rotated_ship = pygame.transform.rotate(self.base_sprite, -visual_angle)

            canvas_w = max(68, rotated_ship.get_width() + 16)
            canvas_h = max(68, rotated_ship.get_height() + 16)
            self.image = pygame.Surface((canvas_w, canvas_h), pygame.SRCALPHA)
            center = pygame.Vector2(canvas_w / 2.0, canvas_h / 2.0)

            if self.is_thrusting:
                forward = self.forward_vector
                right = forward.rotate(90)
                for side in (-1, 1):
                    nozzle = center - forward * 21 + right * (side * 8)
                    jet_len = random.choice([4, 6, 8])
                    jet_pos = nozzle - forward * jet_len
                    pygame.draw.rect(
                        self.image,
                        COLOR_ORANGE,
                        (round(jet_pos.x) - 3, round(jet_pos.y) - 3, 6, 6)
                    )
                    pygame.draw.rect(
                        self.image,
                        COLOR_YELLOW,
                        (round(nozzle.x) - 2, round(nozzle.y) - 2, 4, 4)
                    )

            ship_rect = rotated_ship.get_rect(center=(round(center.x), round(center.y)))
            self.image.blit(rotated_ship, ship_rect)

            if self.weapon.level >= WeaponSystem.LEVEL_DOUBLE:
                forward = self.forward_vector
                right = forward.rotate(90)
                badge_color = (
                    COLOR_YELLOW
                    if self.weapon.level == WeaponSystem.LEVEL_DOUBLE
                    else COLOR_PURPLE
                )
                for side in (-1, 1):
                    wing_tip = center + forward * 4 + right * (side * 15)
                    pygame.draw.rect(
                        self.image,
                        badge_color,
                        (round(wing_tip.x) - 2, round(wing_tip.y) - 2, 4, 4)
                    )
            return

        self.image = pygame.Surface((64, 64), pygame.SRCALPHA)
        center = pygame.Vector2(32, 32)
        forward = self.forward_vector
        right = forward.rotate(90)
        nose = center + forward * 20
        rear_left = center - forward * 15 - right * 13
        rear_center = center - forward * 9
        rear_right = center - forward * 15 + right * 13
        pygame.draw.polygon(self.image, (40, 55, 80), [nose, rear_left, rear_center, rear_right])
        pygame.draw.polygon(self.image, COLOR_ORANGE, [nose, rear_left, rear_center, rear_right], 2)