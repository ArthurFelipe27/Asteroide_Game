"""
Módulo controlador da Introdução Narrativa por Slides (story_intro.py).
Gerencia o índice atual do slide, avanço, retorno, pulo imediato (ESC)
e formatação automática de quebras de linha das legendas.
"""

from typing import List, Optional
import pygame
from asteroids.systems.campaign_manager import CampaignPhase, StorySlide


def wrap_text_lines(text: str, font: pygame.font.Font, max_width: int) -> List[str]:
    """
    Realiza a quebra automática de palavras (word-wrap) para que a legenda
    caiba perfeitamente nas margens internas do painel sem cortar palavras.
    """
    if not text:
        return []

    words = text.split(" ")
    lines: List[str] = []
    current_line = ""

    for word in words:
        test_line = f"{current_line} {word}".strip() if current_line else word
        width, _ = font.size(test_line)
        if width <= max_width or not current_line:
            current_line = test_line
        else:
            lines.append(current_line)
            current_line = word

    if current_line:
        lines.append(current_line)

    return lines


class StoryIntroController:
    """Controla a reprodução passo a passo dos slides narrativos de uma fase."""

    def __init__(self) -> None:
        self.phase: Optional[CampaignPhase] = None
        self.current_index: int = 0
        self.active: bool = False
        self.finished: bool = False
        self.skipped: bool = False
        self.transition_alpha: int = 0  # Usado para transição suave e rápida ao trocar slide

    def start(self, phase: CampaignPhase) -> None:
        """Inicializa a apresentação narrativa no Slide 1 (índice 0)."""
        self.phase = phase
        self.current_index = 0
        self.active = True
        self.finished = False
        self.skipped = False
        self.transition_alpha = 180

    @property
    def total_slides(self) -> int:
        if self.phase is None:
            return 0
        return len(self.phase.slides)

    @property
    def current_slide(self) -> Optional[StorySlide]:
        if self.phase is None or not self.phase.slides:
            return None
        if 0 <= self.current_index < len(self.phase.slides):
            return self.phase.slides[self.current_index]
        return None

    @property
    def progress_label(self) -> str:
        """Retorna o indicador de progresso no formato '01/07', '02/07', etc."""
        total = self.total_slides
        if total <= 0:
            return "00/00"
        return f"{self.current_index + 1:02d}/{total:02d}"

    def next_slide_or_finish(self) -> bool:
        """
        Avança para o próximo slide.
        Se já estiver no último slide, encerra a apresentação e retorna True
        indicando que a partida da fase deve começar.
        """
        if not self.active or self.phase is None:
            return True

        if self.current_index + 1 < self.total_slides:
            self.current_index += 1
            self.transition_alpha = 160
            return False

        self.active = False
        self.finished = True
        return True

    def previous_slide(self) -> bool:
        """Retorna ao slide anterior, caso não esteja no primeiro slide."""
        if not self.active or self.phase is None:
            return False

        if self.current_index > 0:
            self.current_index -= 1
            self.transition_alpha = 160
            return True
        return False

    def skip_to_gameplay(self) -> bool:
        """Pula imediatamente a introdução narrativa (ESC) para iniciar a partida."""
        if not self.active:
            return False
        self.active = False
        self.finished = True
        self.skipped = True
        return True

    def cancel(self) -> None:
        """Encerra a introdução narrativa com segurança ao voltar para o menu principal."""
        self.active = False
        self.finished = False
        self.skipped = False
        self.transition_alpha = 0

    def update(self, dt: float) -> None:
        """Atualiza o rápido efeito de fade-in entre trocas de slides."""
        if self.transition_alpha > 0 and dt > 0.0:
            self.transition_alpha = max(0, int(self.transition_alpha - dt * 650.0))