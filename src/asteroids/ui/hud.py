"""
Módulo de Interface Gráfica (UI):
Menu Principal Dinâmico, Seleção de Fases, Introdução Narrativa,
Seção 'Fragmentos & Conquistas' (com Leitor de Fragmentos), Seção 'Configurações',
Seção 'Personalizar Nave', Seção 'Créditos', Gerenciador de Saves, Loja,
HUD com Footer Dedicado de Status, Modal de Pausa, Modal de Fim de Jogo e Notificações.
"""

from collections import deque
import math
import random
from typing import List, Dict, Any, Optional, Deque, Tuple
import pygame
from asteroids.core.settings import (
    SCREEN_WIDTH,
    SCREEN_HEIGHT,
    PLAYFIELD_HEIGHT,
    HUD_FOOTER_HEIGHT,
    WINDOW_HEIGHT,
    SHIP_COLOR_OPTIONS,
    DEFAULT_SHIP_COLOR_KEY,
    FREE_SHIP_COLOR_KEYS,
    COLOR_BG,
    COLOR_WHITE,
    COLOR_GRAY,
    COLOR_DARK_GRAY,
    COLOR_CYAN,
    COLOR_YELLOW,
    COLOR_GOLD,
    COLOR_GREEN,
    COLOR_RED,
    COLOR_CRIMSON,
    COLOR_ORANGE,
    COLOR_PURPLE
)
from asteroids.core.asset_manager import AssetManager
from asteroids.core.audio_settings import AudioSettings
from asteroids.entities.shield import ShieldSystem
from asteroids.entities.weapon import WeaponSystem
from asteroids.entities.extra_life import ExtraLifeSystem
from asteroids.entities.sonic_power import SonicPowerSystem
from asteroids.entities.boss import AsteroidBoss
from asteroids.systems.campaign_manager import CampaignPhase
from asteroids.ui.story_intro import StoryIntroController, wrap_text_lines
from asteroids.ui.music_notification import MusicCreditModal


class Notification:
    """Banner temporário não-bloqueante exibido durante a partida, menus ou loja."""

    def __init__(self, text: str, color: tuple, duration: float = 2.8) -> None:
        self.text = text
        self.color = color
        self.duration = duration
        self.age = 0.0

    def update(self, dt: float) -> bool:
        self.age += dt
        return self.age < self.duration


