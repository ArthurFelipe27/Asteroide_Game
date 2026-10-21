"""
Subsistema de Detecção de Colisões (collision_system.py).
Implementa Continuous Collision Detection (Segment-to-Circle) com filtro AABB
rápido (broad-phase) e geometria toroidal sem alocações desnecessárias por frame.
"""

import pygame
from asteroids.core.settings import SCREEN_WIDTH, SCREEN_HEIGHT

DEBUG_COLLISIONS = False
_HALF_W = SCREEN_WIDTH * 0.5
_HALF_H = SCREEN_HEIGHT * 0.5


def toroidal_distance_sq(pos1: pygame.Vector2, pos2: pygame.Vector2) -> float:
    """Calcula o quadrado da menor distância euclidiana no espaço toroidal da tela."""
    dx = abs(pos1.x - pos2.x)
    dy = abs(pos1.y - pos2.y)
    if dx > _HALF_W:
        dx = SCREEN_WIDTH - dx
    if dy > _HALF_H:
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
    percorrido pelo projétil (p1 -> p2) e o círculo do alvo, com rejeição rápida AABB
    e aritmética escalar para eliminar alocações de Vector2 em loops de colisão.
    """
    cx = circle_center.x
    cy = circle_center.y
    x1, y1 = p1.x, p1.y
    x2, y2 = p2.x, p2.y

    # Broad-phase AABB rápida: descarta imediatamente alvos fora do retângulo do segmento
    min_x = x1 if x1 < x2 else x2
    max_x = x2 if x1 < x2 else x1
    if cx + radius < min_x or cx - radius > max_x:
        return False

    min_y = y1 if y1 < y2 else y2
    max_y = y2 if y1 < y2 else y1
    if cy + radius < min_y or cy - radius > max_y:
        return False

    r_sq = radius * radius
    dx = x2 - x1
    dy = y2 - y1
    length_sq = dx * dx + dy * dy

    if length_sq == 0.0:
        qx = x1 - cx
        qy = y1 - cy
        return (qx * qx + qy * qy) <= r_sq

    t = ((cx - x1) * dx + (cy - y1) * dy) / length_sq
    if t < 0.0:
        t = 0.0
    elif t > 1.0:
        t = 1.0

    closest_x = x1 + t * dx - cx
    closest_y = y1 + t * dy - cy
    return (closest_x * closest_x + closest_y * closest_y) <= r_sq