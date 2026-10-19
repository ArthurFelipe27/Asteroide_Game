"""
Módulo de Fragmentos Narrativos Colecionáveis (lore_fragment.py).
Contém:
- Catálogo oficial de fragmentos do Setor Órion (Fase 1 - Prólogo)
- Entidade física LoreFragmentItem em pixel art para coleta no espaço
- LoreFragmentSpawner que gera apenas fragmentos ainda não coletados no save ativo
"""

from dataclasses import dataclass
import math
import random
from typing import List, Dict, Optional, Set
import pygame

from asteroids.core.settings import (
    SCREEN_WIDTH,
    SCREEN_HEIGHT,
    COLOR_CYAN,
    COLOR_GOLD,
    COLOR_WHITE,
    COLOR_PURPLE
)


@dataclass(frozen=True)
class LoreFragmentDefinition:
    """Estrutura de dados oficial de um Fragmento Narrativo."""
    key: str
    order: int
    title: str
    phase_id: str
    sector: str
    category: str
    obtain_method: str       # "space_pickup" ou "reward_event"
    unlock_condition: str    # Descrição da condição ou evento associado
    narrative_text: str


# Catálogo oficial de fragmentos narrativos do Setor Órion (Prólogo)
ORION_SECTOR_FRAGMENTS: List[LoreFragmentDefinition] = [
    LoreFragmentDefinition(
        key="orion_frag_1_earth_echo",
        order=1,
        title="Diário de Bordo #01: O Último Crepúsculo da Terra",
        phase_id="phase_1",
        sector="Setor Órion",
        category="Arquivos da Frota",
        obtain_method="space_pickup",
        unlock_condition="Encontrado flutuando entre os destroços do Setor Órion.",
        narrative_text=(
            "Registro do Comandante Vance, 14 de Novembro de 2184: Quando as comportas "
            "orbitais de Ganimedes se fecharam pela última vez, olhamos pelos sensores "
            "traseiros e vimos apenas uma esfera cinzenta sufocada por tempestades de "
            "sílica. A Frota de Colonização partiu com doze naves-arca e trezentos mil "
            "colonos em estase. Não existe planeta de retorno. Echo-7 não é apenas uma "
            "missão científica; é o último batimento cardíaco da nossa espécie."
        )
    ),
    LoreFragmentDefinition(
        key="orion_frag_2_echo7_probe",
        order=2,
        title="Telemetria da Sonda Vanguard: Promessa de Echo-7",
        phase_id="phase_1",
        sector="Setor Órion",
        category="Cartografia Estelar",
        obtain_method="space_pickup",
        unlock_condition="Encontrado flutuando entre os destroços do Setor Órion.",
        narrative_text=(
            "Relatório Astrobiológico Confidencial — Sonda Vanguard-IX: O exoplaneta "
            "Echo-7 apresenta gravidade superficial de 0,99g, pressão atmosférica de "
            "1,02 atm com 21% de oxigênio estável e oceanos temperados ricos em "
            "fitoplâncton compatível. Contudo, as transmissões da sonda cessaram abruptamente "
            "quando seus sensores detectaram assinaturas de rádio criptografadas vindas do "
            "Cinturão de Órion, exatamente na rota obrigatória de desaceleração da frota."
        )
    ),
    LoreFragmentDefinition(
        key="orion_frag_3_cryocenter_sos",
        order=3,
        title="Caixa-Preta da Arca Deméter: O Saque aos Criocentros",
        phase_id="phase_1",
        sector="Setor Órion",
        category="Registros de Emergência",
        obtain_method="space_pickup",
        unlock_condition="Encontrado flutuando entre os destroços do Setor Órion.",
        narrative_text=(
            "Transmissão de Socorro — Oficial Médica Dra. Helena Sato: 'Eles não querem "
            "apenas o deutério dos nossos reatores! As naves-disco perfuraram o casco da "
            "Arca Deméter e estão rebocando os módulos de criogenia inteiros. Os piratas "
            "cibernéticos usam implantes neurais que exigem bio-processadores humanos e "
            "células-tronco preservadas. Se a escolta da retaguarda sobreviveu, não deixem "
            "que levem os dormitórios para fora do cinturão!'"
        )
    ),
    LoreFragmentDefinition(
        key="orion_frag_4_boss_core",
        order=4,
        title="Esquemático Pirata: A Fortaleza-Asteroide Camuflada",
        phase_id="phase_1",
        sector="Setor Órion",
        category="Inteligência Inimiga",
        obtain_method="reward_event",
        unlock_condition="Recompensa por derrotar o Asteroid Boss do Prólogo.",
        narrative_text=(
            "Núcleo de Dados Extraído do Líder Pirata: O colossal 'Asteroid Boss' nunca "
            "foi um meteoro natural. Trata-se de um planetoide de ferro-níquel escavado "
            "pelo cartel cibernético Korsar, equipado com fornalhas de plasma carmesim e "
            "catapultas magnéticas que disparam escória vulcânica. Ele servia como âncora "
            "gravitacional para emboscar comboios inteiros enquanto os OVNIs recolhiam a "
            "sucata das escoltas destruídas."
        )
    ),
    LoreFragmentDefinition(
        key="orion_frag_5_prologue_victory",
        order=5,
        title="Transmissão Interceptada: A Brecha no Cerco de Órion",
        phase_id="phase_1",
        sector="Setor Órion",
        category="Comando da Escolta",
        obtain_method="reward_event",
        unlock_condition="Recompensa por completar a fase Prólogo.",
        narrative_text=(
            "Comunicado Criptografado da Retaguarda: Com a destruição da Fortaleza-Asteroide "
            "e a dispersão das patrulhas de OVNIs no setor externo, o bloqueio pirata sobre "
            "o Cinturão de Órion foi rompido. Os sensores de longo alcance captam os "
            "sinalizadores das arcas sobreviventes reagrupando-se além da nebulosa. "
            "Seu caça de escolta provou que a Frota de Colonização ainda tem dentes."
        )
    )
]

