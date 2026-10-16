"""Testes de colisão contínua (CCD), bordas toroidais, OVNIs e Asteroid Boss."""

import unittest
import pygame

from asteroids.entities.asteroid import Asteroid
from asteroids.entities.projectile import Projectile
from asteroids.entities.enemy_projectile import EnemyProjectile
from asteroids.entities.ufo import UFO, UFOSpawner
from asteroids.entities.boss import AsteroidBoss
from asteroids.ui.boss_intro import BossIntroSequence
from asteroids.systems.collision_system import (
    check_segment_circle_collision,
    toroidal_distance_sq
)


class TestCollisionsAndCombat(unittest.TestCase):
    def setUp(self) -> None:
        pygame.init()

    def test_ccd_projectile_hitting_small_medium_large_asteroids(self) -> None:
        p1 = pygame.Vector2(100, 100)
        p2 = pygame.Vector2(130, 100)
        for cat in ("small", "medium", "large"):
            ast = Asteroid(cat, pygame.Vector2(115, 100))
            self.assertTrue(check_segment_circle_collision(p1, p2, ast.pos, 3 + ast.radius))

    def test_projectile_missing_asteroid(self) -> None:
        p1 = pygame.Vector2(100, 100)
        p2 = pygame.Vector2(100, 140)
        ast = Asteroid("small", pygame.Vector2(200, 100))
        self.assertFalse(check_segment_circle_collision(p1, p2, ast.pos, 3 + ast.radius))

    def test_toroidal_edge_collision_and_asteroid_split(self) -> None:
        p = pygame.Vector2(998, 300)
        a = pygame.Vector2(3, 300)
        self.assertLessEqual(toroidal_distance_sq(p, a), 25.0)

        ast_large = Asteroid("large", pygame.Vector2(200, 200))
        frags = ast_large.split()
        self.assertEqual(len(frags), 2)
        for f in frags:
            self.assertFalse(f.is_destroyed)
            self.assertEqual(f.category, "medium")

    def test_ufo_spawner_and_non_homing_shot(self) -> None:
        spawner = UFOSpawner()
        player_pos = pygame.Vector2(500, 375)
        self.assertIsNone(spawner.try_spawn(1.0, player_pos, 100.0, 0))
        ufo = spawner.try_spawn(15.0, player_pos, 100.0, 0)
        self.assertIsNotNone(ufo)
        shot = ufo.fire_at(pygame.Vector2(400, 100))
        self.assertEqual(shot.origin, "ufo")

    def test_boss_intro_damage_and_phases(self) -> None:
        boss = AsteroidBoss(max_health=500)
        group = pygame.sprite.Group(Asteroid("large", pygame.Vector2(200, 200)))
        intro = BossIntroSequence(duration=2.0)
        intro.start(group, boss)
        self.assertTrue(intro.update(2.1, group, boss))
        self.assertTrue(boss.combat_active)

        p_shot = Projectile(boss.pos, pygame.Vector2(0, -1))
        e_shot = EnemyProjectile(boss.pos, pygame.Vector2(500, 500))
        self.assertFalse(boss.take_projectile_damage(e_shot, damage=10))
        self.assertTrue(boss.take_projectile_damage(p_shot, damage=250))
        self.assertFalse(boss.take_projectile_damage(p_shot, damage=250))
        self.assertEqual(boss.health, 250)
        self.assertEqual(boss.phase, 2)