class UIManager:
    """Gerencia fontes, fila de notificações, botões padronizados e renderização de todas as telas."""

    MAX_SIMULTANEOUS_NOTIFICATIONS = 3

    PAUSE_BUTTON_LABELS = [
        "Continuar",
        "Reiniciar Fase",
        "Configurações de Áudio",
        "Voltar ao Menu"
    ]

    GAME_OVER_BUTTON_LABELS = [
        "Jogar Novamente",
        "Loja de Melhorias",
        "Rankings",
        "Voltar ao Menu",
        "Sair do Jogo"
    ]

    def __init__(self) -> None:
        pygame.font.init()
        self.font_title = pygame.font.SysFont("consolas", 38, bold=True)
        self.font_subtitle = pygame.font.SysFont("consolas", 21, bold=True)
        self.font_hud = pygame.font.SysFont("consolas", 18, bold=True)
        self.font_story = pygame.font.SysFont("consolas", 18, bold=True)
        self.font_body = pygame.font.SysFont("consolas", 16)
        self.font_small = pygame.font.SysFont("consolas", 14)

        # Estrelas em 3 camadas de profundidade para paralaxe sutil e cintilação retrô
        # Formato: [x, y, radius, base_brightness, twinkle_phase, layer]
        self.stars = [
            [
                float(random.randint(0, SCREEN_WIDTH)),
                float(random.randint(0, WINDOW_HEIGHT)),
                1 if layer < 3 else 2,
                random.randint(85, 145) if layer == 1 else (random.randint(145, 200) if layer == 2 else random.randint(200, 245)),
                random.uniform(0.0, math.pi * 2.0),
                layer
            ]
            for layer in ([1] * 60 + [2] * 45 + [3] * 25)
        ]
        self._bg_time: float = 0.0
        self.notifications: List[Notification] = []
        self.notification_queue: Deque[Notification] = deque()

        # Overlays pré-alocados (evita alocar superfícies SRCALPHA 1000x750 por frame)
        self._pause_overlay = pygame.Surface((SCREEN_WIDTH, PLAYFIELD_HEIGHT), pygame.SRCALPHA)
        self._pause_overlay.fill((6, 9, 18, 205))
        self._game_over_overlay = pygame.Surface((SCREEN_WIDTH, PLAYFIELD_HEIGHT), pygame.SRCALPHA)
        self._game_over_overlay.fill((12, 6, 14, 215))
        self._delete_modal_overlay = pygame.Surface((SCREEN_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
        self._delete_modal_overlay.fill((10, 5, 10, 215))
        self._fragment_modal_overlay = pygame.Surface((SCREEN_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
        self._fragment_modal_overlay.fill((6, 8, 16, 230))
        self.last_fragment_max_scroll: int = 0
        self.last_fragment_scrollbar_track: Optional[pygame.Rect] = None
        self.last_fragment_scrollbar_thumb: Optional[pygame.Rect] = None

    def notify(self, text: str, color: tuple = COLOR_GREEN, duration: float = 2.8) -> None:
        for active_n in self.notifications:
            if active_n.text == text:
                return
        for queued_n in self.notification_queue:
            if queued_n.text == text:
                return

        new_notif = Notification(text, color, duration)
        if len(self.notifications) < self.MAX_SIMULTANEOUS_NOTIFICATIONS:
            self.notifications.append(new_notif)
        else:
            self.notification_queue.append(new_notif)

    def update_notifications(self, dt: float) -> None:
        self.notifications = [n for n in self.notifications if n.update(dt)]
        while (
            len(self.notifications) < self.MAX_SIMULTANEOUS_NOTIFICATIONS
            and self.notification_queue
        ):
            self.notifications.append(self.notification_queue.popleft())

    def update_background(
        self,
        dt: float,
        ship_velocity: Optional[pygame.Vector2] = None
    ) -> None:
        """Atualiza paralaxe sutil em 3 camadas e fase de cintilação das estrelas."""
        if dt <= 0.0:
            return
        self._bg_time += dt
        vx = ship_velocity.x if ship_velocity is not None else 0.0
        vy = ship_velocity.y if ship_velocity is not None else 18.0
        for star in self.stars:
            layer = star[5]
            parallax = 0.035 * layer if ship_velocity is not None else 0.25 * layer
            star[0] = (star[0] - vx * parallax * dt) % SCREEN_WIDTH
            star[1] = (star[1] - vy * parallax * dt) % WINDOW_HEIGHT

    def draw_background(self, surface: pygame.Surface) -> None:
        surface.fill(COLOR_BG)
        t = self._bg_time
        for x, y, radius, base_brightness, phase, layer in self.stars:
            twinkle = 1.0 + 0.16 * math.sin(t * (1.8 + layer * 0.7) + phase)
            b = max(40, min(255, int(base_brightness * twinkle)))
            star_size = radius * 2
            star_color = (b, b, min(255, b + 18))
            pygame.draw.rect(surface, star_color, (int(x), int(y), star_size, star_size))

    def draw_notifications(self, surface: pygame.Surface, start_y: int = 116) -> None:
        for idx, notif in enumerate(self.notifications):
            banner_surf = self.font_hud.render(f"★ {notif.text} ★", True, notif.color)
            banner_rect = banner_surf.get_rect(center=(SCREEN_WIDTH // 2, start_y + idx * 25))
            bg_rect = banner_rect.inflate(20, 6)
            pygame.draw.rect(surface, (10, 14, 26), bg_rect, border_radius=4)
            pygame.draw.rect(surface, notif.color, bg_rect, width=1, border_radius=4)
            surface.blit(banner_surf, banner_rect)

    # =========================================================================
    # COMPONENTES VISUAIS COMPARTILHADOS (MOLDURAS E BOTÕES PADRONIZADOS)
    # =========================================================================

    @staticmethod
    def _draw_retro_corner_brackets(
        surface: pygame.Surface,
        rect: pygame.Rect,
        color: tuple = COLOR_GOLD,
        corner_len: int = 18,
        thickness: int = 3
    ) -> None:
        """Desenha cantoneiras em pixel art nos 4 cantos de um painel ou modal."""
        for cx, cy, dx, dy in (
            (rect.left + 8, rect.top + 8, 1, 1),
            (rect.right - 8, rect.top + 8, -1, 1),
            (rect.left + 8, rect.bottom - 8, 1, -1),
            (rect.right - 8, rect.bottom - 8, -1, -1)
        ):
            pygame.draw.line(surface, color, (cx, cy), (cx + dx * corner_len, cy), thickness)
            pygame.draw.line(surface, color, (cx, cy), (cx, cy + dy * corner_len), thickness)

    def _render_fitted_text(
        self,
        text: str,
        color: Tuple[int, int, int],
        max_width: int,
        preferred_font: Optional[pygame.font.Font] = None
    ) -> pygame.Surface:
        """
        Renderiza um texto garantindo que nunca ultrapasse 'max_width',
        reduzindo gradualmente a fonte apenas se necessário.
        """
        font_order = [
            preferred_font or self.font_subtitle,
            self.font_hud,
            self.font_body,
            self.font_small
        ]
        for font in font_order:
            surf = font.render(text, True, color)
            if surf.get_width() <= max_width:
                return surf
        return self.font_small.render(text, True, color)

    def _draw_retro_button(
        self,
        surface: pygame.Surface,
        rect: pygame.Rect,
        label: str,
        is_selected: bool = False,
        is_pressed: bool = False,
        variant: str = "default",
        preferred_font: Optional[pygame.font.Font] = None
    ) -> None:
        """
        Componente compartilhado para todos os botões interativos do jogo:
        - Centraliza o texto horizontal e verticalmente com verificação de largura.
        - Padroniza sombra pixel art, indicador lateral LED e estados normal/hover/pressed.
        - Variantes: 'default', 'primary', 'danger'.
        """
        is_danger = variant == "danger"
        is_primary = variant == "primary"

        if is_pressed:
            bg_col = (44, 78, 62) if not is_danger else (75, 24, 34)
            border_col = COLOR_WHITE
            txt_col = COLOR_WHITE
            accent_col = COLOR_GOLD
            draw_rect = rect.move(0, 2)
        elif is_selected:
            if is_danger:
                bg_col = (48, 18, 28)
                border_col = COLOR_RED
                txt_col = COLOR_RED
                accent_col = COLOR_RED
            elif is_primary:
                bg_col = (20, 50, 38)
                border_col = COLOR_GREEN
                txt_col = COLOR_GREEN
                accent_col = COLOR_GREEN
            else:
                bg_col = (24, 36, 62)
                border_col = COLOR_GOLD
                txt_col = COLOR_YELLOW
                accent_col = COLOR_GOLD
            draw_rect = rect
        else:
            bg_col = (16, 22, 38) if not is_danger else (24, 14, 22)
            border_col = (46, 60, 88) if not is_danger else (80, 32, 42)
            txt_col = (
                COLOR_GREEN
                if is_primary
                else (COLOR_WHITE if not is_danger else (235, 165, 165))
            )
            accent_col = COLOR_CYAN if is_primary else (65, 80, 110)
            draw_rect = rect

        shadow_rect = rect.move(0, 3)
        pygame.draw.rect(surface, (5, 7, 14), shadow_rect, border_radius=8)
        pygame.draw.rect(surface, bg_col, draw_rect, border_radius=8)
        pygame.draw.rect(
            surface,
            border_col,
            draw_rect,
            width=2 if is_selected else 1,
            border_radius=8
        )

        led_h = max(12, draw_rect.height - 18)
        led_rect = pygame.Rect(
            draw_rect.x + 8,
            draw_rect.centery - led_h // 2,
            5,
            led_h
        )
        pygame.draw.rect(surface, accent_col, led_rect, border_radius=2)

        display_str = f">>  {label}  <<" if is_selected else label
        lbl_surf = self._render_fitted_text(
            display_str,
            txt_col,
            max_width=draw_rect.width - 36,
            preferred_font=preferred_font or self.font_subtitle
        )
        surface.blit(lbl_surf, lbl_surf.get_rect(center=draw_rect.center))

    # =========================================================================
    # SEÇÃO: PERSONALIZAR NAVE (6 CORES CLÁSSICAS + 6 NAVES ESPECIAIS)
    # =========================================================================

    @staticmethod
    def get_ship_color_card_rects() -> List[pygame.Rect]:
        rects: List[pygame.Rect] = []
        count = max(1, len(SHIP_COLOR_OPTIONS))
        cols = 6
        card_w = 144
        card_h = 188
        gap_x = 12
        gap_y = 14
        total_w = cols * card_w + (cols - 1) * gap_x
        start_x = (SCREEN_WIDTH - total_w) // 2
        start_y = 156
        for idx in range(count):
            row = idx // cols
            col = idx % cols
            rects.append(
                pygame.Rect(
                    start_x + col * (card_w + gap_x),
                    start_y + row * (card_h + gap_y),
                    card_w,
                    card_h
                )
            )
        return rects

    @staticmethod
    def get_ship_customization_back_button_rect() -> pygame.Rect:
        return pygame.Rect(SCREEN_WIDTH // 2 - 160, 680, 320, 46)

    @staticmethod
    def _format_ship_requirement_text(
        opt: Dict[str, Any], active_profile: Optional[Dict[str, Any]]
    ) -> str:
        u_type = opt.get("unlock_type", "free")
        if u_type == "free":
            return "A pintura altera exclusivamente o visual da nave, mantendo velocidade, hitbox e armas."
        if u_type == "total_score":
            curr = int(active_profile.get("total_score", 0)) if active_profile else 0
            target = int(opt.get("unlock_target", 5000))
            return f"Requisito: Somar {target:,} pontos acumulados (Atual: {curr:,}/{target:,}).".replace(",", ".")
        if u_type == "distance":
            curr_d = float(active_profile.get("max_distance", 0.0)) if active_profile else 0.0
            target_d = float(opt.get("unlock_target", 1500.0))
            return f"Requisito: Atingir {target_d:0.0f}m de distância (Recorde: {curr_d:0.1f}m / {target_d:0.0f}m)."
        if u_type == "all_fragments":
            curr_f = len(active_profile.get("collected_fragments", {})) if active_profile else 0
            target_f = int(opt.get("unlock_target", 5))
            return f"Requisito: Coletar todos os {target_f} fragmentos narrativos (Atual: {curr_f}/{target_f})."
        if u_type == "boss_defeat":
            curr_b = int(active_profile.get("total_bosses", 0)) if active_profile else 0
            return f"Requisito: Derrotar o Asteroid Boss ao menos 1 vez (Derrotados: {curr_b})."
        if u_type == "shop":
            return "Requisito: Comprar na Loja de Melhoria por 10.000 moedas."
        return str(opt.get("unlock_desc", ""))

    def draw_ship_customization_screen(
        self,
        surface: pygame.Surface,
        active_profile: Optional[Dict[str, Any]],
        selected_index: int
    ) -> None:
        title_surf = self.font_title.render("HANGAR — PERSONALIZAR NAVE", True, COLOR_CYAN)
        surface.blit(title_surf, title_surf.get_rect(center=(SCREEN_WIDTH // 2, 46)))

        sub_surf = self.font_body.render(
            "Escolha entre as cores clássicas e as naves especiais desbloqueáveis:",
            True,
            COLOR_GRAY
        )
        surface.blit(sub_surf, sub_surf.get_rect(center=(SCREEN_WIDTH // 2, 86)))

        equipped_key = (
            active_profile.get("ship_color", DEFAULT_SHIP_COLOR_KEY)
            if active_profile
            else DEFAULT_SHIP_COLOR_KEY
        )
        unlocked_ships = (
            set(active_profile.get("unlocked_ships", FREE_SHIP_COLOR_KEYS))
            if active_profile
            else set(FREE_SHIP_COLOR_KEYS)
        )

        if active_profile:
            unlocked_count = sum(1 for o in SHIP_COLOR_OPTIONS if o["key"] in unlocked_ships)
            prof_txt = (
                f"SAVE ATIVO: Slot {active_profile['slot_number']} ({active_profile['player_name']})   |   "
                f"NAVES DESBLOQUEADAS: {unlocked_count}/{len(SHIP_COLOR_OPTIONS)}"
            )
            p_surf = self.font_hud.render(prof_txt, True, COLOR_GOLD)
            surface.blit(p_surf, p_surf.get_rect(center=(SCREEN_WIDTH // 2, 122)))

        assets = AssetManager.get_instance()
        card_rects = self.get_ship_color_card_rects()

        for idx, opt in enumerate(SHIP_COLOR_OPTIONS):
            card = card_rects[idx]
            is_cursor = idx == selected_index
            is_unlocked = opt["key"] in unlocked_ships
            is_equipped = is_unlocked and (opt["key"] == equipped_key)
            accent_rgb = opt["preview_rgb"]

            if not is_unlocked:
                bg_col = (26, 18, 28) if is_cursor else (12, 12, 20)
                border_col = COLOR_ORANGE if is_cursor else (56, 40, 50)
            else:
                bg_col = (24, 34, 58) if is_cursor else ((18, 26, 42) if is_equipped else (12, 16, 28))
                border_col = COLOR_GOLD if is_cursor else (COLOR_GREEN if is_equipped else COLOR_DARK_GRAY)
            border_w = 3 if (is_cursor or is_equipped) else 2

            pygame.draw.rect(surface, bg_col, card, border_radius=10)
            pygame.draw.rect(surface, border_col, card, width=border_w, border_radius=10)

            preview_box = pygame.Rect(card.x + 16, card.y + 12, card.width - 32, 86)
            pygame.draw.rect(surface, (8, 10, 18), preview_box, border_radius=8)
            pygame.draw.rect(
                surface,
                accent_rgb if is_unlocked else COLOR_DARK_GRAY,
                preview_box,
                width=1,
                border_radius=8
            )

            ship_surf = assets.get_ship_sprite(opt["key"], target_diameter=62)
            if ship_surf is not None:
                draw_ship = ship_surf
                if not is_unlocked:
                    draw_ship = ship_surf.copy()
                    draw_ship.set_alpha(95)
                s_rect = draw_ship.get_rect(center=preview_box.center)
                surface.blit(draw_ship, s_rect)

            swatch_rect = pygame.Rect(card.centerx - 22, preview_box.bottom + 8, 44, 6)
            pygame.draw.rect(
                surface,
                accent_rgb if is_unlocked else COLOR_DARK_GRAY,
                swatch_rect,
                border_radius=3
            )

            name_col = (
                COLOR_GOLD
                if (is_cursor and is_unlocked)
                else (COLOR_WHITE if is_unlocked else COLOR_GRAY)
            )
            name_surf = self._render_fitted_text(
                opt["name"], name_col, max_width=card.width - 14, preferred_font=self.font_small
            )
            surface.blit(name_surf, name_surf.get_rect(center=(card.centerx, preview_box.bottom + 32)))

            if not is_unlocked:
                st_txt = "BLOQUEADA"
                st_col = COLOR_RED if is_cursor else COLOR_ORANGE
            elif is_equipped:
                st_txt = "EQUIPADA"
                st_col = COLOR_GREEN
            elif is_cursor:
                st_txt = "EQUIPAR"
                st_col = COLOR_YELLOW
            else:
                st_txt = "DISPONÍVEL"
                st_col = COLOR_GRAY

            st_surf = self.font_small.render(st_txt, True, st_col)
            surface.blit(st_surf, st_surf.get_rect(center=(card.centerx, card.bottom - 18)))

        info_panel = pygame.Rect(SCREEN_WIDTH // 2 - 420, 562, 840, 96)
        pygame.draw.rect(surface, (15, 20, 34), info_panel, border_radius=8)
        pygame.draw.rect(surface, COLOR_DARK_GRAY, info_panel, width=2, border_radius=8)

        sel_opt = SHIP_COLOR_OPTIONS[max(0, min(selected_index, len(SHIP_COLOR_OPTIONS) - 1))]
        sel_unlocked = sel_opt["key"] in unlocked_ships
        status_tag = "DESBLOQUEADA" if sel_unlocked else "BLOQUEADA"
        i1_col = COLOR_CYAN if sel_unlocked else COLOR_ORANGE
        i1 = self.font_hud.render(
            f"Nave em foco: {sel_opt['name']}  [{status_tag}]",
            True,
            i1_col
        )
        req_text = (
            "Pressione Enter ou clique no card para equipar esta nave."
            if sel_unlocked
            else self._format_ship_requirement_text(sel_opt, active_profile)
        )
        i2 = self._render_fitted_text(
            req_text,
            COLOR_WHITE if not sel_unlocked else COLOR_GRAY,
            max_width=info_panel.width - 36,
            preferred_font=self.font_small
        )
        surface.blit(i1, i1.get_rect(center=(SCREEN_WIDTH // 2, info_panel.y + 30)))
        surface.blit(i2, i2.get_rect(center=(SCREEN_WIDTH // 2, info_panel.y + 64)))

        back_btn = self.get_ship_customization_back_button_rect()
        self._draw_retro_button(
            surface,
            back_btn,
            "Voltar",
            is_selected=False,
            variant="primary"
        )
        self.draw_notifications(surface, start_y=746)

    # =========================================================================
    # SEÇÃO: FRAGMENTOS & CONQUISTAS
    # =========================================================================

    @staticmethod
    def get_collection_back_button_rect() -> pygame.Rect:
        return pygame.Rect(SCREEN_WIDTH // 2 - 150, 726, 300, 44)

    @staticmethod
    def get_fragment_reader_rects() -> Tuple[pygame.Rect, pygame.Rect, pygame.Rect]:
        """Retorna (modal, text_area, close_btn) do modal de leitura de fragmentos."""
        modal = pygame.Rect(60, 75, SCREEN_WIDTH - 120, 700)
        close_btn = pygame.Rect(SCREEN_WIDTH // 2 - 160, modal.bottom - 58, 320, 42)
        text_area = pygame.Rect(
            modal.x + 28,
            modal.y + 114,
            modal.width - 56,
            close_btn.top - (modal.y + 128)
        )
        return modal, text_area, close_btn

    def draw_fragments_and_achievements_screen(
        self,
        surface: pygame.Surface,
        active_profile: Optional[Dict[str, Any]],
        active_tab: int,
        cursor_index: int,
        achievements_list: List[Dict[str, Any]],
        fragments_list: List[Dict[str, Any]],
        reading_fragment: Optional[Dict[str, Any]] = None,
        fragment_scroll_y: int = 0
    ) -> None:
        title_surf = self.font_title.render("FRAGMENTOS & CONQUISTAS", True, COLOR_CYAN)
        surface.blit(title_surf, title_surf.get_rect(center=(SCREEN_WIDTH // 2, 46)))

        if active_profile is None:
            warn_box = pygame.Rect(SCREEN_WIDTH // 2 - 320, 260, 640, 180)
            pygame.draw.rect(surface, (22, 18, 34), warn_box, border_radius=10)
            pygame.draw.rect(surface, COLOR_YELLOW, warn_box, width=2, border_radius=10)
            w1 = self.font_subtitle.render("NENHUM SAVE SELECIONADO", True, COLOR_YELLOW)
            w2 = self.font_body.render(
                "Selecione ou crie um perfil em 'Selecionar Save' para consultar",
                True,
                COLOR_WHITE
            )
            w3 = self.font_body.render(
                "suas conquistas e fragmentos narrativos desbloqueados.",
                True,
                COLOR_WHITE
            )
            surface.blit(w1, w1.get_rect(center=(SCREEN_WIDTH // 2, warn_box.y + 45)))
            surface.blit(w2, w2.get_rect(center=(SCREEN_WIDTH // 2, warn_box.y + 95)))
            surface.blit(w3, w3.get_rect(center=(SCREEN_WIDTH // 2, warn_box.y + 125)))
            return

        unlocked_ach_count = sum(1 for a in achievements_list if a["is_unlocked"])
        collected_frag_count = sum(1 for f in fragments_list if f["is_collected"])

        prof_str = (
            f"SAVE ATIVO: Slot {active_profile['slot_number']} ({active_profile['player_name']})  |  "
            f"CONQUISTAS: {unlocked_ach_count}/{len(achievements_list)}  |  "
            f"FRAGMENTOS: {collected_frag_count}/{len(fragments_list)}"
        )
        p_surf = self.font_small.render(prof_str, True, COLOR_GOLD)
        surface.blit(p_surf, p_surf.get_rect(center=(SCREEN_WIDTH // 2, 82)))

        tab0_rect = pygame.Rect(SCREEN_WIDTH // 2 - 290, 104, 275, 38)
        tab1_rect = pygame.Rect(SCREEN_WIDTH // 2 + 15, 104, 275, 38)

        pygame.draw.rect(
            surface,
            (24, 42, 64) if active_tab == 0 else (14, 18, 30),
            tab0_rect,
            border_radius=6
        )
        pygame.draw.rect(
            surface,
            COLOR_GOLD if active_tab == 0 else COLOR_DARK_GRAY,
            tab0_rect,
            width=2,
            border_radius=6
        )
        t0_lbl = self.font_hud.render(
            "Conquistas", True, COLOR_GOLD if active_tab == 0 else COLOR_GRAY
        )
        surface.blit(t0_lbl, t0_lbl.get_rect(center=tab0_rect.center))

        pygame.draw.rect(
            surface,
            (24, 42, 64) if active_tab == 1 else (14, 18, 30),
            tab1_rect,
            border_radius=6
        )
        pygame.draw.rect(
            surface,
            COLOR_CYAN if active_tab == 1 else COLOR_DARK_GRAY,
            tab1_rect,
            width=2,
            border_radius=6
        )
        t1_lbl = self.font_hud.render(
            "Fragmentos de História", True, COLOR_CYAN if active_tab == 1 else COLOR_GRAY
        )
        surface.blit(t1_lbl, t1_lbl.get_rect(center=tab1_rect.center))

        if active_tab == 0:
            max_visible = 5
            total_ach = len(achievements_list)
            start_idx = max(0, min(cursor_index - 2, max(0, total_ach - max_visible)))
            end_idx = min(total_ach, start_idx + max_visible)
            visible_slice = achievements_list[start_idx:end_idx]

            for render_slot, ach in enumerate(visible_slice):
                actual_idx = start_idx + render_slot
                is_sel = actual_idx == cursor_index
                is_unlocked = ach["is_unlocked"]
                card = pygame.Rect(70, 156 + render_slot * 108, SCREEN_WIDTH - 140, 96)
                bg = (22, 32, 50) if is_sel else ((16, 24, 36) if is_unlocked else (12, 14, 22))
                border = COLOR_GOLD if is_sel else (COLOR_GREEN if is_unlocked else COLOR_DARK_GRAY)

                pygame.draw.rect(surface, bg, card, border_radius=8)
                pygame.draw.rect(surface, border, card, width=2, border_radius=8)

                icon_rect = pygame.Rect(card.x + 16, card.y + 19, 54, 58)
                pygame.draw.rect(
                    surface,
                    (32, 48, 36) if is_unlocked else (22, 24, 34),
                    icon_rect,
                    border_radius=6
                )
                pygame.draw.rect(
                    surface,
                    COLOR_GOLD if is_unlocked else COLOR_DARK_GRAY,
                    icon_rect,
                    width=2,
                    border_radius=6
                )
                sym_surf = self.font_subtitle.render(
                    "OK" if is_unlocked else "??",
                    True,
                    COLOR_GOLD if is_unlocked else COLOR_GRAY
                )
                surface.blit(sym_surf, sym_surf.get_rect(center=icon_rect.center))

                name_col = COLOR_GOLD if is_unlocked else COLOR_GRAY
                surface.blit(
                    self.font_subtitle.render(ach["name"], True, name_col),
                    (card.x + 84, card.y + 12)
                )

                desc_surf = self._render_fitted_text(
                    ach["description"],
                    COLOR_WHITE if is_unlocked else COLOR_GRAY,
                    max_width=card.width - 280,
                    preferred_font=self.font_body
                )
                surface.blit(desc_surf, (card.x + 84, card.y + 42))

                cat_label = ach.get("category", "")
                prog_str = f"Progresso: {ach['progress_text']}   |   {cat_label}"
                surface.blit(
                    self.font_small.render(prog_str, True, COLOR_CYAN),
                    (card.x + 84, card.y + 68)
                )

                if is_unlocked:
                    status_str = "DESBLOQUEADA"
                    date_str = f"Em: {str(ach['unlocked_at'])[:16]}" if ach.get("unlocked_at") else ""
                    st_col = COLOR_GREEN
                else:
                    status_str = "BLOQUEADA"
                    date_str = ""
                    st_col = COLOR_RED

                st_surf = self.font_hud.render(status_str, True, st_col)
                surface.blit(st_surf, st_surf.get_rect(topright=(card.right - 20, card.y + 14)))
                if date_str:
                    d_surf = self.font_small.render(date_str, True, COLOR_GRAY)
                    surface.blit(d_surf, d_surf.get_rect(topright=(card.right - 20, card.y + 68)))

            page_info = f"Exibindo {cursor_index + 1} de {total_ach}"
            p_info_surf = self.font_small.render(page_info, True, COLOR_GRAY)
            surface.blit(p_info_surf, p_info_surf.get_rect(midleft=(70, 748)))

        else:
            for idx, frag in enumerate(fragments_list):
                is_sel = idx == cursor_index
                is_col = frag["is_collected"]
                card = pygame.Rect(70, 156 + idx * 108, SCREEN_WIDTH - 140, 96)
                bg = (24, 30, 52) if is_sel else ((16, 22, 38) if is_col else (12, 14, 22))
                border = COLOR_CYAN if is_sel else (COLOR_GOLD if is_col else COLOR_DARK_GRAY)

                pygame.draw.rect(surface, bg, card, border_radius=8)
                pygame.draw.rect(surface, border, card, width=2, border_radius=8)

                title_col = COLOR_WHITE if is_col else COLOR_GRAY
                surface.blit(
                    self.font_subtitle.render(f"{frag['order']:02d}. {frag['title']}", True, title_col),
                    (card.x + 20, card.y + 14)
                )

                origin_str = f"Origem: {frag['phase_label']} — {frag['sector']} ({frag['category']})"
                surface.blit(
                    self.font_small.render(origin_str, True, COLOR_CYAN if is_col else COLOR_GRAY),
                    (card.x + 20, card.y + 44)
                )

                hint_str = (
                    "Selecionar para ler o registro completo."
                    if is_col
                    else f"Pista: {frag['unlock_condition']}"
                )
                surface.blit(
                    self.font_small.render(hint_str, True, COLOR_YELLOW if is_col else COLOR_GRAY),
                    (card.x + 20, card.y + 68)
                )

                st_label = "LER REGISTRO" if is_col else "DESCONHECIDO"
                st_col = COLOR_GREEN if is_col else COLOR_RED
                st_surf = self.font_hud.render(st_label, True, st_col)
                surface.blit(st_surf, st_surf.get_rect(topright=(card.right - 20, card.y + 16)))

        back_btn = self.get_collection_back_button_rect()
        self._draw_retro_button(
            surface,
            back_btn,
            "Voltar",
            is_selected=False,
            variant="primary"
        )

        if reading_fragment is not None:
            surface.blit(self._fragment_modal_overlay, (0, 0))

            modal, text_area, close_btn = self.get_fragment_reader_rects()
            pygame.draw.rect(surface, (16, 22, 38), modal, border_radius=12)
            pygame.draw.rect(surface, COLOR_GOLD, modal, width=3, border_radius=12)
            self._draw_retro_corner_brackets(surface, modal, COLOR_CYAN, corner_len=16)

            m_title = self._render_fitted_text(
                reading_fragment["real_title"],
                COLOR_GOLD,
                max_width=modal.width - 56,
                preferred_font=self.font_subtitle
            )
            surface.blit(m_title, (modal.x + 28, modal.y + 22))

            m_meta_line1 = (
                f"{reading_fragment['phase_label']}  |  {reading_fragment['sector']}  |  "
                f"{reading_fragment['category']}"
            )
            m_meta1_surf = self._render_fitted_text(
                m_meta_line1,
                COLOR_CYAN,
                max_width=modal.width - 56,
                preferred_font=self.font_small
            )
            surface.blit(m_meta1_surf, (modal.x + 28, modal.y + 54))

            collected_str = f"Coletado em: {str(reading_fragment['collected_at'])[:16]}"
            m_meta2_surf = self._render_fitted_text(
                collected_str,
                COLOR_GRAY,
                max_width=modal.width - 56,
                preferred_font=self.font_small
            )
            surface.blit(m_meta2_surf, (modal.x + 28, modal.y + 76))

            pygame.draw.line(
                surface, COLOR_DARK_GRAY, (modal.x + 28, modal.y + 102), (modal.right - 28, modal.y + 102), 2
            )

            # Quebra em parágrafos (suporta '\n\n' ou texto corrido) com fonte maior para leitura confortável
            raw_text = str(reading_fragment.get("narrative_text", ""))
            paragraphs = [p.strip() for p in raw_text.split("\n\n") if p.strip()]
            if not paragraphs:
                paragraphs = [raw_text]

            line_height = 28
            paragraph_gap = 10
            wrap_width = text_area.width - 24

            layout_lines: List[Tuple[int, str]] = []
            y_cursor = 0
            for p_idx, para in enumerate(paragraphs):
                wrapped = wrap_text_lines(para.replace("\n", " "), self.font_story, wrap_width)
                for line in wrapped:
                    layout_lines.append((y_cursor, line))
                    y_cursor += line_height
                if p_idx < len(paragraphs) - 1:
                    y_cursor += paragraph_gap

            total_content_h = y_cursor
            max_scroll = max(0, total_content_h - text_area.height)
            self.last_fragment_max_scroll = max_scroll
            scroll_offset = max(0, min(int(fragment_scroll_y), max_scroll))

            prev_clip = surface.get_clip()
            surface.set_clip(text_area)
            for rel_y, line in layout_lines:
                draw_y = text_area.y + rel_y - scroll_offset
                if draw_y + line_height >= text_area.top and draw_y <= text_area.bottom:
                    surface.blit(
                        self.font_story.render(line, True, COLOR_WHITE),
                        (text_area.x, draw_y)
                    )
            surface.set_clip(prev_clip)

            if max_scroll > 0:
                track_rect = pygame.Rect(text_area.right - 10, text_area.top, 8, text_area.height)
                pygame.draw.rect(surface, (28, 38, 60), track_rect, border_radius=4)
                pygame.draw.rect(surface, COLOR_DARK_GRAY, track_rect, width=1, border_radius=4)
                thumb_h = max(36, int(text_area.height * (text_area.height / float(total_content_h))))
                thumb_travel = max(1, text_area.height - thumb_h)
                thumb_y = text_area.top + int((scroll_offset / float(max_scroll)) * thumb_travel)
                thumb_rect = pygame.Rect(text_area.right - 10, thumb_y, 8, thumb_h)
                pygame.draw.rect(surface, COLOR_CYAN, thumb_rect, border_radius=4)
                self.last_fragment_scrollbar_track = track_rect
                self.last_fragment_scrollbar_thumb = thumb_rect
            else:
                self.last_fragment_scrollbar_track = None
                self.last_fragment_scrollbar_thumb = None

            self._draw_retro_button(
                surface,
                close_btn,
                "Fechar Leitura",
                is_selected=True,
                variant="primary"
            )
        else:
            self.last_fragment_max_scroll = 0
            self.last_fragment_scrollbar_track = None
            self.last_fragment_scrollbar_thumb = None

        self.draw_notifications(surface, start_y=690)

    # =========================================================================
    # SEÇÃO: CRÉDITOS
    # =========================================================================

    def draw_credits_screen(self, surface: pygame.Surface) -> None:
        title_surf = self.font_title.render("CRÉDITOS", True, COLOR_GOLD)
        surface.blit(title_surf, title_surf.get_rect(center=(SCREEN_WIDTH // 2, 105)))

        panel = pygame.Rect(SCREEN_WIDTH // 2 - 310, 175, 620, 420)
        pygame.draw.rect(surface, (16, 22, 38), panel, border_radius=12)
        pygame.draw.rect(surface, COLOR_CYAN, panel, width=3, border_radius=12)
        self._draw_retro_corner_brackets(surface, panel, COLOR_GOLD, corner_len=18)

        c_header = self.font_subtitle.render("CRIADOR", True, COLOR_CYAN)
        surface.blit(c_header, c_header.get_rect(center=(SCREEN_WIDTH // 2, panel.y + 65)))

        c_name = self.font_title.render("Arthur Felipe", True, COLOR_GOLD)
        surface.blit(c_name, c_name.get_rect(center=(SCREEN_WIDTH // 2, panel.y + 115)))

        pygame.draw.line(
            surface,
            COLOR_DARK_GRAY,
            (panel.x + 70, panel.y + 175),
            (panel.right - 70, panel.y + 175),
            2
        )

        t_header = self.font_subtitle.render("TESTADORES", True, COLOR_CYAN)
        surface.blit(t_header, t_header.get_rect(center=(SCREEN_WIDTH // 2, panel.y + 225)))

        testers = ["Saymon", "Kevy Alves"]
        for idx, tester_name in enumerate(testers):
            t_surf = self.font_subtitle.render(f"• {tester_name}", True, COLOR_WHITE)
            surface.blit(
                t_surf,
                t_surf.get_rect(center=(SCREEN_WIDTH // 2, panel.y + 278 + idx * 46))
            )

        btn_rect = pygame.Rect(SCREEN_WIDTH // 2 - 250, 650, 500, 48)
        self._draw_retro_button(
            surface,
            btn_rect,
            "Voltar",
            is_selected=True,
            variant="primary"
        )

    # =========================================================================
    # SELEÇÃO DE FASES DA CAMPANHA E INTRODUÇÃO NARRATIVA (7 SLIDES)
    # =========================================================================

    @staticmethod
    def get_phase_select_button_rects() -> List[pygame.Rect]:
        btn_w = 560
        start_x = (SCREEN_WIDTH - btn_w) // 2
        start_btn = pygame.Rect(start_x, 646, btn_w, 46)
        back_btn = pygame.Rect(start_x, 704, btn_w, 44)
        return [start_btn, back_btn]

    def draw_phase_select_screen(
        self,
        surface: pygame.Surface,
        phases: List[CampaignPhase],
        selected_index: int,
        active_profile: Optional[Dict[str, Any]],
        selected_button_index: int = 0
    ) -> None:
        title_surf = self.font_title.render("SELEÇÃO DE MISSÃO — CAMPANHA", True, COLOR_CYAN)
        surface.blit(title_surf, title_surf.get_rect(center=(SCREEN_WIDTH // 2, 52)))

        if active_profile:
            prof_str = (
                f"PILOTO ATIVO: Save {active_profile['slot_number']} ({active_profile['player_name']})  |  "
                f"MOEDAS: {active_profile['coins']}  |  RECORDE: {active_profile['high_score']} pts"
            )
            p_surf = self.font_small.render(prof_str, True, COLOR_GOLD)
            surface.blit(p_surf, p_surf.get_rect(center=(SCREEN_WIDTH // 2, 90)))

        if not phases:
            empty_surf = self.font_subtitle.render("Nenhuma fase disponível.", True, COLOR_RED)
            surface.blit(empty_surf, empty_surf.get_rect(center=(SCREEN_WIDTH // 2, 390)))
            return

        phase = phases[max(0, min(selected_index, len(phases) - 1))]

        card_rect = pygame.Rect(SCREEN_WIDTH // 2 - 330, 118, 660, 508)
        pygame.draw.rect(surface, (16, 22, 38), card_rect, border_radius=12)
        pygame.draw.rect(surface, COLOR_CYAN, card_rect, width=3, border_radius=12)
        self._draw_retro_corner_brackets(surface, card_rect, COLOR_GOLD, corner_len=16)

        cover_box = pygame.Rect(card_rect.x + 30, card_rect.y + 22, card_rect.width - 60, 345)
        pygame.draw.rect(surface, (8, 10, 18), cover_box, border_radius=8)

        assets = AssetManager.get_instance()
        cover_surf, err_msg = assets.get_campaign_image(
            phase.cover_image_path,
            max_width=cover_box.width - 12,
            max_height=cover_box.height - 12
        )

        if cover_surf is not None:
            img_rect = cover_surf.get_rect(center=cover_box.center)
            surface.blit(cover_surf, img_rect)
            pygame.draw.rect(surface, COLOR_GOLD, img_rect.inflate(6, 6), width=2, border_radius=4)
        else:
            pygame.draw.rect(surface, COLOR_RED, cover_box, width=2, border_radius=8)
            err_title = self.font_hud.render("ERRO: IMAGEM DE CAPA AUSENTE", True, COLOR_RED)
            surface.blit(err_title, err_title.get_rect(center=(cover_box.centerx, cover_box.centery - 20)))
            if err_msg:
                wrapped_err = wrap_text_lines(err_msg, self.font_small, cover_box.width - 40)
                for i, line in enumerate(wrapped_err[:3]):
                    e_surf = self.font_small.render(line, True, COLOR_WHITE)
                    surface.blit(
                        e_surf,
                        e_surf.get_rect(center=(cover_box.centerx, cover_box.centery + 15 + i * 20))
                    )

        phase_title_surf = self.font_title.render(phase.title, True, COLOR_GOLD)
        surface.blit(
            phase_title_surf,
            phase_title_surf.get_rect(center=(SCREEN_WIDTH // 2, cover_box.bottom + 38))
        )

        sub_surf = self.font_body.render(phase.subtitle, True, COLOR_WHITE)
        surface.blit(
            sub_surf,
            sub_surf.get_rect(center=(SCREEN_WIDTH // 2, cover_box.bottom + 76))
        )

        completed_flag = bool(active_profile and active_profile.get("phases_completed", 0) > 0)
        status_txt = (
            f"MISSÃO CONCLUÍDA — {len(phase.slides)} SLIDES DE INTRODUÇÃO"
            if completed_flag
            else f"MISSÃO DISPONÍVEL — {len(phase.slides)} SLIDES DE INTRODUÇÃO"
        )
        status_badge = self.font_hud.render(status_txt, True, COLOR_GREEN)
        surface.blit(
            status_badge,
            status_badge.get_rect(center=(SCREEN_WIDTH // 2, cover_box.bottom + 110))
        )

        btn_rects = self.get_phase_select_button_rects()
        self._draw_retro_button(
            surface,
            btn_rects[0],
            f"Iniciar Missão: {phase.title}",
            is_selected=(selected_button_index == 0),
            variant="primary"
        )
        self._draw_retro_button(
            surface,
            btn_rects[1],
            "Voltar",
            is_selected=(selected_button_index == 1),
            variant="default"
        )

    @staticmethod
    def get_story_intro_button_rects() -> List[pygame.Rect]:
        """
        Retorna os 4 botões da barra inferior da tela de slides:
        0: Slide Anterior | 1: Próximo Slide / Iniciar Partida | 2: Pular Slide | 3: Voltar ao Menu
        """
        btn_w = 208
        btn_h = 44
        gap = 16
        total_w = btn_w * 4 + gap * 3  # 880px (alinhado com x=60..940)
        start_x = (SCREEN_WIDTH - total_w) // 2
        y = 750
        return [
            pygame.Rect(start_x + idx * (btn_w + gap), y, btn_w, btn_h)
            for idx in range(4)
        ]

    def draw_story_intro_screen(
        self,
        surface: pygame.Surface,
        story_controller: StoryIntroController,
        selected_button_index: int = 1
    ) -> None:
        phase = story_controller.phase
        slide = story_controller.current_slide
        if phase is None or slide is None:
            return

        header_rect = pygame.Rect(60, 26, SCREEN_WIDTH - 120, 40)
        pygame.draw.rect(surface, (16, 20, 34), header_rect, border_radius=6)
        pygame.draw.rect(surface, COLOR_DARK_GRAY, header_rect, width=1, border_radius=6)

        h_left = self.font_hud.render(f"CAMPANHA: {phase.title}", True, COLOR_CYAN)
        surface.blit(h_left, (header_rect.x + 18, header_rect.y + 10))

        prog_str = f"SLIDE {story_controller.progress_label}"
        h_right = self.font_hud.render(prog_str, True, COLOR_GOLD)
        surface.blit(h_right, h_right.get_rect(midright=(header_rect.right - 18, header_rect.centery)))

        img_frame = pygame.Rect(60, 80, SCREEN_WIDTH - 120, 465)
        pygame.draw.rect(surface, (6, 8, 14), img_frame, border_radius=8)
        pygame.draw.rect(surface, COLOR_CYAN, img_frame, width=2, border_radius=8)

        assets = AssetManager.get_instance()
        slide_surf, err_msg = assets.get_campaign_image(
            slide.image_path,
            max_width=img_frame.width - 16,
            max_height=img_frame.height - 16
        )

        if slide_surf is not None:
            s_rect = slide_surf.get_rect(center=img_frame.center)
            surface.blit(slide_surf, s_rect)
            pygame.draw.rect(surface, COLOR_DARK_GRAY, s_rect.inflate(4, 4), width=1)
        else:
            pygame.draw.rect(surface, COLOR_RED, img_frame, width=2, border_radius=8)
            err_title = self.font_subtitle.render(
                f"ERRO AO CARREGAR SLIDE {story_controller.progress_label}",
                True,
                COLOR_RED
            )
            surface.blit(err_title, err_title.get_rect(center=(img_frame.centerx, img_frame.centery - 25)))
            if err_msg:
                wrapped_err = wrap_text_lines(err_msg, self.font_body, img_frame.width - 50)
                for i, line in enumerate(wrapped_err[:3]):
                    e_surf = self.font_body.render(line, True, COLOR_WHITE)
                    surface.blit(
                        e_surf,
                        e_surf.get_rect(center=(img_frame.centerx, img_frame.centery + 15 + i * 24))
                    )

        if story_controller.transition_alpha > 0:
            fade_surf = pygame.Surface((img_frame.width - 4, img_frame.height - 4), pygame.SRCALPHA)
            fade_surf.fill((10, 12, 22, story_controller.transition_alpha))
            surface.blit(fade_surf, (img_frame.x + 2, img_frame.y + 2))

        caption_box = pygame.Rect(60, 560, SCREEN_WIDTH - 120, 175)
        pygame.draw.rect(surface, (14, 18, 30), caption_box, border_radius=10)
        pygame.draw.rect(surface, COLOR_GOLD, caption_box, width=2, border_radius=10)

        margin_x = 28
        max_text_width = caption_box.width - (margin_x * 2)
        wrapped_lines = wrap_text_lines(slide.text, self.font_story, max_text_width)

        line_spacing = 26 if len(wrapped_lines) >= 5 else 28
        total_text_h = len(wrapped_lines) * line_spacing
        start_y = caption_box.y + max(14, (caption_box.height - total_text_h) // 2)

        for idx, line in enumerate(wrapped_lines):
            line_surf = self.font_story.render(line, True, COLOR_WHITE)
            surface.blit(line_surf, (caption_box.x + margin_x, start_y + idx * line_spacing))

        is_first = story_controller.current_index <= 0
        is_last = (story_controller.current_index + 1) >= story_controller.total_slides
        action_label = "Iniciar Partida" if is_last else "Próximo Slide"
        btn_rects = self.get_story_intro_button_rects()

        buttons_spec = [
            ("Slide Anterior", "default"),
            (action_label, "primary" if is_last else "default"),
            ("Pular Slide", "default"),
            ("Voltar ao Menu", "danger")
        ]
        for idx, (label, variant) in enumerate(buttons_spec):
            is_sel = idx == selected_button_index
            if idx == 0 and is_first and not is_sel:
                # Visual suavizado quando não há slide anterior disponível
                r = btn_rects[idx]
                pygame.draw.rect(surface, (12, 16, 28), r, border_radius=8)
                pygame.draw.rect(surface, (36, 44, 62), r, width=1, border_radius=8)
                lbl_s = self._render_fitted_text(
                    label, COLOR_DARK_GRAY, max_width=r.width - 24, preferred_font=self.font_hud
                )
                surface.blit(lbl_s, lbl_s.get_rect(center=r.center))
                continue

            self._draw_retro_button(
                surface,
                btn_rects[idx],
                label,
                is_selected=is_sel,
                variant=variant,
                preferred_font=self.font_hud
            )

    # =========================================================================
    # BARRA DE VIDA E CINEMÁTICAS DO ASTEROID BOSS
    # =========================================================================

    def draw_boss_health_bar(self, surface: pygame.Surface, boss: AsteroidBoss) -> None:
        bar_width = 520
        bar_height = 20
        x = (SCREEN_WIDTH - bar_width) // 2
        y = 66

        phase_txt = " — FASE 2 (FÚRIA)" if boss.phase == 2 else ""
        label_str = f"{boss.name}{phase_txt}  |  HP: {boss.health} / {boss.max_health}"
        label_color = COLOR_RED if boss.phase == 2 else COLOR_ORANGE
        label_surf = self.font_hud.render(label_str, True, label_color)
        surface.blit(label_surf, label_surf.get_rect(center=(SCREEN_WIDTH // 2, y - 13)))

        bg_rect = pygame.Rect(x, y, bar_width, bar_height)
        pygame.draw.rect(surface, (28, 16, 24), bg_rect, border_radius=5)

        fill_w = int(bar_width * boss.health_ratio)
        if fill_w > 0:
            fill_color = COLOR_CRIMSON if boss.phase == 2 else COLOR_RED
            fill_rect = pygame.Rect(x, y, fill_w, bar_height)
            pygame.draw.rect(surface, fill_color, fill_rect, border_radius=5)

        pygame.draw.rect(surface, COLOR_WHITE, bg_rect, width=2, border_radius=5)

    def draw_boss_intro_overlay(
        self, surface: pygame.Surface, intro_phase: int, elapsed: float
    ) -> None:
        pulse = (math.sin(elapsed * 10.0) + 1.0) / 2.0
        overlay = pygame.Surface((SCREEN_WIDTH, PLAYFIELD_HEIGHT), pygame.SRCALPHA)
        overlay.fill((35, 5, 10, int(45 + 55 * pulse)))
        surface.blit(overlay, (0, 0))

        center_y = PLAYFIELD_HEIGHT // 2
        if intro_phase in (1, 2):
            warn_surf = self.font_subtitle.render(
                "⚠ ALERTA: AMEAÇA GIGANTE DETECTADA ⚠", True, COLOR_RED
            )
            surface.blit(
                warn_surf, warn_surf.get_rect(center=(SCREEN_WIDTH // 2, center_y - 40))
            )
            sub_surf = self.font_body.render(
                "Cinturão de asteroides se dissipando... Prepare-se para o impacto!",
                True, COLOR_YELLOW
            )
            surface.blit(
                sub_surf, sub_surf.get_rect(center=(SCREEN_WIDTH // 2, center_y))
            )
        elif intro_phase >= 3:
            boss_title = self.font_title.render("ASTEROID BOSS", True, COLOR_ORANGE)
            surface.blit(
                boss_title, boss_title.get_rect(center=(SCREEN_WIDTH // 2, center_y + 55))
            )

    def draw_victory_banner(
        self, surface: pygame.Surface, reward_points: int, reward_coins: int
    ) -> None:
        center_y = PLAYFIELD_HEIGHT // 2
        panel = pygame.Rect(SCREEN_WIDTH // 2 - 310, center_y - 95, 620, 175)
        pygame.draw.rect(surface, (14, 28, 24), panel, border_radius=12)
        pygame.draw.rect(surface, COLOR_GOLD, panel, width=3, border_radius=12)
        self._draw_retro_corner_brackets(surface, panel, COLOR_CYAN, corner_len=16)

        t_surf = self.font_subtitle.render(
            "★ VITÓRIA! ASTEROID BOSS DERROTADO! ★", True, COLOR_GOLD
        )
        surface.blit(t_surf, t_surf.get_rect(center=(SCREEN_WIDTH // 2, panel.y + 42)))

        r_surf = self.font_hud.render(
            f"RECOMPENSAS: +{reward_points} PONTOS   |   +{reward_coins} MOEDAS PERMANENTES",
            True, COLOR_GREEN
        )
        surface.blit(r_surf, r_surf.get_rect(center=(SCREEN_WIDTH // 2, panel.y + 92)))

        c_surf = self.font_small.render(
            "Fase O Cerco de Pedra Concluída! Continuando patrulha espacial...",
            True, COLOR_WHITE
        )
        surface.blit(c_surf, c_surf.get_rect(center=(SCREEN_WIDTH // 2, panel.y + 136)))

    # =========================================================================
    # HUD DE PARTIDA E FOOTER DEDICADO DE STATUS (Y = 750..850)
    # =========================================================================

    def draw_status_footer(
        self,
        surface: pygame.Surface,
        shield: ShieldSystem,
        weapon: WeaponSystem,
        extra_life: Optional[ExtraLifeSystem] = None,
        sonic_power: Optional[SonicPowerSystem] = None
    ) -> None:
        """
        Renderiza a barra inferior dedicada (Footer de Status) separada da área de
        combate (y = PLAYFIELD_HEIGHT até WINDOW_HEIGHT), dividida em 3 módulos:
        1. Escudo Defensivo
        2. Armamento & Temperatura
        3. Vida Extra & Poder Sônico
        """
        footer_y = PLAYFIELD_HEIGHT
        footer_rect = pygame.Rect(0, footer_y, SCREEN_WIDTH, HUD_FOOTER_HEIGHT)

        pygame.draw.rect(surface, (8, 11, 20), footer_rect)
        pygame.draw.line(
            surface, COLOR_CYAN, (0, footer_y), (SCREEN_WIDTH, footer_y), 2
        )
        pygame.draw.line(
            surface, (24, 44, 72), (0, footer_y + 3), (SCREEN_WIDTH, footer_y + 3), 1
        )

        card_y = footer_y + 10
        card_h = HUD_FOOTER_HEIGHT - 18

        mod1_rect = pygame.Rect(14, card_y, 314, card_h)
        mod2_rect = pygame.Rect(338, card_y, 324, card_h)
        mod3_rect = pygame.Rect(672, card_y, 314, card_h)

        # ---------------------------------------------------------------------
        # MÓDULO 1: ESCUDO DEFENSIVO
        # ---------------------------------------------------------------------
        if shield.charges == shield.max_charges:
            s_header = f"ESCUDO: PRONTO ({shield.charges}/{shield.max_charges})"
            s_sub = f"Recarga: {shield.total_cooldown:0.1f}s"
            s_color = COLOR_GREEN
            s_prog = 1.0
        elif shield.charges > 0:
            s_header = f"ESCUDO: ATIVO ({shield.charges}/{shield.max_charges})"
            s_sub = f"Recarga +1: {shield.cooldown_remaining:0.1f}s / {shield.total_cooldown:0.1f}s"
            s_color = COLOR_CYAN
            s_prog = 1.0 - (shield.cooldown_remaining / max(0.001, shield.total_cooldown))
        else:
            s_header = f"ESCUDO: RECARREGANDO (0/{shield.max_charges})"
            s_sub = f"Restante: {shield.cooldown_remaining:0.1f}s / {shield.total_cooldown:0.1f}s"
            s_color = COLOR_YELLOW
            s_prog = 1.0 - (shield.cooldown_remaining / max(0.001, shield.total_cooldown))

        pygame.draw.rect(surface, (14, 20, 34), mod1_rect, border_radius=7)
        pygame.draw.rect(
            surface,
            s_color if shield.charges > 0 else COLOR_DARK_GRAY,
            mod1_rect,
            width=2,
            border_radius=7
        )

        surface.blit(self.font_small.render(s_header, True, s_color), (mod1_rect.x + 12, mod1_rect.y + 9))
        surface.blit(self.font_small.render(s_sub, True, COLOR_GRAY), (mod1_rect.x + 12, mod1_rect.y + 31))

        s_bar_bg = pygame.Rect(mod1_rect.x + 12, mod1_rect.y + 57, mod1_rect.width - 24, 11)
        pygame.draw.rect(surface, (28, 34, 50), s_bar_bg, border_radius=4)
        s_fill_w = int(s_bar_bg.width * max(0.0, min(1.0, s_prog)))
        if s_fill_w > 0:
            pygame.draw.rect(
                surface,
                s_color,
                pygame.Rect(s_bar_bg.x, s_bar_bg.y, s_fill_w, s_bar_bg.height),
                border_radius=4
            )
        pygame.draw.rect(surface, COLOR_DARK_GRAY, s_bar_bg, width=1, border_radius=4)

        # ---------------------------------------------------------------------
        # MÓDULO 2: ARMAMENTO & SUPERAQUECIMENTO
        # ---------------------------------------------------------------------
        w_color = (
            COLOR_CYAN
            if weapon.level == 1
            else (COLOR_YELLOW if weapon.level == 2 else COLOR_PURPLE)
        )
        cool_badge = f" • Resfr. Nv.{weapon.cooling_level}" if weapon.cooling_level > 0 else ""
        w_title = f"ARMA Nv.{weapon.level}: {weapon.name}{cool_badge}"

        heat_pct = weapon.heat_percentage
        if weapon.overheated:
            heat_txt = f"SUPERAQUECIDA! Bloqueada ({weapon.overheat_timer:0.1f}s)"
            h_color = COLOR_RED
        else:
            heat_txt = f"TEMPERATURA: {heat_pct:0.0f}% (+{weapon.heat_per_shot:0.0f}%/tiro)"
            if heat_pct < 50.0:
                h_color = COLOR_GREEN
            elif heat_pct < 80.0:
                h_color = COLOR_YELLOW
            else:
                h_color = COLOR_ORANGE

        pygame.draw.rect(surface, (14, 20, 34), mod2_rect, border_radius=7)
        pygame.draw.rect(
            surface,
            COLOR_RED if weapon.overheated else COLOR_DARK_GRAY,
            mod2_rect,
            width=2,
            border_radius=7
        )

        w_surf = self._render_fitted_text(
            w_title, w_color, mod2_rect.width - 24, preferred_font=self.font_small
        )
        surface.blit(w_surf, (mod2_rect.x + 12, mod2_rect.y + 9))
        surface.blit(self.font_small.render(heat_txt, True, h_color), (mod2_rect.x + 12, mod2_rect.y + 31))

        h_bar_bg = pygame.Rect(mod2_rect.x + 12, mod2_rect.y + 57, mod2_rect.width - 24, 11)
        pygame.draw.rect(surface, (28, 34, 50), h_bar_bg, border_radius=4)
        h_ratio = max(0.0, min(1.0, heat_pct / max(1.0, weapon.max_heat)))
        if h_ratio > 0.0:
            pygame.draw.rect(
                surface,
                h_color,
                pygame.Rect(h_bar_bg.x, h_bar_bg.y, int(h_bar_bg.width * h_ratio), h_bar_bg.height),
                border_radius=4
            )
        pygame.draw.rect(surface, COLOR_DARK_GRAY, h_bar_bg, width=1, border_radius=4)

        # ---------------------------------------------------------------------
        # MÓDULO 3: VIDA EXTRA & PODER SÔNICO
        # ---------------------------------------------------------------------
        if extra_life is not None:
            if extra_life.is_invulnerable:
                el_txt = f"VIDA EXTRA: INVULNERÁVEL ({extra_life.invulnerable_timer:0.1f}s)"
                el_color = COLOR_YELLOW
            elif extra_life.available_units > 0:
                el_txt = f"VIDA EXTRA: {extra_life.available_units}/1 (Pronta)"
                el_color = COLOR_GREEN
            else:
                el_txt = "VIDA EXTRA: 0/1"
                el_color = COLOR_GRAY
        else:
            el_txt = "VIDA EXTRA: 0/1"
            el_color = COLOR_GRAY

        if sonic_power is not None:
            if not sonic_power.unlocked:
                sp_txt = "PODER SÔNICO: BLOQUEADO"
                sp_color = COLOR_GRAY
                sp_prog = 0.0
                mod3_border = COLOR_DARK_GRAY
            elif sonic_power.is_ready:
                sp_txt = "PODER SÔNICO: PRONTO!"
                sp_color = COLOR_CYAN
                sp_prog = 1.0
                mod3_border = COLOR_CYAN
            else:
                sp_txt = f"PODER SÔNICO: RECARGA ({sonic_power.cooldown_remaining:0.1f}s)"
                sp_color = COLOR_PURPLE
                sp_prog = 1.0 - (
                    sonic_power.cooldown_remaining / max(0.001, sonic_power.cooldown_duration)
                )
                mod3_border = COLOR_PURPLE
        else:
            sp_txt = "PODER SÔNICO: BLOQUEADO"
            sp_color = COLOR_GRAY
            sp_prog = 0.0
            mod3_border = COLOR_DARK_GRAY

        pygame.draw.rect(surface, (14, 20, 34), mod3_rect, border_radius=7)
        pygame.draw.rect(surface, mod3_border, mod3_rect, width=2, border_radius=7)

        surface.blit(self.font_small.render(el_txt, True, el_color), (mod3_rect.x + 12, mod3_rect.y + 9))
        surface.blit(self.font_small.render(sp_txt, True, sp_color), (mod3_rect.x + 12, mod3_rect.y + 31))

        sp_bar_bg = pygame.Rect(mod3_rect.x + 12, mod3_rect.y + 57, mod3_rect.width - 24, 11)
        pygame.draw.rect(surface, (28, 34, 50), sp_bar_bg, border_radius=4)
        if sp_prog > 0.0:
            pygame.draw.rect(
                surface,
                sp_color,
                pygame.Rect(
                    sp_bar_bg.x,
                    sp_bar_bg.y,
                    int(sp_bar_bg.width * max(0.0, min(1.0, sp_prog))),
                    sp_bar_bg.height
                ),
                border_radius=4
            )
        pygame.draw.rect(surface, COLOR_DARK_GRAY, sp_bar_bg, width=1, border_radius=4)

    def draw_hud(
        self,
        surface: pygame.Surface,
        score: int,
        distance: float,
        profile_high_score: int,
        player_name: str,
        persistent_coins: int,
        session_coins: int,
        shield: ShieldSystem,
        weapon: WeaponSystem,
        extra_life: Optional[ExtraLifeSystem] = None,
        sonic_power: Optional[SonicPowerSystem] = None,
        boss: Optional[AsteroidBoss] = None
    ) -> None:
        surface.blit(self.font_hud.render(f"PONTOS: {score}", True, COLOR_WHITE), (20, 14))
        surface.blit(
            self.font_small.render(f"PERFIL: {player_name}", True, COLOR_CYAN), (20, 38)
        )

        effective_best = max(score, profile_high_score)
        best_surf = self.font_hud.render(f"RECORDE DO PERFIL: {effective_best}", True, COLOR_YELLOW)
        surface.blit(best_surf, best_surf.get_rect(midtop=(SCREEN_WIDTH // 2, 14)))

        coins_txt = f"MOEDAS SALVAS: {persistent_coins}  |  PARTIDA: +{session_coins}"
        coins_surf = self.font_small.render(coins_txt, True, COLOR_GOLD)
        surface.blit(coins_surf, coins_surf.get_rect(midtop=(SCREEN_WIDTH // 2, 38)))

        dist_surf = self.font_hud.render(f"DISTÂNCIA: {distance:0.1f} m", True, COLOR_CYAN)
        surface.blit(dist_surf, dist_surf.get_rect(topright=(SCREEN_WIDTH - 20, 14)))

        next_coin_mile = ((int(distance) // 100) + 1) * 100
        mile_surf = self.font_small.render(
            f"Próx. marco (+2 moedas): {next_coin_mile} m", True, COLOR_GRAY
        )
        surface.blit(mile_surf, mile_surf.get_rect(topright=(SCREEN_WIDTH - 20, 38)))

        if boss is not None and not boss.defeated:
            self.draw_boss_health_bar(surface, boss)

        self.draw_status_footer(
            surface=surface,
            shield=shield,
            weapon=weapon,
            extra_life=extra_life,
            sonic_power=sonic_power
        )

        self.draw_notifications(surface)

    # =========================================================================
    # MENU PRINCIPAL (ESTILO ARCADE RETRÔ / TERMINAL SCI-FI)
    # =========================================================================

    @staticmethod
    def get_main_menu_button_rects(num_options: int) -> List[pygame.Rect]:
        rects: List[pygame.Rect] = []
        if num_options <= 0:
            return rects

        btn_w = 480
        btn_h = 56
        row_gap = 18
        center_x = (SCREEN_WIDTH - btn_w) // 2
        start_y = 248

        for idx in range(num_options):
            y = start_y + idx * (btn_h + row_gap)
            rects.append(pygame.Rect(center_x, y, btn_w, btn_h))

        return rects

    @staticmethod
    def get_submenu_button_rects(num_options: int) -> List[pygame.Rect]:
        """Retorna os retângulos padronizados dos botões dos submenus (Jogar e Configurações)."""
        rects: List[pygame.Rect] = []
        if num_options <= 0:
            return rects

        btn_w = 480
        btn_h = 54
        row_gap = 16
        center_x = (SCREEN_WIDTH - btn_w) // 2
        start_y = 246

        for idx in range(num_options):
            y = start_y + idx * (btn_h + row_gap)
            rects.append(pygame.Rect(center_x, y, btn_w, btn_h))

        return rects

    def _draw_active_profile_banner(
        self,
        surface: pygame.Surface,
        active_profile: Optional[Dict[str, Any]],
        y: int = 92
    ) -> None:
        """Renderiza o card de resumo do piloto ativo no topo do Menu Principal e Submenus."""
        box_rect = pygame.Rect(SCREEN_WIDTH // 2 - 422, y, 844, 86)
        pygame.draw.rect(surface, (14, 20, 36), box_rect, border_radius=10)
        pygame.draw.rect(surface, COLOR_CYAN, box_rect, width=2, border_radius=10)
        self._draw_retro_corner_brackets(surface, box_rect, COLOR_GOLD, corner_len=12, thickness=2)

        if active_profile:
            ship_box = pygame.Rect(box_rect.x + 16, box_rect.y + 11, 64, 64)
            pygame.draw.rect(surface, (8, 11, 20), ship_box, border_radius=8)
            pygame.draw.rect(surface, COLOR_GOLD, ship_box, width=1, border_radius=8)

            ship_color_key = active_profile.get("ship_color", DEFAULT_SHIP_COLOR_KEY)
            ship_surf = AssetManager.get_instance().get_ship_sprite(
                ship_color_key, target_diameter=48
            )
            if ship_surf is not None:
                surface.blit(ship_surf, ship_surf.get_rect(center=ship_box.center))

            info_center_x = box_rect.x + 88 + (box_rect.width - 104) // 2
            p_text = (
                f"PILOTO ATIVO: Save {active_profile['slot_number']} ({active_profile['player_name']})   |   "
                f"MOEDAS: {active_profile['coins']}   |   RECORDE: {active_profile['high_score']} pts"
            )
            u_text = (
                f"Conquistas: {active_profile.get('achievements_count', 0)}/20   |   "
                f"Fragmentos: {active_profile.get('fragments_count', 0)}/5   |   "
                f"OVNIs Abatidos: {active_profile.get('total_ufos', 0)}"
            )
            p_surf = self.font_hud.render(p_text, True, COLOR_GOLD)
            u_surf = self.font_small.render(u_text, True, COLOR_WHITE)
            surface.blit(p_surf, p_surf.get_rect(center=(info_center_x, box_rect.y + 28)))
            surface.blit(u_surf, u_surf.get_rect(center=(info_center_x, box_rect.y + 58)))
        else:
            empty_msg = "NENHUM SAVE SELECIONADO — Acesse 'Jogar' > 'Selecionar Save' para criar um perfil"
            e_surf = self.font_body.render(empty_msg, True, COLOR_YELLOW)
            surface.blit(e_surf, e_surf.get_rect(center=box_rect.center))

    def draw_main_menu(
        self,
        surface: pygame.Surface,
        active_profile: Optional[Dict[str, Any]],
        selected_index: int,
        options: List[str],
        pressed_index: Optional[int] = None
    ) -> None:
        title_surf = self.font_title.render("ASTEROIDS 2D", True, COLOR_CYAN)
        surface.blit(title_surf, title_surf.get_rect(center=(SCREEN_WIDTH // 2, 42)))

        sub_header = self.font_small.render(
            "★  TERMINAL TÁTICO DA FROTA — O CERCO DE PEDRA  ★",
            True,
            COLOR_GOLD
        )
        surface.blit(sub_header, sub_header.get_rect(center=(SCREEN_WIDTH // 2, 72)))

        self._draw_active_profile_banner(surface, active_profile, y=92)

        num_opts = len(options)
        btn_rects = self.get_main_menu_button_rects(num_opts)
        if btn_rects:
            grid_top = btn_rects[0].top - 24
            grid_bottom = btn_rects[-1].bottom + 24
            frame_w = 560
            terminal_frame = pygame.Rect(
                (SCREEN_WIDTH - frame_w) // 2,
                grid_top,
                frame_w,
                grid_bottom - grid_top
            )
            pygame.draw.rect(surface, (10, 14, 26), terminal_frame, border_radius=12)
            pygame.draw.rect(surface, (36, 52, 82), terminal_frame, width=2, border_radius=12)
            self._draw_retro_corner_brackets(
                surface, terminal_frame, COLOR_CYAN, corner_len=16, thickness=2
            )

        for idx, raw_label in enumerate(options):
            clean_label = raw_label.split(". ", 1)[1] if ". " in raw_label[:4] else raw_label
            if "Sair" in clean_label:
                variant = "danger"
            elif idx == 0:
                variant = "primary"
            else:
                variant = "default"

            self._draw_retro_button(
                surface,
                btn_rects[idx],
                clean_label,
                is_selected=(idx == selected_index),
                is_pressed=(pressed_index == idx),
                variant=variant
            )

        self.draw_notifications(surface, start_y=735)

    def draw_submenu_screen(
        self,
        surface: pygame.Surface,
        title: str,
        subtitle: str,
        active_profile: Optional[Dict[str, Any]],
        options: List[Tuple[str, str]],
        selected_index: int,
        pressed_index: Optional[int] = None
    ) -> None:
        """Renderiza os submenus padronizados ('Jogar' e 'Configurações') no estilo arcade retrô."""
        title_surf = self.font_title.render(title, True, COLOR_CYAN)
        surface.blit(title_surf, title_surf.get_rect(center=(SCREEN_WIDTH // 2, 42)))

        sub_surf = self.font_small.render(subtitle, True, COLOR_GOLD)
        surface.blit(sub_surf, sub_surf.get_rect(center=(SCREEN_WIDTH // 2, 72)))

        self._draw_active_profile_banner(surface, active_profile, y=92)

        btn_rects = self.get_submenu_button_rects(len(options))
        if btn_rects:
            frame_top = btn_rects[0].top - 24
            frame_bottom = btn_rects[-1].bottom + 24
            frame_w = 560
            terminal_frame = pygame.Rect(
                (SCREEN_WIDTH - frame_w) // 2,
                frame_top,
                frame_w,
                frame_bottom - frame_top
            )
            pygame.draw.rect(surface, (10, 14, 26), terminal_frame, border_radius=12)
            pygame.draw.rect(surface, (36, 52, 82), terminal_frame, width=2, border_radius=12)
            self._draw_retro_corner_brackets(
                surface, terminal_frame, COLOR_CYAN, corner_len=16, thickness=2
            )

        for idx, (action_key, label) in enumerate(options):
            if idx == 0 and action_key != "back":
                variant = "primary"
            elif action_key == "back":
                variant = "default"
            else:
                variant = "default"

            self._draw_retro_button(
                surface,
                btn_rects[idx],
                label,
                is_selected=(idx == selected_index),
                is_pressed=(pressed_index == idx),
                variant=variant
            )

        self.draw_notifications(surface, start_y=735)

    # =========================================================================
    # COMO JOGAR / CONTROLES E CONFIGURAÇÕES DE ÁUDIO
    # =========================================================================

    def draw_controls_screen(self, surface: pygame.Surface) -> None:
        title_surf = self.font_title.render("COMO JOGAR — CONTROLES E TÁTICAS", True, COLOR_CYAN)
        surface.blit(title_surf, title_surf.get_rect(center=(SCREEN_WIDTH // 2, 56)))

        cmd_panel = pygame.Rect(70, 102, SCREEN_WIDTH - 140, 302)
        pygame.draw.rect(surface, (16, 22, 38), cmd_panel, border_radius=10)
        pygame.draw.rect(surface, COLOR_CYAN, cmd_panel, width=2, border_radius=10)

        sec1 = self.font_subtitle.render("COMANDOS DA NAVE (TECLADO E MOUSE)", True, COLOR_GOLD)
        surface.blit(sec1, (cmd_panel.x + 24, cmd_panel.y + 16))

        controls_table = [
            ("Guiar e Propulsionar pelo Mouse", "Mover o Cursor na Arena de Combate"),
            ("Movimentar e Girar pelo Teclado", "Teclas W, A, S, D ou Setas Direcionais"),
            ("Disparar Arma Principal", "Botão Esquerdo do Mouse ou Barra de Espaço"),
            ("Ativar Poder Sônico", "Botão Direito do Mouse ou Tecla Q"),
            ("Pausar ou Retomar Partida", "Tecla ESC ou Tecla P"),
            ("Reinício Rápido na Pausa / Fim", "Tecla R")
        ]

        for idx, (action_label, key_badge) in enumerate(controls_table):
            row_y = cmd_panel.y + 56 + idx * 38
            pygame.draw.line(
                surface, (30, 38, 60), (cmd_panel.x + 24, row_y + 27), (cmd_panel.right - 24, row_y + 27), 1
            )
            surface.blit(
                self.font_body.render(action_label, True, COLOR_WHITE),
                (cmd_panel.x + 28, row_y)
            )
            surface.blit(
                self.font_hud.render(key_badge, True, COLOR_GREEN),
                (cmd_panel.x + 410, row_y)
            )

        tips_panel = pygame.Rect(70, 422, SCREEN_WIDTH - 140, 244)
        pygame.draw.rect(surface, (18, 20, 34), tips_panel, border_radius=10)
        pygame.draw.rect(surface, COLOR_GOLD, tips_panel, width=2, border_radius=10)

        sec2 = self.font_subtitle.render("GUIA DE SOBREVIVÊNCIA E SISTEMAS", True, COLOR_YELLOW)
        surface.blit(sec2, (tips_panel.x + 24, tips_panel.y + 16))

        tips = [
            "• SUPERAQUECIMENTO: Cada tiro gera +8% de calor (resfria -25%/s sem atirar).",
            "  Se atingir 100%, a arma trava por 2,5s! Compre Resfriamento Nv.1 e Nv.2 na Loja.",
            "• DEFESA EM CAMADAS: O Escudo absorve impactos e recarrega. A Vida Extra (Loja)",
            "  salva você de um golpe fatal quando estiver sem escudo e dá 2s de invulnerabilidade.",
            "• FRAGMENTOS E CONQUISTAS: Recupere cristais de dados hexagonais no espaço e",
            "  cumpra desafios especiais no Setor Órion para completar sua coleção no save.",
            "• ASTEROID BOSS (500m): Possui 1.500 HP e entra em Fúria aos 750 HP. Use o Poder Sônico!"
        ]
        for i, line in enumerate(tips):
            c = COLOR_WHITE if i % 2 == 0 else COLOR_GRAY
            surface.blit(
                self.font_small.render(line, True, c),
                (tips_panel.x + 24, tips_panel.y + 52 + i * 24)
            )

        btn_rect = pygame.Rect(SCREEN_WIDTH // 2 - 260, 695, 520, 48)
        self._draw_retro_button(
            surface,
            btn_rect,
            "Voltar",
            is_selected=True,
            variant="primary"
        )

    def draw_audio_settings_screen(
        self,
        surface: pygame.Surface,
        audio_settings: AudioSettings,
        selected_row: int
    ) -> None:
        title_surf = self.font_title.render("CONFIGURAÇÕES — ÁUDIO", True, COLOR_CYAN)
        surface.blit(title_surf, title_surf.get_rect(center=(SCREEN_WIDTH // 2, 68)))

        sub_surf = self.font_body.render(
            "Ajuste os volumes independentes (0 = Mudo | 10 = Máximo):",
            True,
            COLOR_GRAY
        )
        surface.blit(sub_surf, sub_surf.get_rect(center=(SCREEN_WIDTH // 2, 114)))

        controls_data = [
            (
                "MÚSICA",
                audio_settings.music_volume,
                "Trilha sonora do lobby (Waiting for the Burn) e das fases (Gravity of the Titan)."
            ),
            (
                "TIROS",
                audio_settings.shot_volume,
                "Disparos simples, duplos e triplos da nave do jogador."
            ),
            (
                "IMPACTOS",
                audio_settings.impact_volume,
                "Colisões, explosões de asteroides, impactos no escudo e onda sônica."
            )
        ]

        for idx, (label, level, desc) in enumerate(controls_data):
            is_sel = idx == selected_row
            card_rect = pygame.Rect(95, 160 + idx * 140, SCREEN_WIDTH - 190, 122)
            bg_color = (24, 32, 54) if is_sel else (15, 20, 34)
            border_color = COLOR_GOLD if is_sel else COLOR_DARK_GRAY

            pygame.draw.rect(surface, bg_color, card_rect, border_radius=10)
            pygame.draw.rect(surface, border_color, card_rect, width=2, border_radius=10)

            prefix = ">> " if is_sel else "   "
            header_color = COLOR_YELLOW if is_sel else COLOR_WHITE
            h_surf = self.font_subtitle.render(
                f"{prefix}{label}: {level}/10", True, header_color
            )
            surface.blit(h_surf, (card_rect.x + 22, card_rect.y + 16))

            status_txt = "MUDO (0%)" if level == 0 else f"VOLUME ATIVO ({level * 10}%)"
            status_col = COLOR_RED if level == 0 else COLOR_GREEN
            st_surf = self.font_hud.render(status_txt, True, status_col)
            surface.blit(st_surf, st_surf.get_rect(topright=(card_rect.right - 22, card_rect.y + 18)))

            minus_btn = pygame.Rect(card_rect.x + 24, card_rect.y + 52, 44, 28)
            pygame.draw.rect(surface, (18, 26, 44), minus_btn, border_radius=5)
            pygame.draw.rect(
                surface, COLOR_CYAN if is_sel else COLOR_DARK_GRAY, minus_btn, width=1, border_radius=5
            )
            minus_surf = self.font_subtitle.render("-", True, COLOR_CYAN if is_sel else COLOR_GRAY)
            surface.blit(minus_surf, minus_surf.get_rect(center=minus_btn.center))

            bar_start_x = card_rect.x + 84
            bar_y = card_rect.y + 56
            seg_w = 26
            seg_h = 20
            seg_gap = 6

            for step in range(1, 11):
                seg_rect = pygame.Rect(
                    bar_start_x + (step - 1) * (seg_w + seg_gap),
                    bar_y,
                    seg_w,
                    seg_h
                )
                if step <= level:
                    fill_col = (
                        COLOR_GREEN if step <= 4 else (COLOR_YELLOW if step <= 8 else COLOR_ORANGE)
                    )
                    pygame.draw.rect(surface, fill_col, seg_rect, border_radius=3)
                    pygame.draw.rect(surface, COLOR_WHITE, seg_rect, width=1, border_radius=3)
                else:
                    pygame.draw.rect(surface, (28, 34, 48), seg_rect, border_radius=3)
                    pygame.draw.rect(surface, COLOR_DARK_GRAY, seg_rect, width=1, border_radius=3)

            plus_btn = pygame.Rect(
                bar_start_x + 10 * (seg_w + seg_gap) + 6, card_rect.y + 52, 44, 28
            )
            pygame.draw.rect(surface, (18, 26, 44), plus_btn, border_radius=5)
            pygame.draw.rect(
                surface, COLOR_CYAN if is_sel else COLOR_DARK_GRAY, plus_btn, width=1, border_radius=5
            )
            plus_surf = self.font_subtitle.render("+", True, COLOR_CYAN if is_sel else COLOR_GRAY)
            surface.blit(plus_surf, plus_surf.get_rect(center=plus_btn.center))

            desc_surf = self.font_small.render(desc, True, COLOR_GRAY)
            surface.blit(desc_surf, (card_rect.x + 26, card_rect.y + 92))

        is_back_sel = selected_row == 3
        btn_rect = pygame.Rect(SCREEN_WIDTH // 2 - 250, 600, 500, 52)
        self._draw_retro_button(
            surface,
            btn_rect,
            "Voltar",
            is_selected=is_back_sel,
            variant="primary"
        )
        self.draw_notifications(surface, start_y=690)

    def draw_music_credit_modal(
        self, surface: pygame.Surface, modal: MusicCreditModal
    ) -> None:
        modal.draw(surface, self.font_hud, self.font_body, self.font_small)

    # =========================================================================
    # SELECIONAR SAVE, CRIAR SAVE E LOJA DE MELHORIAS
    # =========================================================================

    @staticmethod
    def get_save_slots_back_button_rect() -> pygame.Rect:
        return pygame.Rect(SCREEN_WIDTH // 2 - 150, 692, 300, 44)

    def draw_save_slots_screen(
        self,
        surface: pygame.Surface,
        slots: List[Optional[Dict[str, Any]]],
        selected_slot_index: int,
        active_slot_number: Optional[int],
        confirm_delete_slot: Optional[int]
    ) -> None:
        title_surf = self.font_title.render("SELECIONAR SAVE", True, COLOR_CYAN)
        surface.blit(title_surf, title_surf.get_rect(center=(SCREEN_WIDTH // 2, 56)))

        for i in range(3):
            slot_num = i + 1
            slot_data = slots[i]
            is_selected = i == selected_slot_index
            is_active = active_slot_number == slot_num

            card_rect = pygame.Rect(80, 112 + i * 186, SCREEN_WIDTH - 160, 166)
            bg_color = (24, 32, 54) if is_selected else (15, 20, 34)
            border_color = COLOR_GREEN if is_selected else (COLOR_CYAN if is_active else COLOR_DARK_GRAY)

            pygame.draw.rect(surface, bg_color, card_rect, border_radius=10)
            pygame.draw.rect(surface, border_color, card_rect, width=2, border_radius=10)

            badge = " (ATIVO)" if is_active else ""
            header_str = f"SAVE {slot_num}{badge}"

            if slot_data is None:
                surface.blit(
                    self.font_subtitle.render(f"{header_str} — SLOT VAZIO", True, COLOR_GRAY),
                    (card_rect.x + 24, card_rect.y + 24)
                )
                prompt_str = "Selecione este slot para criar um novo perfil de piloto."
                surface.blit(
                    self.font_body.render(prompt_str, True, COLOR_YELLOW if is_selected else COLOR_GRAY),
                    (card_rect.x + 24, card_rect.y + 82)
                )
            else:
                prog_tag = (
                    "Campanha Concluída"
                    if slot_data.get("phases_completed", 0) > 0
                    else ("Campanha em Andamento" if slot_data.get("has_campaign_progress") else "Novo Perfil")
                )
                name_str = f"{header_str}: {slot_data['player_name']} ({prog_tag})"
                surface.blit(
                    self.font_subtitle.render(name_str, True, COLOR_WHITE),
                    (card_rect.x + 24, card_rect.y + 16)
                )
                coins_str = f"Moedas: {slot_data['coins']} | Vida Extra: {slot_data.get('extra_life', 0)}"
                c_surf = self.font_hud.render(coins_str, True, COLOR_GOLD)
                surface.blit(c_surf, c_surf.get_rect(topright=(card_rect.right - 24, card_rect.y + 18)))

                col1 = [
                    f"Maior Pontuação:    {slot_data['high_score']} pts",
                    f"Maior Distância:    {float(slot_data['max_distance']):0.1f} m",
                    f"Conquistas / Frag.: {slot_data.get('achievements_count', 0)}/20  |  {slot_data.get('fragments_count', 0)}/5"
                ]
                col2 = [
                    f"Asteroides / OVNIs: {slot_data['total_asteroids']} / {slot_data.get('total_ufos', 0)}",
                    f"Chefes / Melhorias: {slot_data.get('total_bosses', 0)} / {slot_data['upgrades_count']} de 6",
                    f"Última Sessão:      {str(slot_data['updated_at'])[:16]}"
                ]
                for r_idx, text in enumerate(col1):
                    surface.blit(
                        self.font_small.render(text, True, COLOR_WHITE),
                        (card_rect.x + 24, card_rect.y + 60 + r_idx * 28)
                    )
                for r_idx, text in enumerate(col2):
                    surface.blit(
                        self.font_small.render(text, True, COLOR_GRAY),
                        (card_rect.x + 415, card_rect.y + 60 + r_idx * 28)
                    )

        back_btn = self.get_save_slots_back_button_rect()
        self._draw_retro_button(
            surface,
            back_btn,
            "Voltar",
            is_selected=False,
            variant="primary"
        )

        help_txt = "Excluir Save Selecionado: Tecla X ou Delete"
        h_surf = self.font_small.render(help_txt, True, COLOR_GRAY)
        surface.blit(h_surf, h_surf.get_rect(center=(SCREEN_WIDTH // 2, 756)))

        if confirm_delete_slot is not None:
            surface.blit(self._delete_modal_overlay, (0, 0))

            modal = pygame.Rect(SCREEN_WIDTH // 2 - 280, WINDOW_HEIGHT // 2 - 115, 560, 230)
            pygame.draw.rect(surface, (30, 16, 24), modal, border_radius=10)
            pygame.draw.rect(surface, COLOR_RED, modal, width=3, border_radius=10)
            self._draw_retro_corner_brackets(surface, modal, COLOR_GOLD, corner_len=16)

            warn1 = f"EXCLUIR PERMANENTEMENTE O SAVE {confirm_delete_slot}?"
            warn2 = "Todas as moedas, melhorias, conquistas e fragmentos deste slot"
            warn3 = "serão apagados definitivamente e não poderão ser recuperados."
            act = "Confirmar: S ou Enter   |   Cancelar: N ou Esc"

            w1_surf = self.font_subtitle.render(warn1, True, COLOR_RED)
            w2_surf = self.font_body.render(warn2, True, COLOR_WHITE)
            w3_surf = self.font_body.render(warn3, True, COLOR_WHITE)
            act_surf = self.font_hud.render(act, True, COLOR_YELLOW)
            surface.blit(w1_surf, w1_surf.get_rect(center=(SCREEN_WIDTH // 2, modal.y + 45)))
            surface.blit(w2_surf, w2_surf.get_rect(center=(SCREEN_WIDTH // 2, modal.y + 95)))
            surface.blit(w3_surf, w3_surf.get_rect(center=(SCREEN_WIDTH // 2, modal.y + 122)))
            surface.blit(act_surf, act_surf.get_rect(center=(SCREEN_WIDTH // 2, modal.y + 178)))

        self.draw_notifications(surface, start_y=660)

    def draw_create_save_screen(
        self, surface: pygame.Surface, target_slot: int, typed_name: str, selected_button_index: int = 0
    ) -> None:
        title_surf = self.font_title.render(f"CRIAR PERFIL — SAVE {target_slot}", True, COLOR_CYAN)
        surface.blit(title_surf, title_surf.get_rect(center=(SCREEN_WIDTH // 2, 180)))

        sub_surf = self.font_body.render(
            "Digite o nome do piloto para inicializar este slot:",
            True, COLOR_GRAY
        )
        surface.blit(sub_surf, sub_surf.get_rect(center=(SCREEN_WIDTH // 2, 250)))

        box = pygame.Rect(SCREEN_WIDTH // 2 - 220, 300, 440, 70)
        pygame.draw.rect(surface, (20, 28, 48), box, border_radius=8)
        pygame.draw.rect(surface, COLOR_GREEN, box, width=2, border_radius=8)

        display_str = typed_name if typed_name else ""
        name_surf = self.font_subtitle.render(f"> {display_str}_", True, COLOR_YELLOW)
        surface.blit(name_surf, name_surf.get_rect(center=box.center))

        confirm_btn = pygame.Rect(SCREEN_WIDTH // 2 - 170, 415, 340, 48)
        back_btn = pygame.Rect(SCREEN_WIDTH // 2 - 170, 478, 340, 44)

        self._draw_retro_button(
            surface,
            confirm_btn,
            "Confirmar e Criar Perfil",
            is_selected=(selected_button_index == 0),
            variant="primary"
        )
        self._draw_retro_button(
            surface,
            back_btn,
            "Voltar",
            is_selected=(selected_button_index == 1),
            variant="default"
        )
        self.draw_notifications(surface, start_y=540)

    @staticmethod
    def get_shop_back_button_rect() -> pygame.Rect:
        return pygame.Rect(SCREEN_WIDTH // 2 - 160, 702, 320, 44)

    @staticmethod
    def get_shop_confirm_modal_rects() -> Tuple[pygame.Rect, pygame.Rect, pygame.Rect]:
        """Retorna (modal_rect, cancel_btn_rect, buy_btn_rect) do modal hold-to-buy da loja."""
        modal = pygame.Rect(SCREEN_WIDTH // 2 - 300, WINDOW_HEIGHT // 2 - 165, 600, 330)
        btn_w = 248
        btn_h = 52
        gap = 24
        btn_y = modal.bottom - 76
        left_x = modal.centerx - (btn_w + gap // 2)
        right_x = modal.centerx + (gap // 2)
        cancel_btn = pygame.Rect(left_x, btn_y, btn_w, btn_h)
        buy_btn = pygame.Rect(right_x, btn_y, btn_w, btn_h)
        return modal, cancel_btn, buy_btn

    def draw_shop_confirm_modal(
        self,
        surface: pygame.Surface,
        item: Dict[str, Any],
        current_coins: int,
        hold_progress: float = 0.0,
        selected_button_index: int = 1,
        is_holding: bool = False
    ) -> None:
        """Renderiza o modal de confirmação de compra com botão 'Comprar' preenchido ao segurar."""
        surface.blit(self._delete_modal_overlay, (0, 0))

        modal, cancel_btn, buy_btn = self.get_shop_confirm_modal_rects()
        pygame.draw.rect(surface, (14, 20, 36), modal, border_radius=12)
        pygame.draw.rect(surface, COLOR_GOLD, modal, width=3, border_radius=12)
        self._draw_retro_corner_brackets(surface, modal, COLOR_CYAN, corner_len=18)

        title_surf = self.font_subtitle.render("CONFIRMAR COMPRA", True, COLOR_GOLD)
        surface.blit(title_surf, title_surf.get_rect(center=(modal.centerx, modal.y + 38)))

        pygame.draw.line(
            surface,
            COLOR_DARK_GRAY,
            (modal.x + 28, modal.y + 62),
            (modal.right - 28, modal.y + 62),
            2
        )

        item_name = str(item.get("name", "Item"))
        price = int(item.get("price", 0))
        can_afford = current_coins >= price

        name_surf = self._render_fitted_text(
            item_name, COLOR_WHITE, max_width=modal.width - 56, preferred_font=self.font_subtitle
        )
        surface.blit(name_surf, name_surf.get_rect(center=(modal.centerx, modal.y + 98)))

        price_box = pygame.Rect(modal.centerx - 170, modal.y + 124, 340, 44)
        pygame.draw.rect(surface, (24, 28, 46), price_box, border_radius=8)
        pygame.draw.rect(surface, COLOR_GOLD if can_afford else COLOR_RED, price_box, width=2, border_radius=8)
        price_surf = self.font_hud.render(
            f"VALOR: {price:,} MOEDAS".replace(",", "."),
            True,
            COLOR_GOLD if can_afford else COLOR_RED
        )
        surface.blit(price_surf, price_surf.get_rect(center=price_box.center))

        if can_afford:
            bal_txt = f"Saldo atual: {current_coins:,}  ->  Após compra: {current_coins - price:,} moedas".replace(",", ".")
            bal_col = COLOR_CYAN
            hint_txt = "Pressione e SEGURE 'Comprar' (Mouse ou Enter/Espaço) até 100%."
        else:
            bal_txt = f"Saldo insuficiente! Seu saldo: {current_coins:,} moedas".replace(",", ".")
            bal_col = COLOR_RED
            hint_txt = "Junte mais moedas para concluir esta compra."

        bal_surf = self._render_fitted_text(
            bal_txt, bal_col, max_width=modal.width - 48, preferred_font=self.font_small
        )
        hint_surf = self._render_fitted_text(
            hint_txt, COLOR_GRAY, max_width=modal.width - 48, preferred_font=self.font_small
        )
        surface.blit(bal_surf, bal_surf.get_rect(center=(modal.centerx, modal.y + 190)))
        surface.blit(hint_surf, hint_surf.get_rect(center=(modal.centerx, modal.y + 218)))

        # Botão 0: Cancelar
        self._draw_retro_button(
            surface,
            cancel_btn,
            "Cancelar",
            is_selected=(selected_button_index == 0),
            variant="danger",
            preferred_font=self.font_hud
        )

        # Botão 1: Comprar (Hold-to-buy com barra de preenchimento 0% -> 100%)
        clamped_prog = max(0.0, min(1.0, float(hold_progress)))
        is_buy_sel = selected_button_index == 1
        base_bg = (18, 36, 30) if can_afford else (28, 18, 22)
        border_col = (
            COLOR_WHITE
            if is_holding
            else (COLOR_GREEN if (can_afford and is_buy_sel) else (COLOR_CYAN if can_afford else COLOR_RED))
        )

        pygame.draw.rect(surface, (5, 7, 14), buy_btn.move(0, 3), border_radius=8)
        pygame.draw.rect(surface, base_bg, buy_btn, border_radius=8)

        if clamped_prog > 0.0 and can_afford:
            fill_w = max(4, int(round((buy_btn.width - 4) * clamped_prog)))
            fill_rect = pygame.Rect(buy_btn.x + 2, buy_btn.y + 2, fill_w, buy_btn.height - 4)
            fill_col = COLOR_GOLD if clamped_prog >= 0.85 else COLOR_GREEN
            pygame.draw.rect(surface, fill_col, fill_rect, border_radius=6)

        pygame.draw.rect(surface, border_col, buy_btn, width=2 if (is_buy_sel or is_holding) else 1, border_radius=8)

        if not can_afford:
            buy_label = "Saldo Insuficiente"
            txt_col = COLOR_RED
        elif clamped_prog > 0.02:
            buy_label = f"COMPRANDO... {int(clamped_prog * 100)}%"
            txt_col = (10, 14, 22) if clamped_prog >= 0.55 else COLOR_WHITE
        else:
            buy_label = "Segurar: Comprar" if is_buy_sel else "Comprar"
            txt_col = COLOR_GREEN if is_buy_sel else COLOR_WHITE

        buy_lbl_surf = self._render_fitted_text(
            buy_label, txt_col, max_width=buy_btn.width - 20, preferred_font=self.font_hud
        )
        surface.blit(buy_lbl_surf, buy_lbl_surf.get_rect(center=buy_btn.center))

    def draw_shop_screen(
        self,
        surface: pygame.Surface,
        profile: Dict[str, Any],
        store_items: List[Dict[str, Any]],
        selected_index: int,
        return_to_session: bool = False,
        confirm_item: Optional[Dict[str, Any]] = None,
        hold_progress: float = 0.0,
        confirm_button_index: int = 1,
        is_holding_buy: bool = False
    ) -> None:
        title_surf = self.font_title.render("LOJA DE MELHORIAS", True, COLOR_GOLD)
        surface.blit(title_surf, title_surf.get_rect(center=(SCREEN_WIDTH // 2, 46)))

        prof_bar = (
            f"PERFIL ATIVO: Save {profile['slot_number']} ({profile['player_name']})   |   "
            f"SALDO: {profile['coins']} moedas   |   "
            f"VIDA EXTRA: {profile.get('extra_life', 0)}/1"
        )
        prof_surf = self.font_hud.render(prof_bar, True, COLOR_CYAN)
        surface.blit(prof_surf, prof_surf.get_rect(center=(SCREEN_WIDTH // 2, 86)))

        max_visible = 5
        total_items = len(store_items)
        start_idx = max(0, min(selected_index - 2, max(0, total_items - max_visible)))
        end_idx = min(total_items, start_idx + max_visible)
        visible_slice = store_items[start_idx:end_idx]

        for render_slot, item in enumerate(visible_slice):
            actual_idx = start_idx + render_slot
            is_sel = actual_idx == selected_index
            card = pygame.Rect(75, 118 + render_slot * 112, SCREEN_WIDTH - 150, 100)
            bg = (24, 30, 52) if is_sel else (15, 20, 34)
            border = COLOR_GOLD if is_sel else COLOR_DARK_GRAY

            pygame.draw.rect(surface, bg, card, border_radius=8)
            pygame.draw.rect(surface, border, card, width=2, border_radius=8)

            surface.blit(
                self.font_subtitle.render(f"{actual_idx + 1}. {item['name']}", True, COLOR_WHITE),
                (card.x + 18, card.y + 12)
            )
            price_str = f"Preço: {item['price']} moedas"
            p_surf = self.font_hud.render(price_str, True, COLOR_GOLD)
            surface.blit(p_surf, p_surf.get_rect(topright=(card.right - 20, card.y + 14)))

            desc_surf = self._render_fitted_text(
                item["description"], COLOR_GRAY, card.width - 36, preferred_font=self.font_body
            )
            surface.blit(desc_surf, (card.x + 18, card.y + 42))

            eff_surf = self._render_fitted_text(
                f"Efeito: {item['effect_text']}",
                COLOR_CYAN,
                card.width - 250,
                preferred_font=self.font_small
            )
            surface.blit(eff_surf, (card.x + 18, card.y + 68))

            if item["is_unlocked"]:
                status_color = COLOR_GREEN
                btn_label = "NO INVENTÁRIO (1/1)" if item.get("type") == "consumable" else "ADQUIRIDO"
            elif not item.get("requirement_met", True):
                status_color = COLOR_ORANGE
                btn_label = "REQUER NÍVEL 1"
            elif item["can_afford"]:
                status_color = COLOR_YELLOW
                btn_label = "COMPRAR"
            else:
                status_color = COLOR_RED
                btn_label = "SALDO INSUFICIENTE"

            st_surf = self.font_hud.render(btn_label, True, status_color)
            surface.blit(st_surf, st_surf.get_rect(topright=(card.right - 20, card.y + 66)))

        back_btn = self.get_shop_back_button_rect()
        back_label = "Voltar ao Resultado" if return_to_session else "Voltar"
        self._draw_retro_button(
            surface,
            back_btn,
            back_label,
            is_selected=False,
            variant="primary"
        )
        if confirm_item is not None:
            self.draw_shop_confirm_modal(
                surface=surface,
                item=confirm_item,
                current_coins=int(profile.get("coins", 0)),
                hold_progress=hold_progress,
                selected_button_index=confirm_button_index,
                is_holding=is_holding_buy
            )
        self.draw_notifications(surface, start_y=668)

    # =========================================================================
    # MODAL DE PAUSA E MODAL DE FIM DE JOGO PADRONIZADOS
    # =========================================================================

    @staticmethod
    def get_pause_button_rects() -> List[pygame.Rect]:
        btn_w = 460
        btn_h = 50
        gap = 14
        start_x = (SCREEN_WIDTH - btn_w) // 2
        start_y = 264
        return [
            pygame.Rect(start_x, start_y + idx * (btn_h + gap), btn_w, btn_h)
            for idx in range(4)
        ]

    def draw_pause_overlay(
        self,
        surface: pygame.Surface,
        selected_index: int = 0
    ) -> None:
        surface.blit(self._pause_overlay, (0, 0))

        modal_rect = pygame.Rect(SCREEN_WIDTH // 2 - 280, 134, 560, 430)
        pygame.draw.rect(surface, (14, 20, 36), modal_rect, border_radius=12)
        pygame.draw.rect(surface, COLOR_CYAN, modal_rect, width=3, border_radius=12)
        self._draw_retro_corner_brackets(surface, modal_rect, COLOR_GOLD)

        p_surf = self.font_title.render("JOGO PAUSADO", True, COLOR_GOLD)
        surface.blit(p_surf, p_surf.get_rect(center=(SCREEN_WIDTH // 2, modal_rect.y + 50)))

        sub_surf = self.font_small.render(
            "SIMULAÇÃO E TEMPORIZADORES EM ESPERA",
            True,
            COLOR_CYAN
        )
        surface.blit(sub_surf, sub_surf.get_rect(center=(SCREEN_WIDTH // 2, modal_rect.y + 86)))

        pygame.draw.line(
            surface,
            COLOR_DARK_GRAY,
            (modal_rect.x + 36, modal_rect.y + 106),
            (modal_rect.right - 36, modal_rect.y + 106),
            2
        )

        btn_rects = self.get_pause_button_rects()
        for idx, label in enumerate(self.PAUSE_BUTTON_LABELS):
            self._draw_retro_button(
                surface,
                btn_rects[idx],
                label,
                is_selected=(idx == selected_index),
                variant="primary" if idx == 0 else "default"
            )

    @staticmethod
    def get_game_over_button_rects() -> List[pygame.Rect]:
        btn_w = 500
        btn_h = 40
        gap = 8
        start_x = (SCREEN_WIDTH - btn_w) // 2
        start_y = 454
        return [
            pygame.Rect(start_x, start_y + idx * (btn_h + gap), btn_w, btn_h)
            for idx in range(5)
        ]

    def draw_game_over(
        self,
        surface: pygame.Surface,
        score: int,
        distance: float,
        asteroids_destroyed: int,
        ufos_destroyed: int,
        bosses_defeated: int,
        session_coins: int,
        total_coins: int,
        high_score: int,
        is_new_record: bool,
        selected_button_index: int = 0
    ) -> None:
        surface.blit(self._game_over_overlay, (0, 0))

        modal_rect = pygame.Rect(SCREEN_WIDTH // 2 - 310, 62, 620, 650)
        pygame.draw.rect(surface, (14, 18, 32), modal_rect, border_radius=14)
        pygame.draw.rect(surface, COLOR_CRIMSON, modal_rect, width=3, border_radius=14)
        self._draw_retro_corner_brackets(surface, modal_rect, COLOR_GOLD, corner_len=20)

        t_surf = self.font_title.render("FIM DE JOGO", True, COLOR_RED)
        surface.blit(t_surf, t_surf.get_rect(center=(SCREEN_WIDTH // 2, modal_rect.y + 38)))

        if is_new_record:
            rec_badge = pygame.Rect(SCREEN_WIDTH // 2 - 190, modal_rect.y + 66, 380, 28)
            pygame.draw.rect(surface, (42, 34, 14), rec_badge, border_radius=6)
            pygame.draw.rect(surface, COLOR_GOLD, rec_badge, width=1, border_radius=6)
            rec_surf = self.font_hud.render("★ NOVO RECORDE NO PERFIL! ★", True, COLOR_YELLOW)
            surface.blit(rec_surf, rec_surf.get_rect(center=rec_badge.center))
        else:
            sub_surf = self.font_small.render(
                "RELATÓRIO DE COMBATE DA MISSÃO",
                True,
                COLOR_GRAY
            )
            surface.blit(sub_surf, sub_surf.get_rect(center=(SCREEN_WIDTH // 2, modal_rect.y + 78)))

        stats_panel = pygame.Rect(modal_rect.x + 40, modal_rect.y + 104, modal_rect.width - 80, 268)
        pygame.draw.rect(surface, (20, 25, 42), stats_panel, border_radius=10)
        pygame.draw.rect(surface, COLOR_DARK_GRAY, stats_panel, width=2, border_radius=10)

        stats_rows = [
            ("Pontuação Final:", f"{score} pts", COLOR_WHITE),
            ("Distância Percorrida:", f"{distance:0.1f} m", COLOR_WHITE),
            ("Asteroides Destruídos:", f"{asteroids_destroyed}", COLOR_WHITE),
            ("OVNIs / Chefes Abatidos:", f"{ufos_destroyed} / {bosses_defeated}", COLOR_PURPLE),
            ("Moedas Ganhas na Partida:", f"+{session_coins}", COLOR_GOLD),
            ("Saldo Total do Perfil:", f"{total_coins} moedas", COLOR_GOLD),
            ("Recorde do Perfil:", f"{max(score, high_score)} pts", COLOR_CYAN)
        ]

        for idx, (label_txt, val_txt, row_color) in enumerate(stats_rows):
            row_y = stats_panel.y + 14 + idx * 36
            if idx < len(stats_rows) - 1:
                pygame.draw.line(
                    surface,
                    (30, 38, 60),
                    (stats_panel.x + 20, row_y + 27),
                    (stats_panel.right - 20, row_y + 27),
                    1
                )

            lbl_surf = self.font_body.render(label_txt, True, row_color)
            val_surf = self.font_hud.render(val_txt, True, row_color)
            surface.blit(lbl_surf, (stats_panel.x + 24, row_y))
            surface.blit(
                val_surf,
                val_surf.get_rect(topright=(stats_panel.right - 24, row_y))
            )

        btn_rects = self.get_game_over_button_rects()
        for idx, label in enumerate(self.GAME_OVER_BUTTON_LABELS):
            if idx == 0:
                variant = "primary"
            elif idx == 4:
                variant = "danger"
            else:
                variant = "default"

            self._draw_retro_button(
                surface,
                btn_rects[idx],
                label,
                is_selected=(idx == selected_button_index),
                variant=variant,
                preferred_font=self.font_hud
            )

        self.draw_notifications(surface, start_y=36)

    # =========================================================================
    # SEÇÃO DE RANKINGS PADRONIZADA
    # =========================================================================

    @staticmethod
    def get_high_scores_back_button_rect() -> pygame.Rect:
        return pygame.Rect(SCREEN_WIDTH // 2 - 150, 728, 300, 46)

    @staticmethod
    def get_high_scores_filter_button_rect() -> pygame.Rect:
        return pygame.Rect(SCREEN_WIDTH // 2 - 310, 92, 620, 34)

    def draw_high_scores(
        self,
        surface: pygame.Surface,
        scores_list: List[Dict[str, Any]],
        filter_label: str,
        back_button_hovered: bool = True
    ) -> None:
        title_surf = self.font_title.render("RANKINGS — TOP 10 PILOTOS", True, COLOR_GOLD)
        surface.blit(title_surf, title_surf.get_rect(center=(SCREEN_WIDTH // 2, 52)))

        filter_rect = self.get_high_scores_filter_button_rect()
        pygame.draw.rect(surface, (16, 26, 44), filter_rect, border_radius=6)
        pygame.draw.rect(surface, COLOR_CYAN, filter_rect, width=1, border_radius=6)
        sub_surf = self.font_small.render(
            f"Exibindo: {filter_label}   (Alternar Filtro: Tab ou Clique)",
            True,
            COLOR_CYAN
        )
        surface.blit(sub_surf, sub_surf.get_rect(center=filter_rect.center))

        table_panel = pygame.Rect(50, 140, SCREEN_WIDTH - 100, 566)
        pygame.draw.rect(surface, (12, 16, 28), table_panel, border_radius=12)
        pygame.draw.rect(surface, COLOR_DARK_GRAY, table_panel, width=2, border_radius=12)
        self._draw_retro_corner_brackets(surface, table_panel, COLOR_CYAN, corner_len=16)

        header_bg = pygame.Rect(table_panel.x + 12, table_panel.y + 12, table_panel.width - 24, 38)
        pygame.draw.rect(surface, (20, 30, 52), header_bg, border_radius=6)
        pygame.draw.rect(surface, COLOR_CYAN, header_bg, width=1, border_radius=6)

        col_rank_x = table_panel.x + 42
        col_pilot_x = table_panel.x + 95
        col_score_right = table_panel.x + 385
        col_dist_right = table_panel.x + 520
        col_kills_center = table_panel.x + 635
        col_date_right = table_panel.right - 28

        header_y = header_bg.centery
        h_rank = self.font_hud.render("POS", True, COLOR_GOLD)
        h_pilot = self.font_hud.render("PILOTO", True, COLOR_CYAN)
        h_score = self.font_hud.render("PONTOS", True, COLOR_CYAN)
        h_dist = self.font_hud.render("DISTÂNCIA", True, COLOR_CYAN)
        h_kills = self.font_hud.render("AST / OVNI / BOSS", True, COLOR_CYAN)
        h_date = self.font_hud.render("DATA / HORA", True, COLOR_CYAN)

        surface.blit(h_rank, h_rank.get_rect(center=(col_rank_x, header_y)))
        surface.blit(h_pilot, h_pilot.get_rect(midleft=(col_pilot_x, header_y)))
        surface.blit(h_score, h_score.get_rect(midright=(col_score_right, header_y)))
        surface.blit(h_dist, h_dist.get_rect(midright=(col_dist_right, header_y)))
        surface.blit(h_kills, h_kills.get_rect(center=(col_kills_center, header_y)))
        surface.blit(h_date, h_date.get_rect(midright=(col_date_right, header_y)))

        if not scores_list:
            empty_box = pygame.Rect(table_panel.centerx - 260, table_panel.centery - 45, 520, 90)
            pygame.draw.rect(surface, (18, 22, 36), empty_box, border_radius=8)
            pygame.draw.rect(surface, COLOR_DARK_GRAY, empty_box, width=1, border_radius=8)
            empty = self.font_subtitle.render("Nenhuma partida registrada ainda.", True, COLOR_GRAY)
            surface.blit(empty, empty.get_rect(center=empty_box.center))
        else:
            rows_start_y = header_bg.bottom + 10
            row_h = 46
            row_gap = 4

            for idx, row in enumerate(scores_list[:10]):
                row_y = rows_start_y + idx * (row_h + row_gap)
                row_rect = pygame.Rect(table_panel.x + 14, row_y, table_panel.width - 28, row_h)

                if idx == 0:
                    row_bg = (34, 30, 16)
                    row_border = COLOR_GOLD
                    text_color = COLOR_YELLOW
                    rank_badge_col = COLOR_GOLD
                elif idx == 1:
                    row_bg = (26, 28, 38)
                    row_border = (180, 190, 210)
                    text_color = (225, 230, 240)
                    rank_badge_col = (190, 200, 220)
                elif idx == 2:
                    row_bg = (32, 22, 18)
                    row_border = COLOR_ORANGE
                    text_color = COLOR_ORANGE
                    rank_badge_col = COLOR_ORANGE
                else:
                    row_bg = (16, 22, 36) if idx % 2 == 0 else (13, 18, 30)
                    row_border = (30, 38, 58)
                    text_color = COLOR_WHITE
                    rank_badge_col = COLOR_DARK_GRAY

                pygame.draw.rect(surface, row_bg, row_rect, border_radius=6)
                pygame.draw.rect(
                    surface, row_border, row_rect, width=2 if idx < 3 else 1, border_radius=6
                )

                cy = row_rect.centery

                badge_rect = pygame.Rect(col_rank_x - 20, cy - 14, 40, 28)
                pygame.draw.rect(
                    surface,
                    (24, 30, 48) if idx >= 3 else (16, 18, 26),
                    badge_rect,
                    border_radius=5
                )
                pygame.draw.rect(surface, rank_badge_col, badge_rect, width=1, border_radius=5)
                pos_surf = self.font_hud.render(f"#{idx + 1}", True, text_color)
                surface.blit(pos_surf, pos_surf.get_rect(center=badge_rect.center))

                pilot_name = str(row.get("player_name", "Piloto"))[:15]
                p_surf = self.font_hud.render(pilot_name, True, text_color)
                surface.blit(p_surf, p_surf.get_rect(midleft=(col_pilot_x, cy)))

                score_val = f"{int(row.get('score', 0))} pts"
                s_surf = self.font_hud.render(score_val, True, COLOR_GOLD if idx == 0 else text_color)
                surface.blit(s_surf, s_surf.get_rect(midright=(col_score_right, cy)))

                dist_val = f"{float(row.get('distance', 0.0)):0.1f} m"
                d_surf = self.font_body.render(dist_val, True, COLOR_CYAN if idx < 3 else COLOR_WHITE)
                surface.blit(d_surf, d_surf.get_rect(midright=(col_dist_right, cy)))

                ast_c = int(row.get("asteroids_destroyed", 0))
                ufo_c = int(row.get("ufos_destroyed", 0))
                boss_c = int(row.get("bosses_defeated", 0))
                kills_str = f"{ast_c:3d} / {ufo_c:2d} / {boss_c:1d}"
                k_surf = self.font_body.render(
                    kills_str,
                    True,
                    COLOR_PURPLE if ufo_c > 0 or boss_c > 0 else COLOR_GRAY
                )
                surface.blit(k_surf, k_surf.get_rect(center=(col_kills_center, cy)))

                date_str = str(row.get("played_at", ""))[:16]
                dt_surf = self.font_small.render(date_str, True, COLOR_GRAY)
                surface.blit(dt_surf, dt_surf.get_rect(midright=(col_date_right, cy)))

        back_rect = self.get_high_scores_back_button_rect()
        self._draw_retro_button(
            surface,
            back_rect,
            "Voltar",
            is_selected=back_button_hovered,
            variant="primary"
        )