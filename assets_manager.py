"""
Módulo gerenciador de recursos gráficos (AssetManager).
Carrega os sprites em pixel art uma única vez, remove fundos sólidos de borda
preservando contornos internos, mantém a proporção sem suavização (nearest-neighbor)
e armazena todas as superfícies em cache.
"""

import os
from collections import deque
from pathlib import Path
from typing import Dict, Tuple, Optional, List
import pygame

from settings import (
    BASE_DIR,
    PLAYER_RADIUS,
    ASTEROID_CATEGORIES,
    UFO_RADIUS,
    BOSS_RADIUS,
    BOSS_DEBRIS_RADIUS
)


class AssetManager:
    """Singleton de carregamento e cache de sprites em Pixel Art."""

    _instance: Optional["AssetManager"] = None

    # Mapeamento oficial dos sprites e caminhos de busca relativos ao projeto
    SPRITE_PATHS: Dict[str, List[str]] = {
        "player": [
            "assets/sprites/player/Nave.jpg",
            "assets/sprites/player/Nave.png",
            "Nave.jpg",
            "Nave.png"
        ],
        "asteroid_large": [
            "assets/sprites/asteroids/Asteroide_Grande.jpg",
            "assets/sprites/asteroids/Asteroide_Grande.png",
            "Asteroide_Grande.jpg",
            "Asteroide_Grande.png"
        ],
        "asteroid_medium": [
            "assets/sprites/asteroids/Asteroide_Medio.jpg",
            "assets/sprites/asteroids/Asteroide_Medio.png",
            "Asteroide_Medio.jpg",
            "Asteroide_Medio.png"
        ],
        "asteroid_small": [
            "assets/sprites/asteroids/Asteroide_Pequeno.jpg",
            "assets/sprites/asteroids/Asteroide_Pequeno.png",
            "Asteroide_Pequeno.jpg",
            "Asteroide_Pequeno.png"
        ],
        "ufo": [
            "assets/sprites/enemies/UFO.png",
            "assets/sprites/enemies/UFO.jpg",
            "UFO.png",
            "UFO.jpg"
        ],
        "boss": [
            "assets/sprites/boss/Asteroide_Boss.jpg",
            "assets/sprites/boss/Asteroide_Boss.png",
            "Asteroide_Boss.jpg",
            "Asteroide_Boss.png"
        ]
    }

    def __init__(self) -> None:
        self._raw_cache: Dict[str, Optional[pygame.Surface]] = {}
        self._scaled_cache: Dict[Tuple[str, int, int], pygame.Surface] = {}
        self._loaded = False

    @classmethod
    def get_instance(cls) -> "AssetManager":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def preload_all(self) -> None:
        """Carrega todos os sprites principais na memória no início do jogo."""
        if self._loaded:
            return

        for key in self.SPRITE_PATHS:
            self._load_clean_sprite(key)

        self._loaded = True

    def _resolve_file_path(self, key: str) -> Optional[Path]:
        candidates = self.SPRITE_PATHS.get(key, [])
        for rel_path in candidates:
            full_path = Path(BASE_DIR) / rel_path
            if full_path.exists() and full_path.is_file():
                return full_path
        return None

    @staticmethod
    def _safe_convert_alpha(surface: pygame.Surface) -> pygame.Surface:
        """Converte a superfície com suporte a canal alfa mesmo em modo headless (testes)."""
        try:
            if pygame.display.get_surface() is not None:
                return surface.convert_alpha()
        except pygame.error:
            pass
        return surface.copy()

    @staticmethod
    def _strip_border_background_and_crop(
        surface: pygame.Surface, tolerance: int = 34
    ) -> pygame.Surface:
        """
        Remove o fundo sólido externo (preto nos .jpg ou branco no .png) usando
        Flood-Fill (BFS) a partir das bordas da imagem.
        Isto preserva 100% dos contornos pretos e sombras internas da pixel art,
        além de recortar (auto-crop) as margens vazias para alinhar a hitbox.
        """
        work_surf = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        work_surf.blit(surface, (0, 0))
        w, h = work_surf.get_size()
        if w <= 2 or h <= 2:
            return work_surf

        # Se a imagem já possuir transparência real nas bordas, apenas recorta a área útil
        corner_alphas = [
            work_surf.get_at((0, 0)).a,
            work_surf.get_at((w - 1, 0)).a,
            work_surf.get_at((0, h - 1)).a,
            work_surf.get_at((w - 1, h - 1)).a
        ]
        if min(corner_alphas) < 10:
            bbox = work_surf.get_bounding_rect(min_alpha=15)
            if bbox.width > 0 and bbox.height > 0:
                return work_surf.subsurface(bbox).copy()
            return work_surf

        bg_color = work_surf.get_at((0, 0))
        br, bg_g, bb = bg_color.r, bg_color.g, bg_color.b

        visited = bytearray(w * h)
        queue: deque[Tuple[int, int]] = deque()

        def is_bg_pixel(px: int, py: int) -> bool:
            c = work_surf.get_at((px, py))
            return (
                abs(c.r - br) <= tolerance
                and abs(c.g - bg_g) <= tolerance
                and abs(c.b - bb) <= tolerance
            )

        # Semeia toda a borda externa da imagem
        for x in range(w):
            for y in (0, h - 1):
                idx = y * w + x
                if not visited[idx] and is_bg_pixel(x, y):
                    visited[idx] = 1
                    queue.append((x, y))
        for y in range(h):
            for x in (0, w - 1):
                idx = y * w + x
                if not visited[idx] and is_bg_pixel(x, y):
                    visited[idx] = 1
                    queue.append((x, y))

        work_surf.lock()
        while queue:
            cx, cy = queue.popleft()
            work_surf.set_at((cx, cy), (0, 0, 0, 0))

            for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                if 0 <= nx < w and 0 <= ny < h:
                    n_idx = ny * w + nx
                    if not visited[n_idx] and is_bg_pixel(nx, ny):
                        visited[n_idx] = 1
                        queue.append((nx, ny))
        work_surf.unlock()

        bbox = work_surf.get_bounding_rect(min_alpha=15)
        if bbox.width > 0 and bbox.height > 0:
            return work_surf.subsurface(bbox).copy()
        return work_surf

    def _load_clean_sprite(self, key: str) -> Optional[pygame.Surface]:
        if key in self._raw_cache:
            return self._raw_cache[key]

        file_path = self._resolve_file_path(key)
        if file_path is None:
            print(
                f"[AVISO ASSETS] Sprite '{key}' não encontrado nos caminhos configurados. "
                f"Usando fallback pixel art."
            )
            self._raw_cache[key] = None
            return None

        try:
            loaded = pygame.image.load(str(file_path))
            # Para imagens grandes de alta resolução, reduz em grade inteira antes do flood-fill
            # mantendo nitidez pixelada e inicialização instantânea
            lw, lh = loaded.get_size()
            max_work_dim = 260
            if max(lw, lh) > max_work_dim:
                scale_ratio = max_work_dim / float(max(lw, lh))
                nw = max(16, int(round(lw * scale_ratio)))
                nh = max(16, int(round(lh * scale_ratio)))
                loaded = pygame.transform.scale(loaded, (nw, nh))

            cleaned = self._strip_border_background_and_crop(loaded)
            final_surf = self._safe_convert_alpha(cleaned)
            self._raw_cache[key] = final_surf
            return final_surf
        except (pygame.error, OSError) as err:
            print(f"[ERRO ASSETS] Falha ao carregar '{file_path}': {err}")
            self._raw_cache[key] = None
            return None

    def get_sprite(
        self,
        key: str,
        target_diameter: int,
        keep_aspect: bool = True
    ) -> Optional[pygame.Surface]:
        """
        Retorna o sprite redimensionado proporcionalmente via nearest-neighbor
        (pygame.transform.scale) a partir do cache em memória.
        """
        target_diameter = max(8, int(target_diameter))
        cache_key = (key, target_diameter, 1 if keep_aspect else 0)
        if cache_key in self._scaled_cache:
            return self._scaled_cache[cache_key]

        raw = self._load_clean_sprite(key)
        if raw is None:
            return None

        rw, rh = raw.get_size()
        if keep_aspect and rw > 0 and rh > 0:
            if rw >= rh:
                new_w = target_diameter
                new_h = max(6, int(round(target_diameter * (rh / float(rw)))))
            else:
                new_h = target_diameter
                new_w = max(6, int(round(target_diameter * (rw / float(rh)))))
        else:
            new_w, new_h = target_diameter, target_diameter

        scaled = pygame.transform.scale(raw, (new_w, new_h))
        scaled = self._safe_convert_alpha(scaled)
        self._scaled_cache[cache_key] = scaled
        return scaled

    @staticmethod
    def create_color_flash_surface(
        source: pygame.Surface,
        tint_rgb: Tuple[int, int, int],
        alpha_strength: int = 150
    ) -> pygame.Surface:
        """
        Cria um efeito de flash ou tingimento respeitando estritamente a máscara
        de pixels visíveis do sprite (sem pintar o retângulo transparente).
        """
        result = source.copy()
        mask = pygame.mask.from_surface(source)
        overlay = mask.to_surface(
            setcolor=(tint_rgb[0], tint_rgb[1], tint_rgb[2], alpha_strength),
            unsetcolor=(0, 0, 0, 0)
        )
        result.blit(overlay, (0, 0))
        return result