"""
Módulo gerenciador central de áudio e trilha sonora (audio_manager.py).
Coordena a reprodução de músicas de fundo (Lobby e Prólogo) e efeitos sonoros
com categorias de volume independentes (Música, Tiros e Impactos).
"""

import array
import math
import random
from pathlib import Path
from typing import Optional, Dict, List
import pygame

from asteroids.core.paths import PROJECT_ROOT, ASSETS_DIR, MUSIC_DIR, SOUNDS_DIR
from asteroids.core.audio_settings import AudioSettings
from asteroids.core.settings import (
    LOBBY_MUSIC_FILENAME,
    PROLOGUE_MUSIC_FILENAME
)


class AudioManager:
    """
    Gerencia o mixer do Pygame, as trilhas musicais e os efeitos sonoros categorizados.
    Garante que falhas de hardware ou arquivos ausentes nunca interrompam o gameplay.
    """

    TRACK_FILES: Dict[str, str] = {
        "lobby": LOBBY_MUSIC_FILENAME,
        "phase_1": PROLOGUE_MUSIC_FILENAME
    }

    def __init__(self, settings: Optional[AudioSettings] = None) -> None:
        self.settings: AudioSettings = settings if settings is not None else AudioSettings()
        self.enabled: bool = False
        self.current_track_key: Optional[str] = None
        self.is_music_paused: bool = False
        self._missing_logged: set[str] = set()

        # Sons sintetizados categorizados
        self.laser = None          # Categoria: Tiros (shot_volume)
        self.explosion = None      # Categoria: Impactos (impact_volume)
        self.shield_hit = None     # Categoria: Impactos (impact_volume)
        self.sonic_wave = None     # Categoria: Impactos (impact_volume)
        self.overheat = None       # Categoria: Impactos (impact_volume)

        # Sons auxiliares de ambiente/interface preservados
        self.ufo_laser = None
        self.powerup = None
        self.coin = None
        self.boss_alert = None

        self._initialize_mixer_and_sfx()
        self.apply_volumes()

    def _initialize_mixer_and_sfx(self) -> None:
        """Inicializa o mixer do Pygame uma única vez e sintetiza os efeitos base."""
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=22050, size=-16, channels=2, buffer=512)
            self.laser = self._tone(780, 180, 0.08)
            self.ufo_laser = self._tone(420, 210, 0.11)
            self.explosion = self._noise(0.22)
            self.powerup = self._tone(350, 880, 0.16)
            self.coin = self._tone(580, 1180, 0.10)
            self.shield_hit = self._tone(160, 60, 0.28)
            self.boss_alert = self._tone(140, 290, 0.45)
            self.sonic_wave = self._tone(220, 920, 0.35)
            self.extra_life = self._tone(320, 1040, 0.32)
            self.overheat = self._tone(240, 95, 0.25)
            self.enabled = True
        except pygame.error as err:
            print(f"[AVISO ÁUDIO] Dispositivo de áudio indisponível: {err}")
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

    # =========================================================================
    # CONTROLE INDEPENDENTE DE VOLUMES (0 A 10 -> 0.0 A 1.0)
    # =========================================================================

    def apply_volumes(self) -> None:
        """
        Aplica imediatamente os volumes convertidos (nivel / 10.0) em cada
        categoria correspondente, sem interferência cruzada.
        """
        if not self.enabled:
            return

        music_vol = self.settings.music_float
        shot_vol = self.settings.shot_float
        impact_vol = self.settings.impact_float

        try:
            pygame.mixer.music.set_volume(music_vol)
        except pygame.error:
            pass

        # Categoria 2: Tiros da nave do jogador
        if self.laser is not None:
            self.laser.set_volume(shot_vol)

        # Categoria 3: Impactos, colisões e efeitos de combate/interface
        for impact_snd in (
            self.explosion,
            self.shield_hit,
            self.sonic_wave,
            self.overheat,
            self.powerup,
            self.coin,
            self.boss_alert,
            self.extra_life,
        ):
            if impact_snd is not None:
                impact_snd.set_volume(impact_vol)

    def set_music_volume_level(self, level: int) -> int:
        new_lvl = self.settings.set_music_volume(level)
        if self.enabled:
            try:
                pygame.mixer.music.set_volume(self.settings.music_float)
            except pygame.error:
                pass
        return new_lvl

    def set_shot_volume_level(self, level: int) -> int:
        new_lvl = self.settings.set_shot_volume(level)
        if self.enabled and self.laser is not None:
            self.laser.set_volume(self.settings.shot_float)
        return new_lvl

    def set_impact_volume_level(self, level: int) -> int:
        new_lvl = self.settings.set_impact_volume(level)
        if self.enabled:
            impact_vol = self.settings.impact_float
            for impact_snd in (
                self.explosion,
                self.shield_hit,
                self.sonic_wave,
                self.overheat,
                self.powerup,
                self.coin,
                self.boss_alert,
                self.extra_life,
            ):
                if impact_snd is not None:
                    impact_snd.set_volume(impact_vol)
        return new_lvl

    # =========================================================================
    # RESOLUÇÃO E REPRODUÇÃO DE TRILHAS MUSICAIS (LOBBY E PRÓLOGO)
    # =========================================================================

    def resolve_music_path(self, filename: str) -> Optional[Path]:
        """
        Localiza o arquivo de música em assets/sounds/music/, assets/sounds/
        ou na raiz do projeto, independentemente do diretório de execução.
        """
        candidates: List[Path] = [
            MUSIC_DIR / filename,
            ASSETS_DIR / "audio" / "music" / filename,
            ASSETS_DIR / "music" / filename,
            SOUNDS_DIR / filename,
            PROJECT_ROOT / "assets" / "audio" / "music" / filename,
            PROJECT_ROOT / "assets" / "music" / filename,
            PROJECT_ROOT / filename
        ]
        for candidate in candidates:
            if candidate.exists() and candidate.is_file():
                return candidate
        return None

    def _start_music_track(self, track_key: str, force_restart: bool = False) -> bool:
        """
        Inicia a faixa solicitada ('lobby' ou 'phase_1').
        Retorna True somente quando uma NOVA reprodução daquela faixa é iniciada.
        Se a mesma faixa já estiver ativa e tocando, mantém a reprodução e retorna False.
        """
        if not force_restart and self.current_track_key == track_key and not self.is_music_paused:
            if not self.enabled:
                return False
            try:
                if pygame.mixer.music.get_busy():
                    return False
            except pygame.error:
                return False

        filename = self.TRACK_FILES.get(track_key, track_key)
        track_path = self.resolve_music_path(filename)
        if track_path is None:
            expected_path = MUSIC_DIR / filename
            if filename not in self._missing_logged:
                print(
                    f"[ERRO ÁUDIO] Arquivo de música '{filename}' não encontrado. "
                    f"Caminho esperado: {expected_path}"
                )
                self._missing_logged.add(filename)
            self.current_track_key = None
            return False

        if not self.enabled:
            return False

        try:
            pygame.mixer.music.stop()
            pygame.mixer.music.load(str(track_path))
            pygame.mixer.music.set_volume(self.settings.music_float)
            pygame.mixer.music.play(-1)  # Loop contínuo enquanto no estado correspondente
            self.current_track_key = track_key
            self.is_music_paused = False
            return True
        except pygame.error as err:
            print(f"[ERRO ÁUDIO] Falha ao reproduzir '{track_path}': {err}")
            self.current_track_key = None
            return False

    def ensure_lobby_music(self, force_restart: bool = False) -> bool:
        """
        Garante que Waiting_for_the_Burn.mp3 esteja tocando no lobby.
        Retorna True apenas se a faixa acabou de iniciar uma nova sessão de reprodução
        (usado para disparar o modal de créditos musicais uma única vez).
        """
        return self._start_music_track("lobby", force_restart=force_restart)

    def start_phase_music(self, phase_id: str = "phase_1", force_restart: bool = True) -> bool:
        """
        Interrompe a música do lobby e inicia a trilha da fase (Gravity_of_the_Titan.mp3)
        quando o gameplay efetivamente começa.
        """
        track_key = phase_id if phase_id in self.TRACK_FILES else "phase_1"
        return self._start_music_track(track_key, force_restart=force_restart)

    def stop_music(self) -> None:
        """Interrompe a reprodução musical atual e limpa a chave ativa."""
        self.current_track_key = None
        self.is_music_paused = False
        if not self.enabled:
            return
        try:
            pygame.mixer.music.stop()
        except pygame.error:
            pass

    def pause_music(self) -> None:
        """Pausa a trilha sonora ativa (ao pausar a partida)."""
        if not self.enabled or self.current_track_key is None or self.is_music_paused:
            return
        try:
            pygame.mixer.music.pause()
            self.is_music_paused = True
        except pygame.error:
            pass

    def resume_music(self) -> None:
        """Retoma a trilha sonora ativa de onde parou (ao despausar a partida)."""
        if not self.enabled or self.current_track_key is None or not self.is_music_paused:
            return
        try:
            pygame.mixer.music.unpause()
            self.is_music_paused = False
        except pygame.error:
            pass

    # =========================================================================
    # REPRODUÇÃO DE EFEITOS SONOROS (RESPEITANDO CATEGORIAS E NÍVEL ZERO)
    # =========================================================================

    def play_laser(self) -> None:
        """Disparo da nave (Categoria: Tiros)."""
        if self.enabled and self.laser is not None and self.settings.shot_volume > 0:
            self.laser.set_volume(self.settings.shot_float)
            self.laser.play()

    def play_explosion(self) -> None:
        """Explosão e destruição de asteroides/alvos (Categoria: Impactos)."""
        if self.enabled and self.explosion is not None and self.settings.impact_volume > 0:
            self.explosion.set_volume(self.settings.impact_float)
            self.explosion.play()

    def play_shield_hit(self) -> None:
        """Absorção de impacto pelo escudo (Categoria: Impactos)."""
        if self.enabled and self.shield_hit is not None and self.settings.impact_volume > 0:
            self.shield_hit.set_volume(self.settings.impact_float)
            self.shield_hit.play()

    def play_sonic_wave(self) -> None:
        """Impacto de onda sônica (Categoria: Impactos)."""
        if self.enabled and self.sonic_wave is not None and self.settings.impact_volume > 0:
            self.sonic_wave.set_volume(self.settings.impact_float)
            self.sonic_wave.play()

    def play_overheat(self) -> None:
        """Bloqueio térmico da arma (Categoria: Impactos)."""
        if self.enabled and self.overheat is not None and self.settings.impact_volume > 0:
            self.overheat.set_volume(self.settings.impact_float)
            self.overheat.play()

    def play_ufo_laser(self) -> None:
        if self.enabled and self.ufo_laser is not None and self.settings.shot_volume > 0:
            self.ufo_laser.set_volume(self.settings.shot_float)
            self.ufo_laser.play()

    def play_powerup(self) -> None:
        if self.enabled and self.powerup is not None and self.settings.impact_volume > 0:
            self.powerup.set_volume(self.settings.impact_float)
            self.powerup.play()

    def play_coin(self) -> None:
        if self.enabled and self.coin is not None and self.settings.impact_volume > 0:
            self.coin.set_volume(self.settings.impact_float)
            self.coin.play()

    def play_boss_alert(self) -> None:
        if self.enabled and self.boss_alert is not None and self.settings.impact_volume > 0:
            self.boss_alert.set_volume(self.settings.impact_float)
            self.boss_alert.play()

    def play_extra_life(self) -> None:
        if self.enabled and self.extra_life is not None and self.settings.impact_volume > 0:
            self.extra_life.set_volume(self.settings.impact_float)
            self.extra_life.play()