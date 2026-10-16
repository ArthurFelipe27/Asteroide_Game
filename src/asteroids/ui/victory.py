"""
Módulo da sequência de vitória ao derrotar o Asteroid Boss.
Controla a animação de explosões em cadeia, apresentação das recompensas
e transição de volta à partida contínua.
"""

from typing import Optional
import pygame
from asteroids.core.settings import (
    BOSS_VICTORY_DURATION,
    BOSS_REWARD_POINTS,
    BOSS_REWARD_COINS
)


class VictorySequence:
    """Controla a celebração de vitória contra o Asteroid Boss."""

    def __init__(self, duration: float = BOSS_VICTORY_DURATION) -> None:
        self.duration = max(1.0, float(duration))
        self.elapsed = 0.0
        self.active = False
        self.completed = False
        self.boss_last_pos = pygame.Vector2(500, 165)
        self.burst_timer = 0.0
        self.reward_points = BOSS_REWARD_POINTS
        self.reward_coins = BOSS_REWARD_COINS

    def start(self, boss_pos: pygame.Vector2) -> None:
        """Inicia a sequência de vitória a partir da posição em que o Boss caiu."""
        self.elapsed = 0.0
        self.active = True
        self.completed = False
        self.boss_last_pos = pygame.Vector2(boss_pos)
        self.burst_timer = 0.0

    def update(self, dt: float) -> bool:
        """
        Avança o timer da sequência de vitória.
        Retorna True quando a sequência é concluída para retomar a partida.
        """
        if not self.active or self.completed or dt <= 0.0:
            return self.completed

        self.elapsed += dt
        self.burst_timer += dt

        if self.elapsed >= self.duration:
            self.completed = True
            self.active = False
            return True

        return False

    def should_emit_explosion_burst(self) -> bool:
        """Indica se um novo pulso de partículas deve ser emitido na primeira metade."""
        if self.active and self.elapsed < (self.duration * 0.65) and self.burst_timer >= 0.22:
            self.burst_timer = 0.0
            return True
        return False