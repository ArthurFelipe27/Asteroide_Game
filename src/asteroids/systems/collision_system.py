"""
Subsistema de Detecção de Colisões (collision_system.py).
Implementa Continuous Collision Detection (Segment-to-Circle) e geometria toroidal
para evitar bullet tunneling e falhas nas bordas da tela.
"""

import pygame
from asteroids.core.settings import SCREEN_WIDTH, SCREEN_HEIGHT

DEBUG_COLLISIONS = False


def toroidal_distance_sq(pos1: pygame.Vector2, pos2: pygame.Vector2) -> float:
    """Calcula o quadrado da menor distância euclidiana no espaço toroidal da tela."""
    dx = abs(pos1.x - pos2.x)
    dy = abs(pos1.y - pos2.y)
    if dx > SCREEN_WIDTH / 2.0:
        dx = SCREEN_WIDTH - dx
    if dy > SCREEN_HEIGHT / 2.0:
        dy = SCREEN_HEIGHT - dy
    return dx * dx + dy * dy


def check_segment_circle_collision(
    p1: pygame.Vector2,
    p2: pygame.Vector2,
    circle_center: pygame.Vector2,
    radius: float
) -> bool:
    """
    Verifica colisão contínua (Continuous Collision Detection) entre o segmento
    percorrido pelo projétil (p1 -> p2) e o círculo do alvo, prevenindo tunneling.
    """
    d = p2 - p1
    length_sq = d.length_squared()
    if length_sq == 0:
        return (p1 - circle_center).length_squared() <= (radius * radius)

    t = max(0.0, min(1.0, (circle_center - p1).dot(d) / length_sq))
    closest_point = p1 + t * d
    return (closest_point - circle_center).length_squared() <= (radius * radius)