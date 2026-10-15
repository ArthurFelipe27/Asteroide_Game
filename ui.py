"""
Módulo de Interface Gráfica (UI): Menus, HUD Completo, Notificações e Recordes.
"""

import random
from typing import List, Dict, Any, Optional
import pygame
from settings import (
    SCREEN_WIDTH,
    SCREEN_HEIGHT,
    COLOR_BG,
    COLOR_WHITE,
    COLOR_GRAY,
    COLOR_DARK_GRAY,
    COLOR_CYAN,
    COLOR_YELLOW,
    COLOR_GREEN,
    COLOR_RED,
    COLOR_ORANGE,
    COLOR_PURPLE
)
from shield import ShieldSystem
from weapon import WeaponSystem


class Notification:
    """Banner de notificação não-bloqueante na tela."""

    def __init__(self, text: str, color: tuple, duration: float = 3.0) -> None:
        self.text = text
        self.color = color
        self.duration = duration
        self.age = 0.0

    def update(self, dt: float) -> bool:
        self.age += dt
        return self.age < self.duration


class UIManager:
    """Gerencia fontes, renderização do HUD com escudo/armas e avisos na tela."""

    def __init__(self) -> None:
        pygame.font.init()
        self.font_title = pygame.font.SysFont("consolas", 50, bold=True)
        self.font_subtitle = pygame.font.SysFont("consolas", 26, bold=True)
        self.font_hud = pygame.font.SysFont("consolas", 20, bold=True)
        self.font_body = pygame.font.SysFont("consolas", 18)
        self.font_small = pygame.font.SysFont("consolas", 15)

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

    def notify(self, text: str, color: tuple = COLOR_GREEN, duration: float = 3.0) -> None:
        """Adiciona uma notificação temporária no topo da tela."""
        self.notifications.append(Notification(text, color, duration))

    def update_notifications(self, dt: float) -> None:
        """Atualiza a exibição das notificações ativas."""
        self.notifications = [n for n in self.notifications if n.update(dt)]

    def draw_background(self, surface: pygame.Surface) -> None:
        surface.fill(COLOR_BG)
        for x, y, radius, brightness in self.stars:
            pygame.draw.circle(
                surface, (brightness, brightness, min(255, brightness + 15)), (x, y), radius
            )

    def draw_hud(
        self,
        surface: pygame.Surface,
        score: int,
        distance: float,
        high_score: int,
        player_name: str,
        shield: ShieldSystem,
        weapon: WeaponSystem
    ) -> None:
        """Renderiza o HUD completo com pontuação, distância, status do escudo e armas."""
        # Topo Esquerdo: Pontuação e Piloto
        score_surf = self.font_hud.render(f"PONTOS: {score}", True, COLOR_WHITE)
        pilot_surf = self.font_small.render(f"PILOTO: {player_name}", True, COLOR_GRAY)
        surface.blit(score_surf, (20, 14))
        surface.blit(pilot_surf, (20, 38))

        # Topo Centro: Recorde
        best_surf = self.font_hud.render(f"RECORDE: {max(score, high_score)}", True, COLOR_YELLOW)
        surface.blit(best_surf, best_surf.get_rect(midtop=(SCREEN_WIDTH // 2, 14)))

        # Topo Direito: Distância
        dist_surf = self.font_hud.render(f"DISTÂNCIA: {distance:0.1f} m", True, COLOR_CYAN)
        dist_rect = dist_surf.get_rect(topright=(SCREEN_WIDTH - 20, 14))
        surface.blit(dist_surf, dist_rect)

        # Painel Inferior Esquerdo: Escudo e Armamento
        self._draw_status_panel(surface, shield, weapon)

        # Renderiza notificações ativas no centro superior
        for idx, notif in enumerate(self.notifications):
            banner_surf = self.font_hud.render(f"★ {notif.text} ★", True, notif.color)
            banner_rect = banner_surf.get_rect(center=(SCREEN_WIDTH // 2, 85 + idx * 26))
            surface.blit(banner_surf, banner_rect)

    def _draw_status_panel(
        self,
        surface: pygame.Surface,
        shield: ShieldSystem,
        weapon: WeaponSystem
    ) -> None:
        """Painel compacto com estado do escudo e armamento."""
        panel_rect = pygame.Rect(18, SCREEN_HEIGHT - 85, 340, 70)
        pygame.draw.rect(surface, (16, 20, 32), panel_rect, border_radius=6)
        pygame.draw.rect(surface, COLOR_DARK_GRAY, panel_rect, width=1, border_radius=6)

        # Indicador de Escudo
        if shield.is_ready:
            shield_txt = f"ESCUDO: PRONTO (Recarga: {shield.total_cooldown:0.1f}s)"
            s_color = COLOR_GREEN
        else:
            shield_txt = f"ESCUDO: RECARREGANDO... ({shield.cooldown_remaining:0.1f}s / {shield.total_cooldown:0.1f}s)"
            s_color = COLOR_YELLOW

        s_surf = self.font_small.render(shield_txt, True, s_color)
        surface.blit(s_surf, (28, SCREEN_HEIGHT - 77))

        # Barra de Progresso do Escudo
        bar_bg = pygame.Rect(28, SCREEN_HEIGHT - 56, 320, 8)
        pygame.draw.rect(surface, (30, 35, 50), bar_bg, border_radius=3)
        progress = 1.0 if shield.is_ready else 1.0 - (shield.cooldown_remaining / shield.total_cooldown)
        bar_fill = pygame.Rect(28, SCREEN_HEIGHT - 56, int(320 * max(0.0, min(1.0, progress))), 8)
        pygame.draw.rect(surface, s_color, bar_fill, border_radius=3)

        # Indicador de Armamento
        w_color = COLOR_CYAN if weapon.level == 1 else (COLOR_YELLOW if weapon.level == 2 else COLOR_PURPLE)
        w_txt = f"ARMA: {weapon.name}"
        w_surf = self.font_small.render(w_txt, True, w_color)
        surface.blit(w_surf, (28, SCREEN_HEIGHT - 40))

    def draw_main_menu(
        self, surface: pygame.Surface, player_name: str, selected_index: int, high_score: int
    ) -> None:
        title_surf = self.font_title.render("ASTEROIDS 2D", True, COLOR_CYAN)
        surface.blit(title_surf, title_surf.get_rect(center=(SCREEN_WIDTH // 2, 110)))

        sub_surf = self.font_small.render(
            "Sobrevivência espacial com Escudo Recarregável, Power-ups e Armas Especiais",
            True, COLOR_GRAY
        )
        surface.blit(sub_surf, sub_surf.get_rect(center=(SCREEN_WIDTH // 2, 160)))

        # Caixa do Piloto
        box_rect = pygame.Rect(SCREEN_WIDTH // 2 - 180, 215, 360, 60)
        pygame.draw.rect(surface, (20, 26, 44), box_rect, border_radius=8)
        pygame.draw.rect(surface, COLOR_CYAN, box_rect, width=2, border_radius=8)
        label_surf = self.font_small.render("NOME DO PILOTO:", True, COLOR_GRAY)
        surface.blit(label_surf, label_surf.get_rect(center=(SCREEN_WIDTH // 2, 230)))
        disp_name = player_name if player_name else "Piloto"
        name_surf = self.font_hud.render(f"> {disp_name}_", True, COLOR_YELLOW)
        surface.blit(name_surf, name_surf.get_rect(center=(SCREEN_WIDTH // 2, 255)))

        options = ["1. INICIAR PARTIDA (ENTER)", "2. VISUALIZAR RECORDES (TOP 10)", "3. SAIR DO JOGO"]
        for idx, text in enumerate(options):
            color = COLOR_GREEN if idx == selected_index else COLOR_WHITE
            prefix = ">> " if idx == selected_index else "   "
            opt_surf = self.font_subtitle.render(f"{prefix}{text}", True, color)
            surface.blit(opt_surf, opt_surf.get_rect(center=(SCREEN_WIDTH // 2, 350 + idx * 52)))

        best_surf = self.font_body.render(f"Melhor Pontuação: {high_score} pts", True, COLOR_YELLOW)
        surface.blit(best_surf, best_surf.get_rect(center=(SCREEN_WIDTH // 2, 540)))

        controls = [
            "Controles: [W/A/S/D] ou [Setas] Mover/Girar | [ESPAÇO] Disparar | [P/ESC] Pausar",
            "Itens: [S] -2s Recarga Escudo | [II] Tiro Duplo | [III] Tiro Triplo em Leque"
        ]
        for i, line in enumerate(controls):
            info_surf = self.font_small.render(line, True, COLOR_GRAY)
            surface.blit(info_surf, info_surf.get_rect(center=(SCREEN_WIDTH // 2, 640 + i * 24)))

    def draw_pause_overlay(self, surface: pygame.Surface) -> None:
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((5, 8, 16, 185))
        surface.blit(overlay, (0, 0))

        p_surf = self.font_title.render("JOGO PAUSADO", True, COLOR_YELLOW)
        surface.blit(p_surf, p_surf.get_rect(center=(SCREEN_WIDTH // 2, 290)))
        lines = ["[P] ou [ESC] - Retomar", "[R] - Reiniciar Partida", "[M] - Menu Principal"]
        for idx, line in enumerate(lines):
            inst_surf = self.font_body.render(line, True, COLOR_WHITE)
            surface.blit(inst_surf, inst_surf.get_rect(center=(SCREEN_WIDTH // 2, 380 + idx * 40)))

    def draw_game_over(
        self,
        surface: pygame.Surface,
        score: int,
        distance: float,
        asteroids_destroyed: int,
        high_score: int,
        is_new_record: bool
    ) -> None:
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
        overlay.fill((12, 6, 12, 210))
        surface.blit(overlay, (0, 0))

        t_surf = self.font_title.render("FIM DE JOGO", True, COLOR_RED)
        surface.blit(t_surf, t_surf.get_rect(center=(SCREEN_WIDTH // 2, 140)))

        if is_new_record:
            rec_surf = self.font_subtitle.render("★ NOVO RECORDE ALCANÇADO! ★", True, COLOR_YELLOW)
            surface.blit(rec_surf, rec_surf.get_rect(center=(SCREEN_WIDTH // 2, 205)))

        panel = pygame.Rect(SCREEN_WIDTH // 2 - 220, 240, 440, 200)
        pygame.draw.rect(surface, (20, 24, 38), panel, border_radius=10)
        pygame.draw.rect(surface, COLOR_DARK_GRAY, panel, width=2, border_radius=10)

        stats = [
            f"Pontuação Final:       {score} pts",
            f"Distância Percorrida:  {distance:0.1f} m",
            f"Asteroides Destruídos: {asteroids_destroyed}",
            f"Melhor Recorde:        {max(score, high_score)} pts"
        ]
        for idx, text in enumerate(stats):
            surface.blit(self.font_body.render(text, True, COLOR_WHITE), (panel.x + 30, panel.y + 30 + idx * 38))

        actions = ["[ENTER] ou [R] - Jogar Novamente", "[H] - Ver Ranking", "[M] - Menu", "[ESC] - Sair"]
        for idx, act in enumerate(actions):
            c = COLOR_GREEN if idx == 0 else COLOR_CYAN
            surface.blit(self.font_body.render(act, True, c), self.font_body.render(act, True, c).get_rect(center=(SCREEN_WIDTH // 2, 500 + idx * 35)))

    def draw_high_scores(self, surface: pygame.Surface, scores_list: List[Dict[str, Any]]) -> None:
        title_surf = self.font_title.render("RANKING - TOP 10", True, COLOR_YELLOW)
        surface.blit(title_surf, title_surf.get_rect(center=(SCREEN_WIDTH // 2, 75)))

        headers = f"{'#':<4} {'PILOTO':<16} {'PONTOS':>8} {'DISTÂNCIA':>12} {'AST.':>6} {'DATA/HORA':>20}"
        surface.blit(self.font_body.render(headers, True, COLOR_CYAN), self.font_body.render(headers, True, COLOR_CYAN).get_rect(center=(SCREEN_WIDTH // 2, 145)))
        pygame.draw.line(surface, COLOR_DARK_GRAY, (75, 168), (SCREEN_WIDTH - 75, 168), 2)

        if not scores_list:
            empty = self.font_subtitle.render("Nenhuma partida registrada.", True, COLOR_GRAY)
            surface.blit(empty, empty.get_rect(center=(SCREEN_WIDTH // 2, 340)))
        else:
            for idx, row in enumerate(scores_list):
                line = f"{idx+1:<4} {str(row['player_name'])[:15]:<16} {int(row['score']):>8} {float(row['distance']):0.1f}m {'':>2} {int(row['asteroids_destroyed']):>4} {str(row['played_at'])[:16]:>20}"
                c = COLOR_YELLOW if idx == 0 else (COLOR_ORANGE if idx <= 2 else COLOR_WHITE)
                surface.blit(self.font_body.render(line, True, c), self.font_body.render(line, True, c).get_rect(center=(SCREEN_WIDTH // 2, 195 + idx * 38)))

        back = self.font_body.render("Pressione [ESC], [ENTER] ou [M] para voltar", True, COLOR_GREEN)
        surface.blit(back, back.get_rect(center=(SCREEN_WIDTH // 2, 665)))