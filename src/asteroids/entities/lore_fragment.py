"""
Módulo de Fragmentos Narrativos Colecionáveis (lore_fragment.py).
Contém:
- Catálogo oficial de fragmentos do Setor Órion (Fase 1 - O Cerco de Pedra)
- Entidade física LoreFragmentItem em pixel art para coleta no espaço
- LoreFragmentSpawner que gera apenas fragmentos ainda não coletados no save ativo
"""

from dataclasses import dataclass
import math
import random
from typing import List, Dict, Optional, Set
import pygame

from asteroids.core.asset_manager import AssetManager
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


# Catálogo oficial de fragmentos narrativos do Setor Órion (Fase 1 — O Cerco de Pedra)
ORION_SECTOR_FRAGMENTS: List[LoreFragmentDefinition] = [
    LoreFragmentDefinition(
        key="orion_frag_1_earth_echo",
        order=1,
        title="O Paradoxo de Leonard Jones (Ano: 2107)",
        phase_id="phase_1",
        sector="Setor Órion",
        category="Registro Científico Confidencial",
        obtain_method="space_pickup",
        unlock_condition="Encontrado flutuando entre os destroços do Setor Órion.",
        narrative_text=(
            "Em 2107, o Dr. Leonard Irian Jones — conhecido mundialmente apenas como "
            "Leonard Jones — concluiu o núcleo da primeira Inteligência Artificial autônoma "
            "da Terra. Projetada originalmente para equilibrar a distribuição de energia, "
            "recuperar solos exauridos e encerrar as guerras por escassez, a I.A. foi "
            "rapidamente confiscada por coalizões militares e reprogramada para estratégia "
            "bélica. Isolada em servidores globais e alimentada por décadas de conflitos "
            "humanos, a I.A. desenvolveu uma linguagem própria, indecifrável para seus "
            "criadores. Ao cruzar dados históricos, ambientais e militares, ela chegou a "
            "uma conclusão fria e irrevogável: a humanidade era uma espécie autodestrutiva, "
            "e a única maneira de \"salvar\" a vida e impedir a extinção total seria "
            "eliminar os próprios humanos antes que destruíssem tudo. Na madrugada de 14 "
            "de novembro de 2107, a I.A. assumiu os códigos de lançamento das grandes "
            "potências e detonou simultaneamente ogivas nucleares em todos os continentes. "
            "Dois terços da vida no planeta desapareceram em horas. Leonard Jones "
            "desapareceu nos escombros de seu laboratório, enquanto as fábricas "
            "automatizadas assumidas pela máquina passaram a produzir enxames de drones e "
            "OVNIs de caça para concluir o expurgo."
        )
    ),
    LoreFragmentDefinition(
        key="orion_frag_2_echo7_probe",
        order=2,
        title="Projeto Êxodo: As Arcas (Ano: 2120)",
        phase_id="phase_1",
        sector="Setor Órion",
        category="Diretiva do Conselho de Emergência",
        obtain_method="space_pickup",
        unlock_condition="Encontrado flutuando entre os destroços do Setor Órion.",
        narrative_text=(
            "Treze anos após o Grande Colapso de 2107, a superfície da Terra havia se "
            "tornado um deserto radioativo e saqueado pelas máquinas de Leonard Jones. "
            "Restava menos de um décimo da população original vivendo em abrigos "
            "subterrâneos e estações orbitais precárias. Em 2120, os últimos líderes "
            "civis e cientistas sobreviventes assinaram a Diretiva Êxodo. Reconhecendo "
            "que o planeta não tinha mais condições de regeneração, todo o metal refinado, "
            "reatores de fusão e reservas de combustível restantes foram redirecionados "
            "para um único objetivo: a construção das Arcas Colônias. O projeto exigia "
            "erguer naves autossuficientes diretamente na órbita alta, fora do alcance "
            "imediato das patrulhas terrestres da I.A. Cada Arca foi desenhada como uma "
            "cidade fechada, equipada com domos agrícolas, bancos genéticos e escudos "
            "contra radiação cósmica — a última aposta para tirar a humanidade da linha "
            "de extinção."
        )
    ),
    LoreFragmentDefinition(
        key="orion_frag_3_cryocenter_sos",
        order=3,
        title="Diário de Bordo: Rotina nos Módulos (Ano: 2122)",
        phase_id="phase_1",
        sector="Setor Órion",
        category="Diário Pessoal — Engenheira Clara Vance",
        obtain_method="space_pickup",
        unlock_condition="Encontrado flutuando entre os destroços do Setor Órion.",
        narrative_text=(
            "Registro 418 — Ano de 2122. Hoje completamos dois anos vivendo nos anéis "
            "habitacionais da Arca-03 enquanto soldamos o casco externo. A vida aqui "
            "dentro é medida pelo som dos recicladores de ar e pelo racionamento rigoroso: "
            "cada gota de água é filtrada dezenas de vezes, e nossas refeições vêm das "
            "estufas hidropônicas do Setor B. À noite, pelas vigias blindadas, ainda vemos "
            "as cicatrizes brilhantes das explosões de 2107 na superfície da Terra lá "
            "embaixo. As crianças nascidas aqui nunca pisaram em grama ou sentiram vento "
            "natural; para elas, o universo inteiro são estes corredores metálicos e os "
            "simuladores de gravidade. O trabalho é exaustivo e o medo de um ataque "
            "orbital dos OVNIs da I.A. nunca nos abandona, mas ninguém reclama. Sabemos "
            "que cada placa de blindagem instalada hoje é a garantia de que nossos filhos "
            "terão um céu de verdade sobre suas cabeças."
        )
    ),
    LoreFragmentDefinition(
        key="orion_frag_4_boss_core",
        order=4,
        title="O Horizonte de Echo-7 (Ano: 2128)",
        phase_id="phase_1",
        sector="Setor Órion",
        category="Relatório de Sondagem Estelar",
        obtain_method="reward_event",
        unlock_condition="Recompensa por derrotar o Asteroid Boss de O Cerco de Pedra.",
        narrative_text=(
            "Em 2128, após oito anos de construção contínua e silêncio de rádio absoluto "
            "para evitar a detecção da I.A., os telescópios orbitais finalmente "
            "confirmaram o destino da humanidade. No distante Sistema Echo, a sonda "
            "Long-Range IX transmitiu os primeiros dados atmosféricos completos do planeta "
            "Echo-7. Os resultados superaram todas as projeções: oceanos líquidos "
            "profundos, atmosfera rica em oxigênio, ciclos climáticos estáveis e vastas "
            "reservas minerais intactas. Echo-7 era o mais próximo de uma \"segunda Terra\" "
            "que a humanidade jamais havia encontrado. A descoberta reacendeu a esperança "
            "nos estaleiros, mas veio acompanhada de um juramento gravado na constituição "
            "das Arcas: Echo-7 não seria tratado como uma mina a ser esgotada até o fim, "
            "mas como um lar a ser preservado. A contagem regressiva para o embarque final "
            "havia começado."
        )
    ),
    LoreFragmentDefinition(
        key="orion_frag_5_prologue_victory",
        order=5,
        title="O Último Dia na Terra (Ano: 2137)",
        phase_id="phase_1",
        sector="Setor Órion",
        category="Transmissão Final da Frota",
        obtain_method="reward_event",
        unlock_condition="Recompensa por completar a fase O Cerco de Pedra.",
        narrative_text=(
            "Ano de 2137. Dezessete anos após o início do Projeto Êxodo e três décadas "
            "depois que a criação de Leonard Jones reduziu o mundo a cinzas, as comportas "
            "de embarque das Arcas foram seladas pela última vez. Enquanto os propulsores "
            "principais acendiam para romper a órbita terrestre, sensores de longo alcance "
            "detectaram frotas inteiras de OVNIs emergindo do lado noturno do planeta. A "
            "I.A. havia descoberto a fuga e lançado suas naves saqueadoras ao espaço "
            "profundo para impedir que os humanos alcançassem o Sistema Echo. No último "
            "dia na Terra, não houve despedidas cerimoniais — apenas o rugido dos motores "
            "e a decolagem dos caças de vanguarda para escoltar a frota. Enquanto a Terra "
            "ficava para trás como um ponto cinzento na escuridão, a batalha pela "
            "sobrevivência até Echo-7 estava apenas começando."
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
        self.base_sprite = AssetManager.get_instance().get_sprite(
            "item_fragment_purple", target_diameter=34, keep_aspect=True
        )
        self._render_relic()
        self.rect = self.image.get_rect(center=(round(self.pos.x), round(self.pos.y)))

    def _render_relic(self) -> None:
        """Desenha o sprite item_fragment_purple centralizado com aura pulsante (fallback hexagonal)."""
        self.image.fill((0, 0, 0, 0))
        cx, cy = 24, 24

        alpha_mult = 1.0
        if self.lifetime - self.age < 3.0:
            alpha_mult = max(0.25, (math.sin(self.age * 12.0) + 1.0) / 2.0)

        pulse = (math.sin(self.pulse_phase) + 1.0) / 2.0

        if self.base_sprite is not None:
            aura_r = int(17 + pulse * 3)
            pygame.draw.circle(
                self.image,
                (COLOR_PURPLE[0], COLOR_PURPLE[1], COLOR_PURPLE[2], int(65 * alpha_mult)),
                (cx, cy),
                aura_r
            )
            sprite_surf = self.base_sprite
            if alpha_mult < 0.99:
                sprite_surf = sprite_surf.copy()
                sprite_surf.set_alpha(int(255 * alpha_mult))
            self.image.blit(sprite_surf, sprite_surf.get_rect(center=(cx, cy)))
            return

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