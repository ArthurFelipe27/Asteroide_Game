"""
Módulo de regras de negócio para pontuação, distância, controle de marcos,
recompensas de OVNIs e recompensa idempotente do Asteroid Boss.
"""

from typing import Optional, Set
from asteroids.core.settings import (
    ASTEROID_CATEGORIES,
    PIXELS_PER_METER,
    BASE_CRUISE_SPEED_METERS,
    DISTANCE_MILESTONE_STEP,
    DISTANCE_MILESTONE_POINTS,
    UFO_POINTS_REWARD,
    UFO_COINS_REWARD,
    BOSS_REWARD_POINTS
)
from asteroids.entities.coin import CoinSessionTracker


class ScoreManager:
    """
    Controla pontos de destruição, pontos de distância, pontos de bônus (OVNI/Boss),
    estatísticas da partida e recompensas de moedas.
    """

    def __init__(self, coin_tracker: Optional[CoinSessionTracker] = None) -> None:
        self.coin_tracker = coin_tracker if coin_tracker is not None else CoinSessionTracker()
        self.destruction_points: int = 0
        self.distance_points: int = 0
        self.bonus_points: int = 0
        self.distance_meters: float = 0.0
        self.last_milestone_awarded: int = 0
        self.asteroids_destroyed: int = 0
        self.ufos_destroyed: int = 0
        self.bosses_defeated: int = 0
        self._awarded_events: Set[str] = set()

    def reset(self) -> None:
        """Reinicia todos os contadores para uma nova partida limpa."""
        self.destruction_points = 0
        self.distance_points = 0
        self.bonus_points = 0
        self.distance_meters = 0.0
        self.last_milestone_awarded = 0
        self.asteroids_destroyed = 0
        self.ufos_destroyed = 0
        self.bosses_defeated = 0
        self._awarded_events.clear()
        self.coin_tracker.reset()

    @property
    def total_score(self) -> int:
        return self.destruction_points + self.distance_points + self.bonus_points

    @property
    def session_coins(self) -> int:
        return self.coin_tracker.session_total

    def register_asteroid_destruction(self, category: str) -> int:
        if category not in ASTEROID_CATEGORIES:
            raise ValueError(f"Categoria de asteroide inválida: {category}")

        points = int(ASTEROID_CATEGORIES[category]["points"])
        self.destruction_points += points
        self.asteroids_destroyed += 1
        self.coin_tracker.add_asteroid_reward(category)
        return points

    def register_ufo_destruction(self) -> int:
        """Soma os pontos (+15) e moedas (+5) pela destruição de um OVNI hostil."""
        self.destruction_points += UFO_POINTS_REWARD
        self.ufos_destroyed += 1
        self.coin_tracker.add_collected_coin(UFO_COINS_REWARD)
        return UFO_POINTS_REWARD

    def register_boss_victory(self, run_id: str) -> int:
        """
        Concede +500 pontos pela derrota do Asteroid Boss de forma idempotente.
        Chamadas repetidas com o mesmo run_id na mesma partida são bloqueadas.
        """
        event_token = f"{run_id}:boss_defeated"
        if event_token in self._awarded_events:
            return 0

        self._awarded_events.add(event_token)
        self.bonus_points += BOSS_REWARD_POINTS
        self.bosses_defeated += 1
        return BOSS_REWARD_POINTS

    def register_coin_pickup(self, value: int = 1) -> int:
        return self.coin_tracker.add_collected_coin(value)

    def add_distance_meters(self, meters_delta: float) -> int:
        if meters_delta <= 0.0:
            return 0

        self.distance_meters += meters_delta
        points_awarded = self._evaluate_milestones()
        self.coin_tracker.evaluate_distance_reward(self.distance_meters)
        return points_awarded

    def update_from_movement(self, pixels_moved: float, dt: float) -> int:
        if dt <= 0.0:
            return 0

        ship_meters = max(0.0, pixels_moved) / PIXELS_PER_METER
        cruise_meters = BASE_CRUISE_SPEED_METERS * dt
        return self.add_distance_meters(ship_meters + cruise_meters)

    def _evaluate_milestones(self) -> int:
        current_milestone = (
            int(self.distance_meters // DISTANCE_MILESTONE_STEP)
            * DISTANCE_MILESTONE_STEP
        )
        if current_milestone > self.last_milestone_awarded:
            new_milestones_count = (
                (current_milestone - self.last_milestone_awarded)
                // DISTANCE_MILESTONE_STEP
            )
            awarded_points = new_milestones_count * DISTANCE_MILESTONE_POINTS
            self.distance_points += awarded_points
            self.last_milestone_awarded = current_milestone
            return awarded_points

        return 0