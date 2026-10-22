"""
Módulo de Interface Gráfica (UI):
Menu Principal Dinâmico, Seleção de Fases, Introdução Narrativa,
Seção 'Fragmentos & Conquistas' (com Leitor de Fragmentos), Seção 'Configuração',
Seção 'Personalizar Nave', Seção 'Créditos', Gerenciador de Saves, Loja,
HUD com Footer Dedicado de Status, Modal de Pausa, Modal de Fim de Jogo e Notificações.
"""

from collections import deque
import math
import random
from typing import List, Dict, Any, Optional, Deque
import pygame
from asteroids.core.settings import (
    SCREEN_WIDTH,
    SCREEN_HEIGHT,
    PLAYFIELD_HEIGHT,
    HUD_FOOTER_HEIGHT,
    WINDOW_HEIGHT,
    SHIP_COLOR_OPTIONS,
    DEFAULT_SHIP_COLOR_KEY,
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
    """Gerencia fontes, fila de notificações e renderização de todas as telas."""

    MAX_SIMULTANEOUS_NOTIFICATIONS = 3

    PAUSE_BUTTON_LABELS = [
        "Continuar",
        "Reiniciar Fase",
        "Configurações de Áudio",
        "Voltar ao Menu"
    ]

    GAME_OVER_BUTTON_ITEMS = [
        ("[ENTER / R]", "Jogar Novamente (Sem rever Slides)"),
        ("[L]", "Abrir Loja de Melhorias (Mantém Sessão)"),
        ("[H]", "Ver Ranking Top 10"),
        ("[M]", "Encerrar Sessão e Voltar ao Menu"),
        ("[ESC]", "Sair do Jogo")
    ]

    def __init__(self) -> None:
        pygame.font.init()
        self.font_title = pygame.font.SysFont("consolas", 38, bold=True)
        self.font_subtitle = pygame.font.SysFont("consolas", 21, bold=True)
        self.font_hud = pygame.font.SysFont("consolas", 18, bold=True)
        self.font_story = pygame.font.SysFont("consolas", 18, bold=True)
        self.font_body = pygame.font.SysFont("consolas", 16)
        self.font_small = pygame.font.SysFont("consolas", 14)

        self.stars = [
            (
                random.randint(0, SCREEN_WIDTH),
                random.randint(0, WINDOW_HEIGHT),
                random.choice([1, 1, 2]),
                random.randint(110, 245)
            )
            for _ in range(125)
        ]
        self.notifications: List[Notification] = []
        self.notification_queue: Deque[Notification] = deque()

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

    def draw_background(self, surface: pygame.Surface) -> None:
        surface.fill(COLOR_BG)
        for x, y, radius, brightness in self.stars:
            star_size = radius * 2
            star_color = (brightness, brightness, min(255, brightness + 15))
            pygame.draw.rect(surface, star_color, (x, y, star_size, star_size))

    def draw_notifications(self, surface: pygame.Surface, start_y: int = 116) -> None:
        for idx, notif in enumerate(self.notifications):
            banner_surf = self.font_hud.render(f"★ {notif.text} ★", True, notif.color)
            banner_rect = banner_surf.get_rect(center=(SCREEN_WIDTH // 2, start_y + idx * 25))
            bg_rect = banner_rect.inflate(20, 6)
            pygame.draw.rect(surface, (10, 14, 26), bg_rect, border_radius=4)
            pygame.draw.rect(surface, notif.color, bg_rect, width=1, border_radius=4)
            surface.blit(banner_surf, banner_rect)

    @staticmethod
    def _draw_retro_corner_brackets(
        surface: pygame.Surface,
        rect: pygame.Rect,
        color: tuple = COLOR_GOLD,
        corner_len: int = 18,
        thickness: int = 3
    ) -> None:
        """Desenha cantoneiras em pixel art nos 4 cantos de um modal espacial."""
        for cx, cy, dx, dy in (
            (rect.left + 8, rect.top + 8, 1, 1),
            (rect.right - 8, rect.top + 8, -1, 1),
            (rect.left + 8, rect.bottom - 8, 1, -1),
            (rect.right - 8, rect.bottom - 8, -1, -1)
        ):
            pygame.draw.line(surface, color, (cx, cy), (cx + dx * corner_len, cy), thickness)
            pygame.draw.line(surface, color, (cx, cy), (cx, cy + dy * corner_len), thickness)

    # =========================================================================
    # SEÇÃO: PERSONALIZAR NAVE (5 CORES EM PIXEL ART)
    # =========================================================================

    @staticmethod
    def get_ship_color_card_rects() -> List[pygame.Rect]:
        rects: List[pygame.Rect] = []
        card_w = 164
        card_h = 280
        gap = 16
        total_w = len(SHIP_COLOR_OPTIONS) * card_w + (len(SHIP_COLOR_OPTIONS) - 1) * gap
        start_x = (SCREEN_WIDTH - total_w) // 2
        y = 210
        for idx in range(len(SHIP_COLOR_OPTIONS)):
            rects.append(pygame.Rect(start_x + idx * (card_w + gap), y, card_w, card_h))
        return rects

    def draw_ship_customization_screen(
        self,
        surface: pygame.Surface,
        active_profile: Optional[Dict[str, Any]],
        selected_index: int
    ) -> None:
        title_surf = self.font_title.render("HANGAR — PERSONALIZAR NAVE", True, COLOR_CYAN)
        surface.blit(title_surf, title_surf.get_rect(center=(SCREEN_WIDTH // 2, 68)))

        sub_surf = self.font_body.render(
            "Escolha a pintura do seu caça espacial (exclusiva por Slot de Save):",
            True,
            COLOR_GRAY
        )
        surface.blit(sub_surf, sub_surf.get_rect(center=(SCREEN_WIDTH // 2, 114)))

        equipped_key = (
            active_profile.get("ship_color", DEFAULT_SHIP_COLOR_KEY)
            if active_profile
            else DEFAULT_SHIP_COLOR_KEY
        )

        if active_profile:
            prof_txt = (
                f"SAVE ATIVO: Slot {active_profile['slot_number']} ({active_profile['player_name']})"
            )
            p_surf = self.font_hud.render(prof_txt, True, COLOR_GOLD)
            surface.blit(p_surf, p_surf.get_rect(center=(SCREEN_WIDTH // 2, 154)))

        assets = AssetManager.get_instance()
        card_rects = self.get_ship_color_card_rects()

        for idx, opt in enumerate(SHIP_COLOR_OPTIONS):
            card = card_rects[idx]
            is_cursor = idx == selected_index
            is_equipped = opt["key"] == equipped_key
            accent_rgb = opt["preview_rgb"]

            bg_col = (24, 34, 58) if is_cursor else ((18, 26, 42) if is_equipped else (12, 16, 28))
            border_col = COLOR_GOLD if is_cursor else (COLOR_GREEN if is_equipped else COLOR_DARK_GRAY)
            border_w = 3 if (is_cursor or is_equipped) else 2

            pygame.draw.rect(surface, bg_col, card, border_radius=10)
            pygame.draw.rect(surface, border_col, card, width=border_w, border_radius=10)

            preview_box = pygame.Rect(card.x + 20, card.y + 22, card.width - 40, 128)
            pygame.draw.rect(surface, (8, 10, 18), preview_box, border_radius=8)
            pygame.draw.rect(surface, accent_rgb, preview_box, width=1, border_radius=8)

            ship_surf = assets.get_ship_sprite(opt["key"], target_diameter=74)
            if ship_surf is not None:
                s_rect = ship_surf.get_rect(center=preview_box.center)
                surface.blit(ship_surf, s_rect)

            swatch_rect = pygame.Rect(card.centerx - 24, preview_box.bottom + 14, 48, 8)
            pygame.draw.rect(surface, accent_rgb, swatch_rect, border_radius=3)

            name_col = COLOR_GOLD if is_cursor else COLOR_WHITE
            name_lines = wrap_text_lines(opt["name"], self.font_hud, card.width - 16)
            for l_i, line in enumerate(name_lines[:2]):
                n_surf = self.font_hud.render(line, True, name_col)
                surface.blit(
                    n_surf,
                    n_surf.get_rect(center=(card.centerx, preview_box.bottom + 42 + l_i * 22))
                )

            if is_equipped:
                st_txt = "[ EQUIPADA ]"
                st_col = COLOR_GREEN
            elif is_cursor:
                st_txt = "[ ENTER: USAR ]"
                st_col = COLOR_YELLOW
            else:
                st_txt = "DISPONÍVEL"
                st_col = COLOR_GRAY

            st_surf = self.font_small.render(st_txt, True, st_col)
            surface.blit(st_surf, st_surf.get_rect(center=(card.centerx, card.bottom - 24)))

        info_panel = pygame.Rect(SCREEN_WIDTH // 2 - 360, 525, 720, 94)
        pygame.draw.rect(surface, (15, 20, 34), info_panel, border_radius=8)
        pygame.draw.rect(surface, COLOR_DARK_GRAY, info_panel, width=2, border_radius=8)

        sel_opt = SHIP_COLOR_OPTIONS[max(0, min(selected_index, len(SHIP_COLOR_OPTIONS) - 1))]
        i1 = self.font_hud.render(
            f"Selecionada: {sel_opt['name']}  ({sel_opt['filename']})",
            True,
            COLOR_CYAN
        )
        i2 = self.font_small.render(
            "Nota: A pintura altera exclusivamente o visual da nave, mantendo velocidade, hitbox e armas.",
            True,
            COLOR_GRAY
        )
        surface.blit(i1, i1.get_rect(center=(SCREEN_WIDTH // 2, info_panel.y + 30)))
        surface.blit(i2, i2.get_rect(center=(SCREEN_WIDTH // 2, info_panel.y + 64)))

        back_btn = pygame.Rect(SCREEN_WIDTH // 2 - 260, 650, 520, 48)
        pygame.draw.rect(surface, (20, 48, 36), back_btn, border_radius=8)
        pygame.draw.rect(surface, COLOR_GREEN, back_btn, width=2, border_radius=8)
        b_surf = self.font_hud.render(
            "[ENTER] Confirmar Cor   |   [ESC / BACKSPACE] Voltar ao Menu",
            True,
            COLOR_GREEN
        )
        surface.blit(b_surf, b_surf.get_rect(center=back_btn.center))

        footer = "Use [SETAS ESQ/DIR] ou [CLIQUE DO MOUSE] para escolher e [ENTER] para equipar"
        f_surf = self.font_small.render(footer, True, COLOR_GRAY)
        surface.blit(f_surf, f_surf.get_rect(center=(SCREEN_WIDTH // 2, 745)))
        self.draw_notifications(surface, start_y=705)

    # =========================================================================
    # SEÇÃO: FRAGMENTOS & CONQUISTAS
    # =========================================================================

    def draw_fragments_and_achievements_screen(
        self,
        surface: pygame.Surface,
        active_profile: Optional[Dict[str, Any]],
        active_tab: int,
        cursor_index: int,
        achievements_list: List[Dict[str, Any]],
        fragments_list: List[Dict[str, Any]],
        reading_fragment: Optional[Dict[str, Any]] = None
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
        t0_lbl = self.font_hud.render("1. CONQUISTAS", True, COLOR_GOLD if active_tab == 0 else COLOR_GRAY)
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
        t1_lbl = self.font_hud.render("2. FRAGMENTOS DE HISTÓRIA", True, COLOR_CYAN if active_tab == 1 else COLOR_GRAY)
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
                card = pygame.Rect(70, 158 + render_slot * 110, SCREEN_WIDTH - 140, 98)
                bg = (22, 32, 50) if is_sel else ((16, 24, 36) if is_unlocked else (12, 14, 22))
                border = COLOR_GOLD if is_sel else (COLOR_GREEN if is_unlocked else COLOR_DARK_GRAY)

                pygame.draw.rect(surface, bg, card, border_radius=8)
                pygame.draw.rect(surface, border, card, width=2, border_radius=8)

                icon_rect = pygame.Rect(card.x + 16, card.y + 20, 54, 58)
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
                surface.blit(
                    self.font_body.render(
                        ach["description"], True, COLOR_WHITE if is_unlocked else COLOR_GRAY
                    ),
                    (card.x + 84, card.y + 42)
                )

                cat_label = ach.get("category", "")
                prog_str = f"Progresso: {ach['progress_text']}   |   {cat_label}"
                surface.blit(
                    self.font_small.render(prog_str, True, COLOR_CYAN),
                    (card.x + 84, card.y + 70)
                )

                if is_unlocked:
                    status_str = "[ DESBLOQUEADA ]"
                    date_str = f"Em: {str(ach['unlocked_at'])[:16]}" if ach.get("unlocked_at") else ""
                    st_col = COLOR_GREEN
                else:
                    status_str = "[ BLOQUEADA ]"
                    date_str = ""
                    st_col = COLOR_RED

                st_surf = self.font_hud.render(status_str, True, st_col)
                surface.blit(st_surf, (card.right - 205, card.y + 14))
                if date_str:
                    surface.blit(
                        self.font_small.render(date_str, True, COLOR_GRAY),
                        (card.right - 205, card.y + 68)
                    )

            footer = (
                f"Conquista {cursor_index + 1}/{total_ach}  |  "
                "[TAB / SETAS ESQ-DIR] Alternar Aba  |  [SETAS CIMA/BAIXO] Navegar  |  [ESC] Voltar"
            )
            surface.blit(
                self.font_small.render(footer, True, COLOR_GREEN),
                self.font_small.render(footer, True, COLOR_GREEN).get_rect(center=(SCREEN_WIDTH // 2, 760))
            )

        else:
            for idx, frag in enumerate(fragments_list):
                is_sel = idx == cursor_index
                is_col = frag["is_collected"]
                card = pygame.Rect(70, 158 + idx * 110, SCREEN_WIDTH - 140, 98)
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
                    "Pressione [ENTER] para abrir e ler o registro completo."
                    if is_col
                    else f"Pista: {frag['unlock_condition']}"
                )
                surface.blit(
                    self.font_small.render(hint_str, True, COLOR_YELLOW if is_col else COLOR_GRAY),
                    (card.x + 20, card.y + 70)
                )

                st_label = "[ COLETADO - LER ]" if is_col else "[ DESCONHECIDO ]"
                st_col = COLOR_GREEN if is_col else COLOR_RED
                surface.blit(
                    self.font_hud.render(st_label, True, st_col),
                    (card.right - 220, card.y + 16)
                )

            footer = (
                "[TAB / SETAS ESQ-DIR] Alternar Aba  |  [SETAS CIMA/BAIXO] Escolher  |  "
                "[ENTER] Ler Fragmento  |  [ESC] Voltar"
            )
            surface.blit(
                self.font_small.render(footer, True, COLOR_GREEN),
                self.font_small.render(footer, True, COLOR_GREEN).get_rect(center=(SCREEN_WIDTH // 2, 760))
            )

            if reading_fragment is not None:
                overlay = pygame.Surface((SCREEN_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
                overlay.fill((6, 8, 16, 230))
                surface.blit(overlay, (0, 0))

                modal = pygame.Rect(80, 140, SCREEN_WIDTH - 160, 520)
                pygame.draw.rect(surface, (16, 22, 38), modal, border_radius=12)
                pygame.draw.rect(surface, COLOR_GOLD, modal, width=3, border_radius=12)

                m_title = self.font_subtitle.render(reading_fragment["real_title"], True, COLOR_GOLD)
                surface.blit(m_title, (modal.x + 28, modal.y + 24))

                m_meta = (
                    f"{reading_fragment['phase_label']}  |  {reading_fragment['sector']}  |  "
                    f"{reading_fragment['category']}  |  Coletado em: {str(reading_fragment['collected_at'])[:16]}"
                )
                surface.blit(
                    self.font_small.render(m_meta, True, COLOR_CYAN),
                    (modal.x + 28, modal.y + 58)
                )

                pygame.draw.line(
                    surface, COLOR_DARK_GRAY, (modal.x + 28, modal.y + 84), (modal.right - 28, modal.y + 84), 2
                )

                lines = wrap_text_lines(
                    reading_fragment["narrative_text"], self.font_story, modal.width - 64
                )
                for l_idx, line in enumerate(lines):
                    surface.blit(
                        self.font_story.render(line, True, COLOR_WHITE),
                        (modal.x + 32, modal.y + 112 + l_idx * 30)
                    )

                close_btn = pygame.Rect(SCREEN_WIDTH // 2 - 220, modal.bottom - 64, 440, 44)
                pygame.draw.rect(surface, (20, 48, 36), close_btn, border_radius=8)
                pygame.draw.rect(surface, COLOR_GREEN, close_btn, width=2, border_radius=8)
                c_txt = self.font_hud.render(
                    "[ENTER], [ESC] ou [BACKSPACE] — FECHAR LEITURA", True, COLOR_GREEN
                )
                surface.blit(c_txt, c_txt.get_rect(center=close_btn.center))

        self.draw_notifications(surface, start_y=710)

    # =========================================================================
    # SEÇÃO: CRÉDITOS
    # =========================================================================

    def draw_credits_screen(self, surface: pygame.Surface) -> None:
        title_surf = self.font_title.render("CRÉDITOS", True, COLOR_GOLD)
        surface.blit(title_surf, title_surf.get_rect(center=(SCREEN_WIDTH // 2, 105)))

        panel = pygame.Rect(SCREEN_WIDTH // 2 - 310, 175, 620, 420)
        pygame.draw.rect(surface, (16, 22, 38), panel, border_radius=12)
        pygame.draw.rect(surface, COLOR_CYAN, panel, width=3, border_radius=12)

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
        pygame.draw.rect(surface, (20, 48, 36), btn_rect, border_radius=8)
        pygame.draw.rect(surface, COLOR_GREEN, btn_rect, width=2, border_radius=8)
        back_surf = self.font_hud.render(
            "[ENTER], [ESC] ou [BACKSPACE] — VOLTAR AO MENU PRINCIPAL",
            True,
            COLOR_GREEN
        )
        surface.blit(back_surf, back_surf.get_rect(center=btn_rect.center))

    # =========================================================================
    # SELEÇÃO DE FASES DA CAMPANHA (COM BOTÕES VISÍVEIS E DIMENSIONADOS)
    # =========================================================================

    @staticmethod
    def get_phase_select_button_rects() -> List[pygame.Rect]:
        """
        Retorna os retângulos dos 2 botões da tela de Seleção de Missão:
        0 -> Iniciar Missão
        1 -> Voltar ao Menu Principal
        """
        btn_w = 560
        start_x = (SCREEN_WIDTH - btn_w) // 2
        start_btn = pygame.Rect(start_x, 646, btn_w, 46)
        back_btn = pygame.Rect(start_x, 702, btn_w, 44)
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
            f"[ MISSÃO CONCLUÍDA — {len(phase.slides)} SLIDES DE INTRODUÇÃO ]"
            if completed_flag
            else f"[ MISSÃO DISPONÍVEL — {len(phase.slides)} SLIDES DE INTRODUÇÃO ]"
        )
        status_badge = self.font_hud.render(status_txt, True, COLOR_GREEN)
        surface.blit(
            status_badge,
            status_badge.get_rect(center=(SCREEN_WIDTH // 2, cover_box.bottom + 110))
        )

        btn_rects = self.get_phase_select_button_rects()
        start_rect, back_rect = btn_rects[0], btn_rects[1]

        # Botão 1: Iniciar Missão (dimensionado para caber confortavelmente dentro do botão)
        is_start_sel = selected_button_index == 0
        pygame.draw.rect(
            surface,
            (22, 56, 40) if is_start_sel else (16, 30, 28),
            start_rect,
            border_radius=8
        )
        pygame.draw.rect(
            surface,
            COLOR_GREEN if is_start_sel else COLOR_DARK_GRAY,
            start_rect,
            width=2,
            border_radius=8
        )
        start_label = (
            f">>  INICIAR MISSÃO: {phase.title.upper()}  <<"
            if is_start_sel
            else f"INICIAR MISSÃO: {phase.title.upper()}"
        )
        start_surf = self.font_hud.render(
            start_label, True, COLOR_GREEN if is_start_sel else COLOR_WHITE
        )
        surface.blit(start_surf, start_surf.get_rect(center=start_rect.center))

        # Botão 2: Voltar ao Menu Principal
        is_back_sel = selected_button_index == 1
        pygame.draw.rect(
            surface,
            (28, 38, 64) if is_back_sel else (16, 22, 36),
            back_rect,
            border_radius=8
        )
        pygame.draw.rect(
            surface,
            COLOR_GOLD if is_back_sel else COLOR_CYAN,
            back_rect,
            width=2,
            border_radius=8
        )
        back_label = (
            ">>  Voltar ao Menu Principal  <<"
            if is_back_sel
            else "Voltar ao Menu Principal"
        )
        back_surf = self.font_hud.render(
            back_label, True, COLOR_YELLOW if is_back_sel else COLOR_CYAN
        )
        surface.blit(back_surf, back_surf.get_rect(center=back_rect.center))

    def draw_story_intro_screen(
        self,
        surface: pygame.Surface,
        story_controller: StoryIntroController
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

        is_last = (story_controller.current_index + 1) >= story_controller.total_slides
        if is_last:
            cmd_hint = (
                "ENTER/ESPAÇO: INICIAR PARTIDA | BACKSPACE: VOLTAR | ESC: PULAR HISTÓRIA"
            )
            hint_color = COLOR_GREEN
        else:
            cmd_hint = (
                "ENTER/ESPAÇO: AVANÇAR | BACKSPACE: VOLTAR | ESC: PULAR HISTÓRIA"
            )
            hint_color = COLOR_YELLOW

        cmd_surf = self.font_hud.render(cmd_hint, True, hint_color)
        surface.blit(cmd_surf, cmd_surf.get_rect(center=(SCREEN_WIDTH // 2, 768)))

    # =========================================================================
    # BARRA DE VIDA E CINEMÁTICAS DO ASTEROID BOSS
    # =========================================================================

    def draw_boss_health_bar(self, surface: pygame.Surface, boss: AsteroidBoss) -> None:
        bar_width = 520
        bar_height = 20
        x = (SCREEN_WIDTH - bar_width) // 2
        y = 66

        phase_txt = " [FASE 2 - FÚRIA]" if boss.phase == 2 else ""
        label_str = f"{boss.name}{phase_txt} — HP: {boss.health} / {boss.max_health}"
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
    # HUD DE PARTIDA E NOVO FOOTER DEDICADO DE STATUS (Y = 750..850)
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
        3. Vida Extra & Poder Sônico [Q]
        """
        footer_y = PLAYFIELD_HEIGHT
        footer_rect = pygame.Rect(0, footer_y, SCREEN_WIDTH, HUD_FOOTER_HEIGHT)

        # Fundo sólido de cockpit espacial + linha divisória superior em estilo retrô
        pygame.draw.rect(surface, (8, 11, 20), footer_rect)
        pygame.draw.line(
            surface, COLOR_CYAN, (0, footer_y), (SCREEN_WIDTH, footer_y), 2
        )
        pygame.draw.line(
            surface, (24, 44, 72), (0, footer_y + 3), (SCREEN_WIDTH, footer_y + 3), 1
        )

        card_y = footer_y + 10
        card_h = HUD_FOOTER_HEIGHT - 18  # 82px

        # 3 cartões de status distribuídos horizontalmente sem sobreposição
        mod1_rect = pygame.Rect(14, card_y, 314, card_h)
        mod2_rect = pygame.Rect(338, card_y, 324, card_h)
        mod3_rect = pygame.Rect(672, card_y, 314, card_h)

        # ---------------------------------------------------------------------
        # MÓDULO 1: ESCUDO DEFENSIVO
        # ---------------------------------------------------------------------
        if shield.charges == shield.max_charges:
            s_header = f"ESCUDO: PRONTO [{shield.charges}/{shield.max_charges}]"
            s_sub = f"Recarga base: {shield.total_cooldown:0.1f}s (100%)"
            s_color = COLOR_GREEN
            s_prog = 1.0
        elif shield.charges > 0:
            s_header = f"ESCUDO: ATIVO [{shield.charges}/{shield.max_charges}]"
            s_sub = f"Recarregando +1 ({shield.cooldown_remaining:0.1f}s / {shield.total_cooldown:0.1f}s)"
            s_color = COLOR_CYAN
            s_prog = 1.0 - (shield.cooldown_remaining / max(0.001, shield.total_cooldown))
        else:
            s_header = f"ESCUDO: RECARREGANDO [0/{shield.max_charges}]"
            s_sub = f"Restante: {shield.cooldown_remaining:0.1f}s / {shield.total_cooldown:0.1f}s"
            s_color = COLOR_YELLOW
            s_prog = 1.0 - (shield.cooldown_remaining / max(0.001, shield.total_cooldown))

        pygame.draw.rect(surface, (14, 20, 34), mod1_rect, border_radius=7)
        pygame.draw.rect(surface, s_color if shield.charges > 0 else COLOR_DARK_GRAY, mod1_rect, width=2, border_radius=7)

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
        cool_badge = f" [Resfr. Nv.{weapon.cooling_level}]" if weapon.cooling_level > 0 else ""
        w_title = f"ARMA Nv.{weapon.level}: {weapon.name}{cool_badge}"

        heat_pct = weapon.heat_percentage
        if weapon.overheated:
            heat_txt = f"SUPERAQUECIDA! BLOQUEADA ({weapon.overheat_timer:0.1f}s)"
            h_color = COLOR_RED
        else:
            heat_txt = f"TEMP. ARMA: {heat_pct:0.0f}% (+{weapon.heat_per_shot:0.0f}%/tiro)"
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

        surface.blit(self.font_small.render(w_title[:36], True, w_color), (mod2_rect.x + 12, mod2_rect.y + 9))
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
        # MÓDULO 3: VIDA EXTRA & PODER SÔNICO [Q]
        # ---------------------------------------------------------------------
        if extra_life is not None:
            if extra_life.is_invulnerable:
                el_txt = f"VIDA EXTRA: {extra_life.available_units} [INVULNERÁVEL: {extra_life.invulnerable_timer:0.1f}s]"
                el_color = COLOR_YELLOW
            elif extra_life.available_units > 0:
                el_txt = f"VIDA EXTRA: {extra_life.available_units}/1 (Pronta p/ Impacto)"
                el_color = COLOR_GREEN
            else:
                el_txt = "VIDA EXTRA: 0/1 (Compre na Loja)"
                el_color = COLOR_GRAY
        else:
            el_txt = "VIDA EXTRA: 0/1"
            el_color = COLOR_GRAY

        if sonic_power is not None:
            if not sonic_power.unlocked:
                sp_txt = "PODER SÔNICO [Q]: BLOQUEADO (Loja)"
                sp_color = COLOR_GRAY
                sp_prog = 0.0
                mod3_border = COLOR_DARK_GRAY
            elif sonic_power.is_ready:
                sp_txt = "PODER SÔNICO [Q]: DISPONÍVEL!"
                sp_color = COLOR_CYAN
                sp_prog = 1.0
                mod3_border = COLOR_CYAN
            else:
                sp_txt = f"PODER SÔNICO [Q]: RECARGA ({sonic_power.cooldown_remaining:0.1f}s)"
                sp_color = COLOR_PURPLE
                sp_prog = 1.0 - (
                    sonic_power.cooldown_remaining / max(0.001, sonic_power.cooldown_duration)
                )
                mod3_border = COLOR_PURPLE
        else:
            sp_txt = "PODER SÔNICO [Q]: BLOQUEADO"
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
        # Barra superior (Pontos, Recorde, Moedas e Distância)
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
            f"Próx. bônus (+2 moedas): {next_coin_mile}m", True, COLOR_GRAY
        )
        surface.blit(mile_surf, mile_surf.get_rect(topright=(SCREEN_WIDTH - 20, 38)))

        if boss is not None and not boss.defeated:
            self.draw_boss_health_bar(surface, boss)

        # Novo Footer Dedicado de Status na região inferior (y = 750..850)
        self.draw_status_footer(
            surface=surface,
            shield=shield,
            weapon=weapon,
            extra_life=extra_life,
            sonic_power=sonic_power
        )

        self.draw_notifications(surface)

    # =========================================================================
    # MENU PRINCIPAL, CONFIGURAÇÃO E CONTROLES
    # =========================================================================

    # =========================================================================
    # MENU PRINCIPAL REFORMULADO (ESTILO ARCADE RETRÔ / TERMINAL SCI-FI)
    # =========================================================================

    @staticmethod
    def get_main_menu_button_rects(num_options: int) -> List[pygame.Rect]:
        """
        Calcula os retângulos individuais dos botões do Menu Principal em uma
        grade simétrica de 2 colunas dentro da janela (1000x850).
        Se houver número ímpar de botões, o último botão ('Sair do Jogo') é
        centralizado na linha inferior.
        """
        rects: List[pygame.Rect] = []
        if num_options <= 0:
            return rects

        btn_w = 410
        btn_h = 52
        col_gap = 24
        row_gap = 14

        total_grid_w = btn_w * 2 + col_gap
        left_x = (SCREEN_WIDTH - total_grid_w) // 2
        right_x = left_x + btn_w + col_gap
        start_y = 228

        for idx in range(num_options):
            row = idx // 2
            col = idx % 2
            y = start_y + row * (btn_h + row_gap)

            # Se for o último item e o total for ímpar, centraliza na base do painel
            if idx == num_options - 1 and (num_options % 2 == 1):
                center_x = (SCREEN_WIDTH - btn_w) // 2
                rects.append(pygame.Rect(center_x, y, btn_w, btn_h))
            else:
                x = left_x if col == 0 else right_x
                rects.append(pygame.Rect(x, y, btn_w, btn_h))

        return rects

    def draw_main_menu(
        self,
        surface: pygame.Surface,
        active_profile: Optional[Dict[str, Any]],
        selected_index: int,
        options: List[str],
        pressed_index: Optional[int] = None
    ) -> None:
        """
        Renderiza o Menu Principal com estética de terminal de nave espacial /
        arcade retrô, prévia da nave equipada e botões individuais interativos.
        """
        # 1. Cabeçalho Principal com moldura decorativa retrô
        title_surf = self.font_title.render("ASTEROIDS 2D", True, COLOR_CYAN)
        title_rect = title_surf.get_rect(center=(SCREEN_WIDTH // 2, 42))
        surface.blit(title_surf, title_rect)

        sub_header = self.font_small.render(
            "★  TERMINAL TÁTICO DA FROTA — O CERCO DE PEDRA  ★",
            True,
            COLOR_GOLD
        )
        surface.blit(sub_header, sub_header.get_rect(center=(SCREEN_WIDTH // 2, 72)))

        # 2. Painel de Status do Piloto Ativo (com prévia em pixel art da nave)
        box_rect = pygame.Rect(SCREEN_WIDTH // 2 - 422, 92, 844, 86)
        pygame.draw.rect(surface, (14, 20, 36), box_rect, border_radius=10)
        pygame.draw.rect(surface, COLOR_CYAN, box_rect, width=2, border_radius=10)
        self._draw_retro_corner_brackets(surface, box_rect, COLOR_GOLD, corner_len=12, thickness=2)

        if active_profile:
            # Moldura de prévia da nave equipada à esquerda do painel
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
            empty_msg = "NENHUM SAVE SELECIONADO — Clique em 'Selecionar Save' para criar ou carregar um perfil"
            e_surf = self.font_body.render(empty_msg, True, COLOR_YELLOW)
            surface.blit(e_surf, e_surf.get_rect(center=box_rect.center))

        # 3. Painel emoldurado do Terminal de Navegação + Botões Individuais
        num_opts = len(options)
        btn_rects = self.get_main_menu_button_rects(num_opts)
        if btn_rects:
            grid_top = btn_rects[0].top - 22
            grid_bottom = btn_rects[-1].bottom + 20
            terminal_frame = pygame.Rect(
                SCREEN_WIDTH // 2 - 444,
                grid_top,
                888,
                grid_bottom - grid_top
            )
            pygame.draw.rect(surface, (10, 14, 26), terminal_frame, border_radius=12)
            pygame.draw.rect(surface, (36, 52, 82), terminal_frame, width=2, border_radius=12)
            self._draw_retro_corner_brackets(
                surface, terminal_frame, COLOR_CYAN, corner_len=16, thickness=2
            )

        for idx, raw_label in enumerate(options):
            b_rect = btn_rects[idx]
            is_sel = idx == selected_index
            is_pressed = pressed_index == idx

            # Limpa eventual numeração "1. " caso venha prefixada para exibir badge próprio
            clean_label = raw_label.split(". ", 1)[1] if ". " in raw_label[:4] else raw_label
            is_exit_btn = "Sair" in clean_label
            is_primary_btn = idx == 0 or "Continuar Save" in clean_label

            if is_pressed:
                bg_col = (44, 78, 62) if not is_exit_btn else (75, 24, 34)
                border_col = COLOR_WHITE
                txt_col = COLOR_WHITE
                accent_col = COLOR_GOLD
                draw_rect = b_rect.move(0, 2)
            elif is_sel:
                if is_exit_btn:
                    bg_col = (48, 18, 28)
                    border_col = COLOR_RED
                    txt_col = COLOR_RED
                    accent_col = COLOR_RED
                elif is_primary_btn:
                    bg_col = (20, 48, 38)
                    border_col = COLOR_GREEN
                    txt_col = COLOR_GREEN
                    accent_col = COLOR_GREEN
                else:
                    bg_col = (24, 36, 62)
                    border_col = COLOR_GOLD
                    txt_col = COLOR_YELLOW
                    accent_col = COLOR_GOLD
                draw_rect = b_rect
            else:
                bg_col = (16, 22, 38) if not is_exit_btn else (24, 14, 22)
                border_col = (46, 60, 88) if not is_exit_btn else (80, 32, 42)
                txt_col = COLOR_WHITE if not is_exit_btn else (235, 165, 165)
                accent_col = COLOR_CYAN if is_primary_btn else (65, 80, 110)
                draw_rect = b_rect

            # Sombra discreta em pixel art sob o botão
            shadow_rect = b_rect.move(0, 3)
            pygame.draw.rect(surface, (5, 7, 14), shadow_rect, border_radius=8)

            # Corpo e borda do botão
            pygame.draw.rect(surface, bg_col, draw_rect, border_radius=8)
            pygame.draw.rect(
                surface,
                border_col,
                draw_rect,
                width=2 if is_sel else 1,
                border_radius=8
            )

            # Barra luminosa lateral esquerda estilo terminal sci-fi
            led_rect = pygame.Rect(draw_rect.x + 8, draw_rect.y + 10, 5, draw_rect.height - 20)
            pygame.draw.rect(surface, accent_col, led_rect, border_radius=2)

            # Rótulo centralizado com verificação automática de largura
            display_str = f">>  {clean_label}  <<" if is_sel else clean_label
            lbl_surf = self.font_subtitle.render(display_str, True, txt_col)
            if lbl_surf.get_width() > draw_rect.width - 36:
                lbl_surf = self.font_hud.render(display_str, True, txt_col)

            surface.blit(lbl_surf, lbl_surf.get_rect(center=draw_rect.center))

        # 4. Rodapé de comandos e versão
        footer = (
            "[SETAS / WASD / MOUSE] Navegar pelos Módulos   |   "
            "[ENTER / CLIQUE] Acessar Seção"
        )
        f_surf = self.font_small.render(footer, True, COLOR_GRAY)
        surface.blit(f_surf, f_surf.get_rect(center=(SCREEN_WIDTH // 2, 795)))
        self.draw_notifications(surface, start_y=735)

    def draw_controls_screen(self, surface: pygame.Surface) -> None:
        title_surf = self.font_title.render("COMO JOGAR — CONTROLES E TÁTICAS", True, COLOR_CYAN)
        surface.blit(title_surf, title_surf.get_rect(center=(SCREEN_WIDTH // 2, 62)))

        cmd_panel = pygame.Rect(70, 108, SCREEN_WIDTH - 140, 295)
        pygame.draw.rect(surface, (16, 22, 38), cmd_panel, border_radius=10)
        pygame.draw.rect(surface, COLOR_CYAN, cmd_panel, width=2, border_radius=10)

        sec1 = self.font_subtitle.render("COMANDOS FUNDAMENTAIS DA NAVE", True, COLOR_GOLD)
        surface.blit(sec1, (cmd_panel.x + 24, cmd_panel.y + 16))

        controls_table = [
            ("Movimentar e Girar a Nave", "[W], [A], [S], [D]"),
            ("Movimentação Alternativa", "[SETAS DIRECIONAIS] (Cima, Baixo, Esq, Dir)"),
            ("Atirar com Arma Principal", "[BARRA DE ESPAÇO]"),
            ("Ativar Poder Sônico", "[TECLA Q] (Requer desbloqueio na Loja)"),
            ("Pausar ou Retomar Partida", "[ESC] ou [TECLA P]"),
            ("Reinício Rápido (na Pausa/Fim)", "[TECLA R]")
        ]

        for idx, (action_label, key_badge) in enumerate(controls_table):
            row_y = cmd_panel.y + 56 + idx * 36
            pygame.draw.line(
                surface, (30, 38, 60), (cmd_panel.x + 24, row_y + 26), (cmd_panel.right - 24, row_y + 26), 1
            )
            surface.blit(
                self.font_body.render(action_label, True, COLOR_WHITE),
                (cmd_panel.x + 28, row_y)
            )
            surface.blit(
                self.font_hud.render(key_badge, True, COLOR_GREEN),
                (cmd_panel.x + 430, row_y)
            )

        tips_panel = pygame.Rect(70, 425, SCREEN_WIDTH - 140, 240)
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
            "• ASTEROID BOSS (500m): Possui 1.500 HP e entra em Fúria aos 750 HP. Use o Poder Sônico [Q]!"
        ]
        for i, line in enumerate(tips):
            c = COLOR_WHITE if i % 2 == 0 else COLOR_GRAY
            surface.blit(
                self.font_small.render(line, True, c),
                (tips_panel.x + 24, tips_panel.y + 52 + i * 24)
            )

        btn_rect = pygame.Rect(SCREEN_WIDTH // 2 - 260, 695, 520, 48)
        pygame.draw.rect(surface, (20, 48, 36), btn_rect, border_radius=8)
        pygame.draw.rect(surface, COLOR_GREEN, btn_rect, width=2, border_radius=8)
        back_txt = "[ENTER], [ESC] ou [BACKSPACE] — FECHAR E VOLTAR"
        back_surf = self.font_hud.render(back_txt, True, COLOR_GREEN)
        surface.blit(back_surf, back_surf.get_rect(center=btn_rect.center))

    def draw_audio_settings_screen(
        self,
        surface: pygame.Surface,
        audio_settings: AudioSettings,
        selected_row: int
    ) -> None:
        title_surf = self.font_title.render("CONFIGURAÇÃO — ÁUDIO", True, COLOR_CYAN)
        surface.blit(title_surf, title_surf.get_rect(center=(SCREEN_WIDTH // 2, 72)))

        sub_surf = self.font_body.render(
            "Ajuste os volumes de forma independente (0 = Silencioso | 10 = Máximo):",
            True,
            COLOR_GRAY
        )
        surface.blit(sub_surf, sub_surf.get_rect(center=(SCREEN_WIDTH // 2, 120)))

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

            status_txt = "SILENCIADO (MUDO)" if level == 0 else f"VOLUME ATIVO ({level * 10}%)"
            status_col = COLOR_RED if level == 0 else COLOR_GREEN
            st_surf = self.font_hud.render(status_txt, True, status_col)
            surface.blit(st_surf, (card_rect.right - 255, card_rect.y + 18))

            minus_surf = self.font_subtitle.render("[-]", True, COLOR_CYAN if is_sel else COLOR_GRAY)
            surface.blit(minus_surf, (card_rect.x + 28, card_rect.y + 54))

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

            plus_surf = self.font_subtitle.render(
                "[+]",
                True,
                COLOR_CYAN if is_sel else COLOR_GRAY
            )
            surface.blit(plus_surf, (bar_start_x + 10 * (seg_w + seg_gap) + 8, card_rect.y + 54))

            desc_surf = self.font_small.render(desc, True, COLOR_GRAY)
            surface.blit(desc_surf, (card_rect.x + 28, card_rect.y + 92))

        is_back_sel = selected_row == 3
        btn_rect = pygame.Rect(SCREEN_WIDTH // 2 - 250, 600, 500, 52)
        pygame.draw.rect(
            surface,
            (22, 54, 38) if is_back_sel else (16, 24, 36),
            btn_rect,
            border_radius=8
        )
        pygame.draw.rect(
            surface,
            COLOR_GREEN if is_back_sel else COLOR_DARK_GRAY,
            btn_rect,
            width=2,
            border_radius=8
        )
        btn_label = ">> VOLTAR AO MENU ANTERIOR (ENTER / ESC) <<" if is_back_sel else "VOLTAR AO MENU ANTERIOR (ESC)"
        btn_surf = self.font_hud.render(
            btn_label, True, COLOR_GREEN if is_back_sel else COLOR_WHITE
        )
        surface.blit(btn_surf, btn_surf.get_rect(center=btn_rect.center))

        footer = (
            "[SETAS CIMA/BAIXO] Escolher Controle  |  "
            "[SETAS ESQ/DIR ou A/D] Ajustar Volume (0 a 10)  |  [ESC] Voltar"
        )
        surface.blit(
            self.font_small.render(footer, True, COLOR_GREEN),
            self.font_small.render(footer, True, COLOR_GREEN).get_rect(center=(SCREEN_WIDTH // 2, 745))
        )
        self.draw_notifications(surface, start_y=685)

    def draw_music_credit_modal(
        self, surface: pygame.Surface, modal: MusicCreditModal
    ) -> None:
        modal.draw(surface, self.font_hud, self.font_body, self.font_small)

    # =========================================================================
    # SELECIONAR SAVE E LOJA
    # =========================================================================

    def draw_save_slots_screen(
        self,
        surface: pygame.Surface,
        slots: List[Optional[Dict[str, Any]]],
        selected_slot_index: int,
        active_slot_number: Optional[int],
        confirm_delete_slot: Optional[int]
    ) -> None:
        title_surf = self.font_title.render("SELECIONAR SAVE (CRIAR / CONTINUAR)", True, COLOR_CYAN)
        surface.blit(title_surf, title_surf.get_rect(center=(SCREEN_WIDTH // 2, 58)))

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

            badge = " [ATIVO]" if is_active else ""
            header_str = f"SAVE {slot_num}{badge}"

            if slot_data is None:
                surface.blit(
                    self.font_subtitle.render(f"{header_str} — [SLOT VAZIO]", True, COLOR_GRAY),
                    (card_rect.x + 24, card_rect.y + 24)
                )
                prompt_str = "Pressione [ENTER] ou [C] para CRIAR NOVO SAVE neste slot."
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
                surface.blit(
                    self.font_hud.render(coins_str, True, COLOR_GOLD),
                    (card_rect.right - 335, card_rect.y + 18)
                )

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

        help_txt = (
            "[SETAS] Escolher Slot | [ENTER] Selecionar / Criar Save | "
            "[J] Jogar com este Save | [X/DEL] Excluir | [ESC] Voltar"
        )
        surface.blit(
            self.font_small.render(help_txt, True, COLOR_GREEN),
            self.font_small.render(help_txt, True, COLOR_GREEN).get_rect(center=(SCREEN_WIDTH // 2, 728))
        )

        if confirm_delete_slot is not None:
            overlay = pygame.Surface((SCREEN_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
            overlay.fill((10, 5, 10, 215))
            surface.blit(overlay, (0, 0))

            modal = pygame.Rect(SCREEN_WIDTH // 2 - 280, WINDOW_HEIGHT // 2 - 115, 560, 230)
            pygame.draw.rect(surface, (30, 16, 24), modal, border_radius=10)
            pygame.draw.rect(surface, COLOR_RED, modal, width=3, border_radius=10)

            warn1 = f"EXCLUIR PERMANENTEMENTE O SAVE {confirm_delete_slot}?"
            warn2 = "Todas as moedas, melhorias, conquistas e fragmentos deste slot"
            warn3 = "serão apagados definitivamente e não poderão ser recuperados."
            act = "Pressione [S] para CONFIRMAR ou [N] / [ESC] para CANCELAR"

            surface.blit(
                self.font_subtitle.render(warn1, True, COLOR_RED),
                self.font_subtitle.render(warn1, True, COLOR_RED).get_rect(center=(SCREEN_WIDTH // 2, modal.y + 45))
            )
            surface.blit(
                self.font_body.render(warn2, True, COLOR_WHITE),
                self.font_body.render(warn2, True, COLOR_WHITE).get_rect(center=(SCREEN_WIDTH // 2, modal.y + 95))
            )
            surface.blit(
                self.font_body.render(warn3, True, COLOR_WHITE),
                self.font_body.render(warn3, True, COLOR_WHITE).get_rect(center=(SCREEN_WIDTH // 2, modal.y + 122))
            )
            surface.blit(
                self.font_hud.render(act, True, COLOR_YELLOW),
                self.font_hud.render(act, True, COLOR_YELLOW).get_rect(center=(SCREEN_WIDTH // 2, modal.y + 178))
            )

        self.draw_notifications(surface, start_y=685)

    def draw_create_save_screen(
        self, surface: pygame.Surface, target_slot: int, typed_name: str
    ) -> None:
        title_surf = self.font_title.render(f"CRIAR NOVO PERFIL — SAVE {target_slot}", True, COLOR_CYAN)
        surface.blit(title_surf, title_surf.get_rect(center=(SCREEN_WIDTH // 2, 180)))

        sub_surf = self.font_body.render(
            "Informe o nome do piloto para inicializar o progresso deste slot:",
            True, COLOR_GRAY
        )
        surface.blit(sub_surf, sub_surf.get_rect(center=(SCREEN_WIDTH // 2, 250)))

        box = pygame.Rect(SCREEN_WIDTH // 2 - 220, 300, 440, 70)
        pygame.draw.rect(surface, (20, 28, 48), box, border_radius=8)
        pygame.draw.rect(surface, COLOR_GREEN, box, width=2, border_radius=8)

        display_str = typed_name if typed_name else ""
        name_surf = self.font_subtitle.render(f"> {display_str}_", True, COLOR_YELLOW)
        surface.blit(name_surf, name_surf.get_rect(center=box.center))

        hint = "Pressione [ENTER] para Criar Perfil  |  [ESC] para Cancelar"
        surface.blit(
            self.font_body.render(hint, True, COLOR_GREEN),
            self.font_body.render(hint, True, COLOR_GREEN).get_rect(center=(SCREEN_WIDTH // 2, 440))
        )
        self.draw_notifications(surface, start_y=520)

    def draw_shop_screen(
        self,
        surface: pygame.Surface,
        profile: Dict[str, Any],
        store_items: List[Dict[str, Any]],
        selected_index: int,
        return_to_session: bool = False
    ) -> None:
        title_surf = self.font_title.render("LOJA DE MELHORIAS E HABILIDADES", True, COLOR_GOLD)
        surface.blit(title_surf, title_surf.get_rect(center=(SCREEN_WIDTH // 2, 46)))

        prof_bar = (
            f"PERFIL ATIVO: Save {profile['slot_number']} ({profile['player_name']})   |   "
            f"SALDO: {profile['coins']} moedas   |   "
            f"VIDA EXTRA: {profile.get('extra_life', 0)}/1"
        )
        surface.blit(
            self.font_hud.render(prof_bar, True, COLOR_CYAN),
            self.font_hud.render(prof_bar, True, COLOR_CYAN).get_rect(center=(SCREEN_WIDTH // 2, 86))
        )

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
            surface.blit(
                self.font_hud.render(price_str, True, COLOR_GOLD),
                (card.right - 235, card.y + 14)
            )

            surface.blit(
                self.font_body.render(item["description"], True, COLOR_GRAY),
                (card.x + 18, card.y + 42)
            )
            surface.blit(
                self.font_small.render(f"Efeito: {item['effect_text']}", True, COLOR_CYAN),
                (card.x + 18, card.y + 68)
            )

            if item["is_unlocked"]:
                status_color = COLOR_GREEN
                if item.get("type") == "consumable":
                    btn_label = "[ NO INVENTÁRIO (1/1) ]"
                else:
                    btn_label = "[ JÁ DESBLOQUEADA ]"
            elif not item.get("requirement_met", True):
                status_color = COLOR_ORANGE
                btn_label = "[ REQUER NÍVEL 1 ]"
            elif item["can_afford"]:
                status_color = COLOR_YELLOW
                btn_label = "[ ENTER PARA COMPRAR ]"
            else:
                status_color = COLOR_RED
                btn_label = "[ SALDO INSUFICIENTE ]"

            surface.blit(
                self.font_hud.render(btn_label, True, status_color),
                (card.right - 265, card.y + 66)
            )

        if return_to_session:
            scroll_info = (
                f"Item {selected_index + 1}/{total_items}  |  [ENTER] Comprar  |  "
                f"[R] Retornar Direto à Partida (Sem Slides)  |  [ESC] Voltar ao Resultado"
            )
        else:
            scroll_info = (
                f"Item {selected_index + 1} de {total_items}  |  "
                f"[SETAS CIMA/BAIXO] Navegar  |  [ENTER] Comprar  |  [ESC] Voltar ao Menu"
            )
        surface.blit(
            self.font_small.render(scroll_info, True, COLOR_GREEN),
            self.font_small.render(scroll_info, True, COLOR_GREEN).get_rect(center=(SCREEN_WIDTH // 2, 745))
        )
        self.draw_notifications(surface, start_y=690)

   # =========================================================================
    # MODAL DE PAUSA CORRIGIDO (SEM VAZAMENTO DE TEXTO)
    # =========================================================================

    @staticmethod
    def get_pause_button_rects() -> List[pygame.Rect]:
        btn_w = 460
        btn_h = 50
        gap = 14
        start_x = (SCREEN_WIDTH - btn_w) // 2
        start_y = 258
        return [
            pygame.Rect(start_x, start_y + idx * (btn_h + gap), btn_w, btn_h)
            for idx in range(4)
        ]

    def draw_pause_overlay(
        self,
        surface: pygame.Surface,
        selected_index: int = 0
    ) -> None:
        overlay = pygame.Surface((SCREEN_WIDTH, PLAYFIELD_HEIGHT), pygame.SRCALPHA)
        overlay.fill((6, 9, 18, 205))
        surface.blit(overlay, (0, 0))

        modal_rect = pygame.Rect(SCREEN_WIDTH // 2 - 280, 130, 560, 460)
        pygame.draw.rect(surface, (14, 20, 36), modal_rect, border_radius=12)
        pygame.draw.rect(surface, COLOR_CYAN, modal_rect, width=3, border_radius=12)
        self._draw_retro_corner_brackets(surface, modal_rect, COLOR_GOLD)

        p_surf = self.font_title.render("JOGO PAUSADO", True, COLOR_GOLD)
        surface.blit(p_surf, p_surf.get_rect(center=(SCREEN_WIDTH // 2, modal_rect.y + 50)))

        sub_surf = self.font_small.render(
            "SIMULAÇÃO SUSPENSA — TEMPORIZADORES EM ESPERA",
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
            b_rect = btn_rects[idx]
            is_sel = idx == selected_index

            if is_sel:
                bg_col = (26, 52, 48) if idx == 0 else (28, 38, 66)
                border_col = COLOR_GREEN if idx == 0 else COLOR_GOLD
                txt_col = COLOR_GREEN if idx == 0 else COLOR_YELLOW
                display_txt = f">>  {label}  <<"
            else:
                bg_col = (18, 24, 42)
                border_col = COLOR_DARK_GRAY
                txt_col = COLOR_WHITE
                display_txt = label

            pygame.draw.rect(surface, bg_col, b_rect, border_radius=8)
            pygame.draw.rect(surface, border_col, b_rect, width=2, border_radius=8)

            # Garante que qualquer rótulo caiba sempre dentro da largura interna do botão
            lbl_surf = self.font_subtitle.render(display_txt, True, txt_col)
            if lbl_surf.get_width() > b_rect.width - 24:
                lbl_surf = self.font_hud.render(display_txt, True, txt_col)
            surface.blit(lbl_surf, lbl_surf.get_rect(center=b_rect.center))

        footer_hint = "[SETAS/MOUSE] Navegar  |  [ENTER/CLIQUE] Confirmar  |  [ESC/P] Continuar"
        f_surf = self.font_small.render(footer_hint, True, COLOR_GRAY)
        surface.blit(f_surf, f_surf.get_rect(center=(SCREEN_WIDTH // 2, modal_rect.bottom - 26)))

    @staticmethod
    def get_game_over_button_rects() -> List[pygame.Rect]:
        """Retorna os retângulos dos 5 botões do modal de Fim de Jogo."""
        btn_w = 540
        btn_h = 38
        gap = 8
        start_x = (SCREEN_WIDTH - btn_w) // 2
        start_y = 458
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
        """
        Renderiza o novo modal unificado de Fim de Jogo dentro da área de combate
        (sem sobrepor o HUD superior nem o Footer de Status inferior).
        """
        overlay = pygame.Surface((SCREEN_WIDTH, PLAYFIELD_HEIGHT), pygame.SRCALPHA)
        overlay.fill((12, 6, 14, 215))
        surface.blit(overlay, (0, 0))

        # Container principal do Modal de Fim de Jogo (inspirado na área demarcada em Fim de Jogo.png)
        modal_rect = pygame.Rect(SCREEN_WIDTH // 2 - 310, 66, 620, 646)
        pygame.draw.rect(surface, (14, 18, 32), modal_rect, border_radius=14)
        pygame.draw.rect(surface, COLOR_CRIMSON, modal_rect, width=3, border_radius=14)
        self._draw_retro_corner_brackets(surface, modal_rect, COLOR_GOLD, corner_len=20)

        # Cabeçalho do Modal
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
                "RELATÓRIO DE COMBATE DA MISSÃO — NAVE ABATIDA",
                True,
                COLOR_GRAY
            )
            surface.blit(sub_surf, sub_surf.get_rect(center=(SCREEN_WIDTH // 2, modal_rect.y + 78)))

        # Painel interno estruturado de estatísticas (duas colunas alinhadas: Rótulo à esq. | Valor à dir.)
        stats_panel = pygame.Rect(modal_rect.x + 40, modal_rect.y + 104, modal_rect.width - 80, 270)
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

        # Seção de Botões de Ação do Modal de Fim de Jogo
        btn_rects = self.get_game_over_button_rects()
        for idx, (shortcut_txt, action_txt) in enumerate(self.GAME_OVER_BUTTON_ITEMS):
            b_rect = btn_rects[idx]
            is_sel = idx == selected_button_index

            if is_sel:
                bg_col = (22, 50, 38) if idx == 0 else (26, 36, 62)
                border_col = COLOR_GREEN if idx == 0 else COLOR_GOLD
                txt_col = COLOR_GREEN if idx == 0 else COLOR_YELLOW
            else:
                bg_col = (18, 22, 38)
                border_col = (44, 52, 74)
                txt_col = COLOR_GREEN if idx == 0 else COLOR_CYAN

            pygame.draw.rect(surface, bg_col, b_rect, border_radius=7)
            pygame.draw.rect(surface, border_col, b_rect, width=2 if is_sel else 1, border_radius=7)

            full_label = f"{shortcut_txt} — {action_txt}"
            if is_sel:
                full_label = f">>  {full_label}  <<"

            b_surf = self.font_body.render(full_label, True, txt_col)
            surface.blit(b_surf, b_surf.get_rect(center=b_rect.center))

        self.draw_notifications(surface, start_y=36)

    # =========================================================================
    # SEÇÃO DE RANKINGS REDESENHADA (PAINEL ESTRUTURADO + BOTÃO "VOLTAR")
    # =========================================================================

    @staticmethod
    def get_high_scores_back_button_rect() -> pygame.Rect:
        """Retorna o retângulo do botão 'Voltar' na tela de Rankings."""
        return pygame.Rect(SCREEN_WIDTH // 2 - 150, 728, 300, 46)

    @staticmethod
    def get_high_scores_filter_button_rect() -> pygame.Rect:
        """Retorna o retângulo clicável da barra de alternância de filtro (TAB)."""
        return pygame.Rect(SCREEN_WIDTH // 2 - 310, 92, 620, 34)

    def draw_high_scores(
        self,
        surface: pygame.Surface,
        scores_list: List[Dict[str, Any]],
        filter_label: str,
        back_button_hovered: bool = True
    ) -> None:
        title_surf = self.font_title.render("RANKING — TOP 10 PILOTOS", True, COLOR_GOLD)
        surface.blit(title_surf, title_surf.get_rect(center=(SCREEN_WIDTH // 2, 52)))

        # Barra de filtro superior (Global vs Save Ativo)
        filter_rect = self.get_high_scores_filter_button_rect()
        pygame.draw.rect(surface, (16, 26, 44), filter_rect, border_radius=6)
        pygame.draw.rect(surface, COLOR_CYAN, filter_rect, width=1, border_radius=6)
        sub_surf = self.font_small.render(
            f"Filtro Ativo: {filter_label}   |   [TAB / CLIQUE] Alternar Global / Save Ativo",
            True,
            COLOR_CYAN
        )
        surface.blit(sub_surf, sub_surf.get_rect(center=filter_rect.center))

        # Painel principal da tabela de Ranking (isola do fundo estrelado para leitura limpa)
        table_panel = pygame.Rect(50, 140, SCREEN_WIDTH - 100, 566)
        pygame.draw.rect(surface, (12, 16, 28), table_panel, border_radius=12)
        pygame.draw.rect(surface, COLOR_DARK_GRAY, table_panel, width=2, border_radius=12)
        self._draw_retro_corner_brackets(surface, table_panel, COLOR_CYAN, corner_len=16)

        # Cabeçalho das colunas com fundo próprio e coordenadas X dedicadas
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

                # Badge de Posição (#1 a #10)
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

                # Nome do Piloto
                pilot_name = str(row.get("player_name", "Piloto"))[:15]
                p_surf = self.font_hud.render(pilot_name, True, text_color)
                surface.blit(p_surf, p_surf.get_rect(midleft=(col_pilot_x, cy)))

                # Pontuação
                score_val = f"{int(row.get('score', 0))} pts"
                s_surf = self.font_hud.render(score_val, True, COLOR_GOLD if idx == 0 else text_color)
                surface.blit(s_surf, s_surf.get_rect(midright=(col_score_right, cy)))

                # Distância
                dist_val = f"{float(row.get('distance', 0.0)):0.1f} m"
                d_surf = self.font_body.render(dist_val, True, COLOR_CYAN if idx < 3 else COLOR_WHITE)
                surface.blit(d_surf, d_surf.get_rect(midright=(col_dist_right, cy)))

                # Abates (Asteroides / OVNIs / Boss)
                ast_c = int(row.get("asteroids_destroyed", 0))
                ufo_c = int(row.get("ufos_destroyed", 0))
                boss_c = int(row.get("bosses_defeated", 0))
                kills_str = f"{ast_c:3d} / {ufo_c:2d} / {boss_c:1d}"
                k_surf = self.font_body.render(kills_str, True, COLOR_PURPLE if ufo_c > 0 or boss_c > 0 else COLOR_GRAY)
                surface.blit(k_surf, k_surf.get_rect(center=(col_kills_center, cy)))

                # Data / Hora
                date_str = str(row.get("played_at", ""))[:16]
                dt_surf = self.font_small.render(date_str, True, COLOR_GRAY)
                surface.blit(dt_surf, dt_surf.get_rect(midright=(col_date_right, cy)))

        # Botão visível "Voltar"
        back_rect = self.get_high_scores_back_button_rect()
        pygame.draw.rect(
            surface,
            (22, 54, 38) if back_button_hovered else (16, 26, 38),
            back_rect,
            border_radius=8
        )
        pygame.draw.rect(
            surface,
            COLOR_GREEN if back_button_hovered else COLOR_CYAN,
            back_rect,
            width=2,
            border_radius=8
        )
        b_label = ">>  Voltar  <<" if back_button_hovered else "Voltar"
        b_surf = self.font_subtitle.render(
            b_label, True, COLOR_GREEN if back_button_hovered else COLOR_WHITE
        )
        surface.blit(b_surf, b_surf.get_rect(center=back_rect.center))