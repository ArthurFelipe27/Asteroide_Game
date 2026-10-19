"""
Módulo central de Conquistas e Recompensas Narrativas (achievement_manager.py).
Desacoplado da renderização visual, operando diretamente sobre o save_id ativo
no repositório SQLite e emitindo eventos estruturados para a fila de notificações.
"""

from dataclasses import dataclass
from typing import List, Dict, Any, Optional, Tuple
from asteroids.database.repository import DatabaseManager
from asteroids.entities.lore_fragment import (
    FRAGMENTS_BY_KEY,
    LoreFragmentDefinition,
    get_all_fragments,
    get_fragments_by_sector
)


@dataclass(frozen=True)
class AchievementDefinition:
    """Metadados de uma Conquista oficial do jogo."""
    key: str
    name: str
    description: str
    condition_text: str
    is_cumulative: bool = False
    target_value: int = 1


ACHIEVEMENT_CATALOG: List[AchievementDefinition] = [
    AchievementDefinition(
        key="first_blood_space",
        name="Primeiro Sangue Espacial",
        description="Destrua seu primeiro OVNI pirata.",
        condition_text="Abater 1 OVNI pirata em combate.",
        is_cumulative=False,
        target_value=1
    ),
    AchievementDefinition(
        key="relic_hunter",
        name="Caçador de Relíquias",
        description="Colete todos os Fragmentos de História do Setor Órion.",
        condition_text="Reunir todos os fragmentos cadastrados no Setor Órion.",
        is_cumulative=True,
        target_value=len(get_fragments_by_sector("Setor Órion"))
    ),
    AchievementDefinition(
        key="master_dodge",
        name="Esquiva Mestra",
        description="Derrote o Asteroide Boss do Prólogo sem receber dano na integridade da nave durante o confronto.",
        condition_text="Vencer o Boss do Prólogo sem perder vida/integridade (escudo permitido).",
        is_cumulative=False,
        target_value=1
    ),
    AchievementDefinition(
        key="john_wick",
        name="John Wick?",
        description="Destrua mais de 100 OVNIs piratas.",
        condition_text="Acumular 101 OVNIs piratas destruídos no mesmo save.",
        is_cumulative=True,
        target_value=101
    ),
    AchievementDefinition(
        key="last_warrior",
        name="O Último Guerreiro",
        description="Complete a fase Prólogo.",
        condition_text="Concluir oficialmente a fase Prólogo após a sequência de vitória.",
        is_cumulative=False,
        target_value=1
    )
]

ACHIEVEMENTS_BY_KEY: Dict[str, AchievementDefinition] = {
    ach.key: ach for ach in ACHIEVEMENT_CATALOG
}


