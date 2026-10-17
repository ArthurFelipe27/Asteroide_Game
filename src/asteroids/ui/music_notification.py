"""
Módulo de notificação visual dos créditos musicais (music_notification.py).
Exibe um card retrô não-bloqueante por 4 segundos quando a música do lobby inicia.
"""

import pygame
from asteroids.core.settings import (
    SCREEN_WIDTH,
    MUSIC_NOTIFICATION_DURATION,
    COLOR_CYAN,
    COLOR_GOLD,
    COLOR_WHITE,
    COLOR_GRAY
)


class MusicCreditModal:
    """Controla o estado, o temporizador de 4s e a renderização do modal de créditos."""

    def __init__(self, duration: float = MUSIC_NOTIFICATION_DURATION) -> None:
        self.duration: float = max(1.0, float(duration))
        self.elapsed: float = 0.0
        self.active: bool = False
        self.track_title: str = ""
        self.track_author: str = ""

    def trigger(self, title: str, author: str) -> None:
        """Aciona a exibição do modal para o início de uma nova reprodução no lobby."""
        self.track_title = title
        self.track_author = author
        self.elapsed = 0.0
        self.active = True

    def clear(self) -> None:
        """Oculta imediatamente o modal (por exemplo, ao iniciar o gameplay)."""
        self.active = False
        self.elapsed = 0.0

    def update(self, dt: float) -> bool:
        """
        Avança o temporizador do modal e o desativa automaticamente após 4 segundos.
        Retorna True enquanto estiver visível.
        """
        if not self.active:
            return False
        if dt > 0.0:
            self.elapsed += dt
            if self.elapsed >= self.duration:
                self.active = False
                return False
        return True

    def draw(
        self,
        surface: pygame.Surface,
        font_header: pygame.font.Font,
        font_body: pygame.font.Font,
        font_small: pygame.font.Font
    ) -> None:
        """Renderiza o card estilo jukebox de arcade no canto superior direito."""
        if not self.active:
            return

        # Suave fade-out nos últimos 0.6 segundos
        remaining = self.duration - self.elapsed
        alpha = 240
        if remaining < 0.6:
            alpha = max(0, int(240 * (remaining / 0.6)))

        card_w, card_h = 330, 82
        card_x = SCREEN_WIDTH - card_w - 18
        card_y = 18

        modal_surf = pygame.Surface((card_w, card_h), pygame.SRCALPHA)
        pygame.draw.rect(
            modal_surf, (14, 20, 38, alpha), (0, 0, card_w, card_h), border_radius=8
        )
        pygame.draw.rect(
            modal_surf,
            (COLOR_GOLD[0], COLOR_GOLD[1], COLOR_GOLD[2], alpha),
            (0, 0, card_w, card_h),
            width=2,
            border_radius=8
        )

        # Ícone de nota musical pixelada à esquerda
        pygame.draw.rect(modal_surf, COLOR_CYAN, (16, 20, 6, 32))
        pygame.draw.rect(modal_surf, COLOR_CYAN, (22, 18, 12, 6))
        pygame.draw.rect(modal_surf, COLOR_GOLD, (12, 46, 10, 8))

        badge_surf = font_small.render("♪ TOCANDO AGORA NO LOBBY", True, COLOR_CYAN)
        title_surf = font_header.render(self.track_title, True, COLOR_GOLD)
        author_surf = font_body.render(f"Autor: {self.track_author}", True, COLOR_WHITE)

        modal_surf.blit(badge_surf, (44, 10))
        modal_surf.blit(title_surf, (44, 30))
        modal_surf.blit(author_surf, (44, 54))

        # Pequena barra de tempo restante na base do modal
        prog_ratio = max(0.0, min(1.0, remaining / self.duration))
        bar_w = int((card_w - 16) * prog_ratio)
        if bar_w > 0:
            pygame.draw.rect(
                modal_surf, COLOR_GRAY, (8, card_h - 5, bar_w, 2)
            )

        surface.blit(modal_surf, (card_x, card_y))