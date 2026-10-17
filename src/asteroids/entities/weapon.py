"""
Módulo do subsistema de Armamento e Controle Térmico da Nave Espacial.
Gerencia os níveis de tiro (Simples, Duplo, Triplo) e a mecânica de
superaquecimento, resfriamento gradual e bloqueio temporário.
"""

from typing import List
import pygame
from asteroids.core.settings import (
    WEAPON_DOUBLE_OFFSET,
    WEAPON_TRIPLE_SPREAD_DEG,
    WEAPON_HEAT_INITIAL,
    WEAPON_HEAT_MAX,
    WEAPON_HEAT_PER_SHOT,
    WEAPON_COOLING_RATE,
    WEAPON_OVERHEAT_LOCKOUT_DURATION,
    COOLING_LVL1_MULTIPLIER,
    COOLING_LVL2_MULTIPLIER
)
from asteroids.entities.projectile import Projectile


class WeaponSystem:
    """Gerencia o nível atual da arma, padrões de disparo e temperatura."""

    LEVEL_SINGLE = 1
    LEVEL_DOUBLE = 2
    LEVEL_TRIPLE = 3

    def __init__(self) -> None:
        self.level: int = self.LEVEL_SINGLE
        self.cooling_level: int = 0  # 0 = Base (8%), 1 = -25% (6%), 2 = -50% (4%)

        self.heat: float = WEAPON_HEAT_INITIAL
        self.max_heat: float = WEAPON_HEAT_MAX
        self.base_heat_per_shot: float = WEAPON_HEAT_PER_SHOT
        self.cooling_rate: float = WEAPON_COOLING_RATE
        self.lockout_duration: float = WEAPON_OVERHEAT_LOCKOUT_DURATION

        self.overheated: bool = False
        self.overheat_timer: float = 0.0
        self.just_overheated: bool = False

    def reset(self, cooling_level: int = 0) -> None:
        """
        Reinicia o armamento para o nível 1 e zera todo o estado térmico
        para uma nova partida, aplicando o nível de resfriamento do save.
        """
        self.level = self.LEVEL_SINGLE
        self.cooling_level = max(0, min(2, int(cooling_level)))
        self.heat = WEAPON_HEAT_INITIAL
        self.overheated = False
        self.overheat_timer = 0.0
        self.just_overheated = False

    @property
    def name(self) -> str:
        if self.level == self.LEVEL_TRIPLE:
            return "Disparo Triplo (Leque)"
        if self.level == self.LEVEL_DOUBLE:
            return "Disparo Duplo (Paralelo)"
        return "Disparo Simples"

    @property
    def heat_multiplier(self) -> float:
        """Retorna o multiplicador térmico conforme a melhoria comprada na loja."""
        if self.cooling_level >= 2:
            return COOLING_LVL2_MULTIPLIER
        if self.cooling_level == 1:
            return COOLING_LVL1_MULTIPLIER
        return 1.0

    @property
    def heat_per_shot(self) -> float:
        """Retorna o aquecimento efetivo por disparo (8%, 6% ou 4%)."""
        return self.base_heat_per_shot * self.heat_multiplier

    @property
    def heat_percentage(self) -> float:
        """Retorna a temperatura atual limitada entre 0.0 e 100.0."""
        return max(0.0, min(self.max_heat, self.heat))

    def upgrade_to(self, target_level: int) -> bool:
        """Avança o nível do armamento (Triplo substitui Duplo e não sofre downgrade)."""
        if target_level > self.level:
            self.level = target_level
            return True
        return False

    def register_shot_heat(self) -> bool:
        """
        Aumenta a temperatura em 1 ação de disparo válida.
        Se atingir 100%, ativa o bloqueio por superaquecimento (2.5s).
        Retorna True se a arma acabou de entrar em superaquecimento neste tiro.
        """
        self.just_overheated = False
        self.heat = min(self.max_heat, self.heat + self.heat_per_shot)
        if self.heat >= self.max_heat:
            self.heat = self.max_heat
            self.overheated = True
            self.overheat_timer = self.lockout_duration
            self.just_overheated = True
            return True
        return False

    def consume_overheat_trigger(self) -> bool:
        """Consome e retorna o sinalizador de novo superaquecimento para notificação na UI."""
        if self.just_overheated:
            self.just_overheated = False
            return True
        return False

    def update(self, dt: float, is_firing_this_frame: bool = False) -> None:
        """
        Atualiza o resfriamento gradual ou o temporizador de bloqueio térmico.
        Respeita integralmente a pausa (dt <= 0.0 não altera nada).
        """
        if dt <= 0.0:
            return

        if self.overheated:
            self.overheat_timer = max(0.0, self.overheat_timer - dt)
            # Reduz visualmente a barra proporcionalmente à recuperação do bloqueio
            progress = self.overheat_timer / max(0.001, self.lockout_duration)
            self.heat = max(0.0, min(self.max_heat, self.max_heat * progress))
            if self.overheat_timer <= 0.0:
                self.overheated = False
                self.heat = 0.0
        else:
            if not is_firing_this_frame and self.heat > 0.0:
                self.heat = max(0.0, self.heat - (self.cooling_rate * dt))

    def create_projectiles(
        self,
        ship_pos: pygame.Vector2,
        forward: pygame.Vector2,
        ship_radius: float
    ) -> List[Projectile]:
        """
        Gera os projéteis correspondentes ao nível equipado caso a arma não
        esteja bloqueada por superaquecimento.
        """
        if self.overheated:
            return []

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
            projectiles.append(Projectile(nose_center, forward))
            dir_left = forward.rotate(-WEAPON_TRIPLE_SPREAD_DEG)
            dir_right = forward.rotate(WEAPON_TRIPLE_SPREAD_DEG)
            nose_left = ship_pos + dir_left * (ship_radius + 2) - right * 5
            nose_right = ship_pos + dir_right * (ship_radius + 2) + right * 5
            projectiles.append(Projectile(nose_left, dir_left))
            projectiles.append(Projectile(nose_right, dir_right))

        return projectiles