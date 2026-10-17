"""
Módulo de gerenciamento de fases da campanha (campaign_manager.py).
Define a estrutura de dados expansível para fases e slides narrativos,
registrando oficialmente a Fase 1 (PRÓLOGO).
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
        title="PRÓLOGO",
        subtitle="Frota de Colonização — Cinturão de Órion (Ano 2184)",
        cover_image_path="assets/sprites/campaign/phase_1/Fase-1.jpg",
        available=True,
        slides=[
            StorySlide(
                index=1,
                image_path="assets/sprites/campaign/phase_1/Slide-1_Fase-1.jpg",
                text=(
                    "Ano 2184. A Terra não passa de um eco cinzento, esgotada após "
                    "décadas de colapso total. A única esperança da humanidade restou "
                    "na Frota de Colonização"
                )
            ),
            StorySlide(
                index=2,
                image_path="assets/sprites/campaign/phase_1/Slide-2_Fase-1.jpg",
                text=(
                    "Um comboio massivo transportando os últimos sobreviventes rumo "
                    "ao Echo-7, um novo mundo fértil com gravidade e atmosfera "
                    "idênticas às da antiga Terra."
                )
            ),
            StorySlide(
                index=3,
                image_path="assets/sprites/campaign/phase_1/Slide-3_Fase-1.jpg",
                text="Mas a liberdade tem um preço alto no espaço profundo."
            ),
            StorySlide(
                index=4,
                image_path="assets/sprites/campaign/phase_1/Slide-4_Fase-1.jpg",
                text=(
                    "Na altura do Cinturão de Órion, a frota foi cercada. O que "
                    "parecia ser apenas uma colisão natural com rochas espaciais era, "
                    "na verdade, uma emboscada tramada por piratas cibernéticos."
                )
            ),
            StorySlide(
                index=5,
                image_path="assets/sprites/campaign/phase_1/Slide-5_Fase-1.jpg",
                text=(
                    "Usando cascos de asteroides gigantes como camuflagem para "
                    "esconder seus armamentos e naves (os OVNIs), eles destruíram o "
                    "comboio principal para saquear os recursos e os criocentros."
                )
            ),
            StorySlide(
                index=6,
                image_path="assets/sprites/campaign/phase_1/Slide-6_Fase-1.jpg",
                text=(
                    "Você estava na escolta da retaguarda. Sua nave foi danificada, "
                    "seus aliados estão em menor número, e os piratas controlam o setor."
                )
            ),
            StorySlide(
                index=7,
                image_path="assets/sprites/campaign/phase_1/Slide-7_Fase-1.jpg",
                text=(
                    "Recupere sucata, atualize seus sistemas na rede clandestina, "
                    "destrua as patrulhas inimigas e faça picadinho do líder deles "
                    "antes que fechem o cerco sobre a Frota de Colonização. Sua "
                    "missão de sobrevivência começa agora."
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