"""
Módulo principal de execução do jogo Asteroids 2D.
Integra Gerenciamento de 3 Saves, Sistema de Moedas, Loja de Melhorias,
Escudo Recarregável, Armamentos e Persistência SQLite.
"""

import array
import math
import random
import sys
from typing import List, Optional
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
from ui import UIManager


class Particle:
    """Partícula visual para explosões, coleta de moedas e impactos no escudo."""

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
        pygame.draw.circle(
            surface, self.color, (round(self.pos.x), round(self.pos.y)), self.radius
        )


class SoundEffects:
    """Sintetiza efeitos sonoros procedurais em memória."""

    def __init__(self) -> None:
        self.enabled = False
        try:
            pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
            self.laser = self._tone(780, 180, 0.08)
            self.explosion = self._noise(0.22)
            self.powerup = self._tone(350, 880, 0.16)
            self.coin = self._tone(580, 1180, 0.10)
            self.shield_hit = self._tone(160, 60, 0.28)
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

    def __init__(self) -> None:
        pygame.init()
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        pygame.display.set_caption(TITLE)
        self.clock = pygame.time.Clock()

        self.db = DatabaseManager()
        self.save_manager = SaveManager(self.db)
        self.shop_manager = ShopManager(self.db)
        self.scoring = ScoreManager()
        self.ui = UIManager()
        self.sfx = SoundEffects()

        # Estados: MENU, SAVE_SLOTS, CREATE_SAVE, SHOP, PLAYING, PAUSED, GAME_OVER, HIGH_SCORES
        self.state = "MENU"
        self.menu_index = 0
        self.slot_cursor_index = 0
        self.confirm_delete_slot: Optional[int] = None
        self.create_target_slot: int = 1
        self.typed_profile_name: str = "Piloto"
        self.shop_cursor_index: int = 0
        self.ranking_only_active_save: bool = False

        self.high_score = 0
        self.last_committed_session_coins = 0
        self.top_scores_cache = []
        self.is_new_record = False

        self.player = Player()
        self.asteroids_group = pygame.sprite.Group()
        self.projectiles_group = pygame.sprite.Group()
        self.powerups_group = pygame.sprite.Group()
        self.coins_group = pygame.sprite.Group()

        self.powerup_spawner = PowerUpSpawner(POWERUP_SPAWN_INTERVAL, POWERUP_SPAWN_CHANCE)
        self.coin_spawner = CoinSpawner(COIN_SPAWN_INTERVAL, COIN_SPAWN_CHANCE)
        self.particles: List[Particle] = []
        self.spawn_timer = 0.0

        # Se não existir nenhum save cadastrado no banco, direciona para criação do 1º perfil
        if not self.save_manager.has_any_save():
            self._open_create_save_screen(1)

    def _open_create_save_screen(self, slot_number: int) -> None:
        self.create_target_slot = slot_number
        self.typed_profile_name = f"Piloto {slot_number}"
        self.state = "CREATE_SAVE"

    def start_new_game(self) -> None:
        """
        Prepara e inicia uma nova partida aplicando todas as melhorias permanentes
        do perfil ativo.
        """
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

        self.scoring.reset()
        self.player.reset(unlocked_upgrades=unlocked)
        self.asteroids_group.empty()
        self.projectiles_group.empty()
        self.powerups_group.empty()
        self.coins_group.empty()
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

    def _commit_partial_session_coins(self) -> None:
        """
        Persiste com segurança as moedas já conquistadas caso o jogador saia,
        reinicie ou encerre o jogo durante uma partida em andamento.
        """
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

    # =========================================================================
    # PROCESSAMENTO DE EVENTOS E NAVEGAÇÃO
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
            elif self.state == "PLAYING":
                self._handle_playing_events(event)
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
            if self.menu_index in (0, 1):  # Jogar / Continuar Progresso
                self.start_new_game()
            elif self.menu_index == 2:  # Selecionar Save
                self.confirm_delete_slot = None
                self.state = "SAVE_SLOTS"
            elif self.menu_index == 3:  # Criar Save
                empty_slot = self.save_manager.get_first_empty_slot_number()
                if empty_slot is not None:
                    self._open_create_save_screen(empty_slot)
                else:
                    self.ui.notify(
                        "Todos os 3 slots estão ocupados! Exclua um save primeiro.",
                        COLOR_RED
                    )
                    self.state = "SAVE_SLOTS"
            elif self.menu_index == 4:  # Loja de Melhorias
                if self.save_manager.has_active_save():
                    self.save_manager.refresh_active_profile()
                    self.state = "SHOP"
                else:
                    self.ui.notify("Selecione ou crie um save para acessar a loja!", COLOR_YELLOW)
            elif self.menu_index == 5:  # Ranking
                self._refresh_ranking_cache()
                self.state = "HIGH_SCORES"
            elif self.menu_index == 6:  # Sair
                self.quit_game()

    def _handle_save_slots_events(self, event: pygame.event.Event) -> None:
        # Tratamento do Modal de Confirmação de Exclusão
        if self.confirm_delete_slot is not None:
            if event.key == pygame.K_s:
                ok, msg = self.save_manager.delete_slot(
                    self.confirm_delete_slot, confirmed=True
                )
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
            if self.save_manager.has_any_save():
                self.state = "SAVE_SLOTS"
            else:
                self.state = "MENU"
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

    def _handle_playing_events(self, event: pygame.event.Event) -> None:
        if event.key in (pygame.K_ESCAPE, pygame.K_p):
            self.state = "PAUSED"
        elif event.key == pygame.K_SPACE:
            projectiles = self.player.try_shoot()
            if projectiles:
                for p in projectiles:
                    self.projectiles_group.add(p)
                self.sfx.play_laser()

    def _handle_paused_events(self, event: pygame.event.Event) -> None:
        if event.key in (pygame.K_ESCAPE, pygame.K_p):
            self.state = "PLAYING"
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
    # SIMULAÇÃO E COLISÕES
    # =========================================================================

    def update_simulation(self, dt: float) -> None:
        self.particles = [p for p in self.particles if p.update(dt)]
        self.ui.update_notifications(dt)

        if self.state != "PLAYING":
            return

        keys = pygame.key.get_pressed()
        if keys[pygame.K_SPACE]:
            projectiles = self.player.try_shoot()
            if projectiles:
                for p in projectiles:
                    self.projectiles_group.add(p)
                self.sfx.play_laser()

        if self.player.alive_status:
            pixels_moved = self.player.handle_Update(dt, keys)
            prev_dist_coins = self.scoring.coin_tracker.distance_coins
            self.scoring.update_from_movement(pixels_moved, dt)
            new_dist_coins = self.scoring.coin_tracker.distance_coins
            if new_dist_coins > prev_dist_coins:
                diff = new_dist_coins - prev_dist_coins
                self.ui.notify(f"MARCO DE DISTÂNCIA: +{diff} MOEDAS!", COLOR_GOLD, 2.2)

        self.projectiles_group.update(dt)
        self.asteroids_group.update(dt)
        self.powerups_group.update(dt)
        self.coins_group.update(dt)

        # Spawn de Power-ups
        new_powerup = self.powerup_spawner.try_spawn(
            dt, self.player.pos, len(self.powerups_group)
        )
        if new_powerup:
            self.powerups_group.add(new_powerup)

        # Spawn de Moedas Coletáveis no Mapa
        new_coin = self.coin_spawner.try_spawn(
            dt, self.player.pos, len(self.coins_group)
        )
        if new_coin:
            self.coins_group.add(new_coin)

        # Spawn de Asteroides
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

        self._check_collisions()

    def _check_collisions(self) -> None:
        # 1. Projéteis vs Asteroides
        for proj in list(self.projectiles_group):
            for ast in list(self.asteroids_group):
                if proj.pos.distance_to(ast.pos) <= proj.radius + ast.radius:
                    proj.kill()
                    ast.kill()
                    self.scoring.register_asteroid_destruction(ast.category)
                    self.sfx.play_explosion()
                    self._spawn_explosion(ast.pos, 14, [COLOR_ORANGE, COLOR_YELLOW, COLOR_WHITE])
                    for frag in ast.split():
                        self.asteroids_group.add(frag)
                    break

        if not self.player.alive_status:
            return

        # 2. Nave vs Moedas no Mapa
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
                    self._spawn_explosion(coin_item.pos, 12, [COLOR_GOLD, COLOR_YELLOW, COLOR_WHITE], 150.0)
                    self.ui.notify(f"+{added} moeda", COLOR_GOLD, 1.8)

        # 3. Nave vs Power-ups
        for p_item in list(self.powerups_group):
            if self.player.pos.distance_to(p_item.pos) <= self.player.radius + p_item.radius:
                self._apply_collected_powerup(p_item)
                p_item.kill()
                break

        # 4. Nave vs Asteroides (Avalia Cargas do Escudo)
        for ast in list(self.asteroids_group):
            collision_dist = (self.player.radius + ast.radius) * 0.85
            if self.player.pos.distance_to(ast.pos) <= collision_dist:
                if self.player.shield.absorb_impact():
                    self.sfx.play_shield_hit()
                    self._spawn_explosion(
                        self.player.pos, 22, [COLOR_CYAN, COLOR_WHITE, COLOR_YELLOW], 320.0
                    )
                    rem = self.player.shield.charges
                    self.ui.notify(
                        f"ESCUDO ABSORVEU O IMPACTO! (Cargas restantes: {rem})",
                        COLOR_YELLOW,
                        2.5
                    )
                    ast.kill()
                    for frag in ast.split():
                        self.asteroids_group.add(frag)
                else:
                    self._trigger_game_over()
                break

    def _apply_collected_powerup(self, item: PowerUp) -> None:
        self.sfx.play_powerup()
        self._spawn_explosion(item.pos, 18, [item.info["color"], COLOR_WHITE], 160.0)

        if item.powerup_type == "shield_upgrade":
            if self.player.shield.apply_upgrade():
                msg = f"RECARGA DO ESCUDO REDUZIDA PARA {self.player.shield.total_cooldown:0.1f}s!"
                self.ui.notify(msg, COLOR_CYAN)
            else:
                self.ui.notify("RECARGA DO ESCUDO NO MÍNIMO (4.0s)!", COLOR_WHITE)

        elif item.powerup_type == "double_shot":
            if self.player.weapon.upgrade_to(WeaponSystem.LEVEL_DOUBLE):
                self.ui.notify("DISPARO DUPLO EQUIPADO!", COLOR_YELLOW)
            else:
                self.ui.notify("ARMA JÁ ESTÁ EM NÍVEL IGUAL OU SUPERIOR!", COLOR_WHITE)

        elif item.powerup_type == "triple_shot":
            if self.player.weapon.upgrade_to(WeaponSystem.LEVEL_TRIPLE):
                self.ui.notify("DISPARO TRIPLO EQUIPADO!", COLOR_PURPLE)
            else:
                self.ui.notify("DISPARO TRIPLO MANTIDO!", COLOR_WHITE)

    def _trigger_game_over(self) -> None:
        self.player.alive_status = False
        self.sfx.play_explosion()
        self._spawn_explosion(
            self.player.pos, 38, [COLOR_RED, COLOR_ORANGE, COLOR_YELLOW, COLOR_WHITE]
        )

        self.scoring.coin_tracker.apply_match_completion_bonus()
        earned_coins = self.scoring.coin_tracker.mark_committed()
        self.last_committed_session_coins = earned_coins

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
            coins_earned=earned_coins
        )

        self.save_manager.refresh_active_profile()
        if self.is_new_record:
            self.high_score = final_score

        self.state = "GAME_OVER"

    # =========================================================================
    # RENDERIZAÇÃO
    # =========================================================================

    def render(self) -> None:
        self.ui.draw_background(self.screen)

        if self.state == "MENU":
            self.ui.draw_main_menu(
                self.screen,
                self.save_manager.active_profile,
                self.menu_index,
                self.MENU_OPTIONS
            )

        elif self.state == "SAVE_SLOTS":
            self.ui.draw_save_slots_screen(
                self.screen,
                self.save_manager.get_all_slots(),
                self.slot_cursor_index,
                self.save_manager.active_slot_number,
                self.confirm_delete_slot
            )

        elif self.state == "CREATE_SAVE":
            self.ui.draw_create_save_screen(
                self.screen,
                self.create_target_slot,
                self.typed_profile_name
            )

        elif self.state == "SHOP":
            profile = self.save_manager.active_profile
            if profile:
                items = self.shop_manager.get_store_items_for_save(int(profile["id"]))
                self.ui.draw_shop_screen(
                    self.screen, profile, items, self.shop_cursor_index
                )

        elif self.state in ("PLAYING", "PAUSED", "GAME_OVER"):
            self.asteroids_group.draw(self.screen)
            self.coins_group.draw(self.screen)
            self.powerups_group.draw(self.screen)
            self.projectiles_group.draw(self.screen)

            if self.player.alive_status:
                self.screen.blit(self.player.image, self.player.rect)
                self.player.draw_shield(self.screen)

            for p in self.particles:
                p.draw(self.screen)

            profile = self.save_manager.active_profile
            persistent_coins = int(profile["coins"]) if profile else 0
            p_name = profile["player_name"] if profile else "Piloto"

            self.ui.draw_hud(
                self.screen,
                score=self.scoring.total_score,
                distance=self.scoring.distance_meters,
                profile_high_score=self.high_score,
                player_name=p_name,
                persistent_coins=persistent_coins,
                session_coins=self.scoring.session_coins,
                shield=self.player.shield,
                weapon=self.player.weapon
            )

            if self.state == "PAUSED":
                self.ui.draw_pause_overlay(self.screen)
            elif self.state == "GAME_OVER":
                self.ui.draw_game_over(
                    self.screen,
                    score=self.scoring.total_score,
                    distance=self.scoring.distance_meters,
                    asteroids_destroyed=self.scoring.asteroids_destroyed,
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
            self.ui.draw_high_scores(self.screen, self.top_scores_cache, label)

        pygame.display.flip()

    def run(self) -> None:
        while True:
            dt = self.clock.tick(FPS) / 1000.0
            dt = min(dt, 0.05)
            self.handle_events()
            self.update_simulation(dt)
            self.render()

    def quit_game(self) -> None:
        if self.state in ("PLAYING", "PAUSED"):
            self._commit_partial_session_coins()
        pygame.quit()
        sys.exit(0)


if __name__ == "__main__":
    game = AsteroidsGame()
    game.run()