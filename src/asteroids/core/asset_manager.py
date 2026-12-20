"""
Módulo gerenciador de recursos gráficos (AssetManager).
Carrega os sprites em pixel art e as ilustrações de campanha uma única vez,
mantém a proporção sem suavização (nearest-neighbor) e armazena em cache.
"""

from collections import deque
from pathlib import Path
from typing import Dict, Tuple, Optional, List
import pygame

from asteroids.core.paths import (
    PROJECT_ROOT,
    ASSETS_DIR,
    SPRITES_DIR,
    SPRITES_NAVES_DIR,
    SPRITES_ASTEROIDES_DIR,
    SPRITES_UFOS_DIR,
    SPRITES_BOSS_DIR,
    SPRITES_ITENS_DIR,
)
from asteroids.core.settings import DEFAULT_SHIP_COLOR_KEY, VALID_SHIP_COLOR_KEYS


class AssetManager:
    """Singleton de carregamento e cache de sprites e imagens de campanha."""

    _instance: Optional["AssetManager"] = None

    SPRITE_PATHS: Dict[str, List[Path]] = {
        "player": [
            SPRITES_NAVES_DIR / "ship_vanguard_orange.png",
            ASSETS_DIR / "ship_vanguard_orange.png",
            SPRITES_DIR / "player" / "Nave.png",
        ],
        "ship_Nave.png": [
            SPRITES_NAVES_DIR / "ship_vanguard_orange.png",
            ASSETS_DIR / "ship_vanguard_orange.png",
            SPRITES_DIR / "player" / "Nave.png",
        ],
        "ship_Nave_Vermlho.png": [
            SPRITES_NAVES_DIR / "ship_vanguard_red.png",
            ASSETS_DIR / "ship_vanguard_red.png",
            SPRITES_DIR / "player" / "Nave-Vermelho.png",
        ],
        "ship_Nave_Azul.png": [
            SPRITES_NAVES_DIR / "ship_vanguard_blue.png",
            ASSETS_DIR / "ship_vanguard_blue.png",
            SPRITES_DIR / "player" / "Nave-Azul.png",
        ],
        "ship_Nave_Verde.png": [
            SPRITES_NAVES_DIR / "ship_vanguard_green.png",
            ASSETS_DIR / "ship_vanguard_green.png",
            SPRITES_DIR / "player" / "Nave-Verde.png",
        ],
        "ship_Nave_Roxo.png": [
            SPRITES_NAVES_DIR / "ship_vanguard_purple.png",
            ASSETS_DIR / "ship_vanguard_purple.png",
            SPRITES_DIR / "player" / "Nave-Roxo.png",
        ],
        "ship_Nave_Amarelo.png": [
            SPRITES_NAVES_DIR / "ship_vanguard_yellow.png",
            ASSETS_DIR / "ship_vanguard_yellow.png",
        ],
        "ship_ship_vanguard_japan.png": [
            SPRITES_NAVES_DIR / "ship_vanguard_japan.png",
            ASSETS_DIR / "ship_vanguard_japan.png",
        ],
        "ship_ship_vanguard_usa.png": [
            SPRITES_NAVES_DIR / "ship_vanguard_usa.png",
            ASSETS_DIR / "ship_vanguard_usa.png",
        ],
        "ship_ship_vanguard_china.png": [
            SPRITES_NAVES_DIR / "ship_vanguard_china.png",
            ASSETS_DIR / "ship_vanguard_china.png",
        ],
        "ship_ship_vanguard_russia.png": [
            SPRITES_NAVES_DIR / "ship_vanguard_russia.png",
            ASSETS_DIR / "ship_vanguard_russia.png",
        ],
        "ship_ship_vanguard_eu.png": [
            SPRITES_NAVES_DIR / "ship_vanguard_eu.png",
            ASSETS_DIR / "ship_vanguard_eu.png",
        ],
        "ship_ship_vanguard_brazil.png": [
            SPRITES_NAVES_DIR / "ship_vanguard_brazil.png",
            ASSETS_DIR / "ship_vanguard_brazil.png",
        ],
        "asteroid_large": [
            SPRITES_ASTEROIDES_DIR / "asteroid_large_a.png",
            ASSETS_DIR / "asteroid_large_a.png",
            SPRITES_DIR / "asteroids" / "Asteroide_Grande.png",
        ],
        "asteroid_large_a": [SPRITES_ASTEROIDES_DIR / "asteroid_large_a.png", SPRITES_DIR / "asteroids" / "Asteroide_Grande.png"],
        "asteroid_large_b": [SPRITES_ASTEROIDES_DIR / "asteroid_large_b.png", SPRITES_DIR / "asteroids" / "Asteroide_Grande.png"],
        "asteroid_large_c": [SPRITES_ASTEROIDES_DIR / "asteroid_large_c.png", SPRITES_DIR / "asteroids" / "Asteroide_Grande.png"],
        "asteroid_medium": [
            SPRITES_ASTEROIDES_DIR / "asteroid_medium_a.png",
            ASSETS_DIR / "asteroid_medium_a.png",
            SPRITES_DIR / "asteroids" / "Asteroide_Medio.png",
        ],
        "asteroid_medium_a": [SPRITES_ASTEROIDES_DIR / "asteroid_medium_a.png", SPRITES_DIR / "asteroids" / "Asteroide_Medio.png"],
        "asteroid_medium_b": [SPRITES_ASTEROIDES_DIR / "asteroid_medium_b.png", SPRITES_DIR / "asteroids" / "Asteroide_Medio.png"],
        "asteroid_medium_c": [SPRITES_ASTEROIDES_DIR / "asteroid_medium_c.png", SPRITES_DIR / "asteroids" / "Asteroide_Medio.png"],
        "asteroid_small": [
            SPRITES_ASTEROIDES_DIR / "asteroid_small_a.png",
            ASSETS_DIR / "asteroid_small_a.png",
            SPRITES_DIR / "asteroids" / "Asteroide_Pequeno.png",
        ],
        "asteroid_small_a": [SPRITES_ASTEROIDES_DIR / "asteroid_small_a.png", SPRITES_DIR / "asteroids" / "Asteroide_Pequeno.png"],
        "asteroid_small_b": [SPRITES_ASTEROIDES_DIR / "asteroid_small_b.png", SPRITES_DIR / "asteroids" / "Asteroide_Pequeno.png"],
        "asteroid_small_c": [SPRITES_ASTEROIDES_DIR / "asteroid_small_c.png", SPRITES_DIR / "asteroids" / "Asteroide_Pequeno.png"],
        "ufo": [
            SPRITES_UFOS_DIR / "enemy_ufo_raider.png",
            ASSETS_DIR / "enemy_ufo_raider.png",
            SPRITES_DIR / "enemies" / "UFO.png",
        ],
        "boss": [
            SPRITES_BOSS_DIR / "asteroid_boss_cracked.png",
            ASSETS_DIR / "asteroid_boss_cracked.png",
            SPRITES_BOSS_DIR / "Asteroide_Boss.png",
        ],
        "item_fragment_purple": [SPRITES_ITENS_DIR / "item_fragment_purple.png", ASSETS_DIR / "item_fragment_purple.png"],
        "item_weapon_upgrade": [SPRITES_ITENS_DIR / "item_weapon_upgrade.png", ASSETS_DIR / "item_weapon_upgrade.png"],
        "item_shield_boost": [SPRITES_ITENS_DIR / "item_shield_boost.png", ASSETS_DIR / "item_shield_boost.png"],
        "item_coin_01": [SPRITES_ITENS_DIR / "item_coin_01.png", ASSETS_DIR / "item_coin_01.png"],
        "item_coin_02": [SPRITES_ITENS_DIR / "item_coin_02.png", ASSETS_DIR / "item_coin_02.png"],
        "item_coin_03": [SPRITES_ITENS_DIR / "item_coin_03.png", ASSETS_DIR / "item_coin_03.png"],
        "item_coin_04": [SPRITES_ITENS_DIR / "item_coin_04.png", ASSETS_DIR / "item_coin_04.png"],
        "item_coin_05": [SPRITES_ITENS_DIR / "item_coin_05.png", ASSETS_DIR / "item_coin_05.png"],
        "item_coin_06": [SPRITES_ITENS_DIR / "item_coin_06.png", ASSETS_DIR / "item_coin_06.png"],
        "item_coin_07": [SPRITES_ITENS_DIR / "item_coin_07.png", ASSETS_DIR / "item_coin_07.png"],
        "item_coin_08": [SPRITES_ITENS_DIR / "item_coin_08.png", ASSETS_DIR / "item_coin_08.png"],
    }

    def __init__(self) -> None:
        self._raw_cache: Dict[str, Optional[pygame.Surface]] = {}
        self._scaled_cache: Dict[Tuple[str, int, int], pygame.Surface] = {}
        self._rotated_cache: Dict[Tuple[str, int, int], pygame.Surface] = {}
        self._campaign_raw_cache: Dict[str, Optional[pygame.Surface]] = {}
        self._campaign_scaled_cache: Dict[Tuple[str, int, int], Optional[pygame.Surface]] = {}
        self._campaign_errors: Dict[str, str] = {}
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

    def get_ship_sprite(
        self,
        ship_color_key: Optional[str],
        target_diameter: int = 46
    ) -> Optional[pygame.Surface]:
        """
        Retorna o sprite da nave correspondente à cor escolhida.
        Se a preferência estiver ausente, inválida ou o arquivo não existir,
        utiliza 'Nave.png' (Laranja Padrão) de forma segura.
        """
        safe_key = (
            ship_color_key
            if ship_color_key in VALID_SHIP_COLOR_KEYS
            else DEFAULT_SHIP_COLOR_KEY
        )
        asset_key = f"ship_{safe_key}"
        surf = self.get_sprite(asset_key, target_diameter=target_diameter, keep_aspect=True)
        if surf is not None:
            return surf
        if safe_key != DEFAULT_SHIP_COLOR_KEY:
            fallback = self.get_sprite(
                f"ship_{DEFAULT_SHIP_COLOR_KEY}",
                target_diameter=target_diameter,
                keep_aspect=True
            )
            if fallback is not None:
                return fallback
        return self.get_sprite("player", target_diameter=target_diameter, keep_aspect=True)

    def get_rotated_sprite(
        self,
        key: str,
        target_diameter: int,
        snapped_angle_deg: int
    ) -> Optional[pygame.Surface]:
        """
        Retorna do cache uma superfície já rotacionada para o ângulo discretizado,
        evitando realocar e rotacionar superfícies a cada frame ou fragmentação.
        """
        norm_angle = int(snapped_angle_deg) % 360
        rot_key = (key, int(target_diameter), norm_angle)
        if rot_key in self._rotated_cache:
            return self._rotated_cache[rot_key]

        base = self.get_sprite(key, target_diameter=target_diameter, keep_aspect=True)
        if base is None:
            return None

        rotated = pygame.transform.rotate(base, -norm_angle)
        rotated = self._safe_convert_alpha(rotated)
        self._rotated_cache[rot_key] = rotated
        return rotated

    def _resolve_file_path(self, key: str) -> Optional[Path]:
        for candidate in self.SPRITE_PATHS.get(key, []):
            if candidate.exists() and candidate.is_file():
                return candidate
        return None

    @staticmethod
    def _safe_convert_alpha(surface: pygame.Surface) -> pygame.Surface:
        try:
            if pygame.display.get_surface() is not None:
                return surface.convert_alpha()
        except pygame.error:
            pass
        return surface.copy()

    @staticmethod
    def _safe_convert(surface: pygame.Surface) -> pygame.Surface:
        try:
            if pygame.display.get_surface() is not None:
                return surface.convert()
        except pygame.error:
            pass
        return surface.copy()

    @staticmethod
    def _strip_border_background_and_crop(
        surface: pygame.Surface, tolerance: int = 34
    ) -> pygame.Surface:
        work_surf = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        work_surf.blit(surface, (0, 0))
        w, h = work_surf.get_size()
        if w <= 2 or h <= 2:
            return work_surf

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
                f"[AVISO ASSETS] Recurso gráfico '{key}' não encontrado em {SPRITES_DIR}. "
                f"Verifique a pasta assets/sprites/."
            )
            self._raw_cache[key] = None
            return None

        try:
            loaded = pygame.image.load(str(file_path))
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

    # =========================================================================
    # CARREGAMENTO DE CAPAS E SLIDES DA CAMPANHA (SEM SUAVIZAÇÃO / COM CACHE)
    # =========================================================================

    def get_campaign_image(
        self,
        relative_path: str,
        max_width: int,
        max_height: int
    ) -> Tuple[Optional[pygame.Surface], Optional[str]]:
        """
        Carrega uma ilustração de campanha (capa ou slide) preservando a proporção
        original e compatível com PyInstaller (_internal / assets / caminhos diretos).
        """
        import sys
        norm_rel = relative_path.replace("\\", "/")
        cache_key = (norm_rel, int(max_width), int(max_height))
        if cache_key in self._campaign_scaled_cache:
            return self._campaign_scaled_cache[cache_key], self._campaign_errors.get(norm_rel)

        candidate_paths = [
            PROJECT_ROOT / Path(norm_rel),
            PROJECT_ROOT / "_internal" / Path(norm_rel),
            PROJECT_ROOT / Path(norm_rel.replace("sprites/", "")),
            PROJECT_ROOT / "_internal" / Path(norm_rel.replace("sprites/", "")),
        ]

        if getattr(sys, "frozen", False):
            base_bundle = Path(getattr(sys, "_MEIPASS", PROJECT_ROOT))
            candidate_paths.extend([
                base_bundle / Path(norm_rel),
                base_bundle / "_internal" / Path(norm_rel),
                base_bundle / Path(norm_rel.replace("sprites/", "")),
                base_bundle / "_internal" / Path(norm_rel.replace("sprites/", "")),
            ])

        full_path = None
        for candidate in candidate_paths:
            if candidate.exists() and candidate.is_file():
                full_path = candidate
                break

        if norm_rel not in self._campaign_raw_cache:
            if full_path is None:
                err_msg = (
                    f"Imagem não encontrada no caminho esperado: {candidate_paths[0]}\n"
                    f"Verifique se os arquivos estão em assets/sprites/campaign/ ou em _internal/."
                )
                print(f"[ERRO CAMPANHA] {err_msg}")
                self._campaign_raw_cache[norm_rel] = None
                self._campaign_errors[norm_rel] = err_msg
                self._campaign_scaled_cache[cache_key] = None
                return None, err_msg

            try:
                loaded = pygame.image.load(str(full_path))
                self._campaign_raw_cache[norm_rel] = self._safe_convert(loaded)
                self._campaign_errors.pop(norm_rel, None)
            except (pygame.error, OSError) as err:
                err_msg = f"Falha ao ler imagem '{full_path}': {err}"
                print(f"[ERRO CAMPANHA] {err_msg}")
                self._campaign_raw_cache[norm_rel] = None
                self._campaign_errors[norm_rel] = err_msg
                self._campaign_scaled_cache[cache_key] = None
                return None, err_msg

        raw = self._campaign_raw_cache[norm_rel]
        if raw is None:
            return None, self._campaign_errors.get(norm_rel)

        rw, rh = raw.get_size()
        if rw <= 0 or rh <= 0:
            return None, f"Dimensões inválidas na imagem: {full_path}"

        scale_factor = min(max_width / float(rw), max_height / float(rh))
        new_w = max(16, int(round(rw * scale_factor)))
        new_h = max(16, int(round(rh * scale_factor)))

        scaled = pygame.transform.scale(raw, (new_w, new_h))
        scaled = self._safe_convert(scaled)
        self._campaign_scaled_cache[cache_key] = scaled
        return scaled, None

    @staticmethod
    def create_color_flash_surface(
        source: pygame.Surface,
        tint_rgb: Tuple[int, int, int],
        alpha_strength: int = 150
    ) -> pygame.Surface:
        result = source.copy()
        mask = pygame.mask.from_surface(source)
        overlay = mask.to_surface(
            setcolor=(tint_rgb[0], tint_rgb[1], tint_rgb[2], alpha_strength),
            unsetcolor=(0, 0, 0, 0)
        )
        result.blit(overlay, (0, 0))
        return result