FRAGMENTS_BY_KEY: Dict[str, LoreFragmentDefinition] = {
    frag.key: frag for frag in ORION_SECTOR_FRAGMENTS
}


def get_all_fragments() -> List[LoreFragmentDefinition]:
    """Retorna todos os fragmentos cadastrados ordenados por 'order'."""
    return sorted(ORION_SECTOR_FRAGMENTS, key=lambda f: f.order)


def get_fragments_by_sector(sector_name: str = "Setor Órion") -> List[LoreFragmentDefinition]:
    """Retorna todos os fragmentos pertencentes a um setor específico."""
    return [f for f in get_all_fragments() if f.sector == sector_name]


def get_space_pickup_fragments(phase_id: str = "phase_1") -> List[LoreFragmentDefinition]:
    """Retorna os fragmentos que podem surgir fisicamente no espaço na fase informada."""
    return [
        f for f in get_all_fragments()
        if f.phase_id == phase_id and f.obtain_method == "space_pickup"
    ]


class LoreFragmentItem(pygame.sprite.Sprite):
    """
    Entidade física de um Fragmento Narrativo no espaço (Holocron / Cristal de Dados).
    Possui geometria hexagonal em pixel art ciano/púrpura com núcleo pulsante,
    claramente distinta das moedas douradas e dos power-ups losangulares.
    """

    def __init__(self, fragment_def: LoreFragmentDefinition, position: pygame.Vector2) -> None:
        super().__init__()
        self.fragment_def = fragment_def
        self.fragment_key = fragment_def.key
        self.pos = pygame.Vector2(position)
        self.radius = 16
        self.lifetime = 16.0
        self.age = 0.0
        self.pulse_phase = 0.0
        self.collected = False

        size = 48
        self.image = pygame.Surface((size, size), pygame.SRCALPHA)
        self._render_relic()
        self.rect = self.image.get_rect(center=(round(self.pos.x), round(self.pos.y)))

    def _render_relic(self) -> None:
        """Desenha um cristal de dados hexagonal em estilo pixel art."""
        self.image.fill((0, 0, 0, 0))
        cx, cy = 24, 24

        alpha_mult = 1.0
        if self.lifetime - self.age < 3.0:
            alpha_mult = max(0.25, (math.sin(self.age * 12.0) + 1.0) / 2.0)

        pulse = (math.sin(self.pulse_phase) + 1.0) / 2.0
        outer_r = int(14 + pulse * 2)

        hex_pts = []
        for i in range(6):
            ang = math.radians(i * 60 + 30)
            px = round((cx + math.cos(ang) * outer_r) / 2.0) * 2
            py = round((cy + math.sin(ang) * outer_r) / 2.0) * 2
            hex_pts.append((px, py))

        fill_col = (COLOR_PURPLE[0], COLOR_PURPLE[1], COLOR_PURPLE[2], int(85 * alpha_mult))
        border_col = (COLOR_CYAN[0], COLOR_CYAN[1], COLOR_CYAN[2], int(255 * alpha_mult))
        core_col = (COLOR_GOLD[0], COLOR_GOLD[1], COLOR_GOLD[2], int(255 * alpha_mult))

        pygame.draw.polygon(self.image, fill_col, hex_pts)
        pygame.draw.polygon(self.image, border_col, hex_pts, 2)

        # Núcleo de dados pixelado em formato de cruz/relíquia
        pygame.draw.rect(self.image, core_col, (cx - 4, cy - 4, 8, 8))
        pygame.draw.rect(self.image, COLOR_WHITE, (cx - 2, cy - 2, 4, 4))

    def update(self, dt: float) -> None:
        if self.collected:
            self.kill()
            return

        self.age += dt
        if self.age >= self.lifetime:
            self.kill()
            return

        self.pulse_phase = (self.pulse_phase + dt * 6.0) % (math.pi * 2)
        self._render_relic()
        self.rect = self.image.get_rect(center=(round(self.pos.x), round(self.pos.y)))


