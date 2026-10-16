"""
Módulo principal de execução do jogo Asteroids 2D.
Integra Vida Extra (Consumível), Poder Sônico [Tecla Q], OVNIs Hostis,
Asteroid Boss, 3 Slots de Save, Economia de Moedas, Loja, SQLite,
Colisões Contínuas (CCD) e Coleta Segura de Power-ups.
"""

import array
import math
import random
import sys
import uuid
from typing import List, Optional, Set
import pygame

from settings import (
    SCREEN_WIDTH,
    SCREEN_HEIGHT,
    FPS,
    TITLE,
    INITIAL_SPAWN_INTERVAL,
    MIN_SPAWN_INTERVAL,
    MAX_ACTIVE_ASTEROIDS,
    POWERUP_SPAWN_INTERVAL,
    POWERUP_SPAWN_CHANCE,
    COIN_SPAWN_INTERVAL,
    COIN_SPAWN_CHANCE,
    BOSS_TRIGGER_DISTANCE,
    BOSS_REWARD_POINTS,
    BOSS_REWARD_COINS,
    COLOR_ORANGE,
    COLOR_YELLOW,
    COLOR_GOLD,
    COLOR_WHITE,
    COLOR_RED,
    COLOR_CYAN,
    COLOR_GREEN,
    COLOR_PURPLE
)
from database import DatabaseManager
from save_manager import SaveManager
from shop import ShopManager
from scoring import ScoreManager
from coin import Coin, CoinSpawner
from player import Player
from asteroid import Asteroid, spawn_edge_asteroid
from projectile import Projectile
from powerup import PowerUp, PowerUpSpawner
from weapon import WeaponSystem
from ufo import UFO, UFOSpawner
from enemy_projectile import EnemyProjectile
from boss import AsteroidBoss
from boss_debris import BossDebris
from boss_intro import BossIntroSequence
from victory import VictorySequence
from ui import UIManager

# =========================================================================
# FUNÇÕES GLOBAIS DE COLISÃO (CCD & TOROIDAL WRAP)
# =========================================================================

DEBUG_COLLISIONS = False  # Alterne para True para investigar colisões no console


def _toroidal_distance_sq(pos1: pygame.Vector2, pos2: pygame.Vector2) -> float:
    """Calcula o quadrado da menor distância euclidiana no espaço toroidal da tela."""
    dx = abs(pos1.x - pos2.x)
    dy = abs(pos1.y - pos2.y)
    if dx > SCREEN_WIDTH / 2.0:
        dx = SCREEN_WIDTH - dx
    if dy > SCREEN_HEIGHT / 2.0:
        dy = SCREEN_HEIGHT - dy
    return dx * dx + dy * dy


def _check_segment_circle_collision(
    p1: pygame.Vector2, p2: pygame.Vector2, circle_center: pygame.Vector2, radius: float
) -> bool:
    """
    Verifica colisão contínua (Continuous Collision Detection) entre o segmento
    percorrido pelo projétil (p1 -> p2) e o círculo do asteroide, prevenindo tunneling.
    """
    d = p2 - p1
    length_sq = d.length_squared()
    if length_sq == 0:
        return (p1 - circle_center).length_squared() <= (radius * radius)

    t = max(0.0, min(1.0, (circle_center - p1).dot(d) / length_sq))
    closest_point = p1 + t * d
    return (closest_point - circle_center).length_squared() <= (radius * radius)


# =========================================================================
# CLASSES DE EFEITOS (PARTÍCULAS E ÁUDIO)
# =========================================================================


class Particle:
    """Partícula visual para explosões, coleta de moedas, ondas e impactos."""

    def __init__(self, pos: pygame.Vector2, color: tuple, speed_max: float = 240.0) -> None:
        self.pos = pygame.Vector2(pos)
        angle = random.uniform(0, 360)
        speed = random.uniform(40.0, speed_max)
        self.velocity = pygame.Vector2(1, 0).rotate(angle) * speed
        self.lifetime = random.uniform(0.35, 0.85)
        self.age = 0.0
        self.color = color
        self.radius = random.randint(2, 4)

    def update(self, dt: float) -> bool:
        self.age += dt
        self.pos += self.velocity * dt
        self.velocity *= 0.96
        return self.age < self.lifetime

    def draw(self, surface: pygame.Surface) -> None:
        size = self.radius * 2
        pygame.draw.rect(
            surface,
            self.color,
            (round(self.pos.x) - self.radius, round(self.pos.y) - self.radius, size, size)
        )


class SoundEffects:
    """Sintetiza efeitos sonoros procedurais em memória."""

    def __init__(self) -> None:
        self.enabled = False
        try:
            pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
            self.laser = self._tone(780, 180, 0.08)
            self.ufo_laser = self._tone(420, 210, 0.11)
            self.explosion = self._noise(0.22)
            self.powerup = self._tone(350, 880, 0.16)
            self.coin = self._tone(580, 1180, 0.10)
            self.shield_hit = self._tone(160, 60, 0.28)
            self.boss_alert = self._tone(140, 290, 0.45)
            self.sonic_wave = self._tone(220, 920, 0.35)
            self.extra_life = self._tone(320, 1040, 0.32)
            self.enabled = True
        except pygame.error:
            self.enabled = False

    def _tone(self, f_start: float, f_end: float, dur: float):
        n = int(22050 * dur)
        buf = array.array("h")
        for i in range(n):
            t = i / 22050
            f = f_start + (f_end - f_start) * (i / n)
            val = int(8500 * math.sin(2.0 * math.pi * f * t))
            buf.append(val)
        return pygame.mixer.Sound(buffer=buf)

    def _noise(self, dur: float):
        n = int(22050 * dur)
        buf = array.array("h")
        for i in range(n):
            envelope = 1.0 - (i / n)
            val = int(random.uniform(-11000, 11000) * envelope)
            buf.append(val)
        return pygame.mixer.Sound(buffer=buf)

    def play_laser(self):
        if self.enabled:
            self.laser.play()

    def play_ufo_laser(self):
        if self.enabled:
            self.ufo_laser.play()

    def play_explosion(self):
        if self.enabled:
            self.explosion.play()

    def play_powerup(self):
        if self.enabled:
            self.powerup.play()

    def play_coin(self):
        if self.enabled:
            self.coin.play()

    def play_shield_hit(self):
        if self.enabled:
            self.shield_hit.play()

    def play_boss_alert(self):
        if self.enabled:
            self.boss_alert.play()

    def play_sonic_wave(self):
        if self.enabled:
            self.sonic_wave.play()

    def play_extra_life(self):
        if self.enabled:
            self.extra_life.play()


