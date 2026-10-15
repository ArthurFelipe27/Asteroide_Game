"""
Módulo de regras de negócio para pontuação, distância e controle de marcos.
Completamente desacoplado da renderização gráfica (Pygame).
"""

from settings import (
    ASTEROID_CATEGORIES,
    PIXELS_PER_METER,
    BASE_CRUISE_SPEED_METERS,
    DISTANCE_MILESTONE_STEP,
    DISTANCE_MILESTONE_POINTS
)


class ScoreManager:
    """
    Controla os pontos de destruição, pontos de marcos de distância,
    totalizador em tempo real e estatísticas da partida.
    """

    def __init__(self) -> None:
        self.destruction_points: int = 0
        self.distance_points: int = 0
        self.distance_meters: float = 0.0
        self.last_milestone_awarded: int = 0
        self.asteroids_destroyed: int = 0

    def reset(self) -> None:
        """Reinicia todos os contadores para uma nova partida limpa."""
        self.destruction_points = 0
        self.distance_points = 0
        self.distance_meters = 0.0
        self.last_milestone_awarded = 0
        self.asteroids_destroyed = 0

    @property
    def total_score(self) -> int:
        """Calcula a pontuação total combinando destruição e distância."""
        return self.destruction_points + self.distance_points

    def register_asteroid_destruction(self, category: str) -> int:
        """
        Adiciona os pontos correspondentes à categoria do asteroide destruído.
        Retorna os pontos ganhos na ação.
        """
        if category not in ASTEROID_CATEGORIES:
            raise ValueError(f"Categoria de asteroide inválida: {category}")

        points = int(ASTEROID_CATEGORIES[category]["points"])
        self.destruction_points += points
        self.asteroids_destroyed += 1
        return points

    def add_distance_meters(self, meters_delta: float) -> int:
        """
        Incrementa a distância em metros e verifica se novos marcos de 50m
        foram atingidos. Concede +3 pontos uma única vez para cada marco.
        """
        if meters_delta <= 0.0:
            return 0

        self.distance_meters += meters_delta
        return self._evaluate_milestones()

    def update_from_movement(self, pixels_moved: float, dt: float) -> int:
        """
        Atualiza a distância convertendo pixels deslocados pela nave em metros
        e somando a velocidade base de cruzeiro espacial.
        """
        if dt <= 0.0:
            return 0

        ship_meters = max(0.0, pixels_moved) / PIXELS_PER_METER
        cruise_meters = BASE_CRUISE_SPEED_METERS * dt
        return self.add_distance_meters(ship_meters + cruise_meters)

    def _evaluate_milestones(self) -> int:
        """
        Verifica quantos marcos de 50m existem entre a distância atual e o
        último marco recompensado, evitando recompensas repetidas no mesmo marco.
        """
        current_milestone = int(self.distance_meters // DISTANCE_MILESTONE_STEP) * DISTANCE_MILESTONE_STEP

        if current_milestone > self.last_milestone_awarded:
            new_milestones_count = (
                (current_milestone - self.last_milestone_awarded) // DISTANCE_MILESTONE_STEP
            )
            awarded_points = new_milestones_count * DISTANCE_MILESTONE_POINTS
            self.distance_points += awarded_points
            self.last_milestone_awarded = current_milestone
            return awarded_points

        return 0