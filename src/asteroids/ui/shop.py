"""
Módulo da Loja de Melhorias e Consumíveis (ShopManager).
Centraliza catálogo, preços, validação de pré-requisitos (Nível 2 requer Nível 1),
compras permanentes e consumíveis, e preparação do equipamento inicial da partida.
"""

from typing import List, Dict, Any, Tuple
from asteroids.database.repository import DatabaseManager
from asteroids.core.settings import (
    SHOP_CATALOG,
    SHIELD_BASE_MAX_CHARGES,
    EXTRA_LIFE_KEY,
    EXTRA_LIFE_MAX_UNITS,
    SONIC_POWER_KEY,
    COOLING_LVL1_KEY,
    COOLING_LVL2_KEY,
    SHIP_SKIN_USA_SHOP_KEY,
    SHIP_SKIN_CHINA_SHOP_KEY
)
from asteroids.entities.weapon import WeaponSystem


class ShopManager:
    """Gerencia a loja de melhorias permanentes e itens consumíveis."""

    ORDERED_KEYS = [
        "extra_shield",
        "starter_double_shot",
        "starter_triple_shot",
        "extra_life",
        "sonic_power",
        "cooling_level_1",
        "cooling_level_2",
        SHIP_SKIN_USA_SHOP_KEY,
        SHIP_SKIN_CHINA_SHOP_KEY
    ]

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db
        self.catalog = SHOP_CATALOG

    def get_store_items_for_save(self, save_id: int) -> List[Dict[str, Any]]:
        """
        Retorna a lista dos 7 itens da loja enriquecida com o estado atual
        para o perfil informado (desbloqueada, requisito pendente, disponível ou saldo insuficiente).
        """
        profile = self.db.get_save_by_id(save_id)
        coins = int(profile["coins"]) if profile else 0
        unlocked = set(self.db.get_unlocked_upgrades(save_id))
        consumables = profile.get("consumables", {}) if profile else {}

        items: List[Dict[str, Any]] = []
        for key in self.ORDERED_KEYS:
            data = self.catalog[key]
            item_type = data.get("type", "permanent")
            req_key = data.get("requires")
            requirement_met = (req_key is None) or (req_key in unlocked)
            price = int(data["price"])
            can_afford = (coins >= price) and requirement_met

            if item_type == "consumable":
                qty = int(consumables.get(key, 0))
                max_qty = int(data.get("max_quantity", EXTRA_LIFE_MAX_UNITS))
                is_unlocked = qty >= max_qty
                if is_unlocked:
                    status = f"DISPONÍVEL ({qty}/{max_qty})"
                elif can_afford:
                    status = f"COMPRAR ({qty}/{max_qty})"
                else:
                    status = "SALDO INSUFICIENTE"
            else:
                qty = 1 if key in unlocked else 0
                is_unlocked = key in unlocked
                if is_unlocked:
                    status = "DESBLOQUEADA"
                elif not requirement_met:
                    status = "REQUER NÍVEL 1"
                elif can_afford:
                    status = "DISPONÍVEL"
                else:
                    status = "SALDO INSUFICIENTE"

            items.append({
                "key": key,
                "type": item_type,
                "requires": req_key,
                "requirement_met": requirement_met,
                "name": data["name"],
                "description": data["description"],
                "effect_text": data["effect_text"],
                "price": price,
                "quantity": qty,
                "is_unlocked": is_unlocked,
                "can_afford": can_afford,
                "status": status
            })
        return items

    def buy_upgrade(self, save_id: int, upgrade_key: str) -> Tuple[bool, str]:
        """
        Processa a compra de qualquer item do catálogo validando pré-requisitos,
        unicidade, limite de inventário e saldo.
        """
        if upgrade_key not in self.catalog:
            return False, "Item inexistente no catálogo da loja."

        item = self.catalog[upgrade_key]
        price = int(item["price"])
        req_key = item.get("requires")

        if req_key is not None:
            unlocked = set(self.db.get_unlocked_upgrades(save_id))
            if req_key not in unlocked:
                req_name = self.catalog[req_key]["name"]
                return False, f"Requisito pendente: adquira '{req_name}' primeiro!"

        if item.get("type") == "consumable":
            max_qty = int(item.get("max_quantity", EXTRA_LIFE_MAX_UNITS))
            return self.db.purchase_consumable(
                save_id=save_id,
                item_key=upgrade_key,
                price=price,
                max_quantity=max_qty
            )

        ok, msg = self.db.purchase_upgrade(
            save_id=save_id,
            upgrade_key=upgrade_key,
            price=price
        )
        if ok and item.get("ship_color_key"):
            self.db.unlock_ship_skin(save_id, str(item["ship_color_key"]))
        return ok, msg

    @staticmethod
    def resolve_starting_loadout(
        unlocked_upgrades: List[str],
        extra_life_units: int = 0
    ) -> Dict[str, Any]:
        """
        Determina a configuração inicial da nave a partir do save ativo:
        - Escudo: 1 carga base (+1 se 'extra_shield' estiver desbloqueado)
        - Arma: maior nível adquirido (Triplo > Duplo > Simples)
        - Resfriamento Térmico: Nível 2 (-50%) > Nível 1 (-25%) > Nível 0 (Base)
        - Poder Sônico: True se 'sonic_power' estiver desbloqueado
        - Vida Extra: unidades presentes no inventário (0 ou 1)
        """
        unlocked_set = set(unlocked_upgrades or [])

        max_shield_charges = SHIELD_BASE_MAX_CHARGES
        if "extra_shield" in unlocked_set:
            max_shield_charges += 1

        starting_weapon_level = WeaponSystem.LEVEL_SINGLE
        if "starter_triple_shot" in unlocked_set:
            starting_weapon_level = WeaponSystem.LEVEL_TRIPLE
        elif "starter_double_shot" in unlocked_set:
            starting_weapon_level = WeaponSystem.LEVEL_DOUBLE

        cooling_level = 0
        if COOLING_LVL2_KEY in unlocked_set:
            cooling_level = 2
        elif COOLING_LVL1_KEY in unlocked_set:
            cooling_level = 1

        sonic_unlocked = SONIC_POWER_KEY in unlocked_set

        return {
            "max_shield_charges": max_shield_charges,
            "starting_weapon_level": starting_weapon_level,
            "cooling_level": cooling_level,
            "sonic_unlocked": sonic_unlocked,
            "extra_life_units": max(0, min(1, int(extra_life_units)))
        }