class AchievementAndLoreSystem:
    """
    Coordena de maneira centralizada e transacional:
    - Coleta física e desbloqueio por recompensa de Fragmentos Narrativos
    - Avaliação e desbloqueio idempotente das Conquistas por save_id
    - Consulta formatada de Conquistas e Fragmentos para a interface
    """

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    def _try_unlock(
        self, save_id: int, achievement_key: str
    ) -> Optional[AchievementDefinition]:
        if achievement_key not in ACHIEVEMENTS_BY_KEY:
            return None
        if self.db.unlock_achievement(save_id, achievement_key):
            return ACHIEVEMENTS_BY_KEY[achievement_key]
        return None

    # =========================================================================
    # EVENTOS DE JOGO -> CONQUISTAS E FRAGMENTOS
    # =========================================================================

    def on_ufo_destroyed(
        self, save_id: Optional[int], count: int = 1
    ) -> List[AchievementDefinition]:
        """
        Registra destruição válida de OVNI pirata no save ativo e avalia:
        - 'Primeiro Sangue Espacial' (>= 1 OVNI)
        - 'John Wick?' (>= 101 OVNIs, isto é, mais de 100)
        """
        if save_id is None or count <= 0:
            return []

        total_ufos = self.db.increment_ufo_kills(save_id, count=count)
        newly_unlocked: List[AchievementDefinition] = []

        if total_ufos >= 1:
            ach = self._try_unlock(save_id, "first_blood_space")
            if ach:
                newly_unlocked.append(ach)

        if total_ufos >= 101:
            ach = self._try_unlock(save_id, "john_wick")
            if ach:
                newly_unlocked.append(ach)

        return newly_unlocked

    def collect_or_award_fragment(
        self,
        save_id: Optional[int],
        fragment_key: str,
        expected_method: Optional[str] = None
    ) -> Tuple[Optional[LoreFragmentDefinition], List[AchievementDefinition]]:
        """
        Operação central única para coletar ou conceder um fragmento narrativo:
        1. Valida existência no catálogo oficial
        2. Valida método de obtenção (quando informado)
        3. Persiste imediatamente no SQLite se ainda não coletado no save
        4. Avalia imediatamente a conquista 'Caçador de Relíquias'
        """
        if save_id is None or fragment_key not in FRAGMENTS_BY_KEY:
            return None, []

        frag_def = FRAGMENTS_BY_KEY[fragment_key]
        if expected_method is not None and frag_def.obtain_method != expected_method:
            return None, []

        was_new = self.db.collect_fragment(save_id, fragment_key)
        newly_unlocked: List[AchievementDefinition] = []

        if not was_new:
            return None, []

        # Verifica se todos os fragmentos do Setor Órion foram coletados neste save
        orion_required_keys = {
            f.key for f in get_fragments_by_sector("Setor Órion")
        }
        collected_map = self.db.get_collected_fragments(save_id)
        if orion_required_keys and orion_required_keys.issubset(set(collected_map.keys())):
            ach = self._try_unlock(save_id, "relic_hunter")
            if ach:
                newly_unlocked.append(ach)

        return frag_def, newly_unlocked

    def on_prologue_boss_defeated(
        self,
        save_id: Optional[int],
        hull_damage_taken: bool
    ) -> Tuple[Optional[LoreFragmentDefinition], List[AchievementDefinition]]:
        """
        Acionado quando o Asteroid Boss do Prólogo é derrotado:
        - Avalia 'Esquiva Mestra' (somente se hull_damage_taken for False)
        - Concede o fragmento de recompensa do Boss ('orion_frag_4_boss_core')
        """
        if save_id is None:
            return None, []

        newly_unlocked: List[AchievementDefinition] = []
        if not hull_damage_taken:
            ach = self._try_unlock(save_id, "master_dodge")
            if ach:
                newly_unlocked.append(ach)

        frag_def, frag_achs = self.collect_or_award_fragment(
            save_id=save_id,
            fragment_key="orion_frag_4_boss_core",
            expected_method="reward_event"
        )
        newly_unlocked.extend(frag_achs)
        return frag_def, newly_unlocked

    def on_phase_officially_completed(
        self,
        save_id: Optional[int],
        phase_id: str = "phase_1"
    ) -> Tuple[Optional[LoreFragmentDefinition], List[AchievementDefinition]]:
        """
        Acionado somente quando a sequência de vitória da fase termina oficialmente:
        - Marca a fase como concluída no SQLite
        - Desbloqueia 'O Último Guerreiro' (para phase_1 / Prólogo)
        - Concede o fragmento de conclusão da fase ('orion_frag_5_prologue_victory')
        """
        if save_id is None:
            return None, []

        self.db.mark_phase_completed(save_id, phase_id)
        newly_unlocked: List[AchievementDefinition] = []

        if phase_id == "phase_1":
            ach = self._try_unlock(save_id, "last_warrior")
            if ach:
                newly_unlocked.append(ach)

            frag_def, frag_achs = self.collect_or_award_fragment(
                save_id=save_id,
                fragment_key="orion_frag_5_prologue_victory",
                expected_method="reward_event"
            )
            newly_unlocked.extend(frag_achs)
            return frag_def, newly_unlocked

        return None, newly_unlocked

    # =========================================================================
    # CONSULTAS ESTRUTURADAS PARA A TELA "FRAGMENTOS & CONQUISTAS"
    # =========================================================================

    def get_achievements_view_for_save(self, save_id: int) -> List[Dict[str, Any]]:
        """
        Retorna a lista completa de conquistas com estado, progresso atual/alvo
        e data de desbloqueio exclusiva do save_id informado.
        """
        unlocked_map = self.db.get_unlocked_achievements(save_id)
        collected_map = self.db.get_collected_fragments(save_id)
        total_ufos = self.db.get_total_ufos_destroyed(save_id)
        phase1_done = self.db.is_phase_completed(save_id, "phase_1")

        orion_keys = {f.key for f in get_fragments_by_sector("Setor Órion")}
        orion_collected_count = len(orion_keys.intersection(set(collected_map.keys())))
        orion_total_count = len(orion_keys)

        view_list: List[Dict[str, Any]] = []
        for ach in ACHIEVEMENT_CATALOG:
            is_unlocked = ach.key in unlocked_map
            unlocked_at = unlocked_map.get(ach.key)

            if ach.key == "john_wick":
                target = 101
                current = target if is_unlocked else min(target, total_ufos)
            elif ach.key == "relic_hunter":
                target = orion_total_count
                current = target if is_unlocked else min(target, orion_collected_count)
            elif ach.key == "first_blood_space":
                target = 1
                current = 1 if (is_unlocked or total_ufos >= 1) else 0
            elif ach.key == "last_warrior":
                target = 1
                current = 1 if (is_unlocked or phase1_done) else 0
            else:
                target = 1
                current = 1 if is_unlocked else 0

            view_list.append({
                "key": ach.key,
                "name": ach.name,
                "description": ach.description,
                "condition_text": ach.condition_text,
                "is_unlocked": is_unlocked,
                "unlocked_at": unlocked_at,
                "is_cumulative": ach.is_cumulative,
                "current": current,
                "target": target,
                "progress_text": f"{current}/{target}"
            })
        return view_list

    def get_fragments_view_for_save(self, save_id: int) -> List[Dict[str, Any]]:
        """
        Retorna a lista de fragmentos narrativos para o save_id informado.
        Fragmentos ainda não coletados ocultam seu título e texto real.
        """
        collected_map = self.db.get_collected_fragments(save_id)
        view_list: List[Dict[str, Any]] = []

        for frag in get_all_fragments():
            is_collected = frag.key in collected_map
            collected_at = collected_map.get(frag.key)

            view_list.append({
                "key": frag.key,
                "order": frag.order,
                "title": frag.title if is_collected else f"Registro Desconhecido #{frag.order:02d}",
                "real_title": frag.title,
                "phase_id": frag.phase_id,
                "phase_label": "Fase 1 — Prólogo" if frag.phase_id == "phase_1" else frag.phase_id,
                "sector": frag.sector,
                "category": frag.category if is_collected else "Dados Criptografados",
                "obtain_method": frag.obtain_method,
                "unlock_condition": frag.unlock_condition,
                "is_collected": is_collected,
                "collected_at": collected_at,
                "narrative_text": (
                    frag.narrative_text
                    if is_collected
                    else "Este fragmento de história ainda não foi recuperado no Setor Órion."
                )
            })
        return view_list