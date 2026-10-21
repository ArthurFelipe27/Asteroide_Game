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
        cover_image_path="assets/sprites/campaign/phase_1/Fase-1.jpg",
        available=True,
        slides=[
            StorySlide(
                index=1,
                image_path="assets/sprites/campaign/phase_1/Slide-1_Fase-1.jpg",
                text=(
                    "O avanço da exploração espacial não foi suficiente para salvar a "
                    "humanidade de si mesma. O esgotamento predatório de recursos culminou "
                    "em uma guerra nuclear devastadora, transformando a Terra em uma "
                    "carcaça radioativa estéril."
                )
            ),
            StorySlide(
                index=2,
                image_path="assets/sprites/campaign/phase_1/Slide-2_Fase-1.jpg",
                text=(
                    "Das cinzas do velho mundo, as nações sobreviventes forjaram a Frota "
                    "de Colonização. O destino: Echo-7, um exoplaneta habitável e intocado, "
                    "porém localizado nos confins do espaço profundo."
                )
            ),
            StorySlide(
                index=3,
                image_path="assets/sprites/campaign/phase_1/Slide-3_Fase-1.jpg",
                text=(
                    "Para cruzar essa distância colossal, a engenharia humana deu vida a "
                    "três supernaves colossais — as Arcas: Santa Maria, Pandora e Yggdrasil. "
                    "Todas impulsionadas e blindadas por Neocromo, um metal denso e prateado "
                    "extraído até a última gota das profundezas de Marte."
                )
            ),
            StorySlide(
                index=4,
                image_path="assets/sprites/campaign/phase_1/Slide-4_Fase-1.jpg",
                text=(
                    "O trajeto obrigatório exigia cruzar o denso Cinturão de Asteroides, "
                    "entre as órbitas de Marte e Júpiter. Um território caótico de silêncio "
                    "e rochas milenares... e o esconderijo ideal para abutres espaciais."
                )
            ),
            StorySlide(
                index=5,
                image_path="assets/sprites/campaign/phase_1/Slide-5_Fase-1.jpg",
                text=(
                    "Sabendo que as Arcas carregavam as últimas reservas de Neocromo da "
                    "humanidade, clãs de Piratas Cibernéticos montaram uma emboscada "
                    "silenciosa, infiltrando-se camuflados entre as rochas do cinturão."
                )
            ),
            StorySlide(
                index=6,
                image_path="assets/sprites/campaign/phase_1/Slide-6_Fase-1.jpg",
                text=(
                    "O massacre foi fulminante. A Santa Maria e a Pandora foram partidas "
                    "ao meio e abatidas no vácuo. A capitânia Yggdrasil sofreu danos "
                    "catastróficos em seus escudos e propulsores. Na retaguarda, o esquadrão "
                    "de escolta humana foi quase inteiramente obliterado pelo fogo pesado de "
                    "uma monstruosa nave-capitânia pirata, disfarçada sob a casca de um "
                    "asteroide escarlate."
                )
            ),
            StorySlide(
                index=7,
                image_path="assets/sprites/campaign/phase_1/Slide-7_Fase-1.jpg",
                text=(
                    "Um único piloto conseguiu manobrar através da tempestade de fogo e "
                    "estilhaços: Tadano Silva. Sozinho nos controles de sua nave de assalto, "
                    "sua missão não é mais apenas sobreviver — é aniquilar a fortaleza "
                    "escarlate e impedir a aniquilação da última esperança da Terra."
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