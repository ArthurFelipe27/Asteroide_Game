"""
Módulo da sequência cinematográfica de entrada do Asteroid Boss.
Divide a transição em 4 fases:
- Fase 1: Alerta de ameaça gigante
- Fase 2: Desaparecimento animado dos asteroides comuns
- Fase 3: Entrada e aproximação do Asteroid Boss com tremor de tela
- Fase 4: Posicionamento final e ativação da batalha
"""

import random
from typing import Tuple
import pygame
from asteroids.core.settings import (
    SCREEN_WIDTH,
    BOSS_INTRO_DURATION,
    BOSS_TARGET_Y
)
from asteroids.entities.boss import AsteroidBoss


class BossIntroSequence:
    """Orquestra a animação de entrada de 4 fases do Asteroid Boss."""

    def __init__(self, duration: float = BOSS_INTRO_DURATION) -> None:
        self.duration = max(1.0, float(duration))
        self.elapsed = 0.0
        self.phase = 1
        self.completed = False
        self.asteroids_dissolve_triggered = False
        self.screen_shake_offset: Tuple[int, int] = (0, 0)

    def start(self, asteroids_group: pygame.sprite.Group, boss: AsteroidBoss) -> None:
        """Inicializa a sequência de entrada e prepara o Boss na borda superior."""
        self.elapsed = 0.0
        self.phase = 1
        self.completed = False
        self.asteroids_dissolve_triggered = False
        self.screen_shake_offset = (0, 0)

        boss.pos.update(SCREEN_WIDTH / 2, -boss.radius - 30)
        boss.visual_scale = 0.35
        boss.combat_active = False

        # Garante que asteroides já comecem a dissolver suavemente
        for ast in asteroids_group:
            ast.start_dissolve(duration=self.duration * 0.45)

    def update(
        self,
        dt: float,
        asteroids_group: pygame.sprite.Group,
        boss: AsteroidBoss
    ) -> bool:
        """
        Avança a animação cinematográfica pelo tempo real de simulação (dt).
        Retorna True quando a Fase 4 termina e o combate deve começar.
        """
        if self.completed or dt <= 0.0:
            return self.completed

        self.elapsed += dt
        progress = min(1.0, self.elapsed / self.duration)

        if progress < 0.25:
            # Fase 1 — Alerta
            self.phase = 1
            self.screen_shake_offset = (0, 0)

        elif progress < 0.50:
            # Fase 2 — Desaparecimento dos asteroides comuns
            self.phase = 2
            if not self.asteroids_dissolve_triggered:
                self.asteroids_dissolve_triggered = True
                for ast in asteroids_group:
                    ast.start_dissolve(duration=0.8)
            self.screen_shake_offset = (random.randint(-2, 2), random.randint(-2, 2))

        elif progress < 0.88:
            # Fase 3 — Entrada e aproximação gradual do Asteroid Boss
            self.phase = 3
            asteroids_group.empty()
            sub_prog = (progress - 0.50) / 0.38
            start_y = -boss.radius - 20
            boss.pos.y = start_y + (BOSS_TARGET_Y - start_y) * sub_prog
            boss.visual_scale = 0.40 + 0.60 * sub_prog
            boss.update(dt)
            self.screen_shake_offset = (random.randint(-4, 4), random.randint(-4, 4))

        else:
            # Fase 4 — Posicionamento de combate e exibição da barra de vida
            self.phase = 4
            asteroids_group.empty()
            boss.pos.y = BOSS_TARGET_Y
            boss.visual_scale = 1.0
            boss.update(dt)
            self.screen_shake_offset = (0, 0)

        if self.elapsed >= self.duration:
            self.completed = True
            self.screen_shake_offset = (0, 0)
            asteroids_group.empty()
            boss.activate_combat()
            return True

        return False