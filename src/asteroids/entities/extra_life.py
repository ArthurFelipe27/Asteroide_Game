"""
Módulo do sistema de Vida Extra (Consumível de Loja).
Gerencia a quantidade disponível na partida, ativação automática ao sofrer
um impacto fatal sem escudo, persistência do consumo e invulnerabilidade temporária.
"""

import math
from typing import Optional
import pygame
from asteroids.database.repository import DatabaseManager
from asteroids.core.settings import (
    EXTRA_LIFE_KEY,
    EXTRA_LIFE_INVULNERABILITY_DURATION,
    COLOR_GREEN,
    COLOR_WHITE,
    COLOR_YELLOW
)


class ExtraLifeSystem:
    """Controla a unidade consumível de Vida Extra e a invulnerabilidade pós-uso."""

    def __init__(
        self,
        invulnerability_duration: float = EXTRA_LIFE_INVULNERABILITY_DURATION
    ) -> None:
        self.invulnerability_duration = max(0.1, float(invulnerability_duration))
        self.available_units: int = 0
        self.invulnerable_timer: float = 0.0
        self.pulse_phase: float = 0.0

    def reset(self, available_units: int = 0) -> None:
        """Configura o estado da Vida Extra no início da partida."""
        self.available_units = max(0, min(1, int(available_units)))
        self.invulnerable_timer = 0.0
        self.pulse_phase = 0.0

    @property
    def is_invulnerable(self) -> bool:
        """Indica se a nave está no período de invulnerabilidade após usar a Vida Extra."""
        return self.invulnerable_timer > 0.0

    def try_consume_on_fatal_hit(
        self,
        db: Optional[DatabaseManager] = None,
        save_id: Optional[int] = None
    ) -> bool:
        """
        Acionado quando a nave recebe um impacto sem cargas de escudo.
        Se houver uma Vida Extra disponível:
        - Remove a unidade do inventário no SQLite (se db e save_id fornecidos)
        - Atualiza available_units para 0 imediatamente
        - Inicia os 2 segundos de invulnerabilidade temporária
        """
        if self.available_units <= 0:
            return False

        if db is not None and save_id is not None:
            consumed_in_db = db.consume_item(save_id, EXTRA_LIFE_KEY)
            if not consumed_in_db:
                self.available_units = 0
                return False

        self.available_units -= 1
        self.invulnerable_timer = self.invulnerability_duration
        return True

    def update(self, dt: float) -> None:
        """
        Atualiza o temporizador de invulnerabilidade usando o tempo de simulação (dt).
        Não avança quando o jogo está pausado.
        """
        if dt <= 0.0:
            return

        self.pulse_phase = (self.pulse_phase + dt * 14.0) % (math.pi * 2)
        if self.invulnerable_timer > 0.0:
            self.invulnerable_timer = max(0.0, self.invulnerable_timer - dt)

    def draw_invulnerability_effect(
        self,
        surface: pygame.Surface,
        ship_pos: pygame.Vector2,
        ship_radius: float
    ) -> None:
        """Desenha um halo energético verde/dourado pulsante enquanto invulnerável."""
        if not self.is_invulnerable:
            return

        center = (round(ship_pos.x), round(ship_pos.y))
        pulse = (math.sin(self.pulse_phase) + 1.0) / 2.0
        r = int(ship_radius + 14 + pulse * 5)

        surf_size = (r + 6) * 2
        halo_surf = pygame.Surface((surf_size, surf_size), pygame.SRCALPHA)
        c_pt = (surf_size // 2, surf_size // 2)

        alpha = int(110 + 110 * pulse)
        pygame.draw.circle(
            halo_surf,
            (COLOR_GREEN[0], COLOR_GREEN[1], COLOR_GREEN[2], alpha // 3),
            c_pt,
            r
        )
        pygame.draw.circle(
            halo_surf,
            (COLOR_GREEN[0], COLOR_GREEN[1], COLOR_GREEN[2], alpha),
            c_pt,
            r,
            2
        )
        pygame.draw.circle(
            halo_surf,
            (COLOR_YELLOW[0], COLOR_YELLOW[1], COLOR_YELLOW[2], alpha),
            c_pt,
            max(2, r - 4),
            1
        )
        pygame.draw.circle(halo_surf, COLOR_WHITE, c_pt, max(1, r - 7), 1)
        surface.blit(halo_surf, (center[0] - c_pt[0], center[1] - c_pt[1]))