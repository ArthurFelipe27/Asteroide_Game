"""
Módulo de leitura, validação, conversão e persistência das configurações de áudio.
Armazena os volumes independentes (0 a 10) em config/audio_settings.json.
"""

import json
from pathlib import Path
from typing import Dict, Any

from asteroids.core.paths import AUDIO_SETTINGS_PATH
from asteroids.core.settings import (
    DEFAULT_MUSIC_VOLUME_LEVEL,
    DEFAULT_SHOT_VOLUME_LEVEL,
    DEFAULT_IMPACT_VOLUME_LEVEL,
    MIN_VOLUME_LEVEL,
    MAX_VOLUME_LEVEL
)


def level_to_float_volume(level: int) -> float:
    """
    Converte o nível discreto inteiro (0 a 10) para o intervalo float do Pygame (0.0 a 1.0).
    Regra oficial: volume_real = nivel / 10
    """
    clamped = max(MIN_VOLUME_LEVEL, min(MAX_VOLUME_LEVEL, int(level)))
    return round(clamped / 10.0, 2)


class AudioSettings:
    """Gerencia os três níveis de volume independentes e sua persistência em JSON."""

    def __init__(self, config_path: Path = AUDIO_SETTINGS_PATH) -> None:
        self.config_path = Path(config_path)
        self.music_volume: int = DEFAULT_MUSIC_VOLUME_LEVEL
        self.shot_volume: int = DEFAULT_SHOT_VOLUME_LEVEL
        self.impact_volume: int = DEFAULT_IMPACT_VOLUME_LEVEL
        self.load()

    @staticmethod
    def _validate_level(value: Any, default_level: int) -> int:
        """Valida e restringe um valor carregado ao intervalo inteiro [0, 10]."""
        if isinstance(value, bool):
            return default_level
        try:
            lvl = int(value)
            if MIN_VOLUME_LEVEL <= lvl <= MAX_VOLUME_LEVEL:
                return lvl
            return max(MIN_VOLUME_LEVEL, min(MAX_VOLUME_LEVEL, lvl))
        except (ValueError, TypeError):
            return default_level

    def load(self) -> bool:
        """
        Carrega as preferências de config/audio_settings.json.
        Se o arquivo não existir ou for inválido, aplica os padrões (7, 8, 8) e salva.
        """
        if not self.config_path.exists():
            self.reset_to_defaults()
            self.save()
            return False

        try:
            raw_text = self.config_path.read_text(encoding="utf-8")
            data = json.loads(raw_text)
            if not isinstance(data, dict):
                raise ValueError("Estrutura JSON inválida (esperado objeto).")

            self.music_volume = self._validate_level(
                data.get("music_volume"), DEFAULT_MUSIC_VOLUME_LEVEL
            )
            self.shot_volume = self._validate_level(
                data.get("shot_volume"), DEFAULT_SHOT_VOLUME_LEVEL
            )
            self.impact_volume = self._validate_level(
                data.get("impact_volume"), DEFAULT_IMPACT_VOLUME_LEVEL
            )
            return True
        except (OSError, json.JSONDecodeError, ValueError) as err:
            print(
                f"[AVISO ÁUDIO] Arquivo de configuração inválido ou corrompido "
                f"('{self.config_path}'): {err}. Restaurando padrões."
            )
            self.reset_to_defaults()
            self.save()
            return False

    def save(self) -> bool:
        """Salva os três níveis inteiros no arquivo JSON criando a pasta config/ se necessário."""
        payload: Dict[str, int] = {
            "music_volume": int(self.music_volume),
            "shot_volume": int(self.shot_volume),
            "impact_volume": int(self.impact_volume)
        }
        try:
            self.config_path.parent.mkdir(parents=True, exist_ok=True)
            self.config_path.write_text(
                json.dumps(payload, indent=2, ensure_ascii=False),
                encoding="utf-8"
            )
            return True
        except OSError as err:
            print(f"[ERRO ÁUDIO] Falha ao salvar '{self.config_path}': {err}")
            return False

    def reset_to_defaults(self) -> None:
        self.music_volume = DEFAULT_MUSIC_VOLUME_LEVEL
        self.shot_volume = DEFAULT_SHOT_VOLUME_LEVEL
        self.impact_volume = DEFAULT_IMPACT_VOLUME_LEVEL

    def set_music_volume(self, level: int) -> int:
        self.music_volume = self._validate_level(level, self.music_volume)
        self.save()
        return self.music_volume

    def set_shot_volume(self, level: int) -> int:
        self.shot_volume = self._validate_level(level, self.shot_volume)
        self.save()
        return self.shot_volume

    def set_impact_volume(self, level: int) -> int:
        self.impact_volume = self._validate_level(level, self.impact_volume)
        self.save()
        return self.impact_volume

    @property
    def music_float(self) -> float:
        return level_to_float_volume(self.music_volume)

    @property
    def shot_float(self) -> float:
        return level_to_float_volume(self.shot_volume)

    @property
    def impact_float(self) -> float:
        return level_to_float_volume(self.impact_volume)