"""
Módulo da habilidade especial Poder Sônico (SonicPowerSystem).
Gerencia desbloqueio permanente, recarga de 60s, detecção de asteroides comuns
dentro do raio de 300px, aplicação de 100 de dano ao Asteroid Boss e onda visual.
"""

from typing import List, Dict, Any, Optional
import pygame
from asteroids.core.settings import (
    SONIC_COOLDOWN,
    SONIC_RADIUS,
    SONIC_BOSS_DAMAGE,
    SONIC_WAVE_DURATION,
    COLOR_CYAN,
    COLOR_PURPLE,
    COLOR_WHITE
)
from asteroids.entities.asteroid import Asteroid
from asteroids.entities.boss import AsteroidBoss
from asteroids.systems.collision_system import toroidal_distance_sq


class SonicWaveEffect:
    """Animação circular expansiva emitida pela nave ao ativar o Poder Sônico."""

    def __init__(
        self,
        origin_pos: pygame.Vector2,
        max_radius: float = SONIC_RADIUS,
        duration: float = SONIC_WAVE_DURATION
    ) -> None:
        self.origin = pygame.Vector2(origin_pos)
        self.max_radius = float(max_radius)
        self.duration = max(0.15, float(duration))
        self.elapsed = 0.0

    def update(self, dt: float) -> bool:
        self.elapsed += dt
        return self.elapsed < self.duration

    def draw(self, surface: pygame.Surface) -> None:
        progress = min(1.0, self.elapsed / self.duration)
        current_radius = max(8, int(self.max_radius * progress))
        alpha = max(0, int(245 * (1.0 - progress)))

        size = (current_radius + 8) * 2
        wave_surf = pygame.Surface((size, size), pygame.SRCALPHA)
        center = (size // 2, size // 2)

        # Anel externo púrpura/ciano e anel interno branco brilhante
        pygame.draw.circle(
            wave_surf,
            (COLOR_PURPLE[0], COLOR_PURPLE[1], COLOR_PURPLE[2], alpha // 4),
            center,
            current_radius
        )
        pygame.draw.circle(
            wave_surf,
            (COLOR_CYAN[0], COLOR_CYAN[1], COLOR_CYAN[2], alpha),
            center,
            current_radius,
            4
        )
        inner_r = max(4, int(current_radius * 0.82))
        pygame.draw.circle(
            wave_surf,
            (COLOR_WHITE[0], COLOR_WHITE[1], COLOR_WHITE[2], alpha),
            center,
            inner_r,
            2
        )
        surface.blit(
            wave_surf,
            (round(self.origin.x) - center[0], round(self.origin.y) - center[1])
        )


class SonicPowerSystem:
    """Controla o estado, recarga de 60s e execução do Poder Sônico."""

    def __init__(
        self,
        cooldown_duration: float = SONIC_COOLDOWN,
        effect_radius: float = SONIC_RADIUS,
        boss_damage: int = SONIC_BOSS_DAMAGE
    ) -> None:
        self.cooldown_duration = float(cooldown_duration)
        self.effect_radius = float(effect_radius)
        self.boss_damage = int(boss_damage)

        self.unlocked: bool = False
        self.cooldown_remaining: float = 0.0
        self.activation_counter: int = 0
        self.active_waves: List[SonicWaveEffect] = []

    def reset(self, unlocked: bool = False) -> None:
        """
        Reinicia o estado temporário para uma nova partida.
        Se desbloqueado no save, inicia pronto para uso (cooldown_remaining = 0).
        """
        self.unlocked = bool(unlocked)
        self.cooldown_remaining = 0.0
        self.activation_counter = 0
        self.active_waves.clear()

    @property
    def is_ready(self) -> bool:
        """Disponível somente se estiver desbloqueado e com recarga zerada."""
        return self.unlocked and self.cooldown_remaining <= 0.0

    def update(self, dt: float) -> None:
        """
        Atualiza o temporizador de recarga de 60s e a animação das ondas.
        Respeita a pausa do jogo (não avança se dt == 0).
        """
        if dt <= 0.0:
            return

        if self.cooldown_remaining > 0.0:
            self.cooldown_remaining = max(0.0, self.cooldown_remaining - dt)

        self.active_waves = [w for w in self.active_waves if w.update(dt)]

    def activate(
        self,
        ship_pos: pygame.Vector2,
        asteroids_group: pygame.sprite.Group,
        boss: Optional[AsteroidBoss] = None
    ) -> Dict[str, Any]:
        """
        Ativa o Poder Sônico caso esteja desbloqueado e pronto:
        - Inicia a recarga de 60 segundos
        - Emite a onda de energia circular
        - Seleciona todos os asteroides comuns dentro do alcance (effect_radius)
        - Aplica exatamente 100 de dano ao Asteroid Boss (se em combate ativo)
        - Ignora OVNIs, projéteis inimigos e detritos do chefe
        """
        result: Dict[str, Any] = {
            "activated": False,
            "hit_asteroids": [],
            "boss_hit": False,
            "boss_damage_dealt": 0
        }

        if not self.is_ready:
            return result

        self.cooldown_remaining = self.cooldown_duration
        self.activation_counter += 1
        activation_token = f"sonic_act_{self.activation_counter}"

        self.active_waves.append(
            SonicWaveEffect(origin_pos=ship_pos, max_radius=self.effect_radius)
        )

        # Identifica asteroides comuns dentro do alcance (sem duplicar a mesma instância)
        hit_asteroids: List[Asteroid] = []
        for ast in list(asteroids_group):
            if getattr(ast, "dissolving", False) or getattr(ast, "is_destroyed", False):
                continue
            # Considera a borda do asteroide dentro do raio da onda sônica (com geometria toroidal)
            max_dist = self.effect_radius + ast.radius
            if toroidal_distance_sq(ship_pos, ast.pos) <= (max_dist * max_dist):
                hit_asteroids.append(ast)

        # Se o Asteroid Boss estiver ativo na batalha, aplica 100 HP de dano uma única vez
        boss_hit = False
        boss_damage_dealt = 0
        if boss is not None and boss.combat_active and not boss.defeated:
            if boss.take_sonic_damage(activation_token, damage=self.boss_damage):
                boss_hit = True
                boss_damage_dealt = self.boss_damage

        result["activated"] = True
        result["hit_asteroids"] = hit_asteroids
        result["boss_hit"] = boss_hit
        result["boss_damage_dealt"] = boss_damage_dealt
        return result

    def draw(self, surface: pygame.Surface) -> None:
        """Renderiza as ondas sônicas em expansão."""
        for wave in self.active_waves:
            wave.draw(surface)