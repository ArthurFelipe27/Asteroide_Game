"""
Módulo do sistema de Moedas:
- Entidade coletável Coin no mapa com animação orbital/brilho
- CoinSpawner para geração independente controlada
- CoinSessionTracker para contabilizar moedas da sessão sem duplicidade
"""

import math
import random
from typing import Optional, List, Tuple
import pygame
from asteroids.core.asset_manager import AssetManager
from asteroids.core.settings import (
    SCREEN_WIDTH,
    SCREEN_HEIGHT,
    COIN_ITEM_RADIUS,
    COIN_ITEM_LIFETIME,
    COIN_MAP_VALUE,
    ASTEROID_CATEGORIES,
    COIN_DISTANCE_MILESTONE_STEP,
    COIN_DISTANCE_REWARD,
    COIN_MATCH_COMPLETION_BONUS,
    MAX_ACTIVE_COINS,
    COLOR_GOLD,
    COLOR_YELLOW,
    COLOR_WHITE
)


class Coin(pygame.sprite.Sprite):
    """Representa uma moeda dourada coletável no espaço com animação em 8 quadros."""

    FRAME_KEYS: Tuple[str, ...] = tuple(f"item_coin_{i:02d}" for i in range(1, 9))
    ANIMATION_FPS: float = 12.0

    def __init__(
        self,
        position: pygame.Vector2,
        value: int = COIN_MAP_VALUE,
        animation_fps: float = ANIMATION_FPS
    ) -> None:
        super().__init__()
        self.pos = pygame.Vector2(position)
        self.radius = COIN_ITEM_RADIUS
        self.value = max(1, int(value))
        self.lifetime = COIN_ITEM_LIFETIME
        self.age = 0.0
        self.spin_phase = random.uniform(0.0, math.pi * 2)
        self.collected = False

        self.animation_fps = max(1.0, float(animation_fps))
        self.frame_duration = 1.0 / self.animation_fps
        self.anim_timer: float = 0.0
        self.current_frame_index: int = 0
        self._last_rendered_frame: int = -1
        self._last_alpha_bucket: int = -1

        assets = AssetManager.get_instance()
        target_diam = self.radius * 2 + 6
        loaded_frames: List[pygame.Surface] = []
        for key in self.FRAME_KEYS:
            surf = assets.get_sprite(key, target_diameter=target_diam, keep_aspect=True)
            if surf is not None:
                loaded_frames.append(surf)
        self.frames: List[pygame.Surface] = loaded_frames if len(loaded_frames) == 8 else []

        size = self.radius * 3 + 4
        self.image = pygame.Surface((size, size), pygame.SRCALPHA)
        self.rect = self.image.get_rect(center=(round(self.pos.x), round(self.pos.y)))
        self._render_coin(force=True)

    def _render_coin(self, force: bool = False) -> None:
        """Desenha o quadro atual da moeda centralizado no canvas (fallback procedural se faltar asset)."""
        alpha_mult = 1.0
        if self.lifetime - self.age < 2.5:
            alpha_mult = max(0.25, (math.sin(self.age * 14.0) + 1.0) / 2.0)

        if self.frames:
            alpha_bucket = int(round(alpha_mult * 20))
            if (
                not force
                and self.current_frame_index == self._last_rendered_frame
                and alpha_bucket == self._last_alpha_bucket
            ):
                return
            self._last_rendered_frame = self.current_frame_index
            self._last_alpha_bucket = alpha_bucket

            self.image.fill((0, 0, 0, 0))
            center = (self.image.get_width() // 2, self.image.get_height() // 2)
            frame = self.frames[self.current_frame_index]
            if alpha_mult < 0.99:
                frame = frame.copy()
                frame.set_alpha(int(255 * alpha_mult))
            self.image.blit(frame, frame.get_rect(center=center))
            return

        self.image.fill((0, 0, 0, 0))
        center = (self.image.get_width() // 2, self.image.get_height() // 2)

        width_scale = max(0.35, abs(math.cos(self.spin_phase)))
        ellipse_w = max(6, int(self.radius * 2 * width_scale))
        ellipse_h = self.radius * 2
        ellipse_rect = pygame.Rect(
            center[0] - ellipse_w // 2,
            center[1] - ellipse_h // 2,
            ellipse_w,
            ellipse_h
        )

        fill_color = (COLOR_GOLD[0], COLOR_GOLD[1], COLOR_GOLD[2], int(220 * alpha_mult))
        Rim_color = (COLOR_YELLOW[0], COLOR_YELLOW[1], COLOR_YELLOW[2], int(255 * alpha_mult))
        spark_color = (COLOR_WHITE[0], COLOR_WHITE[1], COLOR_WHITE[2], int(240 * alpha_mult))

        pygame.draw.ellipse(self.image, fill_color, ellipse_rect)
        pygame.draw.ellipse(self.image, Rim_color, ellipse_rect, 2)

        if width_scale > 0.55:
            pygame.draw.line(
                self.image,
                spark_color,
                (center[0], center[1] - 5),
                (center[0], center[1] + 5),
                2
            )

    def update(self, dt: float) -> None:
        """Atualiza a animação em 8 quadros controlada por dt e remove a moeda ao expirar."""
        self.age += dt
        if self.age >= self.lifetime:
            self.kill()
            return

        if self.frames:
            self.anim_timer += dt
            while self.anim_timer >= self.frame_duration:
                self.anim_timer -= self.frame_duration
                self.current_frame_index = (self.current_frame_index + 1) % len(self.frames)
        else:
            self.spin_phase = (self.spin_phase + dt * 5.0) % (math.pi * 2)

        self._render_coin()
        self.rect.center = (round(self.pos.x), round(self.pos.y))


class CoinSpawner:
    """Gerencia o surgimento periódico de moedas em posições válidas do cenário."""

    def __init__(self, interval: float, chance: float) -> None:
        self.interval = interval
        self.chance = chance
        self.timer = 0.0

    def reset(self) -> None:
        self.timer = 0.0

    def try_spawn(
        self,
        dt: float,
        player_pos: pygame.Vector2,
        active_coins_count: int
    ) -> Optional[Coin]:
        self.timer += dt
        if self.timer < self.interval:
            return None

        self.timer = 0.0
        if active_coins_count >= MAX_ACTIVE_COINS or random.random() > self.chance:
            return None

        spawn_pos = pygame.Vector2(SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2)
        for _ in range(12):
            rx = random.uniform(70, SCREEN_WIDTH - 70)
            ry = random.uniform(70, SCREEN_HEIGHT - 70)
            candidate = pygame.Vector2(rx, ry)
            if candidate.distance_to(player_pos) >= 110.0:
                spawn_pos = candidate
                break

        return Coin(position=spawn_pos, value=COIN_MAP_VALUE)


class CoinSessionTracker:
    """
    Contabiliza as moedas obtidas durante a partida atual (não confirmadas)
    e garante que nenhuma recompensa ou confirmação no banco seja duplicada.
    """

    def __init__(self) -> None:
        self.collected_coins: int = 0
        self.asteroid_coins: int = 0
        self.distance_coins: int = 0
        self.completion_bonus: int = 0
        self.last_distance_milestone: int = 0
        self.committed: bool = False

    def reset(self) -> None:
        self.collected_coins = 0
        self.asteroid_coins = 0
        self.distance_coins = 0
        self.completion_bonus = 0
        self.last_distance_milestone = 0
        self.committed = False

    @property
    def session_total(self) -> int:
        """Retorna o total de moedas acumuladas na partida atual."""
        return (
            self.collected_coins
            + self.asteroid_coins
            + self.distance_coins
            + self.completion_bonus
        )

    def add_collected_coin(self, value: int = COIN_MAP_VALUE) -> int:
        if self.committed or value <= 0:
            return 0
        self.collected_coins += int(value)
        return int(value)

    def add_asteroid_reward(self, category: str) -> int:
        if self.committed:
            return 0
        if category not in ASTEROID_CATEGORIES:
            raise ValueError(f"Categoria de asteroide inválida: {category}")

        reward = int(ASTEROID_CATEGORIES[category].get("coins", 0))
        self.asteroid_coins += reward
        return reward

    def evaluate_distance_reward(self, distance_meters: float) -> int:
        """
        Concede +2 moedas a cada novo marco de 100m alcançado.
        Nunca repete a recompensa no mesmo marco.
        """
        if self.committed or distance_meters <= 0.0:
            return 0

        current_milestone = (
            int(distance_meters // COIN_DISTANCE_MILESTONE_STEP)
            * COIN_DISTANCE_MILESTONE_STEP
        )
        if current_milestone > self.last_distance_milestone:
            steps = (
                current_milestone - self.last_distance_milestone
            ) // COIN_DISTANCE_MILESTONE_STEP
            reward = steps * COIN_DISTANCE_REWARD
            self.distance_coins += reward
            self.last_distance_milestone = current_milestone
            return reward

        return 0

    def apply_match_completion_bonus(self) -> int:
        if self.committed or COIN_MATCH_COMPLETION_BONUS <= 0:
            return 0
        self.completion_bonus = int(COIN_MATCH_COMPLETION_BONUS)
        return self.completion_bonus

    def mark_committed(self) -> int:
        """Marca as moedas da sessão como salvas e retorna o valor a persistir."""
        if self.committed:
            return 0
        self.committed = True
        return self.session_total