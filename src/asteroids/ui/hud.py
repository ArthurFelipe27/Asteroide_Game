"""
Módulo de Interface Gráfica (UI):
Menu Principal Dinâmico, Seleção de Fases, Introdução Narrativa,
Seção 'Fragmentos & Conquistas' (com Leitor de Fragmentos), Seção 'Configuração',
Seção 'Créditos', Gerenciador de Saves, Loja, HUD e Fila de Notificações.
"""

from collections import deque
import math
import random
from typing import List, Dict, Any, Optional, Deque
import pygame
from asteroids.core.settings import (
    SCREEN_WIDTH,
    SCREEN_HEIGHT,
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
    COLOR_PURPLE,
    SHIP_COLOR_OPTIONS,
    DEFAULT_SHIP_COLOR_KEY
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
                random.randint(0, SCREEN_HEIGHT),
                random.choice([1, 1, 2]),
                random.randint(110, 245)
            )
            for _ in range(110)
        ]
        self.notifications: List[Notification] = []
        self.notification_queue: Deque[Notification] = deque()

    def notify(self, text: str, color: tuple = COLOR_GREEN, duration: float = 2.8) -> None:
        """
        Enfileira ou exibe uma notificação visual sem sobreposição e sem duplicar
        a mesma mensagem caso já esteja visível ou na fila imediata.
        """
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
        """
        Renderiza a seção 'Fragmentos & Conquistas' exclusiva do save selecionado.
        - Aba 0: Conquistas (Achievements) com progresso e estado
        - Aba 1: Fragmentos Narrativos com modal de leitura completa
        """
        title_surf = self.font_title.render("FRAGMENTOS & CONQUISTAS", True, COLOR_CYAN)
        surface.blit(title_surf, title_surf.get_rect(center=(SCREEN_WIDTH // 2, 42)))

        if active_profile is None:
            warn_box = pygame.Rect(SCREEN_WIDTH // 2 - 320, 240, 640, 180)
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
        surface.blit(p_surf, p_surf.get_rect(center=(SCREEN_WIDTH // 2, 76)))

        # Abas superiores
        tab0_rect = pygame.Rect(SCREEN_WIDTH // 2 - 290, 96, 275, 36)
        tab1_rect = pygame.Rect(SCREEN_WIDTH // 2 + 15, 96, 275, 36)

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

        # Conteúdo da Aba 0: Conquistas
       # Conteúdo da Aba 0: Conquistas (com paginação deslizante para as 20 conquistas)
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
             card = pygame.Rect(70, 144 + render_slot * 104, SCREEN_WIDTH - 140, 94)
             bg = (22, 32, 50) if is_sel else ((16, 24, 36) if is_unlocked else (12, 14, 22))
             border = COLOR_GOLD if is_sel else (COLOR_GREEN if is_unlocked else COLOR_DARK_GRAY)

             pygame.draw.rect(surface, bg, card, border_radius=8)
             pygame.draw.rect(surface, border, card, width=2, border_radius=8)

             icon_rect = pygame.Rect(card.x + 16, card.y + 18, 54, 58)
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
                 (card.x + 84, card.y + 10)
             )
             surface.blit(
                 self.font_body.render(
                     ach["description"], True, COLOR_WHITE if is_unlocked else COLOR_GRAY
                 ),
                 (card.x + 84, card.y + 38)
             )

             cat_label = ach.get("category", "")
             prog_str = f"Progresso: {ach['progress_text']}   |   {cat_label}"
             surface.blit(
                 self.font_small.render(prog_str, True, COLOR_CYAN),
                 (card.x + 84, card.y + 66)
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
                     (card.right - 205, card.y + 64)
                 )

         footer = (
             f"Conquista {cursor_index + 1}/{total_ach}  |  "
             "[TAB / SETAS ESQ-DIR] Alternar Aba  |  [SETAS CIMA/BAIXO] Navegar  |  [ESC] Voltar"
         )
         surface.blit(
             self.font_small.render(footer, True, COLOR_GREEN),
             self.font_small.render(footer, True, COLOR_GREEN).get_rect(center=(SCREEN_WIDTH // 2, 708))
         )

        # Conteúdo da Aba 1: Fragmentos Narrativos
        else:
            for idx, frag in enumerate(fragments_list):
                is_sel = idx == cursor_index
                is_col = frag["is_collected"]
                card = pygame.Rect(70, 144 + idx * 104, SCREEN_WIDTH - 140, 94)
                bg = (24, 30, 52) if is_sel else ((16, 22, 38) if is_col else (12, 14, 22))
                border = COLOR_CYAN if is_sel else (COLOR_GOLD if is_col else COLOR_DARK_GRAY)

                pygame.draw.rect(surface, bg, card, border_radius=8)
                pygame.draw.rect(surface, border, card, width=2, border_radius=8)

                title_col = COLOR_WHITE if is_col else COLOR_GRAY
                surface.blit(
                    self.font_subtitle.render(f"{frag['order']:02d}. {frag['title']}", True, title_col),
                    (card.x + 20, card.y + 12)
                )

                origin_str = f"Origem: {frag['phase_label']} — {frag['sector']} ({frag['category']})"
                surface.blit(
                    self.font_small.render(origin_str, True, COLOR_CYAN if is_col else COLOR_GRAY),
                    (card.x + 20, card.y + 42)
                )

                hint_str = (
                    "Pressione [ENTER] para abrir e ler o registro completo."
                    if is_col
                    else f"Pista: {frag['unlock_condition']}"
                )
                surface.blit(
                    self.font_small.render(hint_str, True, COLOR_YELLOW if is_col else COLOR_GRAY),
                    (card.x + 20, card.y + 66)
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
                self.font_small.render(footer, True, COLOR_GREEN).get_rect(center=(SCREEN_WIDTH // 2, 708))
            )

            # Janela Modal de Leitura do Fragmento Coletado
            if reading_fragment is not None:
                overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
                overlay.fill((6, 8, 16, 230))
                surface.blit(overlay, (0, 0))

                modal = pygame.Rect(80, 110, SCREEN_WIDTH - 160, 520)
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

        self.draw_notifications(surface, start_y=655)

    # =========================================================================
    # SEÇÃO: CRÉDITOS
    # =========================================================================

    def draw_credits_screen(self, surface: pygame.Surface) -> None:
        """Renderiza a seção oficial 'Créditos' em estilo arcade retrô."""
        title_surf = self.font_title.render("CRÉDITOS", True, COLOR_GOLD)
        surface.blit(title_surf, title_surf.get_rect(center=(SCREEN_WIDTH // 2, 85)))

        panel = pygame.Rect(SCREEN_WIDTH // 2 - 310, 145, 620, 420)
        pygame.draw.rect(surface, (16, 22, 38), panel, border_radius=12)
        pygame.draw.rect(surface, COLOR_CYAN, panel, width=3, border_radius=12)

        # Criador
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

        # Testadores
        t_header = self.font_subtitle.render("TESTADORES", True, COLOR_CYAN)
        surface.blit(t_header, t_header.get_rect(center=(SCREEN_WIDTH // 2, panel.y + 225)))

        testers = ["Saymon", "Kevy Alves"]
        for idx, tester_name in enumerate(testers):
            t_surf = self.font_subtitle.render(f"• {tester_name}", True, COLOR_WHITE)
            surface.blit(
                t_surf,
                t_surf.get_rect(center=(SCREEN_WIDTH // 2, panel.y + 278 + idx * 46))
            )

        btn_rect = pygame.Rect(SCREEN_WIDTH // 2 - 250, 615, 500, 48)
        pygame.draw.rect(surface, (20, 48, 36), btn_rect, border_radius=8)
        pygame.draw.rect(surface, COLOR_GREEN, btn_rect, width=2, border_radius=8)
        back_surf = self.font_hud.render(
            "[ENTER], [ESC] ou [BACKSPACE] — VOLTAR AO MENU PRINCIPAL",
            True,
            COLOR_GREEN
        )
        surface.blit(back_surf, back_surf.get_rect(center=btn_rect.center))

    # =========================================================================
    # SELEÇÃO DE FASES DA CAMPANHA E INTRODUÇÃO NARRATIVA (7 SLIDES)
    # =========================================================================

    def draw_phase_select_screen(
        self,
        surface: pygame.Surface,
        phases: List[CampaignPhase],
        selected_index: int,
        active_profile: Optional[Dict[str, Any]]
    ) -> None:
        title_surf = self.font_title.render("SELEÇÃO DE MISSÃO — CAMPANHA", True, COLOR_CYAN)
        surface.blit(title_surf, title_surf.get_rect(center=(SCREEN_WIDTH // 2, 48)))

        if active_profile:
            prof_str = (
                f"PILOTO ATIVO: Save {active_profile['slot_number']} ({active_profile['player_name']})  |  "
                f"MOEDAS: {active_profile['coins']}  |  RECORDE: {active_profile['high_score']} pts"
            )
            p_surf = self.font_small.render(prof_str, True, COLOR_GOLD)
            surface.blit(p_surf, p_surf.get_rect(center=(SCREEN_WIDTH // 2, 84)))

        if not phases:
            empty_surf = self.font_subtitle.render("Nenhuma fase disponível.", True, COLOR_RED)
            surface.blit(empty_surf, empty_surf.get_rect(center=(SCREEN_WIDTH // 2, 360)))
            return

        phase = phases[max(0, min(selected_index, len(phases) - 1))]

        card_rect = pygame.Rect(SCREEN_WIDTH // 2 - 330, 110, 660, 495)
        pygame.draw.rect(surface, (16, 22, 38), card_rect, border_radius=12)
        pygame.draw.rect(surface, COLOR_CYAN, card_rect, width=3, border_radius=12)

        cover_box = pygame.Rect(card_rect.x + 30, card_rect.y + 22, card_rect.width - 60, 340)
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
            status_badge.get_rect(center=(SCREEN_WIDTH // 2, cover_box.bottom + 108))
        )

        btn_rect = pygame.Rect(SCREEN_WIDTH // 2 - 270, 624, 540, 46)
        pygame.draw.rect(surface, (20, 52, 38), btn_rect, border_radius=8)
        pygame.draw.rect(surface, COLOR_GREEN, btn_rect, width=2, border_radius=8)
        btn_txt = self.font_hud.render(
         f">> PRESSIONE [ENTER] OU [ESPAÇO] PARA INICIAR: {phase.title.upper()} <<",
         True,
         COLOR_GREEN
        )
        surface.blit(btn_txt, btn_txt.get_rect(center=btn_rect.center))

        footer_str = "[ENTER / ESPAÇO] Iniciar Missão   |   [ESC / BACKSPACE] Voltar ao Menu Principal"
        f_surf = self.font_small.render(footer_str, True, COLOR_GRAY)
        surface.blit(f_surf, f_surf.get_rect(center=(SCREEN_WIDTH // 2, 704)))

    def draw_story_intro_screen(
        self,
        surface: pygame.Surface,
        story_controller: StoryIntroController
    ) -> None:
        phase = story_controller.phase
        slide = story_controller.current_slide
        if phase is None or slide is None:
            return

        header_rect = pygame.Rect(60, 18, SCREEN_WIDTH - 120, 38)
        pygame.draw.rect(surface, (16, 20, 34), header_rect, border_radius=6)
        pygame.draw.rect(surface, COLOR_DARK_GRAY, header_rect, width=1, border_radius=6)

        h_left = self.font_hud.render(f"CAMPANHA: {phase.title}", True, COLOR_CYAN)
        surface.blit(h_left, (header_rect.x + 18, header_rect.y + 9))

        prog_str = f"SLIDE {story_controller.progress_label}"
        h_right = self.font_hud.render(prog_str, True, COLOR_GOLD)
        surface.blit(h_right, h_right.get_rect(midright=(header_rect.right - 18, header_rect.centery)))

        img_frame = pygame.Rect(60, 66, SCREEN_WIDTH - 120, 430)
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

        caption_box = pygame.Rect(60, 508, SCREEN_WIDTH - 120, 168)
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
        surface.blit(cmd_surf, cmd_surf.get_rect(center=(SCREEN_WIDTH // 2, 708)))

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
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((35, 5, 10, int(45 + 55 * pulse)))
        surface.blit(overlay, (0, 0))

        if intro_phase in (1, 2):
            warn_surf = self.font_subtitle.render(
                "⚠ ALERTA: AMEAÇA GIGANTE DETECTADA ⚠", True, COLOR_RED
            )
            surface.blit(
                warn_surf, warn_surf.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 - 40))
            )
            sub_surf = self.font_body.render(
                "Cinturão de asteroides se dissipando... Prepare-se para o impacto!",
                True, COLOR_YELLOW
            )
            surface.blit(
                sub_surf, sub_surf.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2))
            )
        elif intro_phase >= 3:
            boss_title = self.font_title.render("ASTEROID BOSS", True, COLOR_ORANGE)
            surface.blit(
                boss_title, boss_title.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 + 55))
            )

    def draw_victory_banner(
        self, surface: pygame.Surface, reward_points: int, reward_coins: int
    ) -> None:
        panel = pygame.Rect(SCREEN_WIDTH // 2 - 310, SCREEN_HEIGHT // 2 - 95, 620, 175)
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
    # HUD DE PARTIDA
    # =========================================================================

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
            f"Próx. bônus (+2 moedas): {next_coin_mile}m", True, COLOR_GRAY
        )
        surface.blit(mile_surf, mile_surf.get_rect(topright=(SCREEN_WIDTH - 20, 38)))

        if boss is not None and not boss.defeated:
            self.draw_boss_health_bar(surface, boss)

        panel_left = pygame.Rect(18, SCREEN_HEIGHT - 114, 405, 98)
        pygame.draw.rect(surface, (16, 20, 32), panel_left, border_radius=6)
        pygame.draw.rect(surface, COLOR_DARK_GRAY, panel_left, width=1, border_radius=6)

        if shield.charges == shield.max_charges:
            shield_txt = (
                f"ESCUDO: PRONTO [{shield.charges}/{shield.max_charges} CARGAS] "
                f"(Recarga: {shield.total_cooldown:0.1f}s)"
            )
            s_color = COLOR_GREEN
        elif shield.charges > 0:
            shield_txt = (
                f"ESCUDO: ATIVO [{shield.charges}/{shield.max_charges}] "
                f"Recarregando +1 ({shield.cooldown_remaining:0.1f}s)"
            )
            s_color = COLOR_CYAN
        else:
            shield_txt = (
                f"ESCUDO: RECARREGANDO [0/{shield.max_charges}] "
                f"({shield.cooldown_remaining:0.1f}s / {shield.total_cooldown:0.1f}s)"
            )
            s_color = COLOR_YELLOW

        surface.blit(self.font_small.render(shield_txt, True, s_color), (28, SCREEN_HEIGHT - 106))

        bar_bg = pygame.Rect(28, SCREEN_HEIGHT - 86, 382, 7)
        pygame.draw.rect(surface, (30, 35, 50), bar_bg, border_radius=3)
        progress = (
            1.0
            if not shield.is_recharging
            else 1.0 - (shield.cooldown_remaining / max(0.001, shield.total_cooldown))
        )
        bar_fill = pygame.Rect(
            28, SCREEN_HEIGHT - 86, int(382 * max(0.0, min(1.0, progress))), 7
        )
        pygame.draw.rect(surface, s_color, bar_fill, border_radius=3)

        w_color = (
            COLOR_CYAN
            if weapon.level == 1
            else (COLOR_YELLOW if weapon.level == 2 else COLOR_PURPLE)
        )
        cool_badge = f" [Resfr. Nv.{weapon.cooling_level}]" if weapon.cooling_level > 0 else ""
        w_surf = self.font_small.render(
            f"ARMA (Nv.{weapon.level}): {weapon.name}{cool_badge}", True, w_color
        )
        surface.blit(w_surf, (28, SCREEN_HEIGHT - 73))

        heat_pct = weapon.heat_percentage
        if weapon.overheated:
            heat_txt = f"TEMP: SUPERAQUECIDA! BLOQUEADA ({weapon.overheat_timer:0.1f}s)"
            h_color = COLOR_RED
        else:
            heat_txt = f"TEMP. ARMA: {heat_pct:0.0f}% (+{weapon.heat_per_shot:0.0f}%/tiro)"
            if heat_pct < 50.0:
                h_color = COLOR_GREEN
            elif heat_pct < 80.0:
                h_color = COLOR_YELLOW
            else:
                h_color = COLOR_ORANGE

        surface.blit(self.font_small.render(heat_txt, True, h_color), (28, SCREEN_HEIGHT - 53))

        h_bar_bg = pygame.Rect(28, SCREEN_HEIGHT - 32, 382, 8)
        pygame.draw.rect(surface, (30, 35, 50), h_bar_bg, border_radius=3)
        h_ratio = max(0.0, min(1.0, heat_pct / max(1.0, weapon.max_heat)))
        if h_ratio > 0.0:
            h_bar_fill = pygame.Rect(28, SCREEN_HEIGHT - 32, int(382 * h_ratio), 8)
            pygame.draw.rect(surface, h_color, h_bar_fill, border_radius=3)

        panel_right = pygame.Rect(SCREEN_WIDTH - 388, SCREEN_HEIGHT - 92, 370, 76)
        pygame.draw.rect(surface, (16, 20, 32), panel_right, border_radius=6)
        pygame.draw.rect(surface, COLOR_DARK_GRAY, panel_right, width=1, border_radius=6)

        if extra_life is not None:
            if extra_life.is_invulnerable:
                el_txt = f"VIDA EXTRA: {extra_life.available_units} [INVULNERÁVEL: {extra_life.invulnerable_timer:0.1f}s]"
                el_color = COLOR_YELLOW
            elif extra_life.available_units > 0:
                el_txt = f"Vida Extra: {extra_life.available_units} (Pronta p/ Impacto Fatal)"
                el_color = COLOR_GREEN
            else:
                el_txt = "Vida Extra: 0"
                el_color = COLOR_GRAY
            surface.blit(
                self.font_small.render(el_txt, True, el_color),
                (panel_right.x + 12, SCREEN_HEIGHT - 84)
            )

        if sonic_power is not None:
            if not sonic_power.unlocked:
                sp_txt = "PODER SÔNICO [Q]: BLOQUEADO (Loja)"
                sp_color = COLOR_GRAY
                sp_prog = 0.0
            elif sonic_power.is_ready:
                sp_txt = "PODER SÔNICO [Q]: DISPONÍVEL!"
                sp_color = COLOR_CYAN
                sp_prog = 1.0
            else:
                sp_txt = f"PODER SÔNICO [Q]: RECARGA ({sonic_power.cooldown_remaining:0.1f}s)"
                sp_color = COLOR_PURPLE
                sp_prog = 1.0 - (
                    sonic_power.cooldown_remaining / max(0.001, sonic_power.cooldown_duration)
                )

            surface.blit(
                self.font_small.render(sp_txt, True, sp_color),
                (panel_right.x + 12, SCREEN_HEIGHT - 60)
            )

            s_bar_bg = pygame.Rect(panel_right.x + 12, SCREEN_HEIGHT - 36, 346, 8)
            pygame.draw.rect(surface, (30, 35, 50), s_bar_bg, border_radius=3)
            if sp_prog > 0.0:
                s_bar_fill = pygame.Rect(
                    panel_right.x + 12,
                    SCREEN_HEIGHT - 36,
                    int(346 * max(0.0, min(1.0, sp_prog))),
                    8
                )
                pygame.draw.rect(surface, sp_color, s_bar_fill, border_radius=3)

        self.draw_notifications(surface)

    # =========================================================================
    # MENU PRINCIPAL REFORMULADO, CONFIGURAÇÃO E CONTROLES
    # =========================================================================

    def draw_main_menu(
        self,
        surface: pygame.Surface,
        active_profile: Optional[Dict[str, Any]],
        selected_index: int,
        options: List[str]
    ) -> None:
        title_surf = self.font_title.render("ASTEROIDS 2D", True, COLOR_CYAN)
        surface.blit(title_surf, title_surf.get_rect(center=(SCREEN_WIDTH // 2, 55)))

        box_rect = pygame.Rect(SCREEN_WIDTH // 2 - 350, 92, 700, 72)
        pygame.draw.rect(surface, (18, 24, 42), box_rect, border_radius=8)
        pygame.draw.rect(surface, COLOR_CYAN, box_rect, width=2, border_radius=8)

        if active_profile:
            p_text = (
                f"SAVE {active_profile['slot_number']}: {active_profile['player_name']}  |  "
                f"MOEDAS: {active_profile['coins']}  |  RECORDE: {active_profile['high_score']} pts"
            )
            u_text = (
                f"Conquistas: {active_profile.get('achievements_count', 0)}/20  |  "
                f"Fragmentos: {active_profile.get('fragments_count', 0)}/5  |  "
                f"OVNIs Abatidos: {active_profile.get('total_ufos', 0)}"
            )
            surface.blit(
                self.font_hud.render(p_text, True, COLOR_GOLD),
                self.font_hud.render(p_text, True, COLOR_GOLD).get_rect(center=(SCREEN_WIDTH // 2, 114))
            )
            surface.blit(
                self.font_small.render(u_text, True, COLOR_GRAY),
                self.font_small.render(u_text, True, COLOR_GRAY).get_rect(center=(SCREEN_WIDTH // 2, 142))
            )
        else:
            empty_msg = "NENHUM SAVE SELECIONADO — Acesse 'Selecionar Save' para criar um perfil"
            surface.blit(
                self.font_body.render(empty_msg, True, COLOR_YELLOW),
                self.font_body.render(empty_msg, True, COLOR_YELLOW).get_rect(center=(SCREEN_WIDTH // 2, 128))
            )

        step_y = 42 if len(options) <= 9 else 38
        start_y = 192
        for idx, text in enumerate(options):
            is_sel = idx == selected_index
            color = COLOR_GREEN if is_sel else COLOR_WHITE
            prefix = ">> " if is_sel else "   "
            opt_surf = self.font_subtitle.render(f"{prefix}{text}", True, color)
            surface.blit(
                opt_surf, opt_surf.get_rect(center=(SCREEN_WIDTH // 2, start_y + idx * step_y))
            )

        footer = "Use [SETAS CIMA/BAIXO] para navegar e [ENTER] para confirmar"
        surface.blit(
            self.font_small.render(footer, True, COLOR_GRAY),
            self.font_small.render(footer, True, COLOR_GRAY).get_rect(center=(SCREEN_WIDTH // 2, 712))
        )
        self.draw_notifications(surface, start_y=655)

    def draw_controls_screen(self, surface: pygame.Surface) -> None:
        title_surf = self.font_title.render("COMO JOGAR — CONTROLES E TÁTICAS", True, COLOR_CYAN)
        surface.blit(title_surf, title_surf.get_rect(center=(SCREEN_WIDTH // 2, 55)))

        cmd_panel = pygame.Rect(70, 95, SCREEN_WIDTH - 140, 290)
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

        tips_panel = pygame.Rect(70, 405, SCREEN_WIDTH - 140, 235)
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

        btn_rect = pygame.Rect(SCREEN_WIDTH // 2 - 260, 662, 520, 46)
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
        """
        Renderiza a seção 'CONFIGURAÇÃO — ÁUDIO E SISTEMA', incorporando os três
        controles independentes de volume (0 a 10) e acesso rápido aos controles.
        """
        title_surf = self.font_title.render("CONFIGURAÇÃO — ÁUDIO", True, COLOR_CYAN)
        surface.blit(title_surf, title_surf.get_rect(center=(SCREEN_WIDTH // 2, 65)))

        sub_surf = self.font_body.render(
            "Ajuste os volumes de forma independente (0 = Silencioso | 10 = Máximo):",
            True,
            COLOR_GRAY
        )
        surface.blit(sub_surf, sub_surf.get_rect(center=(SCREEN_WIDTH // 2, 112)))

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
            card_rect = pygame.Rect(95, 148 + idx * 135, SCREEN_WIDTH - 190, 118)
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
            surface.blit(minus_surf, (card_rect.x + 28, card_rect.y + 52))

            bar_start_x = card_rect.x + 84
            bar_y = card_rect.y + 54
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
            surface.blit(plus_surf, (bar_start_x + 10 * (seg_w + seg_gap) + 8, card_rect.y + 52))

            desc_surf = self.font_small.render(desc, True, COLOR_GRAY)
            surface.blit(desc_surf, (card_rect.x + 28, card_rect.y + 88))

        is_back_sel = selected_row == 3
        btn_rect = pygame.Rect(SCREEN_WIDTH // 2 - 250, 568, 500, 50)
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
            self.font_small.render(footer, True, COLOR_GREEN).get_rect(center=(SCREEN_WIDTH // 2, 704))
        )
        self.draw_notifications(surface, start_y=645)

    def draw_music_credit_modal(
        self, surface: pygame.Surface, modal: MusicCreditModal
    ) -> None:
        modal.draw(surface, self.font_hud, self.font_body, self.font_small)

    # =========================================================================
    # SELECIONAR SAVE (COM CRIAÇÃO INTEGRADA) E LOJA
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
        surface.blit(title_surf, title_surf.get_rect(center=(SCREEN_WIDTH // 2, 52)))

        for i in range(3):
            slot_num = i + 1
            slot_data = slots[i]
            is_selected = i == selected_slot_index
            is_active = active_slot_number == slot_num

            card_rect = pygame.Rect(80, 100 + i * 176, SCREEN_WIDTH - 160, 158)
            bg_color = (24, 32, 54) if is_selected else (15, 20, 34)
            border_color = COLOR_GREEN if is_selected else (COLOR_CYAN if is_active else COLOR_DARK_GRAY)

            pygame.draw.rect(surface, bg_color, card_rect, border_radius=10)
            pygame.draw.rect(surface, border_color, card_rect, width=2, border_radius=10)

            badge = " [ATIVO]" if is_active else ""
            header_str = f"SAVE {slot_num}{badge}"

            if slot_data is None:
                surface.blit(
                    self.font_subtitle.render(f"{header_str} — [SLOT VAZIO]", True, COLOR_GRAY),
                    (card_rect.x + 24, card_rect.y + 22)
                )
                prompt_str = "Pressione [ENTER] ou [C] para CRIAR NOVO SAVE neste slot."
                surface.blit(
                    self.font_body.render(prompt_str, True, COLOR_YELLOW if is_selected else COLOR_GRAY),
                    (card_rect.x + 24, card_rect.y + 78)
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
                    (card_rect.x + 24, card_rect.y + 14)
                )
                coins_str = f"Moedas: {slot_data['coins']} | Vida Extra: {slot_data.get('extra_life', 0)}"
                surface.blit(
                    self.font_hud.render(coins_str, True, COLOR_GOLD),
                    (card_rect.right - 335, card_rect.y + 16)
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
                        (card_rect.x + 24, card_rect.y + 56 + r_idx * 27)
                    )
                for r_idx, text in enumerate(col2):
                    surface.blit(
                        self.font_small.render(text, True, COLOR_GRAY),
                        (card_rect.x + 415, card_rect.y + 56 + r_idx * 27)
                    )

        help_txt = (
            "[SETAS] Escolher Slot | [ENTER] Selecionar / Criar Save | "
            "[J] Jogar com este Save | [X/DEL] Excluir | [ESC] Voltar"
        )
        surface.blit(
            self.font_small.render(help_txt, True, COLOR_GREEN),
            self.font_small.render(help_txt, True, COLOR_GREEN).get_rect(center=(SCREEN_WIDTH // 2, 684))
        )

        if confirm_delete_slot is not None:
            overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
            overlay.fill((10, 5, 10, 215))
            surface.blit(overlay, (0, 0))

            modal = pygame.Rect(SCREEN_WIDTH // 2 - 280, SCREEN_HEIGHT // 2 - 115, 560, 230)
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

        self.draw_notifications(surface, start_y=645)

    def draw_create_save_screen(
        self, surface: pygame.Surface, target_slot: int, typed_name: str
    ) -> None:
        title_surf = self.font_title.render(f"CRIAR NOVO PERFIL — SAVE {target_slot}", True, COLOR_CYAN)
        surface.blit(title_surf, title_surf.get_rect(center=(SCREEN_WIDTH // 2, 160)))

        sub_surf = self.font_body.render(
            "Informe o nome do piloto para inicializar o progresso deste slot:",
            True, COLOR_GRAY
        )
        surface.blit(sub_surf, sub_surf.get_rect(center=(SCREEN_WIDTH // 2, 230)))

        box = pygame.Rect(SCREEN_WIDTH // 2 - 220, 280, 440, 70)
        pygame.draw.rect(surface, (20, 28, 48), box, border_radius=8)
        pygame.draw.rect(surface, COLOR_GREEN, box, width=2, border_radius=8)

        display_str = typed_name if typed_name else ""
        name_surf = self.font_subtitle.render(f"> {display_str}_", True, COLOR_YELLOW)
        surface.blit(name_surf, name_surf.get_rect(center=box.center))

        hint = "Pressione [ENTER] para Criar Perfil  |  [ESC] para Cancelar"
        surface.blit(
            self.font_body.render(hint, True, COLOR_GREEN),
            self.font_body.render(hint, True, COLOR_GREEN).get_rect(center=(SCREEN_WIDTH // 2, 420))
        )
        self.draw_notifications(surface, start_y=500)

    def draw_shop_screen(
        self,
        surface: pygame.Surface,
        profile: Dict[str, Any],
        store_items: List[Dict[str, Any]],
        selected_index: int,
        return_to_session: bool = False
    ) -> None:
        title_surf = self.font_title.render("LOJA DE MELHORIAS E HABILIDADES", True, COLOR_GOLD)
        surface.blit(title_surf, title_surf.get_rect(center=(SCREEN_WIDTH // 2, 40)))

        prof_bar = (
            f"PERFIL ATIVO: Save {profile['slot_number']} ({profile['player_name']})   |   "
            f"SALDO: {profile['coins']} moedas   |   "
            f"VIDA EXTRA: {profile.get('extra_life', 0)}/1"
        )
        surface.blit(
            self.font_hud.render(prof_bar, True, COLOR_CYAN),
            self.font_hud.render(prof_bar, True, COLOR_CYAN).get_rect(center=(SCREEN_WIDTH // 2, 78))
        )

        max_visible = 5
        total_items = len(store_items)
        start_idx = max(0, min(selected_index - 2, max(0, total_items - max_visible)))
        end_idx = min(total_items, start_idx + max_visible)
        visible_slice = store_items[start_idx:end_idx]

        for render_slot, item in enumerate(visible_slice):
            actual_idx = start_idx + render_slot
            is_sel = actual_idx == selected_index
            card = pygame.Rect(75, 108 + render_slot * 104, SCREEN_WIDTH - 150, 94)
            bg = (24, 30, 52) if is_sel else (15, 20, 34)
            border = COLOR_GOLD if is_sel else COLOR_DARK_GRAY

            pygame.draw.rect(surface, bg, card, border_radius=8)
            pygame.draw.rect(surface, border, card, width=2, border_radius=8)

            surface.blit(
                self.font_subtitle.render(f"{actual_idx + 1}. {item['name']}", True, COLOR_WHITE),
                (card.x + 18, card.y + 10)
            )
            price_str = f"Preço: {item['price']} moedas"
            surface.blit(
                self.font_hud.render(price_str, True, COLOR_GOLD),
                (card.right - 235, card.y + 12)
            )

            surface.blit(
                self.font_body.render(item["description"], True, COLOR_GRAY),
                (card.x + 18, card.y + 39)
            )
            surface.blit(
                self.font_small.render(f"Efeito: {item['effect_text']}", True, COLOR_CYAN),
                (card.x + 18, card.y + 65)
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
                (card.right - 265, card.y + 63)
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
            self.font_small.render(scroll_info, True, COLOR_GREEN).get_rect(center=(SCREEN_WIDTH // 2, 708))
        )
        self.draw_notifications(surface, start_y=655)

    # =========================================================================
    # PAUSA, FIM DE JOGO E RANKING
    # =========================================================================

    def draw_pause_overlay(self, surface: pygame.Surface) -> None:
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((5, 8, 16, 185))
        surface.blit(overlay, (0, 0))

        p_surf = self.font_title.render("JOGO PAUSADO", True, COLOR_YELLOW)
        surface.blit(p_surf, p_surf.get_rect(center=(SCREEN_WIDTH // 2, 260)))
        lines = [
            "[P] ou [ESC] - Retomar Partida",
            "[R] - Salvar Moedas Obtidas e Reiniciar Fase (Sem Slides)",
            "[M] - Salvar Moedas Obtidas e Voltar ao Menu Principal"
        ]
        for idx, line in enumerate(lines):
            inst = self.font_body.render(line, True, COLOR_WHITE)
            surface.blit(inst, inst.get_rect(center=(SCREEN_WIDTH // 2, 350 + idx * 42)))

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
        is_new_record: bool
    ) -> None:
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((12, 6, 12, 215))
        surface.blit(overlay, (0, 0))

        t_surf = self.font_title.render("FIM DE JOGO", True, COLOR_RED)
        surface.blit(t_surf, t_surf.get_rect(center=(SCREEN_WIDTH // 2, 95)))

        if is_new_record:
            rec_surf = self.font_subtitle.render("★ NOVO RECORDE NO PERFIL! ★", True, COLOR_YELLOW)
            surface.blit(rec_surf, rec_surf.get_rect(center=(SCREEN_WIDTH // 2, 145)))

        panel = pygame.Rect(SCREEN_WIDTH // 2 - 255, 175, 510, 275)
        pygame.draw.rect(surface, (20, 24, 38), panel, border_radius=10)
        pygame.draw.rect(surface, COLOR_DARK_GRAY, panel, width=2, border_radius=10)

        stats = [
            (f"Pontuação Final:          {score} pts", COLOR_WHITE),
            (f"Distância Percorrida:     {distance:0.1f} m", COLOR_WHITE),
            (f"Asteroides Destruídos:    {asteroids_destroyed}", COLOR_WHITE),
            (f"OVNIs / Chefes Abatidos:  {ufos_destroyed} / {bosses_defeated}", COLOR_PURPLE),
            (f"Moedas Ganhas na Partida: +{session_coins}", COLOR_GOLD),
            (f"Saldo Total do Perfil:    {total_coins} moedas", COLOR_GOLD),
            (f"Recorde do Perfil:        {max(score, high_score)} pts", COLOR_CYAN)
        ]
        for idx, (text, color) in enumerate(stats):
            surface.blit(
                self.font_body.render(text, True, color),
                (panel.x + 32, panel.y + 18 + idx * 35)
            )

        actions = [
            "[ENTER] ou [R] - Jogar Novamente (Sem rever Slides)",
            "[L] - Abrir Loja de Melhorias (Mantém Sessão da Fase)",
            "[H] - Ver Ranking Top 10",
            "[M] - Encerrar Sessão e Voltar ao Menu Principal",
            "[ESC] - Sair do Jogo"
        ]
        for idx, act in enumerate(actions):
            c = COLOR_GREEN if idx == 0 else COLOR_CYAN
            surf = self.font_body.render(act, True, c)
            surface.blit(surf, surf.get_rect(center=(SCREEN_WIDTH // 2, 485 + idx * 34)))

        self.draw_notifications(surface, start_y=40)

    def draw_high_scores(
        self,
        surface: pygame.Surface,
        scores_list: List[Dict[str, Any]],
        filter_label: str
    ) -> None:
        title_surf = self.font_title.render("RANKING - TOP 10", True, COLOR_YELLOW)
        surface.blit(title_surf, title_surf.get_rect(center=(SCREEN_WIDTH // 2, 60)))

        sub_surf = self.font_small.render(
            f"Exibindo: {filter_label}  (Pressione [TAB] para alternar Global / Perfil Ativo)",
            True, COLOR_CYAN
        )
        surface.blit(sub_surf, sub_surf.get_rect(center=(SCREEN_WIDTH // 2, 102)))

        headers = f"{'#':<3} {'PILOTO':<14} {'PONTOS':>7} {'DISTÂNCIA':>10} {'AST/OVNI/BOSS':>15} {'DATA/HORA':>18}"
        h_surf = self.font_body.render(headers, True, COLOR_CYAN)
        surface.blit(h_surf, h_surf.get_rect(center=(SCREEN_WIDTH // 2, 145)))
        pygame.draw.line(surface, COLOR_DARK_GRAY, (65, 168), (SCREEN_WIDTH - 65, 168), 2)

        if not scores_list:
            empty = self.font_subtitle.render("Nenhuma partida registrada.", True, COLOR_GRAY)
            surface.blit(empty, empty.get_rect(center=(SCREEN_WIDTH // 2, 340)))
        else:
            for idx, row in enumerate(scores_list):
                comb = f"{int(row['asteroids_destroyed'])}/{int(row.get('ufos_destroyed', 0))}/{int(row.get('bosses_defeated', 0))}"
                line = (
                    f"{idx+1:<3} {str(row['player_name'])[:13]:<14} "
                    f"{int(row['score']):>7} {float(row['distance']):>9.1f}m "
                    f"{comb:>15} {str(row['played_at'])[:16]:>18}"
                )
                c = COLOR_YELLOW if idx == 0 else (COLOR_ORANGE if idx <= 2 else COLOR_WHITE)
                r_surf = self.font_body.render(line, True, c)
                surface.blit(r_surf, r_surf.get_rect(center=(SCREEN_WIDTH // 2, 195 + idx * 38)))

        back = self.font_body.render("Pressione [ESC], [ENTER] ou [M] para voltar", True, COLOR_GREEN)
        surface.blit(back, back.get_rect(center=(SCREEN_WIDTH // 2, 675)))

    # =========================================================================
    # SEÇÃO: PERSONALIZAR NAVE (5 CORES EM PIXEL ART)
    # =========================================================================

    @staticmethod
    def get_ship_color_card_rects() -> List[pygame.Rect]:
        """Retorna os retângulos dos 5 cards de cores para suporte a clique de mouse."""
        rects: List[pygame.Rect] = []
        card_w = 164
        card_h = 270
        gap = 16
        total_w = len(SHIP_COLOR_OPTIONS) * card_w + (len(SHIP_COLOR_OPTIONS) - 1) * gap
        start_x = (SCREEN_WIDTH - total_w) // 2
        y = 195
        for idx in range(len(SHIP_COLOR_OPTIONS)):
            rects.append(pygame.Rect(start_x + idx * (card_w + gap), y, card_w, card_h))
        return rects

    def draw_ship_customization_screen(
        self,
        surface: pygame.Surface,
        active_profile: Optional[Dict[str, Any]],
        selected_index: int
    ) -> None:
        """
        Renderiza a interface de seleção de aparência da nave com prévia visual
        dos 5 sprites originais em pixel art.
        """
        title_surf = self.font_title.render("HANGAR — PERSONALIZAR NAVE", True, COLOR_CYAN)
        surface.blit(title_surf, title_surf.get_rect(center=(SCREEN_WIDTH // 2, 58)))

        sub_surf = self.font_body.render(
            "Escolha a pintura do seu caça espacial (exclusiva por Slot de Save):",
            True,
            COLOR_GRAY
        )
        surface.blit(sub_surf, sub_surf.get_rect(center=(SCREEN_WIDTH // 2, 102)))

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
            surface.blit(p_surf, p_surf.get_rect(center=(SCREEN_WIDTH // 2, 140)))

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

            # Moldura interna de prévia do sprite em pixel art
            preview_box = pygame.Rect(card.x + 20, card.y + 22, card.width - 40, 124)
            pygame.draw.rect(surface, (8, 10, 18), preview_box, border_radius=8)
            pygame.draw.rect(surface, accent_rgb, preview_box, width=1, border_radius=8)

            ship_surf = assets.get_ship_sprite(opt["key"], target_diameter=74)
            if ship_surf is not None:
                # Exibe a nave apontando para cima (como na partida)
                s_rect = ship_surf.get_rect(center=preview_box.center)
                surface.blit(ship_surf, s_rect)

            # Indicador cromático e nome da opção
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

        info_panel = pygame.Rect(SCREEN_WIDTH // 2 - 360, 500, 720, 92)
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

        back_btn = pygame.Rect(SCREEN_WIDTH // 2 - 260, 620, 520, 46)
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
        surface.blit(f_surf, f_surf.get_rect(center=(SCREEN_WIDTH // 2, 704)))
        self.draw_notifications(surface, start_y=668)

    # =========================================================================
    # MODAL DE PAUSA REFORMULADO (4 BOTÕES INTERATIVOS)
    # =========================================================================

    PAUSE_BUTTON_LABELS = [
        "Continuar",
        "Reiniciar Fase",
        "Configurações de Áudio",
        "Voltar ao Menu"
    ]

    @staticmethod
    def get_pause_button_rects() -> List[pygame.Rect]:
        """Retorna os retângulos dos 4 botões do modal de pausa para mouse e teclado."""
        btn_w = 420
        btn_h = 52
        gap = 16
        start_x = (SCREEN_WIDTH - btn_w) // 2
        start_y = 268
        return [
            pygame.Rect(start_x, start_y + idx * (btn_h + gap), btn_w, btn_h)
            for idx in range(4)
        ]

    def draw_pause_overlay(
        self,
        surface: pygame.Surface,
        selected_index: int = 0
    ) -> None:
        """
        Renderiza o novo modal de pausa integrado à identidade visual retrô do jogo,
        com suporte a navegação por teclado e mouse.
        """
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((6, 9, 18, 205))
        surface.blit(overlay, (0, 0))

        modal_rect = pygame.Rect(SCREEN_WIDTH // 2 - 260, 140, 520, 445)
        pygame.draw.rect(surface, (14, 20, 36), modal_rect, border_radius=12)
        pygame.draw.rect(surface, COLOR_CYAN, modal_rect, width=3, border_radius=12)

        # Cantoneiras decorativas em pixel art nos 4 cantos do modal
        corner_len = 18
        for cx, cy, dx, dy in (
            (modal_rect.left + 8, modal_rect.top + 8, 1, 1),
            (modal_rect.right - 8, modal_rect.top + 8, -1, 1),
            (modal_rect.left + 8, modal_rect.bottom - 8, 1, -1),
            (modal_rect.right - 8, modal_rect.bottom - 8, -1, -1)
        ):
            pygame.draw.line(surface, COLOR_GOLD, (cx, cy), (cx + dx * corner_len, cy), 3)
            pygame.draw.line(surface, COLOR_GOLD, (cx, cy), (cx, cy + dy * corner_len), 3)

        p_surf = self.font_title.render("JOGO PAUSADO", True, COLOR_GOLD)
        surface.blit(p_surf, p_surf.get_rect(center=(SCREEN_WIDTH // 2, modal_rect.y + 52)))

        sub_surf = self.font_small.render(
            "SIMULAÇÃO SUSPENSA — TEMPORIZADORES E SISTEMAS EM ESPERA",
            True,
            COLOR_CYAN
        )
        surface.blit(sub_surf, sub_surf.get_rect(center=(SCREEN_WIDTH // 2, modal_rect.y + 88)))

        pygame.draw.line(
            surface,
            COLOR_DARK_GRAY,
            (modal_rect.x + 36, modal_rect.y + 108),
            (modal_rect.right - 36, modal_rect.y + 108),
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
                prefix = ">>  "
                suffix = "  <<"
            else:
                bg_col = (18, 24, 42)
                border_col = COLOR_DARK_GRAY
                txt_col = COLOR_WHITE
                prefix = ""
                suffix = ""

            pygame.draw.rect(surface, bg_col, b_rect, border_radius=8)
            pygame.draw.rect(surface, border_col, b_rect, width=2, border_radius=8)

            lbl_surf = self.font_subtitle.render(f"{prefix}{label}{suffix}", True, txt_col)
            surface.blit(lbl_surf, lbl_surf.get_rect(center=b_rect.center))

        footer_hint = (
            "[SETAS / MOUSE] Selecionar   |   [ENTER / CLIQUE] Confirmar   |   [ESC / P] Continuar"
        )
        f_surf = self.font_small.render(footer_hint, True, COLOR_GRAY)
        surface.blit(f_surf, f_surf.get_rect(center=(SCREEN_WIDTH // 2, modal_rect.bottom - 24)))