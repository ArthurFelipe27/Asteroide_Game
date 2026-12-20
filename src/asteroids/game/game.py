"""
Controlador principal de estados, simulação, áudio, conquistas, fragmentos
narrativos, personalização de nave, modal de pausa, modal de fim de jogo,
rankings, controles híbridos Teclado + Mouse e renderização (game.py).
"""

import math
import random
import sys
import uuid
from typing import List, Optional, Set, Tuple, Dict, Any
import pygame

from asteroids.core.settings import (
    SCREEN_WIDTH,
    SCREEN_HEIGHT,
    PLAYFIELD_HEIGHT,
    WINDOW_HEIGHT,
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
    BOSS_PROJECTILE_DAMAGE,
    BOSS_REWARD_POINTS,
    BOSS_REWARD_COINS,
    UFO_COINS_REWARD,
    LOBBY_MUSIC_TITLE,
    LOBBY_MUSIC_AUTHOR,
    SHIP_COLOR_OPTIONS,
    SHIP_COLOR_BY_KEY,
    DEFAULT_SHIP_COLOR_KEY,
    SHOP_HOLD_BUY_DURATION,
    SHIP_JAPAN_UNLOCK_SCORE,
    SHIP_RUSSIA_UNLOCK_DISTANCE,
    COLOR_ORANGE,
    COLOR_YELLOW,
    COLOR_GOLD,
    COLOR_WHITE,
    COLOR_RED,
    COLOR_CYAN,
    COLOR_BLUE,
    COLOR_GREEN,
    COLOR_PURPLE
)
from asteroids.core.asset_manager import AssetManager
from asteroids.core.audio_settings import AudioSettings
from asteroids.core.audio_manager import AudioManager
from asteroids.database.repository import DatabaseManager
from asteroids.systems.save_manager import SaveManager
from asteroids.systems.scoring import ScoreManager
from asteroids.systems.campaign_manager import CampaignManager, CampaignPhase
from asteroids.systems.achievement_manager import (
    AchievementAndLoreSystem,
    AchievementDefinition
)
from asteroids.systems.collision_system import (
    DEBUG_COLLISIONS,
    toroidal_distance_sq,
    check_segment_circle_collision
)
from asteroids.ui.shop import ShopManager
from asteroids.ui.boss_intro import BossIntroSequence
from asteroids.ui.victory import VictorySequence
from asteroids.ui.story_intro import StoryIntroController
from asteroids.ui.music_notification import MusicCreditModal
from asteroids.ui.hud import UIManager
from asteroids.entities.coin import Coin, CoinSpawner
from asteroids.entities.lore_fragment import (
    LoreFragmentDefinition,
    LoreFragmentItem,
    LoreFragmentSpawner
)
from asteroids.entities.player import Player
from asteroids.entities.asteroid import Asteroid, spawn_edge_asteroid
from asteroids.entities.projectile import Projectile
from asteroids.entities.powerup import PowerUp, PowerUpSpawner
from asteroids.entities.weapon import WeaponSystem
from asteroids.entities.ufo import UFO, UFOSpawner
from asteroids.entities.enemy_projectile import EnemyProjectile
from asteroids.entities.boss import AsteroidBoss
from asteroids.entities.boss_debris import BossDebris


class Particle:
    """Partícula visual em bloco de pixel art com encolhimento e decaimento por dt."""

    def __init__(
        self,
        pos: pygame.Vector2,
        color: tuple,
        speed_max: float = 240.0,
        radius_range: Tuple[int, int] = (2, 4),
        lifetime_range: Tuple[float, float] = (0.32, 0.80),
        velocity: Optional[pygame.Vector2] = None,
        drag: float = 0.96
    ) -> None:
        self.pos = pygame.Vector2(pos)
        if velocity is not None:
            self.velocity = pygame.Vector2(velocity)
        else:
            angle = random.uniform(0, 360)
            speed = random.uniform(40.0, speed_max)
            self.velocity = pygame.Vector2(1, 0).rotate(angle) * speed
        self.lifetime = random.uniform(lifetime_range[0], lifetime_range[1])
        self.age = 0.0
        self.color = color
        self.radius = random.randint(radius_range[0], radius_range[1])
        self.drag = drag

    def update(self, dt: float) -> bool:
        self.age += dt
        self.pos += self.velocity * dt
        self.velocity *= math.pow(self.drag, dt * 60.0)
        return self.age < self.lifetime

    def draw(self, surface: pygame.Surface) -> None:
        life_left = max(0.0, 1.0 - (self.age / max(0.001, self.lifetime)))
        curr_r = max(1, int(round(self.radius * (0.35 + 0.65 * life_left))))
        shade = 0.45 + 0.55 * life_left
        col = (
            max(0, min(255, int(self.color[0] * shade))),
            max(0, min(255, int(self.color[1] * shade))),
            max(0, min(255, int(self.color[2] * shade)))
        )
        size = curr_r * 2
        pygame.draw.rect(
            surface,
            col,
            (round(self.pos.x) - curr_r, round(self.pos.y) - curr_r, size, size)
        )


class ShockwaveRing:
    """Anel expansivo leve em estilo pixel art para impactos, explosões e coletas."""

    def __init__(
        self,
        pos: pygame.Vector2,
        max_radius: float,
        color: tuple,
        duration: float = 0.32,
        width: int = 2
    ) -> None:
        self.pos = pygame.Vector2(pos)
        self.max_radius = float(max_radius)
        self.color = color
        self.duration = max(0.08, float(duration))
        self.width = max(1, int(width))
        self.age = 0.0

    def update(self, dt: float) -> bool:
        self.age += dt
        return self.age < self.duration

    def draw(self, surface: pygame.Surface) -> None:
        progress = min(1.0, self.age / self.duration)
        # Curva ease-out para expansão rápida inicial e desaceleração suave
        eased = 1.0 - (1.0 - progress) * (1.0 - progress)
        radius = max(3, int(self.max_radius * eased))
        fade = max(0.0, 1.0 - progress)
        col = (
            int(self.color[0] * fade),
            int(self.color[1] * fade),
            int(self.color[2] * fade)
        )
        pygame.draw.circle(
            surface,
            col,
            (round(self.pos.x), round(self.pos.y)),
            radius,
            self.width
        )


class FloatingText:
    """Texto retrô flutuante curto (+pontos, +moedas, status) pré-renderizado uma única vez."""

    def __init__(
        self,
        pos: pygame.Vector2,
        text: str,
        color: tuple,
        font: pygame.font.Font,
        duration: float = 0.85
    ) -> None:
        self.pos = pygame.Vector2(pos)
        self.duration = max(0.2, float(duration))
        self.age = 0.0
        self.surf = font.render(text, True, color)
        self.shadow_surf = font.render(text, True, (8, 10, 18))

    def update(self, dt: float) -> bool:
        self.age += dt
        self.pos.y -= 36.0 * dt
        return self.age < self.duration

    def draw(self, surface: pygame.Surface) -> None:
        alpha = max(0, min(255, int(255 * (1.0 - (self.age / self.duration) ** 1.5))))
        self.surf.set_alpha(alpha)
        self.shadow_surf.set_alpha(alpha)
        rect = self.surf.get_rect(center=(round(self.pos.x), round(self.pos.y)))
        surface.blit(self.shadow_surf, rect.move(1, 1))
        surface.blit(self.surf, rect)


SoundEffects = AudioManager


