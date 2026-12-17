"""
Módulo de gerenciamento de fases da campanha (campaign_manager.py).
Define a estrutura de dados expansível para fases e slides narrativos,
registrando oficialmente a Fase 1 (O Cerco de Pedra).
"""

from dataclasses import dataclass
from typing import List, Dict, Optional


@dataclass(frozen=True)
class StorySlide:
    """Representa um slide ilustrado da sequência narrativa de uma fase."""
    index: int
    image_path: str
    text: str


@dataclass(frozen=True)
class CampaignPhase:
    """Estrutura de dados completa que representa uma fase da campanha."""
    phase_id: str
    title: str
    subtitle: str
    cover_image_path: str
    slides: List[StorySlide]
    available: bool = True


# Catálogo declarativo de fases da campanha (preparado para expansão futura)
CAMPAIGN_PHASES_DATA: List[CampaignPhase] = [
    CampaignPhase(
        phase_id="phase_1",
        title="O Cerco de Pedra",
        subtitle="Frota de Colonização — Cinturão de Asteroides",
        cover_image_path="assets/sprites/cenas_historia/Fase-1.jpg",
        available=True,
        slides=[
            StorySlide(
                index=1,
                image_path="assets/sprites/cenas_historia/intro_01_colapso_terra_16x9_a0bd84a7.jpg",
                text=(
                    "Após séculos de exploração implacável, a Terra entrou em colapso. "
                    "Sem recursos naturais e tomada por guerras de escassez, nosso planeta "
                    "natal tornou-se uma casca árida vista da órbita. A sobrevivência da "
                    "humanidade exigia abandonar o berço que nós mesmos destruímos."
                )
            ),
            StorySlide(
                index=2,
                image_path="assets/sprites/cenas_historia/intro_02_conselho_echo7_16x9_d97b25ae.jpg",
                text=(
                    "Diante do fim iminente, os últimos cientistas e líderes mundiais se "
                    "reuniram em uma aliança de emergência. Nos mapas estelares, encontraram "
                    "uma última esperança: Echo-7, um planeta fértil e semelhante à Terra no "
                    "distante Sistema Echo, capaz de abrigar um novo recomeço."
                )
            ),
            StorySlide(
                index=3,
                image_path="assets/sprites/cenas_historia/intro_03_estaleiros_arcas_16x9_93f5059c.jpg",
                text=(
                    "Usando os últimos metais e reservas de energia do planeta, estaleiros "
                    "orbitais ergueram as Arcas Colônias. Essas colossais naves de transporte "
                    "foram projetadas para atravessar o espaço profundo e carregar o futuro "
                    "da civilização humana rumo ao Sistema Echo."
                )
            ),
            StorySlide(
                index=4,
                image_path="assets/sprites/cenas_historia/intro_04_embarque_exodo_16x9_07fe2665.jpg",
                text=(
                    "Sob céus acinzentados, multidões deixaram para trás cidades em ruínas "
                    "para embarcar nas Arcas. Cada família carregava apenas memórias e a "
                    "promessa de não repetir em Echo-7 a ganância que condenou a Terra. "
                    "Com os motores acesos, a frota partiu rumo ao desconhecido."
                )
            ),
            StorySlide(
                index=5,
                image_path="assets/sprites/cenas_historia/intro_05_cinturao_asteroides_16x9_25abc4e6.jpg",
                text=(
                    "No meio da travessia, a rota rumo a Echo-7 cruzou um denso e instável "
                    "cinturão de asteroides. Rochas gigantescas e detritos em alta velocidade "
                    "cercaram as Arcas, transformando cada quilômetro do corredor espacial "
                    "em um campo minado mortal para as naves civis."
                )
            ),
            StorySlide(
                index=6,
                image_path="assets/sprites/cenas_historia/intro_06_emboscada_ovnis_16x9_f0a42787.jpg",
                text=(
                    "Como se o cinturão não bastasse, sinais hostis surgiram entre as rochas. "
                    "Eram OVNIs saqueadores: naves controladas por uma antiga IA humana "
                    "corrompida durante o colapso, agora obcecada em caçar os sobreviventes, "
                    "saquear recursos e impedir a chegada a Echo-7."
                )
            ),
            StorySlide(
                index=7,
                image_path="assets/sprites/cenas_historia/intro_07_vanguarda_ataque_16x9_2f507c91.jpg",
                text=(
                    "Sem escolta suficiente para conter o cerco, um caça interceptador da "
                    "vanguarda avançou à frente da frota. Sua missão é clara: destruir os "
                    "asteroides, abater os OVNIs da IA corrompida e abrir caminho até Echo-7 "
                    "antes que a última Arca seja destruída."
                )
            )
        ]
    )
]


class CampaignManager:
    """Gerencia o registro, a consulta e a seleção das fases da campanha."""

    def __init__(self) -> None:
        self._phases: List[CampaignPhase] = list(CAMPAIGN_PHASES_DATA)
        self._phases_by_id: Dict[str, CampaignPhase] = {
            p.phase_id: p for p in self._phases
        }
        self.selected_phase_index: int = 0

    def get_available_phases(self) -> List[CampaignPhase]:
        """Retorna todas as fases cadastradas na campanha."""
        return [p for p in self._phases if p.available]

    def get_phase_by_id(self, phase_id: str) -> Optional[CampaignPhase]:
        """Recupera uma fase específica pelo seu identificador interno (ex: 'phase_1')."""
        return self._phases_by_id.get(phase_id)

    def get_selected_phase(self) -> Optional[CampaignPhase]:
        """Retorna a fase atualmente destacada na tela de seleção."""
        phases = self.get_available_phases()
        if not phases:
            return None
        self.selected_phase_index = max(0, min(self.selected_phase_index, len(phases) - 1))
        return phases[self.selected_phase_index]

    def move_selection(self, delta: int) -> Optional[CampaignPhase]:
        """Move o cursor de seleção entre as fases disponíveis."""
        phases = self.get_available_phases()
        if not phases:
            return None
        self.selected_phase_index = (self.selected_phase_index + delta) % len(phases)
        return phases[self.selected_phase_index]