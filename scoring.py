"""
Módulo de regras de negócio para pontuação, distância, controle de marcos
e integração com as recompensas de moedas da partida.
"""

from typing import Optional
from settings import (
    ASTEROID_CATEGORIES,
    PIXELS_PER_METER,
    BASE_CRUISE_SPEED_METERS,
    DISTANCE_MILESTONE_STEP,
    DISTANCE_MILESTONE_POINTS
)
from coin import CoinSessionTracker


class ScoreManager:
    """
    Controla os pontos de destruição, pontos de marcos de distância,
    estatísticas da partida e recompensas automáticas de moedas.
    """

    def __init__(self, coin_tracker: Optional[CoinSessionTracker] = None) -> None:
        self.coin_tracker = coin_tracker if coin_tracker is not None else CoinSessionTracker()
        self.destruction_points: int = 0
        self.distance_points: int = 0
        self.distance_meters: float = 0.0
        self.last_milestone_awarded: int = 0
        self.asteroids_destroyed: int = 0

    def reset(self) -> None:
        """Reinicia todos os contadores de pontos, distância e moedas da sessão."""
        self.destruction_points = 0
        self.distance_points = 0
        self.distance_meters = 0.0
        self.last_milestone_awarded = 0
        self.asteroids_destroyed = 0
        self.coin_tracker.reset()

    @property
    def total_score(self) -> int:
        return self.destruction_points + self.distance_points

    @property
    def session_coins(self) -> int:
        return self.coin_tracker.session_total

    def register_asteroid_destruction(self, category: str) -> int:
        """
        Soma os pontos da categoria do asteroide (+2, +4 ou +8)
        e credita as moedas correspondentes (+1, +2 ou +4) na sessão.
        """
        if category not in ASTEROID_CATEGORIES:
            raise ValueError(f"Categoria de asteroide inválida: {category}")

        points = int(ASTEROID_CATEGORIES[category]["points"])
        self.destruction_points += points
        self.asteroids_destroyed += 1
        self.coin_tracker.add_asteroid_reward(category)
        return points

    def register_coin_pickup(self, value: int = 1) -> int:
        """Registra a coleta de uma moeda física no cenário."""
        return self.coin_tracker.add_collected_coin(value)

    def add_distance_meters(self, meters_delta: float) -> int:
        """
        Incrementa a distância em metros, verifica marcos de 50m (+3 pontos)
        e marcos de 100m (+2 moedas).
        """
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