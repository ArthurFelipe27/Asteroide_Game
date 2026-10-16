"""
Módulo do subsistema de Armamento da Nave Espacial.
Gerencia os níveis de tiro (Simples, Duplo, Triplo) e gera instâncias de Projectile.
"""

from typing import List
import pygame
from asteroids.core.settings import (
    WEAPON_DOUBLE_OFFSET,
    WEAPON_TRIPLE_SPREAD_DEG
)
from asteroids.entities.projectile import Projectile


class WeaponSystem:
    """Gerencia o nível atual da arma e os padrões balísticos de disparo."""

    LEVEL_SINGLE = 1
    LEVEL_DOUBLE = 2
    LEVEL_TRIPLE = 3

    def __init__(self) -> None:
        self.level: int = self.LEVEL_SINGLE

    def reset(self) -> None:
        """Reinicia o armamento para o nível 1 padrão."""
        self.level = self.LEVEL_SINGLE

    @property
    def name(self) -> str:
        if self.level == self.LEVEL_TRIPLE:
            return "Disparo Triplo (Leque)"
        if self.level == self.LEVEL_DOUBLE:
            return "Disparo Duplo (Paralelo)"
        return "Disparo Simples"

    def upgrade_to(self, target_level: int) -> bool:
        """
        Aplica a melhoria de armamento.
        Garante que o armamento só avance (Triplo substitui Duplo e não é rebaixado).
        """
        if target_level > self.level:
            self.level = target_level
            return True
        return False

    def create_projectiles(
        self,
        ship_pos: pygame.Vector2,
        forward: pygame.Vector2,
        ship_radius: float
    ) -> List[Projectile]:
        """
        Gera os projéteis correspondentes ao nível de armamento equipado:
        - Nível 1: 1 projétil frontal centralizado
        - Nível 2: 2 projéteis paralelos saindo das laterais das asas
        - Nível 3: 3 projéteis (1 central e 2 angulados em leque de 15°)
        """
        projectiles: List[Projectile] = []
        nose_center = ship_pos + forward * (ship_radius + 4)
        right = forward.rotate(90)

        if self.level == self.LEVEL_SINGLE:
            projectiles.append(Projectile(nose_center, forward))

        elif self.level == self.LEVEL_DOUBLE:
            offset_pos1 = nose_center - right * WEAPON_DOUBLE_OFFSET
            offset_pos2 = nose_center + right * WEAPON_DOUBLE_OFFSET
            projectiles.append(Projectile(offset_pos1, forward))
            projectiles.append(Projectile(offset_pos2, forward))

        elif self.level >= self.LEVEL_TRIPLE:
            # Projétil central
            projectiles.append(Projectile(nose_center, forward))
            # Projéteis laterais em leque de ±15 graus
            dir_left = forward.rotate(-WEAPON_TRIPLE_SPREAD_DEG)
            dir_right = forward.rotate(WEAPON_TRIPLE_SPREAD_DEG)
            nose_left = ship_pos + dir_left * (ship_radius + 2) - right * 5
            nose_right = ship_pos + dir_right * (ship_radius + 2) + right * 5
            projectiles.append(Projectile(nose_left, dir_left))
            projectiles.append(Projectile(nose_right, dir_right))

        return projectiles