class LoreFragmentSpawner:
    """
    Controla o surgimento espaçado de fragmentos narrativos físicos durante a partida.
    Garante que fragmentos já coletados pelo save ativo nunca reapareçam.
    """

    def __init__(self, interval: float = 18.0, chance: float = 0.75) -> None:
        self.interval = max(2.0, float(interval))
        self.chance = float(chance)
        self.timer = 0.0

    def reset(self) -> None:
        self.timer = 0.0

    def try_spawn(
        self,
        dt: float,
        player_pos: pygame.Vector2,
        phase_id: str,
        collected_keys: Set[str],
        active_fragment_keys: Set[str]
    ) -> Optional[LoreFragmentItem]:
        """
        Sorteia e gera no espaço apenas fragmentos 'space_pickup' da fase atual
        que ainda não pertençam a 'collected_keys' nem estejam ativos na tela.
        """
        if len(active_fragment_keys) >= 1:
            return None

        self.timer += dt
        if self.timer < self.interval:
            return None

        self.timer = 0.0
        if random.random() > self.chance:
            return None

        candidates = [
            frag for frag in get_space_pickup_fragments(phase_id)
            if frag.key not in collected_keys and frag.key not in active_fragment_keys
        ]
        if not candidates:
            return None

        chosen_def = random.choice(candidates)

        spawn_pos = pygame.Vector2(SCREEN_WIDTH / 2, SCREEN_HEIGHT / 2)
        for _ in range(12):
            rx = random.uniform(90, SCREEN_WIDTH - 90)
            ry = random.uniform(90, SCREEN_HEIGHT - 120)
            candidate_pos = pygame.Vector2(rx, ry)
            if candidate_pos.distance_to(player_pos) >= 140.0:
                spawn_pos = candidate_pos
                break

        return LoreFragmentItem(chosen_def, spawn_pos)