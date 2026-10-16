"""
Módulo da Loja de Melhorias Permanentes (ShopManager).
Centraliza catálogo, preços, validação de compras e preparação de partida.
"""

from typing import List, Dict, Any, Tuple
from database import DatabaseManager
from settings import SHOP_CATALOG, SHIELD_BASE_MAX_CHARGES
from weapon import WeaponSystem


class ShopManager:
    """Gerencia a loja de melhorias permanentes e sua aplicação nos perfis."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db
        self.catalog = SHOP_CATALOG

    def get_store_items_for_save(self, save_id: int) -> List[Dict[str, Any]]:
        """
        Retorna a lista de itens da loja enriquecida com o estado atual
        para o perfil informado (desbloqueada, disponível ou saldo insuficiente).
        """
        profile = self.db.get_save_by_id(save_id)
        coins = int(profile["coins"]) if profile else 0
        unlocked = set(self.db.get_unlocked_upgrades(save_id))

        items: List[Dict[str, Any]] = []
        ordered_keys = ["extra_shield", "starter_double_shot", "starter_triple_shot"]
        for key in ordered_keys:
            data = self.catalog[key]
            is_unlocked = key in unlocked
            can_afford = coins >= int(data["price"])

            if is_unlocked:
                status = "DESBLOQUEADA"
            elif can_afford:
                status = "DISPONÍVEL"
            else:
                status = "SALDO INSUFICIENTE"

            items.append({
                "key": key,
                "name": data["name"],
                "description": data["description"],
                "effect_text": data["effect_text"],
                "price": int(data["price"]),
                "is_unlocked": is_unlocked,
                "can_afford": can_afford,
                "status": status
            })
        return items

    def buy_upgrade(self, save_id: int, upgrade_key: str) -> Tuple[bool, str]:
        """Valida o item no catálogo e executa a transação atômica de compra."""
        if upgrade_key not in self.catalog:
            return False, "Melhoria inexistente no catálogo."

        item = self.catalog[upgrade_key]
        return self.db.purchase_upgrade(
            save_id=save_id,
            upgrade_key=upgrade_key,
            price=int(item["price"])
        )

    @staticmethod
    def resolve_starting_loadout(unlocked_upgrades: List[str]) -> Dict[str, int]:
        """
        Determina a configuração inicial da nave a partir das melhorias compradas:
        - Escudo: 1 carga base (+1 se 'extra_shield' estiver desbloqueado)
        - Arma: aplica sempre o maior nível adquirido (Triplo > Duplo > Simples)
        """
        unlocked_set = set(unlocked_upgrades)

        max_shield_charges = SHIELD_BASE_MAX_CHARGES
        if "extra_shield" in unlocked_set:
            max_shield_charges += 1

        starting_weapon_level = WeaponSystem.LEVEL_SINGLE
        if "starter_triple_shot" in unlocked_set:
            starting_weapon_level = WeaponSystem.LEVEL_TRIPLE
        elif "starter_double_shot" in unlocked_set:
            starting_weapon_level = WeaponSystem.LEVEL_DOUBLE

        return {
            "max_shield_charges": max_shield_charges,
            "starting_weapon_level": starting_weapon_level
        }