# =========================================================================
# CLASSE PRINCIPAL DO JOGO
# =========================================================================


class AsteroidsGame:
    """Controlador principal do jogo Asteroids 2D."""

    MENU_OPTIONS = [
        "1. JOGAR",
        "2. CONTINUAR PROGRESSO",
        "3. SELECIONAR SAVE",
        "4. CRIAR SAVE",
        "5. LOJA DE MELHORIAS",
        "6. RANKING (TOP 10)",
        "7. SAIR"
    ]

    ACTIVE_SIMULATION_STATES = (
        "PLAYING",
        "BOSS_INTRO",
        "BOSS_FIGHT",
        "BOSS_DEFEATED",
        "VICTORY"
    )

    def __init__(self) -> None:
        pygame.init()
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        pygame.display.set_caption(TITLE)
        from assets_manager import AssetManager
        AssetManager.get_instance().preload_all()
        self.clock = pygame.time.Clock()

        self.db = DatabaseManager()
        self.save_manager = SaveManager(self.db)
        self.shop_manager = ShopManager(self.db)
        self.scoring = ScoreManager()
        self.ui = UIManager()
        self.sfx = SoundEffects()

        self.state = "MENU"
        self.state_before_pause = "PLAYING"
        self.menu_index = 0
        self.slot_cursor_index = 0
        self.confirm_delete_slot: Optional[int] = None
        self.create_target_slot: int = 1
        self.typed_profile_name: str = "Piloto"
        self.shop_cursor_index: int = 0
        self.ranking_only_active_save: bool = False

        self.current_run_id: str = ""
        self.boss_encounter_triggered: bool = False
        self.boss_reward_claimed: bool = False
        self.boss: Optional[AsteroidBoss] = None
        self.boss_intro = BossIntroSequence()
        self.victory_seq = VictorySequence()
        self._destroyed_asteroid_ids: Set[int] = set()

        self.high_score = 0
        self.last_committed_session_coins = 0
        self.top_scores_cache = []
        self.is_new_record = False

        self.player = Player()
        self.asteroids_group = pygame.sprite.Group()
        self.projectiles_group = pygame.sprite.Group()
        self.ufos_group = pygame.sprite.Group()
        self.enemy_projectiles_group = pygame.sprite.Group()
        self.boss_debris_group = pygame.sprite.Group()
        self.powerups_group = pygame.sprite.Group()
        self.coins_group = pygame.sprite.Group()

        self.ufo_spawner = UFOSpawner()
        self.powerup_spawner = PowerUpSpawner(POWERUP_SPAWN_INTERVAL, POWERUP_SPAWN_CHANCE)
        self.coin_spawner = CoinSpawner(COIN_SPAWN_INTERVAL, COIN_SPAWN_CHANCE)
        self.particles: List[Particle] = []
        self.spawn_timer = 0.0

        if not self.save_manager.has_any_save():
            self._open_create_save_screen(1)

    def _open_create_save_screen(self, slot_number: int) -> None:
        self.create_target_slot = slot_number
        self.typed_profile_name = f"Piloto {slot_number}"
        self.state = "CREATE_SAVE"

    def start_new_game(self) -> None:
        if not self.save_manager.has_active_save():
            empty_slot = self.save_manager.get_first_empty_slot_number()
            if empty_slot is not None:
                self.ui.notify("Crie um perfil antes de iniciar a partida!", COLOR_YELLOW)
                self._open_create_save_screen(empty_slot)
            else:
                self.state = "SAVE_SLOTS"
            return

        profile = self.save_manager.refresh_active_profile()
        unlocked = profile.get("upgrades", []) if profile else []
        extra_life_units = int(profile.get("extra_life", 0)) if profile else 0

        self.current_run_id = uuid.uuid4().hex
        self.boss_encounter_triggered = False
        self.boss_reward_claimed = False
        self.boss = None
        self._destroyed_asteroid_ids.clear()

        self.scoring.reset()
        self.player.reset(
            unlocked_upgrades=unlocked,
            extra_life_units=extra_life_units
        )
        self.asteroids_group.empty()
        self.projectiles_group.empty()
        self.ufos_group.empty()
        self.enemy_projectiles_group.empty()
        self.boss_debris_group.empty()
        self.powerups_group.empty()
        self.coins_group.empty()

        self.ufo_spawner.reset()
        self.powerup_spawner.reset()
        self.coin_spawner.reset()
        self.particles.clear()

        self.high_score = int(profile["high_score"]) if profile else 0
        self.last_committed_session_coins = 0
        self.is_new_record = False
        self.spawn_timer = 0.0

        for _ in range(4):
            self.asteroids_group.add(spawn_edge_asteroid(self.player.pos, 0.0))

        self.state = "PLAYING"
        self.state_before_pause = "PLAYING"

    def _commit_partial_session_coins(self) -> None:
        if not self.save_manager.has_active_save():
            return
        pending = self.scoring.coin_tracker.mark_committed()
        if pending > 0:
            save_id = int(self.save_manager.active_profile["id"])
            self.db.add_coins(save_id, pending)
            self.save_manager.refresh_active_profile()

    def _spawn_explosion(
        self, pos: pygame.Vector2, count: int, colors: list, speed: float = 240.0
    ) -> None:
        for _ in range(count):
            self.particles.append(Particle(pos, random.choice(colors), speed))

    def _refresh_ranking_cache(self) -> None:
        if self.ranking_only_active_save and self.save_manager.has_active_save():
            save_id = int(self.save_manager.active_profile["id"])
            self.top_scores_cache = self.db.get_top_scores(10, save_id=save_id)
        else:
            self.top_scores_cache = self.db.get_top_scores(10, save_id=None)

    def _destroy_asteroid_entity(self, ast: Asteroid) -> bool:
        """Destruição atômica e segura contra colisão duplicada."""
        if getattr(ast, "is_destroyed", False) or getattr(ast, "dissolving", False):
            return False

        ast.is_destroyed = True
        ast.kill()
        self.scoring.register_asteroid_destruction(ast.category)
        self._spawn_explosion(ast.pos, 14, [COLOR_ORANGE, COLOR_YELLOW, COLOR_WHITE])

        for frag in ast.split():
            self.asteroids_group.add(frag)
        return True

    def _try_trigger_sonic_power(self) -> None:
        if not self.player.alive_status or self.state not in ("PLAYING", "BOSS_FIGHT"):
            return

        if not self.player.sonic_power.unlocked:
            self.ui.notify("PODER SÔNICO BLOQUEADO! Desbloqueie na Loja.", COLOR_RED, 2.0)
            return

        if not self.player.sonic_power.is_ready:
            rem = self.player.sonic_power.cooldown_remaining
            self.ui.notify(f"PODER SÔNICO EM RECARGA ({rem:0.1f}s restantes)", COLOR_YELLOW, 1.8)
            return

        active_boss = self.boss if self.state == "BOSS_FIGHT" else None
        outcome = self.player.sonic_power.activate(
            ship_pos=self.player.pos,
            asteroids_group=self.asteroids_group,
            boss=active_boss
        )

        if not outcome["activated"]:
            return

        self.sfx.play_sonic_wave()
        self._spawn_explosion(
            self.player.pos, 26, [COLOR_CYAN, COLOR_PURPLE, COLOR_WHITE], 340.0
        )

        destroyed_count = 0
        for hit_ast in outcome["hit_asteroids"]:
            if self._destroy_asteroid_entity(hit_ast):
                destroyed_count += 1

        if destroyed_count > 0:
            self.sfx.play_explosion()

        if outcome["boss_hit"] and self.boss is not None:
            dmg = outcome["boss_damage_dealt"]
            self.sfx.play_explosion()
            self._spawn_explosion(
                self.boss.pos, 32, [COLOR_CYAN, COLOR_PURPLE, COLOR_ORANGE, COLOR_WHITE], 310.0
            )
            self.ui.notify(f"PODER SÔNICO: -{dmg} HP", COLOR_CYAN, 2.6)

            if self.boss.defeated:
                self.state = "BOSS_DEFEATED"
                self._handle_boss_defeat_transition()
        else:
            self.ui.notify(
                f"ONDA SÔNICA ATIVADA! ({destroyed_count} asteroides atingidos)",
                COLOR_CYAN,
                2.2
            )

    # =========================================================================
    # PROCESSAMENTO DE EVENTOS
    # =========================================================================

    def handle_events(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.quit_game()

            if event.type != pygame.KEYDOWN:
                continue

            if self.state == "MENU":
                self._handle_menu_events(event)
            elif self.state == "SAVE_SLOTS":
                self._handle_save_slots_events(event)
            elif self.state == "CREATE_SAVE":
                self._handle_create_save_events(event)
            elif self.state == "SHOP":
                self._handle_shop_events(event)
            elif self.state in self.ACTIVE_SIMULATION_STATES:
                self._handle_active_gameplay_events(event)
            elif self.state == "PAUSED":
                self._handle_paused_events(event)
            elif self.state == "GAME_OVER":
                self._handle_game_over_events(event)
            elif self.state == "HIGH_SCORES":
                self._handle_high_scores_events(event)

    def _handle_menu_events(self, event: pygame.event.Event) -> None:
        total_opts = len(self.MENU_OPTIONS)
        if event.key == pygame.K_UP:
            self.menu_index = (self.menu_index - 1) % total_opts
        elif event.key == pygame.K_DOWN:
            self.menu_index = (self.menu_index + 1) % total_opts
        elif event.key == pygame.K_RETURN:
            if self.menu_index in (0, 1):
                self.start_new_game()
            elif self.menu_index == 2:
                self.confirm_delete_slot = None
                self.state = "SAVE_SLOTS"
            elif self.menu_index == 3:
                empty_slot = self.save_manager.get_first_empty_slot_number()
                if empty_slot is not None:
                    self._open_create_save_screen(empty_slot)
                else:
                    self.ui.notify(
                        "Todos os 3 slots estão ocupados! Exclua um save primeiro.", COLOR_RED
                    )
                    self.state = "SAVE_SLOTS"
            elif self.menu_index == 4:
                if self.save_manager.has_active_save():
                    self.save_manager.refresh_active_profile()
                    self.state = "SHOP"
                else:
                    self.ui.notify("Selecione ou crie um save para acessar a loja!", COLOR_YELLOW)
            elif self.menu_index == 5:
                self._refresh_ranking_cache()
                self.state = "HIGH_SCORES"
            elif self.menu_index == 6:
                self.quit_game()

    def _handle_save_slots_events(self, event: pygame.event.Event) -> None:
        if self.confirm_delete_slot is not None:
            if event.key == pygame.K_s:
                ok, msg = self.save_manager.delete_slot(self.confirm_delete_slot, confirmed=True)
                self.ui.notify(msg, COLOR_GREEN if ok else COLOR_RED)
                self.confirm_delete_slot = None
            elif event.key in (pygame.K_n, pygame.K_ESCAPE):
                self.confirm_delete_slot = None
                self.ui.notify("Exclusão cancelada.", COLOR_CYAN)
            return

        slot_num = self.slot_cursor_index + 1
        slots = self.save_manager.get_all_slots()
        current_slot_data = slots[self.slot_cursor_index]

        if event.key == pygame.K_UP:
            self.slot_cursor_index = (self.slot_cursor_index - 1) % 3
        elif event.key == pygame.K_DOWN:
            self.slot_cursor_index = (self.slot_cursor_index + 1) % 3
        elif event.key in (pygame.K_RETURN, pygame.K_c):
            if current_slot_data is None:
                self._open_create_save_screen(slot_num)
            else:
                self.save_manager.select_slot(slot_num)
                self.ui.notify(
                    f"Save {slot_num} ({current_slot_data['player_name']}) carregado!",
                    COLOR_GREEN
                )
                self.state = "MENU"
        elif event.key in (pygame.K_x, pygame.K_DELETE):
            if current_slot_data is not None:
                self.confirm_delete_slot = slot_num
            else:
                self.ui.notify(f"O Save {slot_num} já está vazio.", COLOR_YELLOW)
        elif event.key == pygame.K_l:
            if current_slot_data is not None:
                self.save_manager.select_slot(slot_num)
                self.state = "SHOP"
        elif event.key == pygame.K_ESCAPE:
            self.state = "MENU"

    def _handle_create_save_events(self, event: pygame.event.Event) -> None:
        if event.key == pygame.K_ESCAPE:
            self.state = "SAVE_SLOTS" if self.save_manager.has_any_save() else "MENU"
        elif event.key == pygame.K_BACKSPACE:
            self.typed_profile_name = self.typed_profile_name[:-1]
        elif event.key == pygame.K_RETURN:
            ok, msg = self.save_manager.create_save(
                self.create_target_slot, self.typed_profile_name
            )
            self.ui.notify(msg, COLOR_GREEN if ok else COLOR_RED)
            if ok:
                self.state = "MENU"
        else:
            if len(self.typed_profile_name) < 16 and event.unicode.isprintable():
                self.typed_profile_name += event.unicode

    def _handle_shop_events(self, event: pygame.event.Event) -> None:
        if not self.save_manager.has_active_save():
            self.state = "MENU"
            return

        save_id = int(self.save_manager.active_profile["id"])
        items = self.shop_manager.get_store_items_for_save(save_id)

        if event.key == pygame.K_UP:
            self.shop_cursor_index = (self.shop_cursor_index - 1) % len(items)
        elif event.key == pygame.K_DOWN:
            self.shop_cursor_index = (self.shop_cursor_index + 1) % len(items)
        elif event.key == pygame.K_RETURN:
            chosen = items[self.shop_cursor_index]
            ok, msg = self.shop_manager.buy_upgrade(save_id, chosen["key"])
            self.save_manager.refresh_active_profile()
            if ok:
                self.sfx.play_powerup()
                self.ui.notify(msg, COLOR_GREEN)
            else:
                self.ui.notify(msg, COLOR_RED)
        elif event.key in (pygame.K_ESCAPE, pygame.K_m):
            self.state = "MENU"

    def _handle_active_gameplay_events(self, event: pygame.event.Event) -> None:
        if event.key in (pygame.K_ESCAPE, pygame.K_p):
            self.state_before_pause = self.state
            self.state = "PAUSED"
        elif event.key == pygame.K_SPACE and self.state != "BOSS_INTRO":
            projectiles = self.player.try_shoot()
            if projectiles:
                for p in projectiles:
                    self.projectiles_group.add(p)
                self.sfx.play_laser()
        elif event.key == pygame.K_q and self.state in ("PLAYING", "BOSS_FIGHT"):
            self._try_trigger_sonic_power()

    def _handle_paused_events(self, event: pygame.event.Event) -> None:
        if event.key in (pygame.K_ESCAPE, pygame.K_p):
            self.state = self.state_before_pause
        elif event.key == pygame.K_r:
            self._commit_partial_session_coins()
            self.start_new_game()
        elif event.key == pygame.K_m:
            self._commit_partial_session_coins()
            self.state = "MENU"

    def _handle_game_over_events(self, event: pygame.event.Event) -> None:
        if event.key in (pygame.K_RETURN, pygame.K_r):
            self.start_new_game()
        elif event.key == pygame.K_l:
            self.save_manager.refresh_active_profile()
            self.state = "SHOP"
        elif event.key == pygame.K_h:
            self._refresh_ranking_cache()
            self.state = "HIGH_SCORES"
        elif event.key == pygame.K_m:
            self.state = "MENU"
        elif event.key == pygame.K_ESCAPE:
            self.quit_game()

    def _handle_high_scores_events(self, event: pygame.event.Event) -> None:
        if event.key == pygame.K_TAB:
            self.ranking_only_active_save = not self.ranking_only_active_save
            self._refresh_ranking_cache()
        elif event.key in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_m):
            self.state = "MENU"

    # =========================================================================
    # TRANSIÇÕES E SIMULAÇÃO
    # =========================================================================

    def _start_boss_encounter(self) -> None:
        self.boss_encounter_triggered = True
        self.sfx.play_boss_alert()

        self.projectiles_group.empty()
        self.enemy_projectiles_group.empty()
        self.boss_debris_group.empty()
        for ufo in list(self.ufos_group):
            self._spawn_explosion(ufo.pos, 10, [COLOR_PURPLE, COLOR_CYAN])
            ufo.kill()

        self.boss = AsteroidBoss()
        self.boss_intro.start(self.asteroids_group, self.boss)
        self.state = "BOSS_INTRO"

    def _handle_boss_defeat_transition(self) -> None:
        if self.boss is None:
            return

        self.boss_debris_group.empty()
        self.enemy_projectiles_group.empty()

        if not self.boss_reward_claimed:
            self.boss_reward_claimed = True
            self.scoring.register_boss_victory(self.current_run_id)

            save_id = (
                int(self.save_manager.active_profile["id"])
                if self.save_manager.has_active_save()
                else None
            )
            self.db.claim_boss_reward_idempotent(
                save_id=save_id,
                run_id=self.current_run_id,
                coin_amount=BOSS_REWARD_COINS
            )
            self.save_manager.refresh_active_profile()

        self.sfx.play_explosion()
        self._spawn_explosion(
            self.boss.pos, 48, [COLOR_RED, COLOR_ORANGE, COLOR_YELLOW, COLOR_WHITE], 340.0
        )
        self.victory_seq.start(self.boss.pos)
        self.state = "VICTORY"

    def update_simulation(self, dt: float) -> None:
        self.particles = [p for p in self.particles if p.update(dt)]
        self.ui.update_notifications(dt)

        if self.state not in self.ACTIVE_SIMULATION_STATES:
            return

        keys = pygame.key.get_pressed()

        if self.state == "BOSS_INTRO":
            if self.player.alive_status:
                self.player.handle_Update(dt, keys)
            self.asteroids_group.update(dt)
            self.coins_group.update(dt)
            self.powerups_group.update(dt)

            if self.boss is not None and self.boss_intro.update(dt, self.asteroids_group, self.boss):
                self.ui.notify("ASTEROID BOSS ENTROU EM COMBATE!", COLOR_RED, 3.0)
                self.state = "BOSS_FIGHT"
            return

        if keys[pygame.K_SPACE] and self.player.alive_status:
            projectiles = self.player.try_shoot()
            if projectiles:
                for p in projectiles:
                    self.projectiles_group.add(p)
                self.sfx.play_laser()

        if self.player.alive_status:
            pixels_moved = self.player.handle_Update(dt, keys)
            if self.state in ("PLAYING", "VICTORY"):
                prev_dist_coins = self.scoring.coin_tracker.distance_coins
                self.scoring.update_from_movement(pixels_moved, dt)
                new_dist_coins = self.scoring.coin_tracker.distance_coins
                if new_dist_coins > prev_dist_coins:
                    diff = new_dist_coins - prev_dist_coins
                    self.ui.notify(f"MARCO DE DISTÂNCIA: +{diff} MOEDAS!", COLOR_GOLD, 2.2)

        self.projectiles_group.update(dt)
        self.powerups_group.update(dt)
        self.coins_group.update(dt)

        new_powerup = self.powerup_spawner.try_spawn(
            dt, self.player.pos, len(self.powerups_group)
        )
        if new_powerup:
            self.powerups_group.add(new_powerup)

        new_coin = self.coin_spawner.try_spawn(
            dt, self.player.pos, len(self.coins_group)
        )
        if new_coin:
            self.coins_group.add(new_coin)

        if self.state == "PLAYING":
            self.asteroids_group.update(dt)
            for ufo in list(self.ufos_group):
                shot = ufo.update(dt, self.player.pos, self.enemy_projectiles_group)
                if shot is not None:
                    self.sfx.play_ufo_laser()
            self.enemy_projectiles_group.update(dt)

            if (
                not self.boss_encounter_triggered
                and self.scoring.distance_meters >= BOSS_TRIGGER_DISTANCE
            ):
                self._start_boss_encounter()
                return

            self.spawn_timer += dt
            dynamic_interval = max(
                MIN_SPAWN_INTERVAL,
                INITIAL_SPAWN_INTERVAL - (self.scoring.distance_meters / 350.0)
            )
            if (
                self.spawn_timer >= dynamic_interval
                and len(self.asteroids_group) < MAX_ACTIVE_ASTEROIDS
            ):
                self.spawn_timer = 0.0
                self.asteroids_group.add(
                    spawn_edge_asteroid(self.player.pos, self.scoring.distance_meters)
                )

            new_ufo = self.ufo_spawner.try_spawn(
                dt,
                self.player.pos,
                self.scoring.distance_meters,
                len(self.ufos_group)
            )
            if new_ufo:
                self.ufos_group.add(new_ufo)

            self._check_collisions()

        elif self.state == "BOSS_FIGHT":
            if self.boss is not None:
                prev_phase = self.boss.phase
                self.boss.update(dt, self.player.pos, self.boss_debris_group)
                if self.boss.phase == 2 and prev_phase == 1:
                    self.ui.notify(
                        "ALERTA: ASTEROID BOSS ENTROU NA FASE 2!", COLOR_RED, 3.0
                    )
            self.boss_debris_group.update(dt)
            self._check_collisions()

            if self.boss is not None and self.boss.defeated:
                self.state = "BOSS_DEFEATED"
                self._handle_boss_defeat_transition()

        elif self.state == "VICTORY":
            if self.victory_seq.should_emit_explosion_burst():
                offset = pygame.Vector2(
                    random.uniform(-65, 65), random.uniform(-55, 55)
                )
                self._spawn_explosion(
                    self.victory_seq.boss_last_pos + offset,
                    20,
                    [COLOR_GOLD, COLOR_ORANGE, COLOR_RED, COLOR_WHITE],
                    280.0
                )
                self.sfx.play_explosion()

            self._check_collectibles_only()

            if self.victory_seq.update(dt):
                self.boss = None
                self.state = "PLAYING"
                self.ui.notify("Setor limpo! Retomando navegação espacial!", COLOR_CYAN, 2.5)

    def _check_collectibles_only(self) -> None:
        """
        Verifica a colisão da nave com moedas e power-ups coletáveis no espaço.
        Garante remoção imediata e execução única por item coletado.
        """
        if not self.player.alive_status:
            return

        for coin_item in list(self.coins_group):
            if (
                not coin_item.collected
                and self.player.pos.distance_to(coin_item.pos) <= self.player.radius + coin_item.radius
            ):
                coin_item.collected = True
                coin_item.kill()
                added = self.scoring.register_coin_pickup(coin_item.value)
                if added > 0:
                    self.sfx.play_coin()
                    self._spawn_explosion(
                        coin_item.pos, 12, [COLOR_GOLD, COLOR_YELLOW, COLOR_WHITE], 150.0
                    )
                    self.ui.notify(f"+{added} moeda", COLOR_GOLD, 1.8)

        for p_item in list(self.powerups_group):
            if getattr(p_item, "collected", False):
                continue
            if self.player.pos.distance_to(p_item.pos) <= self.player.radius + p_item.radius:
                p_item.kill()
                self._apply_collected_powerup(p_item)
                break

    def _apply_collected_powerup(self, item: PowerUp) -> bool:
        """
        Identifica o tipo do power-up coletado e aplica seu efeito no sistema
        correspondente (Escudo ou Armamento) exatamente uma única vez.
        """
        if item is None or getattr(item, "collected", False):
            return False

        item.collected = True
        item.kill()

        self.sfx.play_powerup()
        item_color = item.info.get("color", COLOR_CYAN) if hasattr(item, "info") else COLOR_CYAN
        self._spawn_explosion(item.pos, 18, [item_color, COLOR_WHITE], 160.0)

        p_type = getattr(item, "powerup_type", "")

        if p_type == "shield_upgrade":
            if self.player.shield.apply_upgrade():
                msg = f"RECARGA DO ESCUDO REDUZIDA PARA {self.player.shield.total_cooldown:0.1f}s!"
                self.ui.notify(msg, COLOR_CYAN)
            else:
                self.ui.notify("RECARGA DO ESCUDO JÁ ESTÁ NO MÍNIMO (4.0s)!", COLOR_WHITE)
            return True

        if p_type == "double_shot":
            if self.player.weapon.upgrade_to(WeaponSystem.LEVEL_DOUBLE):
                self.player._render_ship()
                self.ui.notify("DISPARO DUPLO EQUIPADO!", COLOR_YELLOW)
            else:
                self.ui.notify("ARMA JÁ ESTÁ EM NÍVEL IGUAL OU SUPERIOR!", COLOR_WHITE)
            return True

        if p_type == "triple_shot":
            if self.player.weapon.upgrade_to(WeaponSystem.LEVEL_TRIPLE):
                self.player._render_ship()
                self.ui.notify("DISPARO TRIPLO EQUIPADO!", COLOR_PURPLE)
            else:
                self.ui.notify("DISPARO TRIPLO MANTIDO!", COLOR_WHITE)
            return True

        return False

    def _handle_hostile_hit_on_player(self, reason_label: str) -> None:
        """Processa a ordem de proteção contra dano (Invulnerabilidade > Escudo > Vida Extra)."""
        if self.player.extra_life.is_invulnerable:
            return

        if self.player.shield.absorb_impact():
            self.sfx.play_shield_hit()
            self._spawn_explosion(
                self.player.pos, 22, [COLOR_CYAN, COLOR_WHITE, COLOR_YELLOW], 320.0
            )
            rem = self.player.shield.charges
            self.ui.notify(
                f"ESCUDO ABSORVEU {reason_label}! (Cargas restantes: {rem})",
                COLOR_YELLOW,
                2.5
            )
            return

        save_id = (
            int(self.save_manager.active_profile["id"])
            if self.save_manager.has_active_save()
            else None
        )
        if self.player.extra_life.try_consume_on_fatal_hit(db=self.db, save_id=save_id):
            if save_id is not None:
                self.save_manager.refresh_active_profile()
            self.sfx.play_extra_life()
            self._spawn_explosion(
                self.player.pos, 32, [COLOR_GREEN, COLOR_YELLOW, COLOR_WHITE], 340.0
            )
            self.ui.notify("VIDA EXTRA UTILIZADA! (2s Invulnerável)", COLOR_GREEN, 3.0)
            return

        self._trigger_game_over()

    def _check_collisions(self) -> None:
        # 1. Projéteis do Jogador vs Asteroides Comuns (Com CCD)
        for proj in list(self.projectiles_group):
            if proj.has_hit:
                continue
            for ast in list(self.asteroids_group):
                if getattr(ast, "is_destroyed", False) or getattr(ast, "dissolving", False):
                    continue

                col_radius = proj.radius + ast.radius
                hit = _check_segment_circle_collision(
                    proj.prev_pos, proj.pos, ast.pos, col_radius
                )

                if not hit:
                    dist_sq = _toroidal_distance_sq(proj.pos, ast.pos)
                    hit = dist_sq <= (col_radius * col_radius)

                if hit:
                    proj.has_hit = True
                    proj.kill()
                    if DEBUG_COLLISIONS:
                        print(f"[CCD] Projétil atingiu asteroide {ast.category}!")
                    if self._destroy_asteroid_entity(ast):
                        self.sfx.play_explosion()
                    break

        # 2. Projéteis do Jogador vs OVNIs
        for proj in list(self.projectiles_group):
            if proj.has_hit:
                continue
            for ufo in list(self.ufos_group):
                if proj.pos.distance_to(ufo.pos) <= proj.radius + ufo.radius:
                    proj.has_hit = True
                    proj.kill()
                    ufo.kill()
                    pts = self.scoring.register_ufo_destruction()
                    self.sfx.play_explosion()
                    self._spawn_explosion(
                        ufo.pos, 20, [COLOR_PURPLE, COLOR_CYAN, COLOR_WHITE], 260.0
                    )
                    self.ui.notify(f"OVNI DESTRUÍDO! +{pts} pts | +5 moedas", COLOR_PURPLE, 2.0)
                    break

        # 3. Projéteis do Jogador vs Asteroid Boss
        if self.state == "BOSS_FIGHT" and self.boss is not None and not self.boss.defeated:
            for proj in list(self.projectiles_group):
                if proj.has_hit:
                    continue
                if proj.pos.distance_to(self.boss.pos) <= proj.radius + self.boss.radius:
                    proj.has_hit = True
                    proj.kill()
                    if self.boss.take_projectile_damage(proj):
                        self._spawn_explosion(
                            proj.pos, 8, [COLOR_ORANGE, COLOR_YELLOW, COLOR_WHITE], 170.0
                        )

        if not self.player.alive_status:
            return

        # 4. Coleta de Moedas e Power-ups
        self._check_collectibles_only()

        # 5. Projéteis Hostis (OVNIs) vs Nave
        for e_proj in list(self.enemy_projectiles_group):
            if e_proj.has_hit:
                continue
            if self.player.pos.distance_to(e_proj.pos) <= self.player.radius + e_proj.radius:
                e_proj.has_hit = True
                e_proj.kill()
                self._handle_hostile_hit_on_player("TIRO DE OVNI")
                if not self.player.alive_status:
                    return
                break

        # 6. Detritos do Asteroid Boss vs Nave
        for debris in list(self.boss_debris_group):
            if debris.has_hit:
                continue
            if self.player.pos.distance_to(debris.pos) <= self.player.radius + debris.radius:
                debris.has_hit = True
                debris.kill()
                self._handle_hostile_hit_on_player("DETRITO DO BOSS")
                if not self.player.alive_status:
                    return
                break

        # 7. Asteroides Comuns vs Nave
        for ast in list(self.asteroids_group):
            if getattr(ast, "is_destroyed", False) or getattr(ast, "dissolving", False):
                continue
            collision_dist = (self.player.radius + ast.radius) * 0.85
            if self.player.pos.distance_to(ast.pos) <= collision_dist:
                ast.kill()
                for frag in ast.split():
                    self.asteroids_group.add(frag)
                self._handle_hostile_hit_on_player("IMPACTO DE ASTEROIDE")
                if not self.player.alive_status:
                    return
                break

        # 8. OVNIs vs Nave
        for ufo in list(self.ufos_group):
            if self.player.pos.distance_to(ufo.pos) <= (self.player.radius + ufo.radius) * 0.85:
                ufo.kill()
                self._handle_hostile_hit_on_player("COLISÃO COM OVNI")
                if not self.player.alive_status:
                    return
                break

        # 9. Asteroid Boss vs Nave
        if self.state == "BOSS_FIGHT" and self.boss is not None and not self.boss.defeated:
            if self.player.pos.distance_to(self.boss.pos) <= (self.player.radius + self.boss.radius) * 0.88:
                push_dir = self.player.pos - self.boss.pos
                if push_dir.length_squared() == 0:
                    push_dir = pygame.Vector2(0, 1)
                self.player.pos = self.boss.pos + push_dir.normalize() * (
                    self.player.radius + self.boss.radius + 28
                )
                self._handle_hostile_hit_on_player("COLISÃO COM O BOSS")

    def _trigger_game_over(self) -> None:
        self.player.alive_status = False
        self.sfx.play_explosion()
        self._spawn_explosion(
            self.player.pos, 38, [COLOR_RED, COLOR_ORANGE, COLOR_YELLOW, COLOR_WHITE]
        )

        self.scoring.coin_tracker.apply_match_completion_bonus()
        pending_session_coins = self.scoring.coin_tracker.mark_committed()
        boss_bonus_coins = BOSS_REWARD_COINS if self.boss_reward_claimed else 0
        self.last_committed_session_coins = pending_session_coins + boss_bonus_coins

        final_score = self.scoring.total_score
        self.is_new_record = final_score > self.high_score

        profile = self.save_manager.active_profile
        save_id = int(profile["id"]) if profile else None
        player_name = profile["player_name"] if profile else "Piloto"

        self.db.record_match_result(
            save_id=save_id,
            player_name=player_name,
            score=final_score,
            distance=self.scoring.distance_meters,
            asteroids_destroyed=self.scoring.asteroids_destroyed,
            coins_earned=pending_session_coins,
            ufos_destroyed=self.scoring.ufos_destroyed,
            bosses_defeated=self.scoring.bosses_defeated,
            run_id=self.current_run_id,
            total_match_coins_recorded=self.last_committed_session_coins
        )

        self.save_manager.refresh_active_profile()
        if self.is_new_record:
            self.high_score = final_score

        self.state = "GAME_OVER"

    def render(self) -> None:
        scene_surface = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
        self.ui.draw_background(scene_surface)

        if self.state == "MENU":
            self.ui.draw_main_menu(
                scene_surface,
                self.save_manager.active_profile,
                self.menu_index,
                self.MENU_OPTIONS
            )

        elif self.state == "SAVE_SLOTS":
            self.ui.draw_save_slots_screen(
                scene_surface,
                self.save_manager.get_all_slots(),
                self.slot_cursor_index,
                self.save_manager.active_slot_number,
                self.confirm_delete_slot
            )

        elif self.state == "CREATE_SAVE":
            self.ui.draw_create_save_screen(
                scene_surface,
                self.create_target_slot,
                self.typed_profile_name
            )

        elif self.state == "SHOP":
            profile = self.save_manager.active_profile
            if profile:
                items = self.shop_manager.get_store_items_for_save(int(profile["id"]))
                self.ui.draw_shop_screen(
                    scene_surface, profile, items, self.shop_cursor_index
                )

        elif self.state in (*self.ACTIVE_SIMULATION_STATES, "PAUSED", "GAME_OVER"):
            self.asteroids_group.draw(scene_surface)
            self.coins_group.draw(scene_surface)
            self.powerups_group.draw(scene_surface)
            self.ufos_group.draw(scene_surface)
            self.enemy_projectiles_group.draw(scene_surface)

            for debris in self.boss_debris_group:
                for t_pos in debris.trail:
                    pygame.draw.circle(
                        scene_surface, COLOR_ORANGE, (round(t_pos.x), round(t_pos.y)), 2
                    )
            self.boss_debris_group.draw(scene_surface)

            if self.boss is not None and not self.boss.defeated:
                scene_surface.blit(self.boss.image, self.boss.rect)

            self.projectiles_group.draw(scene_surface)

            if self.player.alive_status:
                scene_surface.blit(self.player.image, self.player.rect)
                self.player.draw_shield(scene_surface)

            for p in self.particles:
                p.draw(scene_surface)

            active_boss_for_hud = (
                self.boss
                if (
                    self.boss is not None
                    and not self.boss.defeated
                    and (
                        self.state == "BOSS_FIGHT"
                        or (self.state == "BOSS_INTRO" and self.boss_intro.phase == 4)
                        or (self.state == "PAUSED" and self.state_before_pause == "BOSS_FIGHT")
                    )
                )
                else None
            )

            profile = self.save_manager.active_profile
            persistent_coins = int(profile["coins"]) if profile else 0
            p_name = profile["player_name"] if profile else "Piloto"

            self.ui.draw_hud(
                scene_surface,
                score=self.scoring.total_score,
                distance=self.scoring.distance_meters,
                profile_high_score=self.high_score,
                player_name=p_name,
                persistent_coins=persistent_coins,
                session_coins=self.scoring.session_coins,
                shield=self.player.shield,
                weapon=self.player.weapon,
                extra_life=self.player.extra_life,
                sonic_power=self.player.sonic_power,
                boss=active_boss_for_hud
            )

            if self.state == "BOSS_INTRO" or (
                self.state == "PAUSED" and self.state_before_pause == "BOSS_INTRO"
            ):
                self.ui.draw_boss_intro_overlay(
                    scene_surface, self.boss_intro.phase, self.boss_intro.elapsed
                )

            if self.state == "VICTORY" or (
                self.state == "PAUSED" and self.state_before_pause == "VICTORY"
            ):
                self.ui.draw_victory_banner(
                    scene_surface, BOSS_REWARD_POINTS, BOSS_REWARD_COINS
                )

            if self.state == "PAUSED":
                self.ui.draw_pause_overlay(scene_surface)
            elif self.state == "GAME_OVER":
                self.ui.draw_game_over(
                    scene_surface,
                    score=self.scoring.total_score,
                    distance=self.scoring.distance_meters,
                    asteroids_destroyed=self.scoring.asteroids_destroyed,
                    ufos_destroyed=self.scoring.ufos_destroyed,
                    bosses_defeated=self.scoring.bosses_defeated,
                    session_coins=self.last_committed_session_coins,
                    total_coins=persistent_coins,
                    high_score=self.high_score,
                    is_new_record=self.is_new_record
                )

        elif self.state == "HIGH_SCORES":
            if self.ranking_only_active_save and self.save_manager.has_active_save():
                p = self.save_manager.active_profile
                label = f"Apenas Save {p['slot_number']} ({p['player_name']})"
            else:
                label = "Ranking Geral (Todos os Perfis)"
            self.ui.draw_high_scores(scene_surface, self.top_scores_cache, label)

        shake_offset = (
            self.boss_intro.screen_shake_offset if self.state == "BOSS_INTRO" else (0, 0)
        )
        self.screen.fill((0, 0, 0))
        self.screen.blit(scene_surface, shake_offset)
        pygame.display.flip()

    def run(self) -> None:
        while True:
            dt = self.clock.tick(FPS) / 1000.0
            dt = min(dt, 0.05)
            self.handle_events()
            self.update_simulation(dt)
            self.render()

    def quit_game(self) -> None:
        if self.state in (*self.ACTIVE_SIMULATION_STATES, "PAUSED"):
            self._commit_partial_session_coins()
        pygame.quit()
        sys.exit(0)


if __name__ == "__main__":
    game = AsteroidsGame()
    game.run()