"""
Módulo do subsistema de Escudo Defensivo Recarregável.
Controla o estado, recarga contínua, absorção de impactos e feedback visual.
"""

import math
from typing import Tuple
import pygame
from settings import (
    SHIELD_BASE_COOLDOWN,
    SHIELD_MIN_COOLDOWN,
    SHIELD_COOLDOWN_REDUCTION,
    COLOR_CYAN,
    COLOR_WHITE,
    COLOR_YELLOW
)


class ShieldSystem:
    """Controla o escudo de energia da nave do jogador."""

    def __init__(self) -> None:
        self.base_cooldown: float = SHIELD_BASE_COOLDOWN
        self.min_cooldown: float = SHIELD_MIN_COOLDOWN
        self.reduction_step: float = SHIELD_COOLDOWN_REDUCTION
        self.upgrades_collected: int = 0

        self.is_ready: bool = True
        self.cooldown_remaining: float = 0.0
        self.impact_flash_timer: float = 0.0  # Animação visual de impacto
        self.pulse_phase: float = 0.0

    def reset(self) -> None:
        """Restaura o escudo com carga cheia e limpa melhorias para nova partida."""
        self.upgrades_collected = 0
        self.is_ready = True
        self.cooldown_remaining = 0.0
        self.impact_flash_timer = 0.0
        self.pulse_phase = 0.0

    @property
    def total_cooldown(self) -> float:
        """Retorna o tempo de recarga total atual aplicando as reduções."""
        calculated = self.base_cooldown - (self.upgrades_collected * self.reduction_step)
        return max(self.min_cooldown, calculated)

    def apply_upgrade(self) -> bool:
        """
        Aplica a melhoria de recarga permanente da partida.
        Se o escudo estiver recarregando, ajusta o tempo restante proporcionalmente
        sem conceder recarga instantânea indevida.
        """
        old_total = self.total_cooldown
        if old_total <= self.min_cooldown:
            return False  # Já atingiu o teto máximo de eficiência

        self.upgrades_collected += 1
        new_total = self.total_cooldown

        if not self.is_ready and self.cooldown_remaining > 0.0:
            # Reajusta o tempo restante para não exceder o novo tempo total
            self.cooldown_remaining = min(self.cooldown_remaining, new_total)
        return True

    def absorb_impact(self) -> bool:
        """
        Consome a carga do escudo caso esteja pronto e inicia o timer de recarga.
        Retorna True se absorveu o dano, ou False se o escudo estava descarregado.
        """
        if not self.is_ready:
            return False

        self.is_ready = False
        self.cooldown_remaining = self.total_cooldown
        self.impact_flash_timer = 0.45  # 450ms de flash de energia
        return True

    def update(self, dt: float) -> bool:
        """
        Atualiza o timer de recarga baseado no Delta Time (respeita a pausa).
        Retorna True se o escudo acabou de ser completamente restaurado neste frame.
        """
        just_recharged = False
        self.pulse_phase = (self.pulse_phase + dt * 4.0) % (2.0 * math.pi)

        if self.impact_flash_timer > 0.0:
            self.impact_flash_timer = max(0.0, self.impact_flash_timer - dt)

        if not self.is_ready:
            self.cooldown_remaining = max(0.0, self.cooldown_remaining - dt)
            if self.cooldown_remaining <= 0.0:
                self.is_ready = True
                just_recharged = True

        return just_recharged

    def draw(self, surface: pygame.Surface, ship_pos: pygame.Vector2, ship_radius: float) -> None:
        """Desenha a bolha de energia ao redor da nave com base no seu estado."""
        center = (round(ship_pos.x), round(ship_pos.y))
        radius = ship_radius + 10

        # Efeito de impacto recente (flash de energia)
        if self.impact_flash_timer > 0.0:
            flash_intensity = self.impact_flash_timer / 0.45
            flash_radius = int(radius + (1.0 - flash_intensity) * 16)
            shield_surf = pygame.Surface((flash_radius * 2 + 4, flash_radius * 2 + 4), pygame.SRCALPHA)
            pygame.draw.circle(
                shield_surf,
                (255, 255, 255, int(180 * flash_intensity)),
                (flash_radius + 2, flash_radius + 2),
                flash_radius,
                3
            )
            pygame.draw.circle(
                shield_surf,
                (255, 200, 50, int(130 * flash_intensity)),
                (flash_radius + 2, flash_radius + 2),
                max(2, flash_radius - 4),
                2
            )
            surface.blit(
                shield_surf,
                (center[0] - flash_radius - 2, center[1] - flash_radius - 2)
            )

        # Escudo Carregado e Ativo
        elif self.is_ready:
            pulse = math.sin(self.pulse_phase) * 2.0
            r = int(radius + pulse)
            shield_surf = pygame.Surface((r * 2 + 4, r * 2 + 4), pygame.SRCALPHA)
            # Halo transparente
            pygame.draw.circle(shield_surf, (0, 220, 255, 45), (r + 2, r + 2), r)
            # Anel externo ciano
            pygame.draw.circle(shield_surf, COLOR_CYAN, (r + 2, r + 2), r, 2)
            # Destaque superior de reflexo
            pygame.draw.circle(shield_surf, COLOR_WHITE, (r + 2, r + 2), max(1, r - 3), 1)
            surface.blit(shield_surf, (center[0] - r - 2, center[1] - r - 2))

        # Escudo em Recarga (Círculo tracejado / arco indicador suave)
        else:
            progress = 1.0 - (self.cooldown_remaining / max(0.001, self.total_cooldown))
            r = int(radius)
            shield_surf = pygame.Surface((r * 2 + 4, r * 2 + 4), pygame.SRCALPHA)
            # Desenha anel base translúcido e nós de progresso
            pygame.draw.circle(shield_surf, (50, 70, 90, 80), (r + 2, r + 2), r, 1)
            num_nodes = 8
            active_nodes = int(progress * num_nodes)
            for i in range(active_nodes):
                ang = (i / num_nodes) * 2 * math.pi
                nx = int(r + 2 + math.cos(ang) * r)
                ny = int(r + 2 + math.sin(ang) * r)
                pygame.draw.circle(shield_surf, COLOR_YELLOW, (nx, ny), 2)
            surface.blit(shield_surf, (center[0] - r - 2, center[1] - r - 2))