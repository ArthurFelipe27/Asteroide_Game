"""
Módulo de gerenciamento dos 3 slots de salvamento (Save Profiles).
Isola a lógica de seleção, criação, recarregamento e exclusão de perfis.
"""

from typing import Optional, List, Dict, Any, Tuple
from asteroids.database.repository import DatabaseManager
from asteroids.core.settings import MAX_SAVE_SLOTS


class SaveManager:
    """Gerencia os 3 perfis independentes e mantém o estado do perfil ativo."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db
        self.active_slot_number: Optional[int] = None
        self.active_profile: Optional[Dict[str, Any]] = None
        self._auto_select_most_recent_save()

    def _auto_select_most_recent_save(self) -> None:
        """Seleciona automaticamente o perfil atualizado mais recentemente ao abrir o jogo."""
        slots = [s for s in self.get_all_slots() if s is not None]
        if not slots:
            self.active_slot_number = None
            self.active_profile = None
            return

        slots.sort(key=lambda s: str(s.get("updated_at", "")), reverse=True)
        best = slots[0]
        self.active_slot_number = int(best["slot_number"])
        self.active_profile = best

    def get_all_slots(self) -> List[Optional[Dict[str, Any]]]:
        """Retorna a lista de 3 posições (Slots 1, 2 e 3)."""
        return self.db.get_all_slots_overview()

    def has_any_save(self) -> bool:
        """Indica se existe pelo menos um slot ocupado no banco."""
        return any(s is not None for s in self.get_all_slots())

    def has_active_save(self) -> bool:
        """Indica se há um perfil válido carregado no momento."""
        return self.active_profile is not None

    def get_first_empty_slot_number(self) -> Optional[int]:
        """Retorna o número (1 a 3) do primeiro slot livre ou None se todos ocupados."""
        for idx, slot_data in enumerate(self.get_all_slots(), start=1):
            if slot_data is None:
                return idx
        return None

    def create_save(self, slot_number: int, player_name: str) -> Tuple[bool, str]:
        """
        Cria um novo perfil no slot indicado (1 a 3), desde que esteja vazio.
        Seleciona automaticamente o perfil recém-criado.
        """
        if not (1 <= slot_number <= MAX_SAVE_SLOTS):
            return False, f"Slot inválido ({slot_number}). Escolha entre 1 e {MAX_SAVE_SLOTS}."

        existing = self.db.get_save_by_slot(slot_number)
        if existing is not None:
            return False, f"O Save {slot_number} já está ocupado. Exclua-o antes de recriar."

        save_id = self.db.create_save_slot(slot_number, player_name)
        if save_id is None:
            return False, "Não foi possível criar o perfil no banco de dados."

        self.select_slot(slot_number)
        return True, f"Perfil '{self.active_profile['player_name']}' criado no Save {slot_number}!"

    def select_slot(self, slot_number: int) -> bool:
        """Seleciona e carrega todos os dados e melhorias de um slot ocupado."""
        profile = self.db.get_save_by_slot(slot_number)
        if profile is None:
            return False

        self.active_slot_number = slot_number
        self.active_profile = profile
        return True

    def refresh_active_profile(self) -> Optional[Dict[str, Any]]:
        """Recarrega os dados do perfil ativo diretamente do SQLite."""
        if self.active_slot_number is None:
            return None
        self.active_profile = self.db.get_save_by_slot(self.active_slot_number)
        return self.active_profile

    def delete_slot(self, slot_number: int, confirmed: bool = False) -> Tuple[bool, str]:
        """
        Exclui um perfil somente se 'confirmed=True' for explicitamente informado.
        """
        if not confirmed:
            return False, "A exclusão exige confirmação explícita."

        existing = self.db.get_save_by_slot(slot_number)
        if existing is None:
            return False, f"O Save {slot_number} já está vazio."

        deleted = self.db.delete_save_slot(slot_number)
        if not deleted:
            return False, "Erro ao excluir o perfil do banco de dados."

        if self.active_slot_number == slot_number:
            self._auto_select_most_recent_save()

        return True, f"Save {slot_number} excluído permanentemente."

    def is_ship_unlocked(self, ship_color: str) -> bool:
        """Verifica se a pintura/nave informada está desbloqueada para o save ativo."""
        from asteroids.core.settings import FREE_SHIP_COLOR_KEYS
        if ship_color in FREE_SHIP_COLOR_KEYS:
            return True
        if not self.has_active_save():
            return False
        unlocked = self.active_profile.get("unlocked_ships", FREE_SHIP_COLOR_KEYS)
        return ship_color in unlocked

    def set_active_ship_color(self, ship_color: str) -> Tuple[bool, str]:
        """Persiste a cor de nave selecionada no save ativo (validando desbloqueio) e atualiza o perfil."""
        from asteroids.core.settings import (
            DEFAULT_SHIP_COLOR_KEY,
            VALID_SHIP_COLOR_KEYS,
            SHIP_COLOR_BY_KEY
        )
        if not self.has_active_save():
            return False, "Nenhum save ativo selecionado."

        safe_color = (
            ship_color if ship_color in VALID_SHIP_COLOR_KEYS else DEFAULT_SHIP_COLOR_KEY
        )
        save_id = int(self.active_profile["id"])

        # Sincroniza eventuais desbloqueios antes de validar
        self.db.sync_special_ship_unlocks(save_id)
        self.refresh_active_profile()

        if not self.is_ship_unlocked(safe_color):
            opt = SHIP_COLOR_BY_KEY.get(safe_color, {})
            desc = opt.get("unlock_desc", "Requisito ainda não cumprido.")
            return False, f"Nave bloqueada! {desc}"

        if not self.db.update_ship_color(save_id, safe_color):
            return False, "Falha ao salvar a cor da nave no banco de dados."

        self.active_profile["ship_color"] = safe_color
        return True, safe_color