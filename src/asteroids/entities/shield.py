"""
Módulo do subsistema de Escudo Defensivo Recarregável.
Suporta múltiplas cargas defensivas (Escudo Extra) e redução de tempo de recarga.
"""

import math
import pygame
from asteroids.core.settings import (
    SHIELD_BASE_COOLDOWN,
    SHIELD_MIN_COOLDOWN,
    SHIELD_COOLDOWN_REDUCTION,
    SHIELD_BASE_MAX_CHARGES,
    COLOR_CYAN,
    COLOR_WHITE,
    COLOR_YELLOW,
    COLOR_GREEN
)


class ShieldSystem:
    """Controla as cargas e a recarga do escudo de energia da nave."""

    def __init__(self) -> None:
        self.base_cooldown: float = SHIELD_BASE_COOLDOWN
        self.min_cooldown: float = SHIELD_MIN_COOLDOWN
        self.reduction_step: float = SHIELD_COOLDOWN_REDUCTION
        self.upgrades_collected: int = 0

        self.max_charges: int = SHIELD_BASE_MAX_CHARGES
        self.charges: int = SHIELD_BASE_MAX_CHARGES
        self.cooldown_remaining: float = 0.0
        self.impact_flash_timer: float = 0.0
        self.post_impact_invulnerable_timer: float = 0.0
        self.recharge_flash_timer: float = 0.0
        self.pulse_phase: float = 0.0

    def reset(self, max_charges: int = SHIELD_BASE_MAX_CHARGES) -> None:
        """
        Configura a quantidade inicial de cargas do escudo para a nova partida
        e restaura o tempo de recarga base.
        """
        self.upgrades_collected = 0
        self.max_charges = max(1, int(max_charges))
        self.charges = self.max_charges
        self.cooldown_remaining = 0.0
        self.impact_flash_timer = 0.0
        self.post_impact_invulnerable_timer = 0.0
        self.recharge_flash_timer = 0.0
        self.pulse_phase = 0.0

    @property
    def is_ready(self) -> bool:
        """O escudo está pronto para absorver impacto sempre que houver ao menos 1 carga."""
        return self.charges > 0

    @property
    def is_post_impact_invulnerable(self) -> bool:
        """Indica se a nave está na breve janela de i-frames após o escudo absorver um golpe."""
        return self.post_impact_invulnerable_timer > 0.0

    @property
    def is_recharging(self) -> bool:
        """Indica se o gerador está trabalhando para restaurar cargas."""
        return self.charges < self.max_charges

    @property
    def total_cooldown(self) -> float:
        """Retorna o tempo de recarga total atual após power-ups de partida."""
        calculated = self.base_cooldown - (self.upgrades_collected * self.reduction_step)
        return max(self.min_cooldown, calculated)

    def apply_upgrade(self) -> bool:
        """
        Reduz o tempo de recarga em 2s (power-up de mapa) até o limite de 4s.
        Se estiver recarregando, ajusta proporcionalmente sem dar carga instantânea.
        """
        if self.total_cooldown <= self.min_cooldown:
            return False

        self.upgrades_collected += 1
        new_total = self.total_cooldown

        if self.is_recharging and self.cooldown_remaining > 0.0:
            self.cooldown_remaining = min(self.cooldown_remaining, new_total)
        return True

    def absorb_impact(self) -> bool:
        """
        Consome 1 carga do escudo para proteger a nave.
        Se o escudo estava com carga máxima, inicia imediatamente o ciclo de recarga.
        """
        if self.charges <= 0:
            return False

        self.charges -= 1
        self.impact_flash_timer = 0.45
        self.post_impact_invulnerable_timer = 0.65

        if self.cooldown_remaining <= 0.0:
            self.cooldown_remaining = self.total_cooldown

        return True

    def update(self, dt: float) -> bool:
        """
        Atualiza o temporizador de recarga quando charges < max_charges.
        Retorna True sempre que uma carga acaba de ser regenerada.
        """
        just_recharged = False
        self.pulse_phase = (self.pulse_phase + dt * 4.0) % (2.0 * math.pi)

        if self.impact_flash_timer > 0.0:
            self.impact_flash_timer = max(0.0, self.impact_flash_timer - dt)
        if self.post_impact_invulnerable_timer > 0.0:
            self.post_impact_invulnerable_timer = max(
                0.0, self.post_impact_invulnerable_timer - dt
            )
        if self.recharge_flash_timer > 0.0:
            self.recharge_flash_timer = max(0.0, self.recharge_flash_timer - dt)

        if self.charges < self.max_charges:
            self.cooldown_remaining = max(0.0, self.cooldown_remaining - dt)
            if self.cooldown_remaining <= 0.0:
                self.charges += 1
                self.recharge_flash_timer = 0.40
                just_recharged = True
                if self.charges < self.max_charges:
                    self.cooldown_remaining = self.total_cooldown
                else:
                    self.cooldown_remaining = 0.0

        return just_recharged

    def draw(self, surface: pygame.Surface, ship_pos: pygame.Vector2, ship_radius: float) -> None:
        """Renderiza a bolha de escudo (com anel duplo caso possua 2 cargas ativas)."""
        center = (round(ship_pos.x), round(ship_pos.y))
        radius = ship_radius + 10

        if self.impact_flash_timer > 0.0:
            flash_intensity = self.impact_flash_timer / 0.45
            flash_radius = int(radius + (1.0 - flash_intensity) * 16)
            shield_surf = pygame.Surface((flash_radius * 2 + 4, flash_radius * 2 + 4), pygame.SRCALPHA)
            pygame.draw.circle(
                shield_surf,
                (255, 255, 255, int(185 * flash_intensity)),
                (flash_radius + 2, flash_radius + 2),
                flash_radius,
                3
            )
            surface.blit(shield_surf, (center[0] - flash_radius - 2, center[1] - flash_radius - 2))

        if self.recharge_flash_timer > 0.0:
            rec_ratio = self.recharge_flash_timer / 0.40
            rec_r = int(radius + (1.0 - rec_ratio) * 18)
            rec_surf = pygame.Surface((rec_r * 2 + 4, rec_r * 2 + 4), pygame.SRCALPHA)
            pygame.draw.circle(
                rec_surf,
                (COLOR_GREEN[0], COLOR_GREEN[1], COLOR_GREEN[2], int(210 * rec_ratio)),
                (rec_r + 2, rec_r + 2),
                rec_r,
                2
            )
            surface.blit(rec_surf, (center[0] - rec_r - 2, center[1] - rec_r - 2))

        if self.is_post_impact_invulnerable:
            if int(self.post_impact_invulnerable_timer * 18.0) % 2 == 0:
                pygame.draw.circle(surface, COLOR_WHITE, center, int(radius + 3), 1)

        if self.charges > 0:
            pulse = math.sin(self.pulse_phase) * 2.0
            r = int(radius + pulse)
            surf_size = (r + 8) * 2
            shield_surf = pygame.Surface((surf_size, surf_size), pygame.SRCALPHA)
            c_pt = (surf_size // 2, surf_size // 2)

            pygame.draw.circle(shield_surf, (0, 220, 255, 42), c_pt, r)
            pygame.draw.circle(shield_surf, COLOR_CYAN, c_pt, r, 2)

            # Se houver carga extra ativa (2+ cargas), desenha um segundo anel energético externo
            if self.charges >= 2:
                pygame.draw.circle(shield_surf, COLOR_GREEN, c_pt, r + 4, 2)

            surface.blit(shield_surf, (center[0] - c_pt[0], center[1] - c_pt[1]))
        else:
            progress = 1.0 - (self.cooldown_remaining / max(0.001, self.total_cooldown))
            r = int(radius)
            shield_surf = pygame.Surface((r * 2 + 4, r * 2 + 4), pygame.SRCALPHA)
            pygame.draw.circle(shield_surf, (50, 70, 90, 80), (r + 2, r + 2), r, 1)
            num_nodes = 8
            active_nodes = int(progress * num_nodes)
            for i in range(active_nodes):
                ang = (i / num_nodes) * 2 * math.pi
                nx = int(r + 2 + math.cos(ang) * r)
                ny = int(r + 2 + math.sin(ang) * r)
                pygame.draw.circle(shield_surf, COLOR_YELLOW, (nx, ny), 2)
            surface.blit(shield_surf, (center[0] - r - 2, center[1] - r - 2))