class AsteroidsGame:
    """Controlador principal do jogo Asteroids 2D."""

    MAX_PARTICLES = 180

    ACTIVE_SIMULATION_STATES = (
        "PLAYING",
        "BOSS_INTRO",
        "BOSS_FIGHT",
        "BOSS_DEFEATED",
        "VICTORY"
    )

    LOBBY_GROUP_STATES = (
        "MENU",
        "PLAY_MENU",
        "SETTINGS_MENU",
        "AUDIO_SETTINGS",
        "CONTROLS",
        "SAVE_SLOTS",
        "CREATE_SAVE",
        "SHOP",
        "SHIP_CUSTOMIZATION",
        "HIGH_SCORES",
        "PHASE_SELECT",
        "COLLECTION",
        "CREDITS"
    )

    def __init__(self) -> None:
        pygame.init()
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, WINDOW_HEIGHT))
        pygame.display.set_caption(TITLE)
        self.clock = pygame.time.Clock()
        self._scene_surface = pygame.Surface((SCREEN_WIDTH, WINDOW_HEIGHT))

        AssetManager.get_instance().preload_all()

        self.db = DatabaseManager()
        self.save_manager = SaveManager(self.db)
        self.shop_manager = ShopManager(self.db)
        self.campaign_manager = CampaignManager()
        self.achievement_system = AchievementAndLoreSystem(self.db)
        self.story_intro = StoryIntroController()
        self.scoring = ScoreManager()
        self.ui = UIManager()

        self.audio_settings = AudioSettings()
        self.audio_manager = AudioManager(self.audio_settings)
        self.sfx = self.audio_manager
        self.music_modal = MusicCreditModal()

        self.state = "MENU"
        self.state_before_pause = "PLAYING"
        self.previous_menu_state = "MENU"
        self.menu_index = 0
        self.menu_pressed_index: Optional[int] = None
        self.play_menu_index: int = 0
        self.play_menu_pressed_index: Optional[int] = None
        self.settings_menu_index: int = 0
        self.settings_menu_pressed_index: Optional[int] = None
        self.story_intro_button_index: int = 1
        self.phase_select_button_index = 0
        self.pause_cursor_index = 0
        self.game_over_cursor_index = 0
        self.ship_color_cursor_index = 0
        self.audio_cursor_index = 0
        self.audio_dragging_row: Optional[int] = None
        self.slot_cursor_index = 0
        self.confirm_delete_slot: Optional[int] = None
        self.create_target_slot: int = 1
        self.typed_profile_name: str = "Piloto"
        self.shop_cursor_index: int = 0
        self.shop_confirm_item: Optional[Dict[str, Any]] = None
        self.shop_hold_progress: float = 0.0
        self.shop_hold_duration: float = SHOP_HOLD_BUY_DURATION
        self.shop_hold_mouse_active: bool = False
        self.shop_hold_key_active: bool = False
        self.shop_confirm_button_index: int = 1
        self.shop_purchase_in_flight: bool = False
        self._session_japan_checked: bool = False
        self._session_russia_checked: bool = False
        self.ranking_only_active_save: bool = False
        self.high_scores_origin_state: str = "MENU"
        self.high_scores_back_hovered: bool = True
        self.controls_origin_state: str = "MENU"
        self.phase_select_origin_state: str = "MENU"
        self.save_slots_origin_state: str = "MENU"
        self.collection_origin_state: str = "MENU"
        self.ship_customization_origin_state: str = "MENU"

        # Controle híbrido de voo pelo Mouse durante a partida
        self.mouse_flight_active: bool = False
        self.mouse_target_pos: Tuple[float, float] = (SCREEN_WIDTH / 2.0, SCREEN_HEIGHT / 2.0)

        # Estados da seção "Fragmentos & Conquistas"
        self.collection_tab: int = 0
        self.collection_cursor_index: int = 0
        self.reading_fragment: Optional[Dict[str, Any]] = None
        self.fragment_scroll_y: int = 0
        self.fragment_scrollbar_dragging: bool = False
        self._fragment_drag_start_y: int = 0
        self._fragment_drag_start_scroll: int = 0

        # Controle de sessão de campanha vs retorno da loja
        self.in_campaign_session: bool = False
        self.shop_opened_from_session: bool = False

        self.current_phase_id: str = "phase_1"
        self.current_run_id: str = ""
        self.boss_encounter_triggered: bool = False
        self.boss_reward_claimed: bool = False
        self.boss_fight_hull_damaged: bool = False
        self.boss: Optional[AsteroidBoss] = None
        self.boss_intro = BossIntroSequence()
        self.victory_seq = VictorySequence()

        self.high_score = 0
        self.last_committed_session_coins = 0
        self.top_scores_cache = []
        self.is_new_record = False

        # Caches de consultas SQLite para telas de UI (evita I/O a 60 FPS no render())
        self._slots_cache: Optional[List[Optional[Dict[str, Any]]]] = None
        self._shop_items_cache: Optional[List[Dict[str, Any]]] = None
        self._shop_cache_save_id: Optional[int] = None
        self._collection_ach_cache: Optional[List[Dict[str, Any]]] = None
        self._collection_frag_cache: Optional[List[Dict[str, Any]]] = None
        self._collection_cache_save_id: Optional[int] = None

        initial_color = self._get_active_ship_color()
        self.player = Player(ship_color=initial_color)
        self.asteroids_group = pygame.sprite.Group()
        self.projectiles_group = pygame.sprite.Group()
        self.ufos_group = pygame.sprite.Group()
        self.enemy_projectiles_group = pygame.sprite.Group()
        self.boss_debris_group = pygame.sprite.Group()
        self.powerups_group = pygame.sprite.Group()
        self.coins_group = pygame.sprite.Group()
        self.fragments_group = pygame.sprite.Group()

        self.ufo_spawner = UFOSpawner()
        self.powerup_spawner = PowerUpSpawner(POWERUP_SPAWN_INTERVAL, POWERUP_SPAWN_CHANCE)
        self.coin_spawner = CoinSpawner(COIN_SPAWN_INTERVAL, COIN_SPAWN_CHANCE)
        self.fragment_spawner = LoreFragmentSpawner(interval=18.0, chance=0.75)
        self.particles: List[Particle] = []
        self.shockwaves: List[ShockwaveRing] = []
        self.floating_texts: List[FloatingText] = []
        self._shake_timer: float = 0.0
        self._shake_duration: float = 0.0
        self._shake_intensity: float = 0.0
        self._thruster_emit_timer: float = 0.0
        self._transition_alpha: float = 0.0
        self._last_rendered_state: str = self.state
        self._fade_surface = pygame.Surface((SCREEN_WIDTH, WINDOW_HEIGHT))
        self._fade_surface.fill((6, 8, 16))
        self.spawn_timer = 0.0

        if not self.save_manager.has_any_save():
            self._open_create_save_screen(1)
        else:
            if self.save_manager.has_active_save():
                save_id = int(self.save_manager.active_profile["id"])
                self.achievement_system.sync_save_state(save_id)
                self.save_manager.refresh_active_profile()
                self.player.set_ship_color(self._get_active_ship_color())
            self._activate_lobby_music_if_needed()

    def _get_active_ship_color(self) -> str:
        profile = self.save_manager.active_profile
        if profile and profile.get("ship_color"):
            return str(profile["ship_color"])
        return DEFAULT_SHIP_COLOR_KEY

    def _invalidate_ui_caches(self) -> None:
        """Invalida caches de leitura SQLite usados no render() de SAVE_SLOTS, SHOP e COLLECTION."""
        self._slots_cache = None
        self._shop_items_cache = None
        self._shop_cache_save_id = None
        self._collection_ach_cache = None
        self._collection_frag_cache = None
        self._collection_cache_save_id = None

    def _get_cached_slots(self) -> List[Optional[Dict[str, Any]]]:
        if self._slots_cache is None:
            self._slots_cache = self.save_manager.get_all_slots()
        return self._slots_cache

    def _get_cached_shop_items(self, save_id: int) -> List[Dict[str, Any]]:
        if self._shop_items_cache is None or self._shop_cache_save_id != save_id:
            self._shop_items_cache = self.shop_manager.get_store_items_for_save(save_id)
            self._shop_cache_save_id = save_id
        return self._shop_items_cache

    def _get_cached_collection_views(
        self, save_id: int
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        if (
            self._collection_ach_cache is None
            or self._collection_frag_cache is None
            or self._collection_cache_save_id != save_id
        ):
            self._collection_ach_cache = self.achievement_system.get_achievements_view_for_save(
                save_id
            )
            self._collection_frag_cache = self.achievement_system.get_fragments_view_for_save(
                save_id
            )
            self._collection_cache_save_id = save_id
        return self._collection_ach_cache, self._collection_frag_cache

    # =========================================================================
    # MENU PRINCIPAL DINÂMICO E GERENCIAMENTO DE SESSÃO
    # =========================================================================

    def get_main_menu_items(self) -> List[Tuple[str, str]]:
        """
        Retorna as 5 opções oficiais da tela inicial do Menu Principal:
        Jogar, Loja de Melhoria, Configurações, Créditos e Sair.
        """
        return [
            ("play_menu", "Jogar"),
            ("shop", "Loja de Melhoria"),
            ("settings_menu", "Configurações"),
            ("credits", "Créditos"),
            ("quit", "Sair")
        ]

    @staticmethod
    def get_play_menu_items() -> List[Tuple[str, str]]:
        """Retorna as opções do submenu 'Jogar'."""
        return [
            ("continue_game", "Continuar Jogo"),
            ("select_save", "Selecionar Save"),
            ("select_mission", "Selecionar Missão"),
            ("controls", "Como Jogar"),
            ("back", "Voltar")
        ]

    @staticmethod
    def get_settings_menu_items() -> List[Tuple[str, str]]:
        """Retorna as opções do submenu 'Configurações'."""
        return [
            ("ranking", "Rankings"),
            ("collection", "Fragmentos e Conquistas"),
            ("customize_ship", "Personalizar Nave"),
            ("audio", "Áudio"),
            ("back", "Voltar")
        ]

    @property
    def MENU_OPTIONS(self) -> List[str]:
        return [
            f"{idx + 1}. {label}"
            for idx, (_, label) in enumerate(self.get_main_menu_items())
        ]

    def _notify_unlocked_achievements(
        self, unlocked_list: List[AchievementDefinition]
    ) -> None:
        if not unlocked_list:
            return
        for ach in unlocked_list:
            self.sfx.play_powerup()
            self.ui.notify(f"CONQUISTA DESBLOQUEADA: {ach.name}!", COLOR_GOLD, 3.4)

    def _notify_unlocked_fragment(
        self, frag_def: Optional[LoreFragmentDefinition], is_reward: bool = False
    ) -> None:
        if frag_def is None:
            return
        self.sfx.play_powerup()
        prefix = "RECOMPENSA NARRATIVA" if is_reward else "FRAGMENTO COLETADO"
        self.ui.notify(f"{prefix}: {frag_def.title}", COLOR_CYAN, 3.4)

    def _notify_unlocked_ships(self, ship_keys: List[str]) -> None:
        if not ship_keys:
            return
        for key in ship_keys:
            opt = SHIP_COLOR_BY_KEY.get(key, {})
            name = opt.get("name", key)
            self.sfx.play_powerup()
            self.ui.notify(f"NAVE ESPECIAL DESBLOQUEADA: {name}!", COLOR_GOLD, 3.5)

    def _sync_and_notify_special_ships(
        self,
        extra_session_score: int = 0,
        extra_session_distance: float = 0.0,
        boss_defeated_now: bool = False
    ) -> List[str]:
        if not self.save_manager.has_active_save():
            return []
        save_id = int(self.save_manager.active_profile["id"])
        newly = self.db.sync_special_ship_unlocks(
            save_id=save_id,
            extra_session_score=extra_session_score,
            extra_session_distance=extra_session_distance,
            boss_defeated_now=boss_defeated_now
        )
        if newly:
            self.save_manager.refresh_active_profile()
            self._invalidate_ui_caches()
            self._notify_unlocked_ships(newly)
        return newly

    def _activate_lobby_music_if_needed(self, force_restart: bool = False) -> None:
        started_new = self.audio_manager.ensure_lobby_music(force_restart=force_restart)
        if started_new:
            self.music_modal.trigger(LOBBY_MUSIC_TITLE, LOBBY_MUSIC_AUTHOR)

    def return_to_lobby(self) -> None:
        """
        Encerra o contexto temporário da sessão de partida anterior, faz flush das
        estatísticas em memória para o SQLite e retorna ao Menu Principal.
        """
        self.achievement_system.flush_pending_stats()
        self._invalidate_ui_caches()
        self.in_campaign_session = False
        self.shop_opened_from_session = False
        self.reading_fragment = None
        self.fragment_scroll_y = 0
        self.fragment_scrollbar_dragging = False
        self._close_shop_confirm_modal()
        self.menu_pressed_index = None
        self.play_menu_pressed_index = None
        self.settings_menu_pressed_index = None
        self.audio_dragging_row = None
        self.mouse_flight_active = False
        if self.save_manager.has_active_save():
            save_id = int(self.save_manager.active_profile["id"])
            unlocked_sync = self.achievement_system.sync_save_state(save_id)
            self.save_manager.refresh_active_profile()
            self.player.set_ship_color(self._get_active_ship_color())
            self._notify_unlocked_achievements(unlocked_sync)
        self.state = "MENU"
        menu_items = self.get_main_menu_items()
        self.menu_index = max(0, min(self.menu_index, len(menu_items) - 1))
        self._activate_lobby_music_if_needed()

    def _open_create_save_screen(self, slot_number: int) -> None:
        self.create_target_slot = slot_number
        self.typed_profile_name = f"Piloto {slot_number}"
        self.state = "CREATE_SAVE"
        self._activate_lobby_music_if_needed()

    def open_play_menu(self) -> None:
        """Abre o submenu 'Jogar' mantendo a trilha sonora do lobby."""
        self.play_menu_index = 0
        self.play_menu_pressed_index = None
        if self.save_manager.has_active_save():
            self.save_manager.refresh_active_profile()
        self.state = "PLAY_MENU"
        self._activate_lobby_music_if_needed()

    def open_settings_menu(self) -> None:
        """Abre o submenu 'Configurações' mantendo a trilha sonora do lobby."""
        self.settings_menu_index = 0
        self.settings_menu_pressed_index = None
        if self.save_manager.has_active_save():
            self.save_manager.refresh_active_profile()
        self.state = "SETTINGS_MENU"
        self._activate_lobby_music_if_needed()

    def continue_active_game(self) -> None:
        """
        Ação 'Continuar Jogo' do submenu Jogar:
        - Sem save ativo: redireciona para criação/seleção de save.
        - Com save ativo que já possui progresso de campanha: inicia partida diretamente.
        - Com save novo (sem progresso de campanha): abre a seleção/introdução da missão.
        """
        if not self.save_manager.has_active_save():
            empty_slot = self.save_manager.get_first_empty_slot_number()
            if empty_slot is not None:
                self.ui.notify("Crie um perfil antes de jogar!", COLOR_YELLOW)
                self._open_create_save_screen(empty_slot)
            else:
                self.open_save_slots_screen(origin_state="PLAY_MENU")
            return

        profile = self.save_manager.refresh_active_profile()
        if profile and profile.get("has_campaign_progress", False):
            self.start_new_game()
        else:
            self.open_phase_select_screen(origin_state="PLAY_MENU")

    def open_save_slots_screen(self, origin_state: str = "MENU") -> None:
        self.save_slots_origin_state = origin_state
        self.confirm_delete_slot = None
        self._invalidate_ui_caches()
        self.state = "SAVE_SLOTS"

    def close_save_slots_screen(self) -> None:
        if self.save_slots_origin_state == "PLAY_MENU":
            self.open_play_menu()
        else:
            self.return_to_lobby()

    def open_ship_customization_screen(self, origin_state: str = "MENU") -> None:
        """Abre a tela de seleção de cor da nave para o save ativo."""
        self.ship_customization_origin_state = origin_state
        if not self.save_manager.has_active_save():
            self.ui.notify("Selecione ou crie um save para personalizar a nave!", COLOR_YELLOW)
            self.open_save_slots_screen(origin_state=origin_state)
            return

        save_id = int(self.save_manager.active_profile["id"])
        self.db.sync_special_ship_unlocks(save_id)
        self.save_manager.refresh_active_profile()
        current_key = self._get_active_ship_color()
        self.ship_color_cursor_index = 0
        for idx, opt in enumerate(SHIP_COLOR_OPTIONS):
            if opt["key"] == current_key:
                self.ship_color_cursor_index = idx
                break
        self.state = "SHIP_CUSTOMIZATION"

    def close_ship_customization_screen(self) -> None:
        if self.ship_customization_origin_state == "SETTINGS_MENU":
            self.open_settings_menu()
        else:
            self.state = "MENU"

    def open_controls_screen(self, origin_state: str = "MENU") -> None:
        self.controls_origin_state = origin_state
        self.state = "CONTROLS"

    def close_controls_screen(self) -> None:
        if self.controls_origin_state == "PLAY_MENU":
            self.open_play_menu()
        else:
            self.state = "MENU"

    def open_credits_screen(self) -> None:
        self.state = "CREDITS"

    def close_credits_screen(self) -> None:
        self.state = "MENU"

    def open_high_scores_screen(self, origin_state: str = "MENU") -> None:
        """Abre a seção de Rankings preservando a tela de origem ('MENU', 'SETTINGS_MENU' ou 'GAME_OVER')."""
        self.high_scores_origin_state = origin_state
        self.high_scores_back_hovered = True
        self._refresh_ranking_cache()
        self.state = "HIGH_SCORES"
        if origin_state in ("MENU", "SETTINGS_MENU"):
            self._activate_lobby_music_if_needed()

    def close_high_scores_screen(self) -> None:
        """Retorna com segurança à tela anterior que abriu o Ranking."""
        if self.high_scores_origin_state == "GAME_OVER":
            self.state = "GAME_OVER"
        elif self.high_scores_origin_state == "SETTINGS_MENU":
            self.open_settings_menu()
        else:
            self.return_to_lobby()

    def open_collection_screen(self, origin_state: str = "MENU") -> None:
        """Abre a seção 'Fragmentos & Conquistas' associada ao save ativo."""
        self.collection_origin_state = origin_state
        if not self.save_manager.has_active_save():
            self.ui.notify(
                "Selecione ou crie um save antes de consultar Fragmentos & Conquistas!",
                COLOR_YELLOW
            )
            self.open_save_slots_screen(origin_state=origin_state)
            return

        self.achievement_system.flush_pending_stats()
        save_id = int(self.save_manager.active_profile["id"])
        unlocked_sync = self.achievement_system.sync_save_state(save_id)
        self.save_manager.refresh_active_profile()
        self._notify_unlocked_achievements(unlocked_sync)

        self.collection_tab = 0
        self.collection_cursor_index = 0
        self.reading_fragment = None
        self.fragment_scroll_y = 0
        self.fragment_scrollbar_dragging = False
        self._invalidate_ui_caches()
        self.state = "COLLECTION"

    def close_collection_screen(self) -> None:
        self.reading_fragment = None
        self.fragment_scroll_y = 0
        self.fragment_scrollbar_dragging = False
        if self.collection_origin_state == "SETTINGS_MENU":
            self.open_settings_menu()
        else:
            self.return_to_lobby()

    def open_audio_settings_screen(self, origin_state: str = "MENU") -> None:
        self.previous_menu_state = origin_state
        self.audio_cursor_index = 0
        self.audio_dragging_row = None
        self.state = "AUDIO_SETTINGS"

    def close_audio_settings_screen(self) -> None:
        """
        Retorna da tela de áudio ao estado anterior ('MENU' ou 'PAUSED').
        Se veio do modal de pausa, mantém o jogo pausado sem retomar a simulação.
        """
        self.audio_dragging_row = None
        self.state = self.previous_menu_state
        if self.state == "PAUSED":
            self.audio_manager.pause_music()

    def pause_gameplay(self) -> None:
        """Abre o modal de pausa interrompendo a simulação e pausando a trilha sonora."""
        if self.state in self.ACTIVE_SIMULATION_STATES:
            self.state_before_pause = self.state
            self.pause_cursor_index = 0
            self.mouse_flight_active = False
            self.state = "PAUSED"
            self.audio_manager.pause_music()

    def resume_gameplay_from_pause(self) -> None:
        """Fecha o modal de pausa e retoma a simulação exatamente de onde parou."""
        if self.state == "PAUSED":
            self.mouse_flight_active = False
            self.state = self.state_before_pause
            self.audio_manager.resume_music()

    def open_shop_from_session(self) -> None:
        self.save_manager.refresh_active_profile()
        self._invalidate_ui_caches()
        self.shop_opened_from_session = True
        self.previous_menu_state = "GAME_OVER"
        self.state = "SHOP"

    def resume_match_from_session_shop(self) -> None:
        self.shop_opened_from_session = False
        self.start_new_game()

    def open_phase_select_screen(self, origin_state: str = "MENU") -> None:
        self.phase_select_origin_state = origin_state
        if not self.save_manager.has_active_save():
            empty_slot = self.save_manager.get_first_empty_slot_number()
            if empty_slot is not None:
                self.ui.notify("Crie um perfil antes de selecionar uma fase!", COLOR_YELLOW)
                self._open_create_save_screen(empty_slot)
            else:
                self.open_save_slots_screen(origin_state=origin_state)
            return

        self.save_manager.refresh_active_profile()
        self.phase_select_button_index = 0
        self.state = "PHASE_SELECT"

    def close_phase_select_screen(self) -> None:
        if self.phase_select_origin_state == "PLAY_MENU":
            self.open_play_menu()
        else:
            self.return_to_lobby()

    def select_phase_and_start_intro(
        self, phase: Optional[CampaignPhase] = None
    ) -> bool:
        target_phase = phase or self.campaign_manager.get_selected_phase()
        if target_phase is None or not target_phase.available:
            return False

        self.current_phase_id = target_phase.phase_id
        if self.save_manager.has_active_save():
            save_id = int(self.save_manager.active_profile["id"])
            self.db.mark_phase_started(save_id, self.current_phase_id)
            self.save_manager.refresh_active_profile()

        self.music_modal.clear()
        self.audio_manager.stop_music()
        self.story_intro.start(target_phase)
        self.story_intro_button_index = 1
        self.state = "STORY_INTRO"
        return True

    def cancel_story_intro_to_menu(self) -> None:
        """Encerra a tela de slides com segurança e retorna ao Menu Principal."""
        self.story_intro.cancel()
        self.story_intro_button_index = 1
        self.return_to_lobby()

    def start_new_game(self) -> None:
        """
        Inicializa o gameplay da fase selecionada aplicando as melhorias e a cor
        de nave do save ativo.
        """
        if not self.save_manager.has_active_save():
            empty_slot = self.save_manager.get_first_empty_slot_number()
            if empty_slot is not None:
                self.ui.notify("Crie um perfil antes de iniciar a partida!", COLOR_YELLOW)
                self._open_create_save_screen(empty_slot)
            else:
                self.state = "SAVE_SLOTS"
            return

        self.achievement_system.flush_pending_stats()
        save_id = int(self.save_manager.active_profile["id"])
        self.db.mark_phase_started(save_id, self.current_phase_id)

        self.achievement_system.reset_session_trackers()
        unlocked_sync = self.achievement_system.sync_save_state(save_id)

        profile = self.save_manager.refresh_active_profile()
        self._notify_unlocked_achievements(unlocked_sync)

        unlocked = profile.get("upgrades", []) if profile else []
        extra_life_units = int(profile.get("extra_life", 0)) if profile else 0
        ship_color = self._get_active_ship_color()

        self.in_campaign_session = True
        self.shop_opened_from_session = False
        self.current_run_id = uuid.uuid4().hex
        self.boss_encounter_triggered = False
        self.boss_reward_claimed = False
        self.boss_fight_hull_damaged = False
        self.boss = None
        self._session_japan_checked = False
        self._session_russia_checked = False

        self.scoring.reset()
        self.player.reset(
            unlocked_upgrades=unlocked,
            extra_life_units=extra_life_units,
            ship_color=ship_color
        )
        # Inicia o modo de voo sem movimento brusco até o jogador mover o mouse
        self.mouse_flight_active = False
        self.mouse_target_pos = (self.player.pos.x, self.player.pos.y)

        self.asteroids_group.empty()
        self.projectiles_group.empty()
        self.ufos_group.empty()
        self.enemy_projectiles_group.empty()
        self.boss_debris_group.empty()
        self.powerups_group.empty()
        self.coins_group.empty()
        self.fragments_group.empty()

        self.ufo_spawner.reset()
        self.powerup_spawner.reset()
        self.coin_spawner.reset()
        self.fragment_spawner.reset()
        self.particles.clear()
        self.shockwaves.clear()
        self.floating_texts.clear()
        self._shake_timer = 0.0
        self._shake_intensity = 0.0
        self._thruster_emit_timer = 0.0

        self.high_score = int(profile["high_score"]) if profile else 0
        self.last_committed_session_coins = 0
        self.is_new_record = False
        self.spawn_timer = 0.0

        for _ in range(4):
            self.asteroids_group.add(spawn_edge_asteroid(self.player.pos, 0.0))

        self.music_modal.clear()
        self.audio_manager.start_phase_music(self.current_phase_id, force_restart=True)

        self.state = "PLAYING"
        self.state_before_pause = "PLAYING"
        self.pause_cursor_index = 0
        self.game_over_cursor_index = 0

    def _commit_partial_session_coins(self) -> None:
        self.achievement_system.flush_pending_stats()
        if not self.save_manager.has_active_save():
            return
        pending = self.scoring.coin_tracker.mark_committed()
        if pending > 0:
            save_id = int(self.save_manager.active_profile["id"])
            self.db.add_coins(save_id, pending)
            unlocked_achs = self.achievement_system.check_coin_balance_achievements(save_id)
            self.save_manager.refresh_active_profile()
            self._notify_unlocked_achievements(unlocked_achs)
        else:
            self.save_manager.refresh_active_profile()

    def _spawn_explosion(
        self, pos: pygame.Vector2, count: int, colors: list, speed: float = 240.0
    ) -> None:
        available = max(0, self.MAX_PARTICLES - len(self.particles))
        actual_count = min(count, available)
        for _ in range(actual_count):
            self.particles.append(Particle(pos, random.choice(colors), speed))

    def _spawn_shockwave(
        self,
        pos: pygame.Vector2,
        max_radius: float,
        color: tuple,
        duration: float = 0.30,
        width: int = 2
    ) -> None:
        if len(self.shockwaves) < 18:
            self.shockwaves.append(ShockwaveRing(pos, max_radius, color, duration, width))

    def _spawn_floating_text(
        self, pos: pygame.Vector2, text: str, color: tuple, duration: float = 0.85
    ) -> None:
        if len(self.floating_texts) < 16:
            self.floating_texts.append(
                FloatingText(pos, text, color, self.ui.font_small, duration)
            )

    def _trigger_screen_shake(self, intensity: float, duration: float = 0.18) -> None:
        if intensity >= self._shake_intensity or self._shake_timer <= 0.0:
            self._shake_intensity = float(intensity)
            self._shake_duration = max(0.05, float(duration))
            self._shake_timer = self._shake_duration

    def _refresh_ranking_cache(self) -> None:
        self.achievement_system.flush_pending_stats()
        if self.ranking_only_active_save and self.save_manager.has_active_save():
            save_id = int(self.save_manager.active_profile["id"])
            self.top_scores_cache = self.db.get_top_scores(10, save_id=save_id)
        else:
            self.top_scores_cache = self.db.get_top_scores(10, save_id=None)

    def _destroy_asteroid_entity(
        self, ast: Asteroid, by_player_weapon: bool = False
    ) -> bool:
        """
        Processa a destruição segura de um asteroide e garante sua remoção imediata.
        """
        if (
            getattr(ast, "is_destroyed", False)
            or getattr(ast, "dissolving", False)
        ):
            return False

        # Marca na própria instância (imune à reciclagem de id() pelo GC do Python)
        ast.is_destroyed = True
        
        # Garante que ele saia do grupo de sprites para sumir da tela e parar de colidir
        ast.kill()

        pts = self.scoring.register_asteroid_destruction(ast.category)
        if ast.category == "large":
            self._spawn_explosion(ast.pos, 20, [COLOR_ORANGE, COLOR_YELLOW, COLOR_WHITE, (165, 170, 185)], 260.0)
            self._spawn_shockwave(ast.pos, 58.0, COLOR_ORANGE, duration=0.34, width=2)
            self._trigger_screen_shake(4.0, 0.16)
        elif ast.category == "medium":
            self._spawn_explosion(ast.pos, 14, [COLOR_ORANGE, COLOR_YELLOW, COLOR_WHITE], 220.0)
            self._spawn_shockwave(ast.pos, 38.0, COLOR_YELLOW, duration=0.26, width=2)
            self._trigger_screen_shake(2.2, 0.10)
        else:
            self._spawn_explosion(ast.pos, 9, [COLOR_YELLOW, COLOR_WHITE, (180, 185, 200)], 180.0)
            self._spawn_shockwave(ast.pos, 22.0, COLOR_WHITE, duration=0.20, width=1)
        if by_player_weapon:
            self._spawn_floating_text(ast.pos, f"+{pts}", COLOR_YELLOW, duration=0.70)

        # Gera os fragmentos menores (se houver divisão)
        for frag in ast.split():
            self.asteroids_group.add(frag)

        if by_player_weapon and self.save_manager.has_active_save():
            save_id = int(self.save_manager.active_profile["id"])
            unlocked_achs = self.achievement_system.on_asteroid_destroyed_by_weapon(
                save_id, count=1, defer_db_write=True
            )
            total_now = (
                int(self.save_manager.active_profile["coins"]) + self.scoring.session_coins
            )
            if total_now >= 2500:
                unlocked_achs.extend(
                    self.achievement_system.check_coin_balance_achievements(
                        save_id, current_balance=total_now
                    )
                )
            if unlocked_achs:
                self._notify_unlocked_achievements(unlocked_achs)

        return True

    def _destroy_ufo_entity_by_player(
        self,
        ufo: UFO,
        by_shield_ram: bool = False,
        player_survived: bool = True
    ) -> bool:
        """
        Processa a destruição válida de um OVNI pirata pelo jogador utilizando
        cache em memória para evitar travamentos de I/O durante o combate.
        """
        if getattr(ufo, "is_destroyed", False):
            return False

        ufo.is_destroyed = True
        ufo.kill()
        pts = self.scoring.register_ufo_destruction()
        self.sfx.play_explosion()
        self._spawn_explosion(
            ufo.pos, 24, [COLOR_PURPLE, COLOR_CYAN, COLOR_WHITE], 280.0
        )
        self._spawn_shockwave(ufo.pos, 64.0, COLOR_PURPLE, duration=0.38, width=3)
        self._spawn_shockwave(ufo.pos, 42.0, COLOR_CYAN, duration=0.26, width=2)
        self._spawn_floating_text(ufo.pos, f"+{pts} pts", COLOR_PURPLE, duration=0.95)
        self._trigger_screen_shake(5.0, 0.20)
        self.ui.notify(f"OVNI DESTRUÍDO! +{pts} pts | +{UFO_COINS_REWARD} moedas", COLOR_PURPLE, 2.0)

        if self.save_manager.has_active_save():
            save_id = int(self.save_manager.active_profile["id"])
            unlocked_achs = self.achievement_system.on_ufo_destroyed(
                save_id,
                count=1,
                by_shield_ram=by_shield_ram,
                player_survived=player_survived,
                defer_db_write=True
            )
            total_now = (
                int(self.save_manager.active_profile["coins"]) + self.scoring.session_coins
            )
            if total_now >= 2500:
                unlocked_achs.extend(
                    self.achievement_system.check_coin_balance_achievements(
                        save_id, current_balance=total_now
                    )
                )
            if unlocked_achs:
                self._notify_unlocked_achievements(unlocked_achs)

        return True

    def _fire_player_weapon(self) -> None:
        projectiles = self.player.try_shoot()
        if projectiles:
            self.achievement_system.on_primary_weapon_fired(projectiles)
            for p in projectiles:
                self.projectiles_group.add(p)
                if len(self.particles) < self.MAX_PARTICLES:
                    spark_vel = p.velocity * 0.22 + pygame.Vector2(
                        random.uniform(-45, 45), random.uniform(-45, 45)
                    )
                    self.particles.append(
                        Particle(
                            p.pos,
                            COLOR_WHITE,
                            radius_range=(1, 2),
                            lifetime_range=(0.07, 0.14),
                            velocity=spark_vel,
                            drag=0.88
                        )
                    )
            self.sfx.play_laser()
            if self.player.weapon.consume_overheat_trigger():
                self.sfx.play_overheat()
                self.ui.notify("ARMA SUPERAQUECIDA! Aguarde 2,5s", COLOR_RED, 2.5)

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
        self._trigger_screen_shake(6.0, 0.24)

        destroyed_count = 0
        for hit_ast in outcome["hit_asteroids"]:
            if self._destroy_asteroid_entity(hit_ast, by_player_weapon=True):
                destroyed_count += 1

        if destroyed_count > 0:
            self.sfx.play_explosion()

        if outcome["boss_hit"] and self.boss is not None:
            dmg = outcome["boss_damage_dealt"]
            self.achievement_system.on_boss_damaged("sonic", dmg)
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
    # PROCESSAMENTO DE EVENTOS E NAVEGAÇÃO (TECLADO E MOUSE)
    # =========================================================================

    def handle_events(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.quit_game()

            # Despacho de eventos de Mouse por estado
            if event.type in (
                pygame.MOUSEMOTION,
                pygame.MOUSEBUTTONDOWN,
                pygame.MOUSEBUTTONUP,
                pygame.MOUSEWHEEL
            ):
                if self.state == "MENU":
                    self._handle_menu_mouse_events(event)
                elif self.state == "PLAY_MENU":
                    self._handle_play_menu_mouse_events(event)
                elif self.state == "SETTINGS_MENU":
                    self._handle_settings_menu_mouse_events(event)
                elif self.state in self.ACTIVE_SIMULATION_STATES:
                    self._handle_active_gameplay_mouse_events(event)
                elif self.state == "PAUSED":
                    self._handle_paused_mouse_events(event)
                elif self.state == "GAME_OVER":
                    self._handle_game_over_mouse_events(event)
                elif self.state == "PHASE_SELECT":
                    self._handle_phase_select_mouse_events(event)
                elif self.state == "STORY_INTRO":
                    self._handle_story_intro_mouse_events(event)
                elif self.state == "AUDIO_SETTINGS":
                    self._handle_audio_settings_mouse_events(event)
                elif self.state == "SAVE_SLOTS":
                    self._handle_save_slots_mouse_events(event)
                elif self.state == "CREATE_SAVE":
                    self._handle_create_save_mouse_events(event)
                elif self.state == "SHOP":
                    self._handle_shop_mouse_events(event)
                elif self.state == "COLLECTION":
                    self._handle_collection_mouse_events(event)
                elif self.state == "HIGH_SCORES":
                    self._handle_high_scores_mouse_events(event)
                elif self.state == "SHIP_CUSTOMIZATION":
                    self._handle_ship_customization_mouse_events(event)
                elif self.state == "CONTROLS":
                    self._handle_controls_mouse_events(event)
                elif self.state == "CREDITS":
                    self._handle_credits_mouse_events(event)
                continue

            if event.type == pygame.KEYUP:
                if self.state == "SHOP" and self.shop_confirm_item is not None:
                    if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                        self.shop_hold_key_active = False
                continue

            if event.type != pygame.KEYDOWN:
                continue

            if self.state == "MENU":
                self._handle_menu_events(event)
            elif self.state == "PLAY_MENU":
                self._handle_play_menu_events(event)
            elif self.state == "SETTINGS_MENU":
                self._handle_settings_menu_events(event)
            elif self.state == "SHIP_CUSTOMIZATION":
                self._handle_ship_customization_events(event)
            elif self.state == "AUDIO_SETTINGS":
                self._handle_audio_settings_events(event)
            elif self.state == "COLLECTION":
                self._handle_collection_events(event)
            elif self.state == "CREDITS":
                self._handle_credits_events(event)
            elif self.state == "PHASE_SELECT":
                self._handle_phase_select_events(event)
            elif self.state == "STORY_INTRO":
                self._handle_story_intro_events(event)
            elif self.state == "CONTROLS":
                self._handle_controls_events(event)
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

    def _execute_main_menu_action(self, action_key: str) -> None:
        """Executa a transição de estado correspondente ao botão acionado no Menu Principal."""
        if action_key == "play_menu":
            self.open_play_menu()
        elif action_key == "shop":
            if self.save_manager.has_active_save():
                self.save_manager.refresh_active_profile()
                self._invalidate_ui_caches()
                self.shop_opened_from_session = False
                self.previous_menu_state = "MENU"
                self.state = "SHOP"
            else:
                self.ui.notify("Selecione ou crie um save para acessar a loja!", COLOR_YELLOW)
                self.open_save_slots_screen(origin_state="MENU")
        elif action_key == "settings_menu":
            self.open_settings_menu()
        elif action_key == "credits":
            self.open_credits_screen()
        elif action_key == "quit":
            self.quit_game()

    def _execute_play_menu_action(self, action_key: str) -> None:
        """Executa a ação selecionada no submenu 'Jogar'."""
        if action_key == "continue_game":
            self.continue_active_game()
        elif action_key == "select_save":
            self.open_save_slots_screen(origin_state="PLAY_MENU")
        elif action_key == "select_mission":
            self.open_phase_select_screen(origin_state="PLAY_MENU")
        elif action_key == "controls":
            self.open_controls_screen(origin_state="PLAY_MENU")
        elif action_key == "back":
            self.return_to_lobby()

    def _execute_settings_menu_action(self, action_key: str) -> None:
        """Executa a ação selecionada no submenu 'Configurações'."""
        if action_key == "ranking":
            self.open_high_scores_screen(origin_state="SETTINGS_MENU")
        elif action_key == "collection":
            self.open_collection_screen(origin_state="SETTINGS_MENU")
        elif action_key == "customize_ship":
            self.open_ship_customization_screen(origin_state="SETTINGS_MENU")
        elif action_key == "audio":
            self.open_audio_settings_screen(origin_state="SETTINGS_MENU")
        elif action_key == "back":
            self.return_to_lobby()

    @staticmethod
    def _navigate_two_column_grid(current_index: int, total_items: int, direction: str) -> int:
        """
        Navega de forma previsível em uma grade de 2 colunas (onde, se total_items for
        ímpar, o último item fica centralizado na última linha):
        - 'up': sobe exatamente 1 linha na mesma coluna (com wrap suave para a base).
        - 'down': desce exatamente 1 linha na mesma coluna (ou vai para o último item
          centralizado se estiver na penúltima linha).
        - 'left' / 'right': alterna entre as 2 colunas da mesma linha.
        """
        if total_items <= 1:
            return 0

        current_index = max(0, min(current_index, total_items - 1))
        has_odd_last = (total_items % 2) == 1
        last_idx = total_items - 1

        if direction == "left":
            if has_odd_last and current_index == last_idx:
                return max(0, last_idx - 2)
            if current_index % 2 == 1:
                return current_index - 1
            return min(last_idx, current_index + 1)

        if direction == "right":
            if has_odd_last and current_index == last_idx:
                return max(0, last_idx - 1)
            if current_index % 2 == 0:
                return min(last_idx, current_index + 1)
            return current_index - 1

        if direction == "down":
            if current_index + 2 < total_items:
                return current_index + 2
            if has_odd_last and current_index == last_idx - 1:
                return last_idx
            col = current_index % 2
            return min(col, last_idx)

        if direction == "up":
            if has_odd_last and current_index == last_idx:
                return max(0, last_idx - 2)
            if current_index - 2 >= 0:
                return current_index - 2
            col = current_index % 2
            if has_odd_last:
                return last_idx
            candidate = (total_items - 2) + col
            return max(0, min(candidate, last_idx))

        return current_index

    def _handle_menu_events(self, event: pygame.event.Event) -> None:
        menu_items = self.get_main_menu_items()
        total_opts = len(menu_items)
        self.menu_index = max(0, min(self.menu_index, total_opts - 1))
        self.menu_pressed_index = None

        if event.key in (pygame.K_UP, pygame.K_w):
            self.menu_index = (self.menu_index - 1) % total_opts
        elif event.key in (pygame.K_DOWN, pygame.K_s):
            self.menu_index = (self.menu_index + 1) % total_opts
        elif event.key in (pygame.K_c, pygame.K_F1):
            self.open_controls_screen("MENU")
        elif event.key == pygame.K_v:
            self.open_audio_settings_screen("MENU")
        elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
            action_key, _ = menu_items[self.menu_index]
            self._execute_main_menu_action(action_key)

    def _handle_play_menu_events(self, event: pygame.event.Event) -> None:
        items = self.get_play_menu_items()
        total_opts = len(items)
        self.play_menu_index = max(0, min(self.play_menu_index, total_opts - 1))
        self.play_menu_pressed_index = None

        if event.key in (pygame.K_UP, pygame.K_w):
            self.play_menu_index = (self.play_menu_index - 1) % total_opts
        elif event.key in (pygame.K_DOWN, pygame.K_s):
            self.play_menu_index = (self.play_menu_index + 1) % total_opts
        elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
            action_key, _ = items[self.play_menu_index]
            self._execute_play_menu_action(action_key)
        elif event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE, pygame.K_m):
            self.return_to_lobby()

    def _handle_play_menu_mouse_events(self, event: pygame.event.Event) -> None:
        items = self.get_play_menu_items()
        btn_rects = self.ui.get_submenu_button_rects(len(items))

        if event.type == pygame.MOUSEMOTION:
            for idx, r in enumerate(btn_rects):
                if r.collidepoint(event.pos):
                    self.play_menu_index = idx
                    break
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for idx, r in enumerate(btn_rects):
                if r.collidepoint(event.pos):
                    self.play_menu_index = idx
                    self.play_menu_pressed_index = idx
                    break
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            pressed_idx = self.play_menu_pressed_index
            self.play_menu_pressed_index = None
            for idx, r in enumerate(btn_rects):
                if r.collidepoint(event.pos):
                    if pressed_idx is None or pressed_idx == idx:
                        self.play_menu_index = idx
                        action_key, _ = items[idx]
                        self._execute_play_menu_action(action_key)
                    break

    def _handle_settings_menu_events(self, event: pygame.event.Event) -> None:
        items = self.get_settings_menu_items()
        total_opts = len(items)
        self.settings_menu_index = max(0, min(self.settings_menu_index, total_opts - 1))
        self.settings_menu_pressed_index = None

        if event.key in (pygame.K_UP, pygame.K_w):
            self.settings_menu_index = (self.settings_menu_index - 1) % total_opts
        elif event.key in (pygame.K_DOWN, pygame.K_s):
            self.settings_menu_index = (self.settings_menu_index + 1) % total_opts
        elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
            action_key, _ = items[self.settings_menu_index]
            self._execute_settings_menu_action(action_key)
        elif event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE, pygame.K_m):
            self.return_to_lobby()

    def _handle_settings_menu_mouse_events(self, event: pygame.event.Event) -> None:
        items = self.get_settings_menu_items()
        btn_rects = self.ui.get_submenu_button_rects(len(items))

        if event.type == pygame.MOUSEMOTION:
            for idx, r in enumerate(btn_rects):
                if r.collidepoint(event.pos):
                    self.settings_menu_index = idx
                    break
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for idx, r in enumerate(btn_rects):
                if r.collidepoint(event.pos):
                    self.settings_menu_index = idx
                    self.settings_menu_pressed_index = idx
                    break
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            pressed_idx = self.settings_menu_pressed_index
            self.settings_menu_pressed_index = None
            for idx, r in enumerate(btn_rects):
                if r.collidepoint(event.pos):
                    if pressed_idx is None or pressed_idx == idx:
                        self.settings_menu_index = idx
                        action_key, _ = items[idx]
                        self._execute_settings_menu_action(action_key)
                    break

    def _handle_menu_mouse_events(self, event: pygame.event.Event) -> None:
        menu_items = self.get_main_menu_items()
        btn_rects = self.ui.get_main_menu_button_rects(len(menu_items))

        if event.type == pygame.MOUSEMOTION:
            for idx, r in enumerate(btn_rects):
                if r.collidepoint(event.pos):
                    self.menu_index = idx
                    break
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for idx, r in enumerate(btn_rects):
                if r.collidepoint(event.pos):
                    self.menu_index = idx
                    self.menu_pressed_index = idx
                    break
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            pressed_idx = self.menu_pressed_index
            self.menu_pressed_index = None
            for idx, r in enumerate(btn_rects):
                if r.collidepoint(event.pos):
                    if pressed_idx is None or pressed_idx == idx:
                        self.menu_index = idx
                        action_key, _ = menu_items[idx]
                        self._execute_main_menu_action(action_key)
                    break

    def _confirm_selected_ship_color(self) -> bool:
        opt = SHIP_COLOR_OPTIONS[self.ship_color_cursor_index]
        ok, res = self.save_manager.set_active_ship_color(opt["key"])
        if ok:
            self.player.set_ship_color(opt["key"])
            self.sfx.play_powerup()
            self.ui.notify(f"NAVE EQUIPADA: {opt['name']}!", COLOR_GREEN, 2.4)
            return True
        self.ui.notify(res, COLOR_RED, 2.8)
        return False

    def _handle_ship_customization_events(self, event: pygame.event.Event) -> None:
        total = len(SHIP_COLOR_OPTIONS)
        cols = 6
        if event.key in (pygame.K_LEFT, pygame.K_a):
            self.ship_color_cursor_index = (self.ship_color_cursor_index - 1) % total
        elif event.key in (pygame.K_RIGHT, pygame.K_d):
            self.ship_color_cursor_index = (self.ship_color_cursor_index + 1) % total
        elif event.key in (pygame.K_UP, pygame.K_w):
            self.ship_color_cursor_index = (self.ship_color_cursor_index - cols) % total
        elif event.key in (pygame.K_DOWN, pygame.K_s):
            self.ship_color_cursor_index = (self.ship_color_cursor_index + cols) % total
        elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
            if self._confirm_selected_ship_color():
                self.close_ship_customization_screen()
        elif event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE, pygame.K_m):
            self.close_ship_customization_screen()

    def _handle_ship_customization_mouse_events(self, event: pygame.event.Event) -> None:
        rects = self.ui.get_ship_color_card_rects()
        back_btn = self.ui.get_ship_customization_back_button_rect()
        if event.type == pygame.MOUSEMOTION:
            for idx, r in enumerate(rects):
                if r.collidepoint(event.pos):
                    self.ship_color_cursor_index = idx
                    break
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if back_btn.collidepoint(event.pos):
                self.close_ship_customization_screen()
                return
            for idx, r in enumerate(rects):
                if r.collidepoint(event.pos):
                    self.ship_color_cursor_index = idx
                    self._confirm_selected_ship_color()
                    return

    def _handle_collection_events(self, event: pygame.event.Event) -> None:
        if not self.save_manager.has_active_save():
            self.return_to_lobby()
            return

        if self.reading_fragment is not None:
            if event.key in (pygame.K_UP, pygame.K_w):
                self.fragment_scroll_y = max(0, self.fragment_scroll_y - 36)
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                self.fragment_scroll_y = min(
                    self.ui.last_fragment_max_scroll, self.fragment_scroll_y + 36
                )
            elif event.key in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_BACKSPACE, pygame.K_SPACE):
                self.reading_fragment = None
                self.fragment_scroll_y = 0
            return

        save_id = int(self.save_manager.active_profile["id"])
        ach_list = self.achievement_system.get_achievements_view_for_save(save_id)
        frag_list = self.achievement_system.get_fragments_view_for_save(save_id)
        current_list = ach_list if self.collection_tab == 0 else frag_list
        max_len = max(1, len(current_list))

        if event.key in (pygame.K_TAB, pygame.K_LEFT, pygame.K_RIGHT, pygame.K_a, pygame.K_d):
            self.collection_tab = 1 - self.collection_tab
            self.collection_cursor_index = 0
        elif event.key in (pygame.K_UP, pygame.K_w):
            self.collection_cursor_index = (self.collection_cursor_index - 1) % max_len
        elif event.key in (pygame.K_DOWN, pygame.K_s):
            self.collection_cursor_index = (self.collection_cursor_index + 1) % max_len
        elif event.key in (pygame.K_RETURN, pygame.K_SPACE) and self.collection_tab == 1:
            selected_frag = frag_list[self.collection_cursor_index]
            if selected_frag["is_collected"]:
                self.reading_fragment = selected_frag
                self.fragment_scroll_y = 0
            else:
                self.ui.notify(
                    "Fragmento ainda desconhecido! Continue explorando o Setor Órion.",
                    COLOR_YELLOW,
                    2.0
                )
        elif event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE, pygame.K_m):
            self.close_collection_screen()

    def _handle_collection_mouse_events(self, event: pygame.event.Event) -> None:
        if not self.save_manager.has_active_save():
            return

        back_btn = self.ui.get_collection_back_button_rect()
        if self.reading_fragment is not None:
            if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                self.fragment_scrollbar_dragging = False
                return

            if event.type == pygame.MOUSEMOTION:
                if self.fragment_scrollbar_dragging:
                    track = self.ui.last_fragment_scrollbar_track
                    thumb = self.ui.last_fragment_scrollbar_thumb
                    max_scroll = self.ui.last_fragment_max_scroll
                    if track is not None and thumb is not None and max_scroll > 0:
                        travel = max(1, track.height - thumb.height)
                        delta_y = event.pos[1] - self._fragment_drag_start_y
                        new_scroll = self._fragment_drag_start_scroll + int(
                            round((delta_y / float(travel)) * max_scroll)
                        )
                        self.fragment_scroll_y = max(0, min(max_scroll, new_scroll))
                return

            if event.type == pygame.MOUSEWHEEL:
                self.fragment_scroll_y = max(
                    0,
                    min(
                        self.ui.last_fragment_max_scroll,
                        self.fragment_scroll_y - event.y * 36
                    )
                )
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button in (1, 3):
                track = self.ui.last_fragment_scrollbar_track
                thumb = self.ui.last_fragment_scrollbar_thumb
                max_scroll = self.ui.last_fragment_max_scroll
                if event.button == 1 and track is not None and thumb is not None and max_scroll > 0:
                    thumb_hit = thumb.inflate(10, 6)
                    track_hit = track.inflate(10, 4)
                    if thumb_hit.collidepoint(event.pos):
                        self.fragment_scrollbar_dragging = True
                        self._fragment_drag_start_y = event.pos[1]
                        self._fragment_drag_start_scroll = self.fragment_scroll_y
                        return
                    if track_hit.collidepoint(event.pos):
                        travel = max(1, track.height - thumb.height)
                        rel_y = event.pos[1] - track.top - (thumb.height // 2)
                        ratio = max(0.0, min(1.0, rel_y / float(travel)))
                        self.fragment_scroll_y = int(round(ratio * max_scroll))
                        self.fragment_scrollbar_dragging = True
                        self._fragment_drag_start_y = event.pos[1]
                        self._fragment_drag_start_scroll = self.fragment_scroll_y
                        return

                modal, _, close_btn = self.ui.get_fragment_reader_rects()
                if close_btn.collidepoint(event.pos) or not modal.collidepoint(event.pos):
                    self.reading_fragment = None
                    self.fragment_scroll_y = 0
                    self.fragment_scrollbar_dragging = False
            return

        save_id = int(self.save_manager.active_profile["id"])
        ach_list = self.achievement_system.get_achievements_view_for_save(save_id)
        frag_list = self.achievement_system.get_fragments_view_for_save(save_id)
        current_list = ach_list if self.collection_tab == 0 else frag_list
        total_items = max(1, len(current_list))

        if event.type == pygame.MOUSEWHEEL:
            self.collection_cursor_index = (self.collection_cursor_index - event.y) % total_items
            return

        tab0_rect = pygame.Rect(SCREEN_WIDTH // 2 - 290, 104, 275, 38)
        tab1_rect = pygame.Rect(SCREEN_WIDTH // 2 + 15, 104, 275, 38)

        max_visible = 5
        start_idx = (
            max(0, min(self.collection_cursor_index - 2, max(0, total_items - max_visible)))
            if self.collection_tab == 0
            else 0
        )
        visible_count = min(max_visible, total_items - start_idx)

        if event.type == pygame.MOUSEMOTION:
            for render_slot in range(visible_count):
                card = pygame.Rect(70, 156 + render_slot * 108, SCREEN_WIDTH - 140, 96)
                if card.collidepoint(event.pos):
                    self.collection_cursor_index = start_idx + render_slot
                    break
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if back_btn.collidepoint(event.pos):
                self.close_collection_screen()
                return
            if tab0_rect.collidepoint(event.pos):
                self.collection_tab = 0
                self.collection_cursor_index = 0
                return
            if tab1_rect.collidepoint(event.pos):
                self.collection_tab = 1
                self.collection_cursor_index = 0
                return

            for render_slot in range(visible_count):
                card = pygame.Rect(70, 156 + render_slot * 108, SCREEN_WIDTH - 140, 96)
                if card.collidepoint(event.pos):
                    actual_idx = start_idx + render_slot
                    self.collection_cursor_index = actual_idx
                    if self.collection_tab == 1:
                        selected_frag = frag_list[actual_idx]
                        if selected_frag["is_collected"]:
                            self.reading_fragment = selected_frag
                            self.fragment_scroll_y = 0
                        else:
                            self.ui.notify(
                                "Fragmento ainda desconhecido! Continue explorando o Setor Órion.",
                                COLOR_YELLOW,
                                2.0
                            )
                    return

    def _handle_credits_events(self, event: pygame.event.Event) -> None:
        if event.key in (
            pygame.K_ESCAPE,
            pygame.K_RETURN,
            pygame.K_SPACE,
            pygame.K_BACKSPACE,
            pygame.K_m
        ):
            self.close_credits_screen()

    def _handle_credits_mouse_events(self, event: pygame.event.Event) -> None:
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            btn_rect = pygame.Rect(SCREEN_WIDTH // 2 - 250, 650, 500, 48)
            if btn_rect.collidepoint(event.pos):
                self.close_credits_screen()

    def _handle_audio_settings_events(self, event: pygame.event.Event) -> None:
        if event.key in (pygame.K_UP, pygame.K_w):
            self.audio_cursor_index = (self.audio_cursor_index - 1) % 4
        elif event.key in (pygame.K_DOWN, pygame.K_s):
            self.audio_cursor_index = (self.audio_cursor_index + 1) % 4
        elif event.key in (pygame.K_LEFT, pygame.K_a, pygame.K_MINUS):
            if self.audio_cursor_index < 3:
                self._adjust_selected_audio_control(-1)
        elif event.key in (pygame.K_RIGHT, pygame.K_d, pygame.K_PLUS, pygame.K_EQUALS):
            if self.audio_cursor_index < 3:
                self._adjust_selected_audio_control(1)
        elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
            if self.audio_cursor_index == 3:
                self.close_audio_settings_screen()
        elif event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
            self.close_audio_settings_screen()

    def _set_audio_row_volume_level(
        self, row_idx: int, new_level: int, play_feedback: bool = True
    ) -> None:
        clamped = max(0, min(10, int(new_level)))
        if row_idx == 0:
            if clamped != self.audio_settings.music_volume or play_feedback:
                val = self.audio_manager.set_music_volume_level(clamped)
                if play_feedback:
                    self.ui.notify(f"VOLUME DE MÚSICA: {val}/10", COLOR_CYAN, 1.2)
        elif row_idx == 1:
            changed = clamped != self.audio_settings.shot_volume
            val = self.audio_manager.set_shot_volume_level(clamped)
            if play_feedback and changed:
                self.sfx.play_laser()
                self.ui.notify(f"VOLUME DE TIROS: {val}/10", COLOR_YELLOW, 1.2)
        elif row_idx == 2:
            changed = clamped != self.audio_settings.impact_volume
            val = self.audio_manager.set_impact_volume_level(clamped)
            if play_feedback and changed:
                self.sfx.play_explosion()
                self.ui.notify(f"VOLUME DE IMPACTOS: {val}/10", COLOR_ORANGE, 1.2)

    def _handle_audio_settings_mouse_events(self, event: pygame.event.Event) -> None:
        back_btn_rect = pygame.Rect(SCREEN_WIDTH // 2 - 250, 600, 500, 52)
        seg_w = 26
        seg_gap = 6
        total_bar_w = 10 * (seg_w + seg_gap)

        if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.audio_dragging_row = None
            return

        if event.type == pygame.MOUSEMOTION:
            if self.audio_dragging_row is not None:
                row_idx = self.audio_dragging_row
                card_x = 95
                bar_start_x = card_x + 84
                rel_x = event.pos[0] - bar_start_x
                if rel_x <= 0:
                    lvl = 0
                else:
                    lvl = min(10, int(math.ceil(rel_x / float(seg_w + seg_gap))))
                self._set_audio_row_volume_level(row_idx, lvl, play_feedback=False)
                return

            if back_btn_rect.collidepoint(event.pos):
                self.audio_cursor_index = 3
                return

            for idx in range(3):
                card_rect = pygame.Rect(95, 160 + idx * 140, SCREEN_WIDTH - 190, 122)
                if card_rect.collidepoint(event.pos):
                    self.audio_cursor_index = idx
                    break

        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if back_btn_rect.collidepoint(event.pos):
                self.audio_cursor_index = 3
                self.close_audio_settings_screen()
                return

            for idx in range(3):
                card_rect = pygame.Rect(95, 160 + idx * 140, SCREEN_WIDTH - 190, 122)
                if not card_rect.collidepoint(event.pos):
                    continue

                self.audio_cursor_index = idx
                minus_btn = pygame.Rect(card_rect.x + 24, card_rect.y + 52, 44, 28)
                bar_start_x = card_rect.x + 84
                plus_btn = pygame.Rect(
                    bar_start_x + 10 * (seg_w + seg_gap) + 6, card_rect.y + 52, 44, 28
                )
                bar_hit_rect = pygame.Rect(bar_start_x - 8, card_rect.y + 46, total_bar_w + 12, 34)

                if minus_btn.collidepoint(event.pos):
                    self._adjust_selected_audio_control(-1)
                    return
                if plus_btn.collidepoint(event.pos):
                    self._adjust_selected_audio_control(1)
                    return
                if bar_hit_rect.collidepoint(event.pos):
                    self.audio_dragging_row = idx
                    rel_x = event.pos[0] - bar_start_x
                    lvl = 0 if rel_x <= 0 else min(10, int(math.ceil(rel_x / float(seg_w + seg_gap))))
                    self._set_audio_row_volume_level(idx, lvl, play_feedback=True)
                    return

    def _adjust_selected_audio_control(self, delta: int) -> None:
        if self.audio_cursor_index == 0:
            new_val = self.audio_manager.set_music_volume_level(
                self.audio_settings.music_volume + delta
            )
            self.ui.notify(f"VOLUME DE MÚSICA: {new_val}/10", COLOR_CYAN, 1.4)
        elif self.audio_cursor_index == 1:
            new_val = self.audio_manager.set_shot_volume_level(
                self.audio_settings.shot_volume + delta
            )
            self.sfx.play_laser()
            self.ui.notify(f"VOLUME DE TIROS: {new_val}/10", COLOR_YELLOW, 1.4)
        elif self.audio_cursor_index == 2:
            new_val = self.audio_manager.set_impact_volume_level(
                self.audio_settings.impact_volume + delta
            )
            self.sfx.play_explosion()
            self.ui.notify(f"VOLUME DE IMPACTOS: {new_val}/10", COLOR_ORANGE, 1.4)

    def _handle_phase_select_events(self, event: pygame.event.Event) -> None:
        if event.key in (pygame.K_UP, pygame.K_DOWN, pygame.K_w, pygame.K_s, pygame.K_TAB):
            self.phase_select_button_index = 1 - self.phase_select_button_index
        elif event.key in (pygame.K_LEFT, pygame.K_a):
            self.campaign_manager.move_selection(-1)
        elif event.key in (pygame.K_RIGHT, pygame.K_d):
            self.campaign_manager.move_selection(1)
        elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
            if self.phase_select_button_index == 0:
                self.select_phase_and_start_intro()
            else:
                self.close_phase_select_screen()
        elif event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE, pygame.K_m):
            self.close_phase_select_screen()

    def _handle_phase_select_mouse_events(self, event: pygame.event.Event) -> None:
        btn_rects = self.ui.get_phase_select_button_rects()
        if event.type == pygame.MOUSEMOTION:
            for idx, r in enumerate(btn_rects):
                if r.collidepoint(event.pos):
                    self.phase_select_button_index = idx
                    break
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if btn_rects[0].collidepoint(event.pos):
                self.phase_select_button_index = 0
                self.select_phase_and_start_intro()
            elif btn_rects[1].collidepoint(event.pos):
                self.phase_select_button_index = 1
                self.close_phase_select_screen()

    def _execute_story_intro_button_action(self, index: int) -> None:
        """
        Executa a ação dos 4 botões da tela de slides:
        0 -> Slide Anterior
        1 -> Próximo Slide / Iniciar Partida
        2 -> Pular Slide (inicia a partida imediatamente)
        3 -> Voltar ao Menu
        """
        if index == 0:
            self.story_intro.previous_slide()
        elif index == 1:
            if self.story_intro.next_slide_or_finish():
                self.start_new_game()
        elif index == 2:
            if self.story_intro.skip_to_gameplay():
                self.start_new_game()
        elif index == 3:
            self.cancel_story_intro_to_menu()

    def _handle_story_intro_events(self, event: pygame.event.Event) -> None:
        if event.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_RIGHT, pygame.K_d):
            self._execute_story_intro_button_action(1)
        elif event.key in (pygame.K_BACKSPACE, pygame.K_LEFT, pygame.K_a):
            self._execute_story_intro_button_action(0)
        elif event.key == pygame.K_ESCAPE:
            self._execute_story_intro_button_action(2)
        elif event.key == pygame.K_m:
            self._execute_story_intro_button_action(3)

    def _handle_story_intro_mouse_events(self, event: pygame.event.Event) -> None:
        btn_rects = self.ui.get_story_intro_button_rects()
        if event.type == pygame.MOUSEMOTION:
            for idx, r in enumerate(btn_rects):
                if r.collidepoint(event.pos):
                    self.story_intro_button_index = idx
                    return
        elif event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1:
                for idx, r in enumerate(btn_rects):
                    if r.collidepoint(event.pos):
                        self.story_intro_button_index = idx
                        self._execute_story_intro_button_action(idx)
                        return
                # Clique na área da ilustração/legenda preserva avanço rápido
                self._execute_story_intro_button_action(1)
            elif event.button == 3:
                self._execute_story_intro_button_action(0)

    def _handle_controls_events(self, event: pygame.event.Event) -> None:
        if event.key in (
            pygame.K_ESCAPE,
            pygame.K_RETURN,
            pygame.K_SPACE,
            pygame.K_BACKSPACE,
            pygame.K_c,
            pygame.K_m
        ):
            self.close_controls_screen()

    def _handle_controls_mouse_events(self, event: pygame.event.Event) -> None:
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            btn_rect = pygame.Rect(SCREEN_WIDTH // 2 - 260, 695, 520, 48)
            if btn_rect.collidepoint(event.pos):
                self.close_controls_screen()

    def _handle_save_slots_events(self, event: pygame.event.Event) -> None:
        if self.confirm_delete_slot is not None:
            if event.key in (pygame.K_s, pygame.K_RETURN):
                ok, msg = self.save_manager.delete_slot(self.confirm_delete_slot, confirmed=True)
                self._invalidate_ui_caches()
                self.player.set_ship_color(self._get_active_ship_color())
                self.ui.notify(msg, COLOR_GREEN if ok else COLOR_RED)
                self.confirm_delete_slot = None
            elif event.key in (pygame.K_n, pygame.K_ESCAPE, pygame.K_BACKSPACE):
                self.confirm_delete_slot = None
                self.ui.notify("Exclusão cancelada.", COLOR_CYAN)
            return

        slot_num = self.slot_cursor_index + 1
        slots = self.save_manager.get_all_slots()
        current_slot_data = slots[self.slot_cursor_index]

        if event.key in (pygame.K_UP, pygame.K_w):
            self.slot_cursor_index = (self.slot_cursor_index - 1) % 3
        elif event.key in (pygame.K_DOWN, pygame.K_s):
            self.slot_cursor_index = (self.slot_cursor_index + 1) % 3
        elif event.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_c):
            if current_slot_data is None:
                self._open_create_save_screen(slot_num)
            else:
                self.save_manager.select_slot(slot_num)
                self.player.set_ship_color(self._get_active_ship_color())
                self.achievement_system.reset_session_trackers()
                self.reading_fragment = None
                self.ui.notify(
                    f"Save {slot_num} ({current_slot_data['player_name']}) selecionado!",
                    COLOR_GREEN
                )
                self.return_to_lobby()
        elif event.key == pygame.K_j:
            if current_slot_data is not None:
                self.save_manager.select_slot(slot_num)
                self.player.set_ship_color(self._get_active_ship_color())
                self.achievement_system.reset_session_trackers()
                self.open_phase_select_screen()
            else:
                self._open_create_save_screen(slot_num)
        elif event.key in (pygame.K_x, pygame.K_DELETE):
            if current_slot_data is not None:
                self.confirm_delete_slot = slot_num
            else:
                self.ui.notify(f"O Save {slot_num} já está vazio.", COLOR_YELLOW)
        elif event.key == pygame.K_l:
            if current_slot_data is not None:
                self.save_manager.select_slot(slot_num)
                self.player.set_ship_color(self._get_active_ship_color())
                self.achievement_system.reset_session_trackers()
                self.shop_opened_from_session = False
                self.previous_menu_state = "SAVE_SLOTS"
                self.state = "SHOP"
        elif event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
            self.close_save_slots_screen()

    def _handle_save_slots_mouse_events(self, event: pygame.event.Event) -> None:
        back_btn = self.ui.get_save_slots_back_button_rect()
        if self.confirm_delete_slot is not None:
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                modal = pygame.Rect(SCREEN_WIDTH // 2 - 280, WINDOW_HEIGHT // 2 - 115, 560, 230)
                if not modal.collidepoint(event.pos):
                    self.confirm_delete_slot = None
                    self.ui.notify("Exclusão cancelada.", COLOR_CYAN)
            return

        slots = self.save_manager.get_all_slots()
        if event.type == pygame.MOUSEMOTION:
            if back_btn.collidepoint(event.pos):
                return
            for i in range(3):
                card_rect = pygame.Rect(80, 112 + i * 186, SCREEN_WIDTH - 160, 166)
                if card_rect.collidepoint(event.pos):
                    self.slot_cursor_index = i
                    break
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if back_btn.collidepoint(event.pos):
                self.close_save_slots_screen()
                return
            for i in range(3):
                card_rect = pygame.Rect(80, 112 + i * 186, SCREEN_WIDTH - 160, 166)
                if card_rect.collidepoint(event.pos):
                    self.slot_cursor_index = i
                    slot_num = i + 1
                    slot_data = slots[i]
                    if slot_data is None:
                        self._open_create_save_screen(slot_num)
                    else:
                        self.save_manager.select_slot(slot_num)
                        self.player.set_ship_color(self._get_active_ship_color())
                        self.achievement_system.reset_session_trackers()
                        self.reading_fragment = None
                        self.ui.notify(
                            f"Save {slot_num} ({slot_data['player_name']}) selecionado!",
                            COLOR_GREEN
                        )
                        self.return_to_lobby()
                    return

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
                self.player.set_ship_color(self._get_active_ship_color())
                self.achievement_system.reset_session_trackers()
                self.return_to_lobby()
        else:
            if len(self.typed_profile_name) < 16 and event.unicode.isprintable():
                self.typed_profile_name += event.unicode

    def _handle_create_save_mouse_events(self, event: pygame.event.Event) -> None:
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            confirm_btn = pygame.Rect(SCREEN_WIDTH // 2 - 170, 415, 340, 48)
            back_btn = pygame.Rect(SCREEN_WIDTH // 2 - 170, 478, 340, 44)
            if confirm_btn.collidepoint(event.pos):
                ok, msg = self.save_manager.create_save(
                    self.create_target_slot, self.typed_profile_name
                )
                self.ui.notify(msg, COLOR_GREEN if ok else COLOR_RED)
                if ok:
                    self.player.set_ship_color(self._get_active_ship_color())
                    self.achievement_system.reset_session_trackers()
                    self.return_to_lobby()
            elif back_btn.collidepoint(event.pos):
                self.state = "SAVE_SLOTS" if self.save_manager.has_any_save() else "MENU"

    def _open_shop_confirm_modal(self, item: Dict[str, Any]) -> bool:
        """Abre o modal pop-up de confirmação hold-to-buy para o item selecionado."""
        if item.get("is_unlocked"):
            label = "Você já possui este item no inventário!" if item.get("type") == "consumable" else "Este item já foi adquirido!"
            self.ui.notify(label, COLOR_YELLOW)
            return False
        if not item.get("requirement_met", True):
            self.ui.notify("Requisito pendente: adquira o Nível 1 primeiro!", COLOR_ORANGE)
            return False

        self.shop_confirm_item = dict(item)
        self.shop_hold_progress = 0.0
        self.shop_hold_mouse_active = False
        self.shop_hold_key_active = False
        self.shop_confirm_button_index = 1
        self.shop_purchase_in_flight = False
        return True

    def _close_shop_confirm_modal(self) -> None:
        """Fecha o modal de confirmação cancelando qualquer progresso sem alterar saldo/inventário."""
        self.shop_confirm_item = None
        self.shop_hold_progress = 0.0
        self.shop_hold_mouse_active = False
        self.shop_hold_key_active = False
        self.shop_purchase_in_flight = False

    def _complete_shop_confirm_purchase(self) -> bool:
        """Executa de forma atômica e com guarda anti-reentrada a compra confirmada no modal."""
        if self.shop_purchase_in_flight or self.shop_confirm_item is None:
            return False
        if not self.save_manager.has_active_save():
            self._close_shop_confirm_modal()
            return False

        self.shop_purchase_in_flight = True
        save_id = int(self.save_manager.active_profile["id"])
        item_key = str(self.shop_confirm_item["key"])
        try:
            ok, msg = self.shop_manager.buy_upgrade(save_id, item_key)
            self.save_manager.refresh_active_profile()
            if ok:
                self._invalidate_ui_caches()
                self.sfx.play_powerup()
                self.ui.notify(msg, COLOR_GREEN)
                unlocked_achs = self.achievement_system.check_shop_achievements(save_id)
                self._sync_and_notify_special_ships()
                self.save_manager.refresh_active_profile()
                self._notify_unlocked_achievements(unlocked_achs)
            else:
                self.ui.notify(msg, COLOR_RED)
            return ok
        finally:
            self._close_shop_confirm_modal()

    def _buy_selected_shop_item(self, save_id: int, items: List[Dict[str, Any]]) -> None:
        chosen = items[self.shop_cursor_index]
        ok, msg = self.shop_manager.buy_upgrade(save_id, chosen["key"])
        self.save_manager.refresh_active_profile()
        if ok:
            self._invalidate_ui_caches()
            self.sfx.play_powerup()
            self.ui.notify(msg, COLOR_GREEN)
            unlocked_achs = self.achievement_system.check_shop_achievements(save_id)
            self._sync_and_notify_special_ships()
            self.save_manager.refresh_active_profile()
            self._notify_unlocked_achievements(unlocked_achs)
        else:
            self.ui.notify(msg, COLOR_RED)

    def _handle_shop_events(self, event: pygame.event.Event) -> None:
        if not self.save_manager.has_active_save():
            self.return_to_lobby()
            return

        if self.shop_confirm_item is not None:
            if event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE):
                self._close_shop_confirm_modal()
            elif event.key in (pygame.K_LEFT, pygame.K_RIGHT, pygame.K_a, pygame.K_d, pygame.K_TAB):
                self.shop_confirm_button_index = 1 - self.shop_confirm_button_index
                self.shop_hold_key_active = False
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                if self.shop_confirm_button_index == 0:
                    self._close_shop_confirm_modal()
                else:
                    coins = int(self.save_manager.active_profile.get("coins", 0))
                    if coins < int(self.shop_confirm_item.get("price", 0)):
                        self.ui.notify("Saldo insuficiente para concluir esta compra!", COLOR_RED)
                    else:
                        self.shop_hold_key_active = True
            return

        save_id = int(self.save_manager.active_profile["id"])
        items = self._get_cached_shop_items(save_id)

        if event.key in (pygame.K_UP, pygame.K_w):
            self.shop_cursor_index = (self.shop_cursor_index - 1) % len(items)
        elif event.key in (pygame.K_DOWN, pygame.K_s):
            self.shop_cursor_index = (self.shop_cursor_index + 1) % len(items)
        elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
            self._open_shop_confirm_modal(items[self.shop_cursor_index])
        elif event.key == pygame.K_r and self.shop_opened_from_session:
            self.resume_match_from_session_shop()
        elif event.key in (pygame.K_ESCAPE, pygame.K_BACKSPACE, pygame.K_m):
            if self.shop_opened_from_session:
                self.state = "GAME_OVER"
            else:
                self.return_to_lobby()

    def _handle_shop_mouse_events(self, event: pygame.event.Event) -> None:
        if not self.save_manager.has_active_save():
            return

        if self.shop_confirm_item is not None:
            modal, cancel_btn, buy_btn = self.ui.get_shop_confirm_modal_rects()
            if event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                self.shop_hold_mouse_active = False
                return
            if event.type == pygame.MOUSEMOTION:
                if cancel_btn.collidepoint(event.pos):
                    self.shop_confirm_button_index = 0
                elif buy_btn.collidepoint(event.pos):
                    self.shop_confirm_button_index = 1
                if self.shop_hold_mouse_active and not buy_btn.collidepoint(event.pos):
                    self.shop_hold_mouse_active = False
                return
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if cancel_btn.collidepoint(event.pos) or not modal.collidepoint(event.pos):
                    self._close_shop_confirm_modal()
                    return
                if buy_btn.collidepoint(event.pos):
                    self.shop_confirm_button_index = 1
                    coins = int(self.save_manager.active_profile.get("coins", 0))
                    if coins < int(self.shop_confirm_item.get("price", 0)):
                        self.ui.notify("Saldo insuficiente para concluir esta compra!", COLOR_RED)
                    else:
                        self.shop_hold_mouse_active = True
                    return
            return

        back_btn = self.ui.get_shop_back_button_rect()
        save_id = int(self.save_manager.active_profile["id"])
        items = self._get_cached_shop_items(save_id)
        total_items = len(items)
        max_visible = 5
        start_idx = max(0, min(self.shop_cursor_index - 2, max(0, total_items - max_visible)))
        visible_count = min(max_visible, total_items - start_idx)

        if event.type == pygame.MOUSEWHEEL:
            self.shop_cursor_index = (self.shop_cursor_index - event.y) % total_items
            return

        if event.type == pygame.MOUSEMOTION:
            if back_btn.collidepoint(event.pos):
                return
            for render_slot in range(visible_count):
                card = pygame.Rect(75, 118 + render_slot * 112, SCREEN_WIDTH - 150, 100)
                if card.collidepoint(event.pos):
                    self.shop_cursor_index = start_idx + render_slot
                    break
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if back_btn.collidepoint(event.pos):
                if self.shop_opened_from_session:
                    self.state = "GAME_OVER"
                else:
                    self.return_to_lobby()
                return

            for render_slot in range(visible_count):
                card = pygame.Rect(75, 118 + render_slot * 112, SCREEN_WIDTH - 150, 100)
                if card.collidepoint(event.pos):
                    self.shop_cursor_index = start_idx + render_slot
                    self._open_shop_confirm_modal(items[self.shop_cursor_index])
                    return

    def _handle_active_gameplay_events(self, event: pygame.event.Event) -> None:
        if event.key in (pygame.K_ESCAPE, pygame.K_p):
            self.pause_gameplay()
        elif event.key in (
            pygame.K_w, pygame.K_a, pygame.K_s, pygame.K_d,
            pygame.K_UP, pygame.K_DOWN, pygame.K_LEFT, pygame.K_RIGHT
        ):
            self.mouse_flight_active = False
        elif event.key == pygame.K_SPACE and self.state != "BOSS_INTRO":
            self._fire_player_weapon()
        elif event.key == pygame.K_q and self.state in ("PLAYING", "BOSS_FIGHT"):
            self._try_trigger_sonic_power()

    def _handle_active_gameplay_mouse_events(self, event: pygame.event.Event) -> None:
        """
        Processa movimentação e disparos da nave pelo mouse durante a partida ativa:
        - Movimento do cursor na área de combate (y <= PLAYFIELD_HEIGHT) ativa a guia da nave.
        - Botão esquerdo (1): disparo da arma principal.
        - Botão direito (3): ativa o Poder Sônico.
        """
        if event.type == pygame.MOUSEMOTION:
            mx, my = event.pos
            if 0 <= my <= PLAYFIELD_HEIGHT:
                self.mouse_target_pos = (float(mx), float(my))
                self.mouse_flight_active = True
        elif event.type == pygame.MOUSEBUTTONDOWN:
            mx, my = event.pos
            if 0 <= my <= PLAYFIELD_HEIGHT:
                self.mouse_target_pos = (float(mx), float(my))
                self.mouse_flight_active = True
            if event.button == 1 and self.state != "BOSS_INTRO":
                self._fire_player_weapon()
            elif event.button == 3 and self.state in ("PLAYING", "BOSS_FIGHT"):
                self._try_trigger_sonic_power()

    def _execute_pause_modal_action(self, index: int) -> None:
        """
        Executa a opção selecionada no Modal de Pausa:
        0 -> Continuar
        1 -> Reiniciar Fase
        2 -> Configurações de Áudio (mantendo retorno para PAUSED)
        3 -> Voltar ao Menu
        """
        if index == 0:
            self.resume_gameplay_from_pause()
        elif index == 1:
            self._commit_partial_session_coins()
            self.start_new_game()
        elif index == 2:
            self.open_audio_settings_screen(origin_state="PAUSED")
        elif index == 3:
            self._commit_partial_session_coins()
            self.return_to_lobby()

    def _handle_paused_events(self, event: pygame.event.Event) -> None:
        if event.key in (pygame.K_UP, pygame.K_w):
            self.pause_cursor_index = (self.pause_cursor_index - 1) % 4
        elif event.key in (pygame.K_DOWN, pygame.K_s):
            self.pause_cursor_index = (self.pause_cursor_index + 1) % 4
        elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
            self._execute_pause_modal_action(self.pause_cursor_index)
        elif event.key in (pygame.K_ESCAPE, pygame.K_p):
            self.resume_gameplay_from_pause()
        elif event.key == pygame.K_r:
            self._execute_pause_modal_action(1)
        elif event.key == pygame.K_m:
            self._execute_pause_modal_action(3)

    def _handle_paused_mouse_events(self, event: pygame.event.Event) -> None:
        btn_rects = self.ui.get_pause_button_rects()
        if event.type == pygame.MOUSEMOTION:
            for idx, r in enumerate(btn_rects):
                if r.collidepoint(event.pos):
                    self.pause_cursor_index = idx
                    break
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for idx, r in enumerate(btn_rects):
                if r.collidepoint(event.pos):
                    self.pause_cursor_index = idx
                    self._execute_pause_modal_action(idx)
                    break

    def _execute_game_over_action(self, index: int) -> None:
        """
        Executa a opção selecionada no Modal de Fim de Jogo:
        0 -> Jogar Novamente (Sem rever Slides)
        1 -> Abrir Loja de Melhorias (Mantém Sessão)
        2 -> Ver Ranking Top 10
        3 -> Encerrar Sessão e Voltar ao Menu Principal
        4 -> Sair do Jogo
        """
        if index == 0:
            self.start_new_game()
        elif index == 1:
            self.open_shop_from_session()
        elif index == 2:
            self.open_high_scores_screen("GAME_OVER")
        elif index == 3:
            self.return_to_lobby()
        elif index == 4:
            self.quit_game()

    def _handle_game_over_events(self, event: pygame.event.Event) -> None:
        if event.key in (pygame.K_UP, pygame.K_w):
            self.game_over_cursor_index = (self.game_over_cursor_index - 1) % 5
        elif event.key in (pygame.K_DOWN, pygame.K_s):
            self.game_over_cursor_index = (self.game_over_cursor_index + 1) % 5
        elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
            self._execute_game_over_action(self.game_over_cursor_index)
        elif event.key == pygame.K_r:
            self._execute_game_over_action(0)
        elif event.key == pygame.K_l:
            self._execute_game_over_action(1)
        elif event.key == pygame.K_h:
            self._execute_game_over_action(2)
        elif event.key == pygame.K_m:
            self._execute_game_over_action(3)
        elif event.key == pygame.K_ESCAPE:
            self._execute_game_over_action(4)

    def _handle_game_over_mouse_events(self, event: pygame.event.Event) -> None:
        btn_rects = self.ui.get_game_over_button_rects()
        if event.type == pygame.MOUSEMOTION:
            for idx, r in enumerate(btn_rects):
                if r.collidepoint(event.pos):
                    self.game_over_cursor_index = idx
                    break
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for idx, r in enumerate(btn_rects):
                if r.collidepoint(event.pos):
                    self.game_over_cursor_index = idx
                    self._execute_game_over_action(idx)
                    break

    def _handle_high_scores_events(self, event: pygame.event.Event) -> None:
        if event.key in (pygame.K_TAB, pygame.K_LEFT, pygame.K_RIGHT, pygame.K_a, pygame.K_d):
            self.ranking_only_active_save = not self.ranking_only_active_save
            self._refresh_ranking_cache()
        elif event.key in (pygame.K_UP, pygame.K_DOWN, pygame.K_w, pygame.K_s):
            self.high_scores_back_hovered = True
        elif event.key in (
            pygame.K_ESCAPE,
            pygame.K_RETURN,
            pygame.K_SPACE,
            pygame.K_BACKSPACE,
            pygame.K_m
        ):
            self.close_high_scores_screen()

    def _handle_high_scores_mouse_events(self, event: pygame.event.Event) -> None:
        back_rect = self.ui.get_high_scores_back_button_rect()
        filter_rect = self.ui.get_high_scores_filter_button_rect()
        if event.type == pygame.MOUSEMOTION:
            self.high_scores_back_hovered = back_rect.collidepoint(event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if back_rect.collidepoint(event.pos):
                self.close_high_scores_screen()
            elif filter_rect.collidepoint(event.pos):
                self.ranking_only_active_save = not self.ranking_only_active_save
                self._refresh_ranking_cache()

    # =========================================================================
    # TRANSIÇÕES DE CHEFE, CONQUISTAS E SIMULAÇÃO
    # =========================================================================

    def _start_boss_encounter(self) -> None:
        self.boss_encounter_triggered = True
        self.boss_fight_hull_damaged = False
        self.achievement_system.on_boss_encounter_started("phase_1_asteroid_boss")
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
            self.achievement_system.flush_pending_stats()
            self.db.claim_boss_reward_idempotent(
                save_id=save_id,
                run_id=self.current_run_id,
                coin_amount=BOSS_REWARD_COINS
            )

            if save_id is not None:
                frag_def, unlocked_achs = self.achievement_system.on_boss_defeated(
                    save_id=save_id,
                    boss_id="phase_1_asteroid_boss",
                    hull_damage_taken=self.boss_fight_hull_damaged
                )
                self.save_manager.refresh_active_profile()
                total_now = (
                    int(self.save_manager.active_profile["coins"]) + self.scoring.session_coins
                )
                unlocked_achs.extend(
                    self.achievement_system.check_coin_balance_achievements(
                        save_id, current_balance=total_now
                    )
                )
                self.save_manager.refresh_active_profile()
                self._notify_unlocked_fragment(frag_def, is_reward=True)
                self._notify_unlocked_achievements(unlocked_achs)
                self._sync_and_notify_special_ships(
                    extra_session_score=self.scoring.total_score,
                    extra_session_distance=self.scoring.distance_meters,
                    boss_defeated_now=True
                )

        self.sfx.play_explosion()
        self._spawn_explosion(
            self.boss.pos, 48, [COLOR_RED, COLOR_ORANGE, COLOR_YELLOW, COLOR_WHITE], 340.0
        )
        self.victory_seq.start(self.boss.pos)
        self.state = "VICTORY"

    def _complete_current_phase_after_victory_sequence(self) -> None:
        if self.save_manager.has_active_save():
            self.achievement_system.flush_pending_stats()
            save_id = int(self.save_manager.active_profile["id"])
            frag_def, unlocked_achs = self.achievement_system.on_phase_officially_completed(
                save_id=save_id,
                phase_id=self.current_phase_id
            )
            self.save_manager.refresh_active_profile()
            self._notify_unlocked_fragment(frag_def, is_reward=True)
            self._notify_unlocked_achievements(unlocked_achs)
            self._sync_and_notify_special_ships(
                extra_session_score=self.scoring.total_score,
                extra_session_distance=self.scoring.distance_meters
            )

        self.boss = None
        self.state = "PLAYING"
        self.ui.notify("Setor limpo! Retomando navegação espacial!", COLOR_CYAN, 2.5)

    def update_simulation(self, dt: float) -> None:
        self.ui.update_notifications(dt)
        self.music_modal.update(dt)

        if self._transition_alpha > 0.0:
            self._transition_alpha = max(0.0, self._transition_alpha - dt * 1150.0)

        if self._shake_timer > 0.0:
            self._shake_timer = max(0.0, self._shake_timer - dt)

        ship_vel = (
            self.player.velocity
            if self.state in self.ACTIVE_SIMULATION_STATES and self.player.alive_status
            else None
        )
        if self.state != "PAUSED":
            self.ui.update_background(dt, ship_velocity=ship_vel)

        if self.state == "STORY_INTRO":
            self.story_intro.update(dt)
            return

        if self.state == "SHOP" and self.shop_confirm_item is not None:
            is_holding = (
                (self.shop_hold_mouse_active or self.shop_hold_key_active)
                and not self.shop_purchase_in_flight
            )
            if is_holding and dt > 0.0:
                self.shop_hold_progress = min(
                    1.0, self.shop_hold_progress + (dt / max(0.1, self.shop_hold_duration))
                )
                if self.shop_hold_progress >= 1.0:
                    self._complete_shop_confirm_purchase()
            elif not is_holding and self.shop_hold_progress > 0.0 and dt > 0.0:
                self.shop_hold_progress = max(0.0, self.shop_hold_progress - dt * 2.8)
            return

        # Enquanto estiver em PAUSED, GAME_OVER ou menus, congela a simulação da partida
        if self.state not in self.ACTIVE_SIMULATION_STATES:
            return

        self.particles = [p for p in self.particles if p.update(dt)]
        self.shockwaves = [sw for sw in self.shockwaves if sw.update(dt)]
        self.floating_texts = [ft for ft in self.floating_texts if ft.update(dt)]
        keys = pygame.key.get_pressed()
        mouse_buttons = pygame.mouse.get_pressed(3)

        if self.state == "BOSS_INTRO":
            if self.player.alive_status:
                self.player.handle_Update(
                    dt,
                    keys,
                    mouse_target=self.mouse_target_pos,
                    mouse_control_active=self.mouse_flight_active
                )
            self.asteroids_group.update(dt)
            self.coins_group.update(dt)
            self.powerups_group.update(dt)
            self.fragments_group.update(dt)

            if self.boss is not None and self.boss_intro.update(dt, self.asteroids_group, self.boss):
                self.boss_fight_hull_damaged = False
                self.achievement_system.on_boss_encounter_started("phase_1_asteroid_boss")
                self.ui.notify("ASTEROID BOSS ENTROU EM COMBATE!", COLOR_RED, 3.0)
                self.state = "BOSS_FIGHT"
            return

        # Disparo contínuo por Barra de Espaço ou Botão Esquerdo do Mouse
        if (keys[pygame.K_SPACE] or mouse_buttons[0]) and self.player.alive_status:
            self._fire_player_weapon()

        if self.player.alive_status:
            pixels_moved = self.player.handle_Update(
                dt,
                keys,
                mouse_target=self.mouse_target_pos,
                mouse_control_active=self.mouse_flight_active
            )
            if self.player.is_thrusting:
                self._thruster_emit_timer += dt
                if self._thruster_emit_timer >= 0.025 and len(self.particles) < self.MAX_PARTICLES:
                    self._thruster_emit_timer = 0.0
                    fwd = self.player.forward_vector
                    right = fwd.rotate(90)
                    for side in (-1, 1):
                        nozzle = self.player.pos - fwd * 18 + right * (side * 6)
                        exhaust_vel = (
                            -fwd * random.uniform(75.0, 140.0)
                            + self.player.velocity * 0.25
                            + right * random.uniform(-18.0, 18.0)
                        )
                        self.particles.append(
                            Particle(
                                nozzle,
                                random.choice([COLOR_ORANGE, COLOR_YELLOW]),
                                radius_range=(1, 2),
                                lifetime_range=(0.14, 0.28),
                                velocity=exhaust_vel,
                                drag=0.92
                            )
                        )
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
        self.fragments_group.update(dt)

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

        if self.save_manager.has_active_save() and self.state == "PLAYING":
            collected_keys = set(
                self.save_manager.active_profile.get("collected_fragments", {}).keys()
            )
            active_frag_keys = {f.fragment_key for f in self.fragments_group}
            new_frag = self.fragment_spawner.try_spawn(
                dt=dt,
                player_pos=self.player.pos,
                phase_id=self.current_phase_id,
                collected_keys=collected_keys,
                active_fragment_keys=active_frag_keys
            )
            if new_frag is not None:
                self.fragments_group.add(new_frag)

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
                    self._spawn_shockwave(self.boss.pos, 150.0, COLOR_RED, duration=0.55, width=4)
                    self._spawn_explosion(
                        self.boss.pos, 28, [COLOR_RED, COLOR_ORANGE, COLOR_YELLOW], 300.0
                    )
                    self._spawn_floating_text(self.boss.pos, "FASE 2!", COLOR_RED, duration=1.2)
                    self._trigger_screen_shake(7.5, 0.35)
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
                self._complete_current_phase_after_victory_sequence()

        if self.save_manager.has_active_save() and self.state in ("PLAYING", "BOSS_FIGHT"):
            save_id = int(self.save_manager.active_profile["id"])
            rt_achs = self.achievement_system.update_realtime_combat_checks(
                dt=dt,
                save_id=save_id,
                player_pos=self.player.pos,
                player_radius=float(self.player.radius),
                player_alive=self.player.alive_status,
                asteroids_group=self.asteroids_group,
                projectiles_group=self.projectiles_group
            )
            effective_coins = (
                int(self.save_manager.active_profile["coins"]) + self.scoring.session_coins
            )
            coin_achs = (
                self.achievement_system.check_coin_balance_achievements(
                    save_id, current_balance=effective_coins
                )
                if effective_coins >= 2500
                else []
            )
            combined_achs = rt_achs + coin_achs
            if combined_achs:
                self._notify_unlocked_achievements(combined_achs)

            # Verificação leve em memória para desbloqueio imediato de Japão (5000 pts) e Rússia (1500m)
            base_total_score = int(self.save_manager.active_profile.get("total_score", 0))
            if (
                not self._session_japan_checked
                and (base_total_score + self.scoring.total_score) >= SHIP_JAPAN_UNLOCK_SCORE
            ):
                self._session_japan_checked = True
                self._sync_and_notify_special_ships(
                    extra_session_score=self.scoring.total_score,
                    extra_session_distance=self.scoring.distance_meters
                )
            if (
                not self._session_russia_checked
                and self.scoring.distance_meters >= SHIP_RUSSIA_UNLOCK_DISTANCE
            ):
                self._session_russia_checked = True
                self._sync_and_notify_special_ships(
                    extra_session_score=self.scoring.total_score,
                    extra_session_distance=self.scoring.distance_meters
                )

    def _check_collectibles_only(self) -> None:
        if not self.player.alive_status:
            return

        for coin_item in list(self.coins_group):
            coin_r = self.player.radius + coin_item.radius
            if (
                not coin_item.collected
                and toroidal_distance_sq(self.player.pos, coin_item.pos) <= (coin_r * coin_r)
            ):
                coin_item.collected = True
                coin_item.kill()
                added = self.scoring.register_coin_pickup(coin_item.value)
                if added > 0:
                    self.sfx.play_coin()
                    self._spawn_explosion(
                        coin_item.pos, 12, [COLOR_GOLD, COLOR_YELLOW, COLOR_WHITE], 150.0
                    )
                    self._spawn_shockwave(coin_item.pos, 30.0, COLOR_GOLD, duration=0.25, width=2)
                    self._spawn_floating_text(coin_item.pos, f"+{added}", COLOR_GOLD, duration=0.75)
                    self.ui.notify(f"+{added} moeda", COLOR_GOLD, 1.8)
                    if self.save_manager.has_active_save():
                        save_id = int(self.save_manager.active_profile["id"])
                        total_now = (
                            int(self.save_manager.active_profile["coins"])
                            + self.scoring.session_coins
                        )
                        if total_now >= 2500:
                            coin_achs = self.achievement_system.check_coin_balance_achievements(
                                save_id, current_balance=total_now
                            )
                            if coin_achs:
                                self._notify_unlocked_achievements(coin_achs)

        for frag_item in list(self.fragments_group):
            frag_r = self.player.radius + frag_item.radius
            if (
                not frag_item.collected
                and toroidal_distance_sq(self.player.pos, frag_item.pos) <= (frag_r * frag_r)
            ):
                frag_item.collected = True
                frag_item.kill()
                if self.save_manager.has_active_save():
                    save_id = int(self.save_manager.active_profile["id"])
                    frag_def, unlocked_achs = self.achievement_system.collect_or_award_fragment(
                        save_id=save_id,
                        fragment_key=frag_item.fragment_key,
                        expected_method="space_pickup"
                    )
                    if frag_def is not None:
                        self._spawn_explosion(
                            frag_item.pos, 18, [COLOR_CYAN, COLOR_GOLD, COLOR_WHITE], 180.0
                        )
                        self.save_manager.active_profile.setdefault(
                            "collected_fragments", {}
                        )[frag_item.fragment_key] = "now"
                        self._notify_unlocked_fragment(frag_def, is_reward=False)
                        self._notify_unlocked_achievements(unlocked_achs)
                        self._sync_and_notify_special_ships(
                            extra_session_score=self.scoring.total_score,
                            extra_session_distance=self.scoring.distance_meters
                        )

        for p_item in list(self.powerups_group):
            if getattr(p_item, "collected", False):
                continue
            p_r = self.player.radius + p_item.radius
            if toroidal_distance_sq(self.player.pos, p_item.pos) <= (p_r * p_r):
                self._apply_collected_powerup(p_item)

    def _apply_collected_powerup(self, item: PowerUp) -> bool:
        if item is None or getattr(item, "collected", False):
            return False

        item.collected = True
        item.kill()

        self.sfx.play_powerup()
        item_color = item.info.get("color", COLOR_CYAN) if hasattr(item, "info") else COLOR_CYAN
        self._spawn_explosion(item.pos, 18, [item_color, COLOR_WHITE], 160.0)
        self._spawn_shockwave(item.pos, 46.0, item_color, duration=0.34, width=2)
        sym = item.info.get("symbol", "UP") if hasattr(item, "info") else "UP"
        self._spawn_floating_text(item.pos, f"POWER {sym}!", item_color, duration=0.95)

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
        if (
            self.player.extra_life.is_invulnerable
            or self.player.shield.is_post_impact_invulnerable
        ):
            return

        if self.player.shield.absorb_impact():
            self.sfx.play_shield_hit()
            self._spawn_explosion(
                self.player.pos, 22, [COLOR_CYAN, COLOR_WHITE, COLOR_YELLOW], 320.0
            )
            self._spawn_shockwave(self.player.pos, 58.0, COLOR_CYAN, duration=0.32, width=3)
            self._trigger_screen_shake(5.5, 0.22)
            rem = self.player.shield.charges
            self.ui.notify(
                f"ESCUDO ABSORVEU {reason_label}! (Cargas restantes: {rem})",
                COLOR_YELLOW,
                2.5
            )
            return

        if self.state == "BOSS_FIGHT":
            self.boss_fight_hull_damaged = True
            self.achievement_system.on_player_hull_damaged_in_boss_fight()

        save_id = (
            int(self.save_manager.active_profile["id"])
            if self.save_manager.has_active_save()
            else None
        )
        if self.player.extra_life.try_consume_on_fatal_hit(db=self.db, save_id=save_id):
            if save_id is not None and self.save_manager.active_profile is not None:
                self.save_manager.active_profile["extra_life"] = 0
            self.sfx.play_extra_life()
            self._spawn_explosion(
                self.player.pos, 32, [COLOR_GREEN, COLOR_YELLOW, COLOR_WHITE], 340.0
            )
            self._spawn_shockwave(self.player.pos, 82.0, COLOR_GREEN, duration=0.45, width=3)
            self._spawn_floating_text(self.player.pos, "VIDA EXTRA!", COLOR_GREEN, duration=1.1)
            self._trigger_screen_shake(6.5, 0.28)
            self.ui.notify("VIDA EXTRA UTILIZADA! (2s Invulnerável)", COLOR_GREEN, 3.0)
            return

        self._trigger_game_over()

    def _check_collisions(self) -> None:
        save_id = (
            int(self.save_manager.active_profile["id"])
            if self.save_manager.has_active_save()
            else None
        )

        live_asteroids = [
            a for a in self.asteroids_group
            if not getattr(a, "is_destroyed", False) and not getattr(a, "dissolving", False)
        ]

        for proj in list(self.projectiles_group):
            if proj.has_hit:
                continue
            p_pos = proj.pos
            p_prev = proj.prev_pos
            p_rad = proj.radius

            for ast in live_asteroids:
                if ast.is_destroyed:
                    continue

                col_radius = p_rad + ast.radius
                hit = check_segment_circle_collision(p_prev, p_pos, ast.pos, col_radius)
                if not hit:
                    if (
                        p_pos.x < col_radius
                        or p_pos.x > SCREEN_WIDTH - col_radius
                        or p_pos.y < col_radius
                        or p_pos.y > SCREEN_HEIGHT - col_radius
                    ):
                        hit = toroidal_distance_sq(p_pos, ast.pos) <= (col_radius * col_radius)

                if hit:
                    proj.has_hit = True
                    proj.kill()
                    if DEBUG_COLLISIONS:
                        print(f"[CCD] Projétil atingiu asteroide {ast.category}!")
                    hit_achs = self.achievement_system.on_player_projectile_hit_target(
                        save_id, proj
                    )
                    if self._destroy_asteroid_entity(ast, by_player_weapon=True):
                        self.sfx.play_explosion()
                    if hit_achs:
                        self._notify_unlocked_achievements(hit_achs)
                    break

        for proj in list(self.projectiles_group):
            if proj.has_hit:
                continue
            p_pos = proj.pos
            p_prev = proj.prev_pos
            p_rad = proj.radius
            for ufo in list(self.ufos_group):
                if getattr(ufo, "is_destroyed", False):
                    continue
                col_r = p_rad + ufo.radius
                hit = check_segment_circle_collision(p_prev, p_pos, ufo.pos, col_r)
                if not hit and (
                    p_pos.x < col_r
                    or p_pos.x > SCREEN_WIDTH - col_r
                    or p_pos.y < col_r
                    or p_pos.y > SCREEN_HEIGHT - col_r
                ):
                    hit = toroidal_distance_sq(p_pos, ufo.pos) <= (col_r * col_r)
                if hit:
                    proj.has_hit = True
                    proj.kill()
                    hit_achs = self.achievement_system.on_player_projectile_hit_target(
                        save_id, proj
                    )
                    self._destroy_ufo_entity_by_player(ufo)
                    if hit_achs:
                        self._notify_unlocked_achievements(hit_achs)
                    break

        if self.state == "BOSS_FIGHT" and self.boss is not None and not self.boss.defeated:
            b_pos = self.boss.pos
            b_rad = self.boss.radius
            for proj in list(self.projectiles_group):
                if proj.has_hit:
                    continue
                col_r = proj.radius + b_rad
                if check_segment_circle_collision(proj.prev_pos, proj.pos, b_pos, col_r):
                    proj.has_hit = True
                    proj.kill()
                    hit_achs = self.achievement_system.on_player_projectile_hit_target(
                        save_id, proj
                    )
                    if self.boss.take_projectile_damage(proj):
                        self.achievement_system.on_boss_damaged(
                            "projectile", BOSS_PROJECTILE_DAMAGE
                        )
                        self._spawn_explosion(
                            proj.pos, 8, [COLOR_ORANGE, COLOR_YELLOW, COLOR_WHITE], 170.0
                        )
                    if hit_achs:
                        self._notify_unlocked_achievements(hit_achs)

        if not self.player.alive_status:
            return

        self._check_collectibles_only()

        pl_pos = self.player.pos
        pl_rad = self.player.radius

        for e_proj in list(self.enemy_projectiles_group):
            if e_proj.has_hit:
                continue
            col_r = pl_rad + e_proj.radius
            if check_segment_circle_collision(e_proj.prev_pos, e_proj.pos, pl_pos, col_r):
                e_proj.has_hit = True
                e_proj.kill()
                self._handle_hostile_hit_on_player("TIRO DE OVNI")
                if not self.player.alive_status:
                    return
                break

        for debris in list(self.boss_debris_group):
            if debris.has_hit:
                continue
            col_r = pl_rad + debris.radius
            if check_segment_circle_collision(debris.prev_pos, debris.pos, pl_pos, col_r):
                debris.has_hit = True
                debris.kill()
                self._handle_hostile_hit_on_player("DETRITO DO BOSS")
                if not self.player.alive_status:
                    return
                break

        for ast in live_asteroids:
            if ast.is_destroyed:
                continue
            collision_dist = (pl_rad + ast.radius) * 0.85
            if toroidal_distance_sq(pl_pos, ast.pos) <= (collision_dist * collision_dist):
                ast.is_destroyed = True
                ast.kill()
                self._spawn_explosion(ast.pos, 14, [COLOR_ORANGE, COLOR_YELLOW, COLOR_WHITE])
                self.sfx.play_explosion()
                for frag in ast.split(avoid_pos=pl_pos):
                    self.asteroids_group.add(frag)
                self._handle_hostile_hit_on_player("IMPACTO DE ASTEROIDE")
                if not self.player.alive_status:
                    return
                break

        for ufo in list(self.ufos_group):
            if getattr(ufo, "is_destroyed", False):
                continue
            col_dist = (pl_rad + ufo.radius) * 0.85
            if toroidal_distance_sq(pl_pos, ufo.pos) <= (col_dist * col_dist):
                had_active_shield = (
                    self.player.shield.charges > 0
                    and not self.player.extra_life.is_invulnerable
                    and not self.player.shield.is_post_impact_invulnerable
                )
                self._handle_hostile_hit_on_player("COLISÃO COM OVNI")
                if had_active_shield and self.player.alive_status:
                    self._destroy_ufo_entity_by_player(
                        ufo,
                        by_shield_ram=True,
                        player_survived=True
                    )
                else:
                    ufo.is_destroyed = True
                    ufo.kill()
                    self._spawn_explosion(
                        ufo.pos, 18, [COLOR_PURPLE, COLOR_CYAN, COLOR_WHITE], 240.0
                    )
                if not self.player.alive_status:
                    return
                break

        if self.state == "BOSS_FIGHT" and self.boss is not None and not self.boss.defeated:
            if pl_pos.distance_to(self.boss.pos) <= (pl_rad + self.boss.radius) * 0.88:
                push_dir = pl_pos - self.boss.pos
                if push_dir.length_squared() == 0:
                    push_dir = pygame.Vector2(0, 1)
                push_unit = push_dir.normalize()
                pushed_pos = self.boss.pos + push_unit * (pl_rad + self.boss.radius + 28)
                self.player.pos.x = max(pl_rad, min(SCREEN_WIDTH - pl_rad, pushed_pos.x))
                self.player.pos.y = max(pl_rad, min(PLAYFIELD_HEIGHT - pl_rad, pushed_pos.y))
                self.player.velocity = push_unit * 220.0
                self._handle_hostile_hit_on_player("COLISÃO COM O BOSS")

    def _trigger_game_over(self) -> None:
        self.player.alive_status = False
        self.mouse_flight_active = False
        self.sfx.play_explosion()
        self._spawn_explosion(
            self.player.pos, 38, [COLOR_RED, COLOR_ORANGE, COLOR_YELLOW, COLOR_WHITE]
        )

        self.achievement_system.flush_pending_stats()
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

        if save_id is not None:
            coin_achs = self.achievement_system.check_coin_balance_achievements(save_id)
            self._notify_unlocked_achievements(coin_achs)
            self._sync_and_notify_special_ships()

        self.save_manager.refresh_active_profile()
        if self.is_new_record:
            self.high_score = final_score

        self.game_over_cursor_index = 0
        self.state = "GAME_OVER"

    def render(self) -> None:
        scene_surface = self._scene_surface
        self.ui.draw_background(scene_surface)

        if self.state == "MENU":
            self.ui.draw_main_menu(
                scene_surface,
                self.save_manager.active_profile,
                self.menu_index,
                self.MENU_OPTIONS,
                pressed_index=self.menu_pressed_index
            )

        elif self.state == "PLAY_MENU":
            self.ui.draw_submenu_screen(
                scene_surface,
                "JOGAR",
                "★  SELECIONE COMO DESEJA INICIAR SUA MISSÃO  ★",
                self.save_manager.active_profile,
                self.get_play_menu_items(),
                self.play_menu_index,
                pressed_index=self.play_menu_pressed_index
            )

        elif self.state == "SETTINGS_MENU":
            self.ui.draw_submenu_screen(
                scene_surface,
                "CONFIGURAÇÕES",
                "★  AJUSTES, PROGRESSO E PERSONALIZAÇÃO DO PILOTO  ★",
                self.save_manager.active_profile,
                self.get_settings_menu_items(),
                self.settings_menu_index,
                pressed_index=self.settings_menu_pressed_index
            )

        elif self.state == "SHIP_CUSTOMIZATION":
            self.ui.draw_ship_customization_screen(
                scene_surface,
                self.save_manager.active_profile,
                self.ship_color_cursor_index
            )

        elif self.state == "AUDIO_SETTINGS":
            self.ui.draw_audio_settings_screen(
                scene_surface,
                self.audio_settings,
                self.audio_cursor_index
            )

        elif self.state == "COLLECTION":
            profile = self.save_manager.active_profile
            if profile:
                ach_view, frag_view = self._get_cached_collection_views(int(profile["id"]))
            else:
                ach_view, frag_view = [], []
            self.ui.draw_fragments_and_achievements_screen(
                scene_surface,
                profile,
                self.collection_tab,
                self.collection_cursor_index,
                ach_view,
                frag_view,
                self.reading_fragment,
                fragment_scroll_y=self.fragment_scroll_y
            )

        elif self.state == "CREDITS":
            self.ui.draw_credits_screen(scene_surface)

        elif self.state == "PHASE_SELECT":
            self.ui.draw_phase_select_screen(
                scene_surface,
                self.campaign_manager.get_available_phases(),
                self.campaign_manager.selected_phase_index,
                self.save_manager.active_profile,
                selected_button_index=self.phase_select_button_index
            )

        elif self.state == "STORY_INTRO":
            self.ui.draw_story_intro_screen(
                scene_surface,
                self.story_intro,
                selected_button_index=self.story_intro_button_index
            )

        elif self.state == "CONTROLS":
            self.ui.draw_controls_screen(scene_surface)

        elif self.state == "SAVE_SLOTS":
            self.ui.draw_save_slots_screen(
                scene_surface,
                self._get_cached_slots(),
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
                items = self._get_cached_shop_items(int(profile["id"]))
                self.ui.draw_shop_screen(
                    scene_surface,
                    profile,
                    items,
                    self.shop_cursor_index,
                    return_to_session=self.shop_opened_from_session,
                    confirm_item=self.shop_confirm_item,
                    hold_progress=self.shop_hold_progress,
                    confirm_button_index=self.shop_confirm_button_index,
                    is_holding_buy=(self.shop_hold_mouse_active or self.shop_hold_key_active)
                )

        elif self.state in (*self.ACTIVE_SIMULATION_STATES, "PAUSED", "GAME_OVER"):
            scene_surface.set_clip(pygame.Rect(0, 0, SCREEN_WIDTH, PLAYFIELD_HEIGHT))

            self.asteroids_group.draw(scene_surface)
            self.coins_group.draw(scene_surface)
            self.fragments_group.draw(scene_surface)
            self.powerups_group.draw(scene_surface)
            self.ufos_group.draw(scene_surface)
            self.enemy_projectiles_group.draw(scene_surface)
            for e_proj in self.enemy_projectiles_group:
                if len(e_proj.trail) >= 2:
                    pygame.draw.lines(scene_surface, COLOR_PURPLE, False, e_proj.trail, 2)

            for debris in self.boss_debris_group:
                for t_pos in debris.trail:
                    pygame.draw.rect(
                        scene_surface,
                        COLOR_ORANGE,
                        (round(t_pos.x) - 2, round(t_pos.y) - 2, 4, 4)
                    )
            self.boss_debris_group.draw(scene_surface)

            if self.boss is not None and not self.boss.defeated:
                if self.boss.is_charging_attack:
                    charge_r = int(self.boss.radius + 10 + 4 * math.sin(pygame.time.get_ticks() * 0.03))
                    pygame.draw.circle(
                        scene_surface,
                        COLOR_ORANGE if self.boss.phase == 1 else COLOR_RED,
                        (round(self.boss.pos.x), round(self.boss.pos.y)),
                        charge_r,
                        2
                    )
                scene_surface.blit(self.boss.image, self.boss.rect)

            trail_col = COLOR_CYAN if self.player.weapon.level >= WeaponSystem.LEVEL_DOUBLE else COLOR_BLUE
            for proj in self.projectiles_group:
                if len(proj.trail) >= 2:
                    pygame.draw.lines(scene_surface, trail_col, False, proj.trail, 2)
            self.projectiles_group.draw(scene_surface)

            if self.player.alive_status:
                scene_surface.blit(self.player.image, self.player.rect)
                self.player.draw_shield(scene_surface)

            for sw in self.shockwaves:
                sw.draw(scene_surface)

            for p in self.particles:
                p.draw(scene_surface)

            for ft in self.floating_texts:
                ft.draw(scene_surface)

            scene_surface.set_clip(None)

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
                self.ui.draw_pause_overlay(scene_surface, self.pause_cursor_index)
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
                    is_new_record=self.is_new_record,
                    selected_button_index=self.game_over_cursor_index
                )

        elif self.state == "HIGH_SCORES":
            if self.ranking_only_active_save and self.save_manager.has_active_save():
                p = self.save_manager.active_profile
                label = f"Apenas Save {p['slot_number']} ({p['player_name']})"
            else:
                label = "Ranking Geral (Todos os Perfis)"
            self.ui.draw_high_scores(
                scene_surface,
                self.top_scores_cache,
                label,
                back_button_hovered=self.high_scores_back_hovered
            )

        if self.state in self.LOBBY_GROUP_STATES and self.previous_menu_state != "PAUSED":
            self.ui.draw_music_credit_modal(scene_surface, self.music_modal)

        if self.state != self._last_rendered_state:
            major_states = ("MENU", "PHASE_SELECT", "STORY_INTRO", "PLAYING", "GAME_OVER")
            if self.state in major_states or self._last_rendered_state in major_states:
                self._transition_alpha = 185.0
            self._last_rendered_state = self.state

        if self._transition_alpha > 1.0:
            self._fade_surface.set_alpha(int(self._transition_alpha))
            scene_surface.blit(self._fade_surface, (0, 0))

        shake_x, shake_y = (
            self.boss_intro.screen_shake_offset if self.state == "BOSS_INTRO" else (0, 0)
        )
        if self._shake_timer > 0.0 and self.state in self.ACTIVE_SIMULATION_STATES:
            ratio = self._shake_timer / max(0.001, self._shake_duration)
            amp = max(1, int(round(self._shake_intensity * ratio)))
            shake_x += random.randint(-amp, amp)
            shake_y += random.randint(-amp, amp)

        self.screen.fill((0, 0, 0))
        self.screen.blit(scene_surface, (shake_x, shake_y))
        pygame.display.flip()

    def run(self) -> None:
        while True:
            dt = self.clock.tick(FPS) / 1000.0
            dt = min(dt, 0.05)
            self.handle_events()
            self.update_simulation(dt)
            self.render()

    def quit_game(self) -> None:
        self.achievement_system.flush_pending_stats()
        if self.state in (*self.ACTIVE_SIMULATION_STATES, "PAUSED"):
            self._commit_partial_session_coins()
        pygame.quit()
        sys.exit(0)


def run_game() -> None:
    """Inicializa e executa a instância principal do jogo."""
    game = AsteroidsGame()
    game.run()