"""
Módulo responsável pela persistência de dados em SQLite.
Gerencia perfis (save_slots), melhorias permanentes (upgrades),
inventário de consumíveis (consumables), conquistas (achievements),
fragmentos narrativos (collected_fragments), progresso de fases (campaign_progress),
eventos idempotentes de recompensa (reward_events) e histórico de partidas (scores).
"""

import sqlite3
from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple, Set
from asteroids.core.settings import (
    DB_PATH,
    MAX_SAVE_SLOTS,
    INITIAL_PROFILE_COINS,
    BOSS_REWARD_COINS,
    BOSS_REWARD_EVENT_KEY,
    EXTRA_LIFE_KEY,
    EXTRA_LIFE_MAX_UNITS,
    DEFAULT_SHIP_COLOR_KEY,
    VALID_SHIP_COLOR_KEYS,
    FREE_SHIP_COLOR_KEYS,
    SHIP_COLOR_OPTIONS,
    SHIP_JAPAN_UNLOCK_SCORE,
    SHIP_RUSSIA_UNLOCK_DISTANCE,
    SHIP_EU_UNLOCK_FRAGMENTS,
    SHIP_SKIN_USA_SHOP_KEY,
    SHIP_SKIN_CHINA_SHOP_KEY
)


class DatabaseManager:
    """Gerencia conexões, migrações incrementais não-destrutivas e transações SQLite."""

    def __init__(self, db_path: str = DB_PATH) -> None:
        self.db_path = db_path
        self.initialize_database()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def initialize_database(self) -> bool:
        """
        Cria tabelas e aplica migrações não-destrutivas preservando todos os saves
        e dados anteriores.
        """
        create_saves_sql = """
        CREATE TABLE IF NOT EXISTS save_slots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            slot_number INTEGER NOT NULL UNIQUE CHECK (slot_number BETWEEN 1 AND 3),
            player_name TEXT NOT NULL,
            coins INTEGER NOT NULL DEFAULT 0 CHECK (coins >= 0),
            total_ufos_destroyed INTEGER NOT NULL DEFAULT 0 CHECK (total_ufos_destroyed >= 0),
            weapon_asteroids_destroyed INTEGER NOT NULL DEFAULT 0 CHECK (weapon_asteroids_destroyed >= 0),
            total_score INTEGER NOT NULL DEFAULT 0 CHECK (total_score >= 0),
            max_distance_reached REAL NOT NULL DEFAULT 0.0 CHECK (max_distance_reached >= 0.0),
            ship_color TEXT NOT NULL DEFAULT 'Nave.png',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        """

        create_upgrades_sql = """
        CREATE TABLE IF NOT EXISTS upgrades (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            save_id INTEGER NOT NULL,
            upgrade_key TEXT NOT NULL,
            purchased_at TEXT NOT NULL,
            UNIQUE(save_id, upgrade_key),
            FOREIGN KEY (save_id) REFERENCES save_slots(id) ON DELETE CASCADE
        );
        """

        create_consumables_sql = """
        CREATE TABLE IF NOT EXISTS consumables (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            save_id INTEGER NOT NULL,
            item_key TEXT NOT NULL,
            quantity INTEGER NOT NULL DEFAULT 0 CHECK (quantity >= 0 AND quantity <= 1),
            updated_at TEXT NOT NULL,
            UNIQUE(save_id, item_key),
            FOREIGN KEY (save_id) REFERENCES save_slots(id) ON DELETE CASCADE
        );
        """

        create_reward_events_sql = """
        CREATE TABLE IF NOT EXISTS reward_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            save_id INTEGER DEFAULT NULL,
            run_id TEXT NOT NULL,
            event_key TEXT NOT NULL,
            amount INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            UNIQUE(run_id, event_key),
            FOREIGN KEY (save_id) REFERENCES save_slots(id) ON DELETE CASCADE
        );
        """

        create_achievements_sql = """
        CREATE TABLE IF NOT EXISTS achievements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            save_id INTEGER NOT NULL,
            achievement_key TEXT NOT NULL,
            unlocked_at TEXT NOT NULL,
            UNIQUE(save_id, achievement_key),
            FOREIGN KEY (save_id) REFERENCES save_slots(id) ON DELETE CASCADE
        );
        """

        create_fragments_sql = """
        CREATE TABLE IF NOT EXISTS collected_fragments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            save_id INTEGER NOT NULL,
            fragment_key TEXT NOT NULL,
            collected_at TEXT NOT NULL,
            UNIQUE(save_id, fragment_key),
            FOREIGN KEY (save_id) REFERENCES save_slots(id) ON DELETE CASCADE
        );
        """

        create_campaign_progress_sql = """
        CREATE TABLE IF NOT EXISTS campaign_progress (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            save_id INTEGER NOT NULL,
            phase_id TEXT NOT NULL,
            started INTEGER NOT NULL DEFAULT 0,
            completed INTEGER NOT NULL DEFAULT 0,
            started_at TEXT DEFAULT NULL,
            completed_at TEXT DEFAULT NULL,
            UNIQUE(save_id, phase_id),
            FOREIGN KEY (save_id) REFERENCES save_slots(id) ON DELETE CASCADE
        );
        """

        create_unlocked_ships_sql = """
        CREATE TABLE IF NOT EXISTS unlocked_ships (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            save_id INTEGER NOT NULL,
            ship_key TEXT NOT NULL,
            unlocked_at TEXT NOT NULL,
            UNIQUE(save_id, ship_key),
            FOREIGN KEY (save_id) REFERENCES save_slots(id) ON DELETE CASCADE
        );
        """

        create_scores_sql = """
        CREATE TABLE IF NOT EXISTS scores (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id TEXT DEFAULT NULL,
            save_id INTEGER DEFAULT NULL,
            player_name TEXT NOT NULL DEFAULT 'Piloto',
            score INTEGER NOT NULL DEFAULT 0,
            distance REAL NOT NULL DEFAULT 0.0,
            asteroids_destroyed INTEGER NOT NULL DEFAULT 0,
            ufos_destroyed INTEGER NOT NULL DEFAULT 0,
            bosses_defeated INTEGER NOT NULL DEFAULT 0,
            coins_earned INTEGER NOT NULL DEFAULT 0,
            played_at TEXT NOT NULL,
            FOREIGN KEY (save_id) REFERENCES save_slots(id) ON DELETE CASCADE
        );
        """

        create_index_sql = """
        CREATE INDEX IF NOT EXISTS idx_scores_ranking
        ON scores (score DESC, distance DESC, played_at ASC);
        """

        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute(create_saves_sql)
            cursor.execute(create_upgrades_sql)
            cursor.execute(create_consumables_sql)
            cursor.execute(create_reward_events_sql)
            cursor.execute(create_achievements_sql)
            cursor.execute(create_fragments_sql)
            cursor.execute(create_campaign_progress_sql)
            cursor.execute(create_unlocked_ships_sql)
            cursor.execute(create_scores_sql)

            # Migração incremental na tabela 'scores' para bancos antigos
            cursor.execute("PRAGMA table_info(scores);")
            existing_score_cols = {row["name"] for row in cursor.fetchall()}
            score_migrations = [
                ("save_id", "INTEGER DEFAULT NULL REFERENCES save_slots(id) ON DELETE CASCADE"),
                ("run_id", "TEXT DEFAULT NULL"),
                ("ufos_destroyed", "INTEGER NOT NULL DEFAULT 0"),
                ("bosses_defeated", "INTEGER NOT NULL DEFAULT 0"),
                ("coins_earned", "INTEGER NOT NULL DEFAULT 0")
            ]
            for col_name, col_def in score_migrations:
                if col_name not in existing_score_cols:
                    cursor.execute(f"ALTER TABLE scores ADD COLUMN {col_name} {col_def};")

            # Migração incremental na tabela 'save_slots' para contadores e cor da nave
            cursor.execute("PRAGMA table_info(save_slots);")
            existing_save_cols = {row["name"] for row in cursor.fetchall()}

            if "total_ufos_destroyed" not in existing_save_cols:
                cursor.execute(
                    "ALTER TABLE save_slots ADD COLUMN total_ufos_destroyed INTEGER NOT NULL DEFAULT 0;"
                )
                cursor.execute(
                    """
                    UPDATE save_slots
                    SET total_ufos_destroyed = COALESCE(
                        (SELECT SUM(sc.ufos_destroyed) FROM scores sc WHERE sc.save_id = save_slots.id),
                        0
                    );
                    """
                )

            if "weapon_asteroids_destroyed" not in existing_save_cols:
                cursor.execute(
                    "ALTER TABLE save_slots ADD COLUMN weapon_asteroids_destroyed INTEGER NOT NULL DEFAULT 0;"
                )
                cursor.execute(
                    """
                    UPDATE save_slots
                    SET weapon_asteroids_destroyed = COALESCE(
                        (SELECT SUM(sc.asteroids_destroyed) FROM scores sc WHERE sc.save_id = save_slots.id),
                        0
                    );
                    """
                )

            if "ship_color" not in existing_save_cols:
                cursor.execute(
                    "ALTER TABLE save_slots ADD COLUMN ship_color TEXT NOT NULL DEFAULT 'Nave.png';"
                )

            if "total_score" not in existing_save_cols:
                cursor.execute(
                    "ALTER TABLE save_slots ADD COLUMN total_score INTEGER NOT NULL DEFAULT 0;"
                )
                cursor.execute(
                    """
                    UPDATE save_slots
                    SET total_score = COALESCE(
                        (SELECT SUM(sc.score) FROM scores sc WHERE sc.save_id = save_slots.id),
                        0
                    );
                    """
                )

            if "max_distance_reached" not in existing_save_cols:
                cursor.execute(
                    "ALTER TABLE save_slots ADD COLUMN max_distance_reached REAL NOT NULL DEFAULT 0.0;"
                )
                cursor.execute(
                    """
                    UPDATE save_slots
                    SET max_distance_reached = COALESCE(
                        (SELECT MAX(sc.distance) FROM scores sc WHERE sc.save_id = save_slots.id),
                        0.0
                    );
                    """
                )

            cursor.execute(create_index_sql)
            conn.commit()
            return True
        except sqlite3.Error as err:
            print(f"[ERRO SQLite] Falha ao inicializar/migrar banco de dados: {err}")
            return False
        finally:
            if conn:
                conn.close()

    # =========================================================================
    # OPERAÇÕES DE SLOTS DE SALVAMENTO (SAVE SLOTS)
    # =========================================================================

    def create_save_slot(self, slot_number: int, player_name: str) -> Optional[int]:
        if not (1 <= slot_number <= MAX_SAVE_SLOTS):
            return None

        clean_name = (player_name or "").strip()[:18] or f"Piloto {slot_number}"
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        insert_sql = """
        INSERT INTO save_slots (
            slot_number, player_name, coins,
            total_ufos_destroyed, weapon_asteroids_destroyed, ship_color,
            created_at, updated_at
        )
        VALUES (?, ?, ?, 0, 0, ?, ?, ?);
        """
        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute(
                insert_sql,
                (
                    slot_number,
                    clean_name,
                    INITIAL_PROFILE_COINS,
                    DEFAULT_SHIP_COLOR_KEY,
                    now_str,
                    now_str
                )
            )
            conn.commit()
            return cursor.lastrowid
        except sqlite3.Error:
            return None
        finally:
            if conn:
                conn.close()

    def get_save_by_slot(self, slot_number: int) -> Optional[Dict[str, Any]]:
        query_sql = """
        SELECT
            s.id,
            s.slot_number,
            s.player_name,
            s.coins,
            s.total_ufos_destroyed,
            s.weapon_asteroids_destroyed,
            s.total_score AS stored_total_score,
            s.max_distance_reached AS stored_max_distance,
            s.ship_color,
            s.created_at,
            s.updated_at,
            COALESCE((SELECT MAX(sc.score) FROM scores sc WHERE sc.save_id = s.id), 0) AS high_score,
            COALESCE((SELECT SUM(sc.score) FROM scores sc WHERE sc.save_id = s.id), 0) AS matches_total_score,
            COALESCE((SELECT MAX(sc.distance) FROM scores sc WHERE sc.save_id = s.id), 0.0) AS matches_max_distance,
            COALESCE((SELECT COUNT(sc.id) FROM scores sc WHERE sc.save_id = s.id), 0) AS total_matches,
            COALESCE((SELECT SUM(sc.asteroids_destroyed) FROM scores sc WHERE sc.save_id = s.id), 0) AS matches_asteroids,
            COALESCE((SELECT SUM(sc.ufos_destroyed) FROM scores sc WHERE sc.save_id = s.id), 0) AS matches_ufos,
            COALESCE((SELECT SUM(sc.bosses_defeated) FROM scores sc WHERE sc.save_id = s.id), 0) AS matches_bosses,
            COALESCE(
                (SELECT COUNT(re.id) FROM reward_events re WHERE re.save_id = s.id AND re.event_key = 'boss_defeated'),
                0
            ) AS reward_bosses,
            COALESCE((SELECT COUNT(u.id) FROM upgrades u WHERE u.save_id = s.id), 0) AS upgrades_count,
            COALESCE((SELECT COUNT(f.id) FROM collected_fragments f WHERE f.save_id = s.id), 0) AS fragments_count,
            COALESCE((SELECT COUNT(cp.id) FROM campaign_progress cp WHERE cp.save_id = s.id AND cp.started = 1), 0) AS phases_started,
            COALESCE((SELECT COUNT(cp.id) FROM campaign_progress cp WHERE cp.save_id = s.id AND cp.completed = 1), 0) AS phases_completed
        FROM save_slots s
        WHERE s.slot_number = ?;
        """
        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute(query_sql, (slot_number,))
            row = cursor.fetchone()
            if not row:
                return None

            profile = dict(row)
            profile["total_ufos"] = max(
                int(profile.get("total_ufos_destroyed", 0)),
                int(profile.get("matches_ufos", 0))
            )
            profile["total_asteroids"] = max(
                int(profile.get("weapon_asteroids_destroyed", 0)),
                int(profile.get("matches_asteroids", 0))
            )
            profile["total_score"] = max(
                int(profile.get("stored_total_score", 0)),
                int(profile.get("matches_total_score", 0))
            )
            profile["max_distance"] = max(
                float(profile.get("stored_max_distance", 0.0)),
                float(profile.get("matches_max_distance", 0.0))
            )
            profile["total_bosses"] = max(
                int(profile.get("reward_bosses", 0)),
                int(profile.get("matches_bosses", 0))
            )

            raw_color = profile.get("ship_color") or DEFAULT_SHIP_COLOR_KEY
            profile["ship_color"] = (
                raw_color if raw_color in VALID_SHIP_COLOR_KEYS else DEFAULT_SHIP_COLOR_KEY
            )

            cursor.execute(
                "SELECT upgrade_key FROM upgrades WHERE save_id = ? ORDER BY id ASC;",
                (profile["id"],)
            )
            profile["upgrades"] = [r["upgrade_key"] for r in cursor.fetchall()]

            cursor.execute(
                "SELECT item_key, quantity FROM consumables WHERE save_id = ?;",
                (profile["id"],)
            )
            consumables_map = {r["item_key"]: int(r["quantity"]) for r in cursor.fetchall()}
            profile["consumables"] = consumables_map
            profile["extra_life"] = consumables_map.get(EXTRA_LIFE_KEY, 0)

            cursor.execute(
                "SELECT achievement_key, unlocked_at FROM achievements WHERE save_id = ? ORDER BY id ASC;",
                (profile["id"],)
            )
            profile["achievements"] = {
                r["achievement_key"]: r["unlocked_at"] for r in cursor.fetchall()
            }
            from asteroids.systems.achievement_manager import ACHIEVEMENTS_BY_KEY
            profile["achievements_count"] = sum(
                1 for k in profile["achievements"] if k in ACHIEVEMENTS_BY_KEY
            )

            cursor.execute(
                "SELECT fragment_key, collected_at FROM collected_fragments WHERE save_id = ? ORDER BY id ASC;",
                (profile["id"],)
            )
            profile["collected_fragments"] = {
                r["fragment_key"]: r["collected_at"] for r in cursor.fetchall()
            }

            cursor.execute(
                "SELECT ship_key FROM unlocked_ships WHERE save_id = ? ORDER BY id ASC;",
                (profile["id"],)
            )
            persisted_ships = {r["ship_key"] for r in cursor.fetchall()}
            unlocked_ships: Set[str] = set(FREE_SHIP_COLOR_KEYS) | persisted_ships
            upgrades_set = set(profile["upgrades"])
            if SHIP_SKIN_USA_SHOP_KEY in upgrades_set:
                unlocked_ships.add("ship_vanguard_usa.png")
            if SHIP_SKIN_CHINA_SHOP_KEY in upgrades_set:
                unlocked_ships.add("ship_vanguard_china.png")
            if profile["total_score"] >= SHIP_JAPAN_UNLOCK_SCORE:
                unlocked_ships.add("ship_vanguard_japan.png")
            if profile["total_bosses"] >= 1:
                unlocked_ships.add("ship_vanguard_brazil.png")
            if profile["max_distance"] >= SHIP_RUSSIA_UNLOCK_DISTANCE:
                unlocked_ships.add("ship_vanguard_russia.png")
            if len(profile["collected_fragments"]) >= SHIP_EU_UNLOCK_FRAGMENTS:
                unlocked_ships.add("ship_vanguard_eu.png")
            profile["unlocked_ships"] = unlocked_ships

            has_progress = (
                int(profile["phases_started"]) > 0
                or int(profile["total_matches"]) > 0
                or int(profile["upgrades_count"]) > 0
                or int(profile["fragments_count"]) > 0
                or int(profile["achievements_count"]) > 0
                or int(profile["coins"]) > 0
            )
            profile["has_campaign_progress"] = has_progress
            return profile
        except sqlite3.Error as err:
            print(f"[ERRO SQLite] Falha ao buscar slot {slot_number}: {err}")
            return None
        finally:
            if conn:
                conn.close()

    def get_save_by_id(self, save_id: int) -> Optional[Dict[str, Any]]:
        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT slot_number FROM save_slots WHERE id = ?;", (save_id,))
            row = cursor.fetchone()
            if not row:
                return None
            slot_num = int(row["slot_number"])
        except sqlite3.Error:
            return None
        finally:
            if conn:
                conn.close()
        return self.get_save_by_slot(slot_num)

    def get_all_slots_overview(self) -> List[Optional[Dict[str, Any]]]:
        return [self.get_save_by_slot(slot) for slot in range(1, MAX_SAVE_SLOTS + 1)]

    def delete_save_slot(self, slot_number: int) -> bool:
        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute("BEGIN IMMEDIATE;")
            cursor.execute("SELECT id FROM save_slots WHERE slot_number = ?;", (slot_number,))
            row = cursor.fetchone()
            if not row:
                conn.rollback()
                return False

            save_id = int(row["id"])
            cursor.execute("DELETE FROM unlocked_ships WHERE save_id = ?;", (save_id,))
            cursor.execute("DELETE FROM achievements WHERE save_id = ?;", (save_id,))
            cursor.execute("DELETE FROM collected_fragments WHERE save_id = ?;", (save_id,))
            cursor.execute("DELETE FROM campaign_progress WHERE save_id = ?;", (save_id,))
            cursor.execute("DELETE FROM reward_events WHERE save_id = ?;", (save_id,))
            cursor.execute("DELETE FROM consumables WHERE save_id = ?;", (save_id,))
            cursor.execute("DELETE FROM scores WHERE save_id = ?;", (save_id,))
            cursor.execute("DELETE FROM upgrades WHERE save_id = ?;", (save_id,))
            cursor.execute("DELETE FROM save_slots WHERE id = ?;", (save_id,))
            conn.commit()
            return True
        except sqlite3.Error as err:
            if conn:
                conn.rollback()
            print(f"[ERRO SQLite] Falha ao excluir slot {slot_number}: {err}")
            return False
        finally:
            if conn:
                conn.close()

    # =========================================================================
    # PERSONALIZAÇÃO DE CORES DA NAVE POR SAVE SLOT
    # =========================================================================

    def update_ship_color(self, save_id: int, ship_color: str) -> bool:
        """Salva a preferência de cor da nave exclusivamente para o save_id informado."""
        safe_color = (
            ship_color if ship_color in VALID_SHIP_COLOR_KEYS else DEFAULT_SHIP_COLOR_KEY
        )
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute("BEGIN IMMEDIATE;")
            cursor.execute(
                "UPDATE save_slots SET ship_color = ?, updated_at = ? WHERE id = ?;",
                (safe_color, now_str, int(save_id))
            )
            if cursor.rowcount == 0:
                conn.rollback()
                return False
            conn.commit()
            return True
        except sqlite3.Error:
            if conn:
                conn.rollback()
            return False
        finally:
            if conn:
                conn.close()

    def get_ship_color(self, save_id: int) -> str:
        """Recupera a cor da nave registrada no save_id (ou 'Nave.png' por padrão)."""
        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT ship_color FROM save_slots WHERE id = ?;", (int(save_id),))
            row = cursor.fetchone()
            if row and row["ship_color"] in VALID_SHIP_COLOR_KEYS:
                return str(row["ship_color"])
            return DEFAULT_SHIP_COLOR_KEY
        except sqlite3.Error:
            return DEFAULT_SHIP_COLOR_KEY
        finally:
            if conn:
                conn.close()

    def unlock_ship_skin(self, save_id: int, ship_key: str) -> bool:
        """
        Persiste de forma idempotente o desbloqueio de uma nave especial para o save_id.
        Retorna True somente se foi desbloqueada pela primeira vez.
        """
        if ship_key not in VALID_SHIP_COLOR_KEYS:
            return False

        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute("BEGIN IMMEDIATE;")
            cursor.execute(
                "SELECT 1 FROM unlocked_ships WHERE save_id = ? AND ship_key = ?;",
                (int(save_id), ship_key)
            )
            if cursor.fetchone():
                conn.rollback()
                return False

            cursor.execute(
                "INSERT INTO unlocked_ships (save_id, ship_key, unlocked_at) VALUES (?, ?, ?);",
                (int(save_id), ship_key, now_str)
            )
            cursor.execute(
                "UPDATE save_slots SET updated_at = ? WHERE id = ?;",
                (now_str, int(save_id))
            )
            conn.commit()
            return True
        except sqlite3.Error:
            if conn:
                conn.rollback()
            return False
        finally:
            if conn:
                conn.close()

    def get_unlocked_ship_skins(self, save_id: int) -> Set[str]:
        """Retorna todas as chaves de naves desbloqueadas (gratuitas + especiais) do save_id."""
        profile = self.get_save_by_id(save_id)
        if not profile:
            return set(FREE_SHIP_COLOR_KEYS)
        return set(profile.get("unlocked_ships", FREE_SHIP_COLOR_KEYS))

    def sync_special_ship_unlocks(
        self,
        save_id: int,
        extra_session_score: int = 0,
        extra_session_distance: float = 0.0,
        boss_defeated_now: bool = False
    ) -> List[str]:
        """
        Avalia todos os 6 critérios de desbloqueio das naves especiais e persiste
        permanentemente em unlocked_ships para que nunca se percam entre partidas.
        Retorna a lista de chaves recém-desbloqueadas nesta avaliação.
        """
        profile = self.get_save_by_id(save_id)
        if not profile:
            return []

        newly_unlocked: List[str] = []
        upgrades_set = set(profile.get("upgrades", []))
        total_score = int(profile.get("total_score", 0)) + max(0, int(extra_session_score))
        max_dist = max(float(profile.get("max_distance", 0.0)), float(extra_session_distance))
        boss_count = int(profile.get("total_bosses", 0)) + (1 if boss_defeated_now else 0)
        frag_count = len(profile.get("collected_fragments", {}))

        candidates = [
            ("ship_vanguard_japan.png", total_score >= SHIP_JAPAN_UNLOCK_SCORE),
            ("ship_vanguard_usa.png", SHIP_SKIN_USA_SHOP_KEY in upgrades_set),
            ("ship_vanguard_china.png", SHIP_SKIN_CHINA_SHOP_KEY in upgrades_set),
            ("ship_vanguard_brazil.png", boss_count >= 1),
            ("ship_vanguard_russia.png", max_dist >= SHIP_RUSSIA_UNLOCK_DISTANCE),
            ("ship_vanguard_eu.png", frag_count >= SHIP_EU_UNLOCK_FRAGMENTS),
        ]

        for ship_key, condition_met in candidates:
            if condition_met and self.unlock_ship_skin(save_id, ship_key):
                newly_unlocked.append(ship_key)

        return newly_unlocked

    # =========================================================================
    # CONQUISTAS, FRAGMENTOS NARRATIVOS, PROGRESSO DE CAMPANHA E CONTADORES
    # =========================================================================

    def increment_ufo_kills(self, save_id: int, count: int = 1) -> int:
        """
        Incrementa imediatamente e de forma persistente o total de OVNIs piratas
        destruídos no save ativo e retorna o novo total acumulado daquele save.
        """
        if count <= 0:
            return self.get_total_ufos_destroyed(save_id)

        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute("BEGIN IMMEDIATE;")
            cursor.execute(
                """
                UPDATE save_slots
                SET total_ufos_destroyed = total_ufos_destroyed + ?, updated_at = ?
                WHERE id = ?;
                """,
                (int(count), now_str, int(save_id))
            )
            cursor.execute(
                "SELECT total_ufos_destroyed FROM save_slots WHERE id = ?;",
                (int(save_id),)
            )
            row = cursor.fetchone()
            conn.commit()
            return int(row["total_ufos_destroyed"]) if row else 0
        except sqlite3.Error:
            if conn:
                conn.rollback()
            return 0
        finally:
            if conn:
                conn.close()

    def get_total_ufos_destroyed(self, save_id: int) -> int:
        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute(
                "SELECT total_ufos_destroyed FROM save_slots WHERE id = ?;",
                (int(save_id),)
            )
            row = cursor.fetchone()
            return int(row["total_ufos_destroyed"]) if row else 0
        except sqlite3.Error:
            return 0
        finally:
            if conn:
                conn.close()

    def increment_weapon_asteroid_kills(self, save_id: int, count: int = 1) -> int:
        """
        Incrementa imediatamente e de forma persistente o total de asteroides
        destruídos diretamente por armas da nave no save ativo.
        """
        if count <= 0:
            return self.get_weapon_asteroids_destroyed(save_id)

        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute("BEGIN IMMEDIATE;")
            cursor.execute(
                """
                UPDATE save_slots
                SET weapon_asteroids_destroyed = weapon_asteroids_destroyed + ?, updated_at = ?
                WHERE id = ?;
                """,
                (int(count), now_str, int(save_id))
            )
            cursor.execute(
                "SELECT weapon_asteroids_destroyed FROM save_slots WHERE id = ?;",
                (int(save_id),)
            )
            row = cursor.fetchone()
            conn.commit()
            return int(row["weapon_asteroids_destroyed"]) if row else 0
        except sqlite3.Error:
            if conn:
                conn.rollback()
            return 0
        finally:
            if conn:
                conn.close()

    def get_weapon_asteroids_destroyed(self, save_id: int) -> int:
        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute(
                "SELECT weapon_asteroids_destroyed FROM save_slots WHERE id = ?;",
                (int(save_id),)
            )
            row = cursor.fetchone()
            return int(row["weapon_asteroids_destroyed"]) if row else 0
        except sqlite3.Error:
            return 0
        finally:
            if conn:
                conn.close()

    def get_save_coins(self, save_id: int) -> int:
        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT coins FROM save_slots WHERE id = ?;", (int(save_id),))
            row = cursor.fetchone()
            return int(row["coins"]) if row else 0
        except sqlite3.Error:
            return 0
        finally:
            if conn:
                conn.close()

    def has_boss_reward_event(
        self, save_id: int, event_key: str = BOSS_REWARD_EVENT_KEY
    ) -> bool:
        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute(
                "SELECT 1 FROM reward_events WHERE save_id = ? AND event_key = ? LIMIT 1;",
                (int(save_id), event_key)
            )
            return cursor.fetchone() is not None
        except sqlite3.Error:
            return False
        finally:
            if conn:
                conn.close()

    def unlock_achievement(self, save_id: int, achievement_key: str) -> bool:
        """
        Registra o desbloqueio de uma conquista para o save_id de maneira idempotente.
        Retorna True somente se a conquista foi desbloqueada agora (primeira vez).
        """
        if not achievement_key:
            return False

        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute("BEGIN IMMEDIATE;")
            cursor.execute(
                "SELECT 1 FROM achievements WHERE save_id = ? AND achievement_key = ?;",
                (int(save_id), achievement_key)
            )
            if cursor.fetchone():
                conn.rollback()
                return False

            cursor.execute(
                """
                INSERT INTO achievements (save_id, achievement_key, unlocked_at)
                VALUES (?, ?, ?);
                """,
                (int(save_id), achievement_key, now_str)
            )
            cursor.execute(
                "UPDATE save_slots SET updated_at = ? WHERE id = ?;",
                (now_str, int(save_id))
            )
            conn.commit()
            return True
        except sqlite3.Error:
            if conn:
                conn.rollback()
            return False
        finally:
            if conn:
                conn.close()

    def get_unlocked_achievements(self, save_id: int) -> Dict[str, str]:
        """Retorna um dicionário {achievement_key: unlocked_at} do save informado."""
        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute(
                "SELECT achievement_key, unlocked_at FROM achievements WHERE save_id = ? ORDER BY id ASC;",
                (int(save_id),)
            )
            return {r["achievement_key"]: r["unlocked_at"] for r in cursor.fetchall()}
        except sqlite3.Error:
            return {}
        finally:
            if conn:
                conn.close()

    def collect_fragment(self, save_id: int, fragment_key: str) -> bool:
        """
        Persiste imediatamente a coleta/desbloqueio de um fragmento narrativo no save_id.
        Retorna True somente se o fragmento foi inédito neste save.
        """
        if not fragment_key:
            return False

        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute("BEGIN IMMEDIATE;")
            cursor.execute(
                "SELECT 1 FROM collected_fragments WHERE save_id = ? AND fragment_key = ?;",
                (int(save_id), fragment_key)
            )
            if cursor.fetchone():
                conn.rollback()
                return False

            cursor.execute(
                """
                INSERT INTO collected_fragments (save_id, fragment_key, collected_at)
                VALUES (?, ?, ?);
                """,
                (int(save_id), fragment_key, now_str)
            )
            cursor.execute(
                "UPDATE save_slots SET updated_at = ? WHERE id = ?;",
                (now_str, int(save_id))
            )
            conn.commit()
            return True
        except sqlite3.Error:
            if conn:
                conn.rollback()
            return False
        finally:
            if conn:
                conn.close()

    def get_collected_fragments(self, save_id: int) -> Dict[str, str]:
        """Retorna um dicionário {fragment_key: collected_at} do save informado."""
        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute(
                "SELECT fragment_key, collected_at FROM collected_fragments WHERE save_id = ? ORDER BY id ASC;",
                (int(save_id),)
            )
            return {r["fragment_key"]: r["collected_at"] for r in cursor.fetchall()}
        except sqlite3.Error:
            return {}
        finally:
            if conn:
                conn.close()

    def mark_phase_started(self, save_id: int, phase_id: str) -> bool:
        """Registra de forma persistente que uma fase da campanha foi iniciada pelo save."""
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute("BEGIN IMMEDIATE;")
            cursor.execute(
                "SELECT id FROM campaign_progress WHERE save_id = ? AND phase_id = ?;",
                (int(save_id), phase_id)
            )
            if not cursor.fetchone():
                cursor.execute(
                    """
                    INSERT INTO campaign_progress (save_id, phase_id, started, completed, started_at)
                    VALUES (?, ?, 1, 0, ?);
                    """,
                    (int(save_id), phase_id, now_str)
                )
            else:
                cursor.execute(
                    """
                    UPDATE campaign_progress
                    SET started = 1, started_at = COALESCE(started_at, ?)
                    WHERE save_id = ? AND phase_id = ?;
                    """,
                    (now_str, int(save_id), phase_id)
                )
            cursor.execute(
                "UPDATE save_slots SET updated_at = ? WHERE id = ?;",
                (now_str, int(save_id))
            )
            conn.commit()
            return True
        except sqlite3.Error:
            if conn:
                conn.rollback()
            return False
        finally:
            if conn:
                conn.close()

    def mark_phase_completed(self, save_id: int, phase_id: str) -> bool:
        """
        Marca uma fase da campanha como oficialmente concluída para o save_id.
        Retorna True na primeira conclusão ou False se já estava concluída.
        """
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute("BEGIN IMMEDIATE;")
            cursor.execute(
                "SELECT completed FROM campaign_progress WHERE save_id = ? AND phase_id = ?;",
                (int(save_id), phase_id)
            )
            row = cursor.fetchone()
            already_completed = bool(row and int(row["completed"]) == 1)

            if row is None:
                cursor.execute(
                    """
                    INSERT INTO campaign_progress (save_id, phase_id, started, completed, started_at, completed_at)
                    VALUES (?, ?, 1, 1, ?, ?);
                    """,
                    (int(save_id), phase_id, now_str, now_str)
                )
            elif not already_completed:
                cursor.execute(
                    """
                    UPDATE campaign_progress
                    SET started = 1, completed = 1, completed_at = ?
                    WHERE save_id = ? AND phase_id = ?;
                    """,
                    (now_str, int(save_id), phase_id)
                )

            cursor.execute(
                "UPDATE save_slots SET updated_at = ? WHERE id = ?;",
                (now_str, int(save_id))
            )
            conn.commit()
            return not already_completed
        except sqlite3.Error:
            if conn:
                conn.rollback()
            return False
        finally:
            if conn:
                conn.close()

    def is_phase_completed(self, save_id: int, phase_id: str) -> bool:
        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute(
                "SELECT completed FROM campaign_progress WHERE save_id = ? AND phase_id = ?;",
                (int(save_id), phase_id)
            )
            row = cursor.fetchone()
            return bool(row and int(row["completed"]) == 1)
        except sqlite3.Error:
            return False
        finally:
            if conn:
                conn.close()

    # =========================================================================
    # OPERAÇÕES DE MOEDAS, LOJA, CONSUMÍVEIS E RECOMPENSA DO CHEFE
    # =========================================================================

    def claim_boss_reward_idempotent(
        self,
        save_id: Optional[int],
        run_id: str,
        coin_amount: int = BOSS_REWARD_COINS,
        event_key: str = BOSS_REWARD_EVENT_KEY
    ) -> bool:
        if not run_id:
            return False

        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        safe_amount = max(0, int(coin_amount))
        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute("BEGIN IMMEDIATE;")

            cursor.execute(
                "SELECT 1 FROM reward_events WHERE run_id = ? AND event_key = ?;",
                (run_id, event_key)
            )
            if cursor.fetchone():
                conn.rollback()
                return False

            cursor.execute(
                """
                INSERT INTO reward_events (save_id, run_id, event_key, amount, created_at)
                VALUES (?, ?, ?, ?, ?);
                """,
                (save_id, run_id, event_key, safe_amount, now_str)
            )

            if save_id is not None and safe_amount > 0:
                cursor.execute(
                    "UPDATE save_slots SET coins = coins + ?, updated_at = ? WHERE id = ?;",
                    (safe_amount, now_str, int(save_id))
                )

            conn.commit()
            return True
        except sqlite3.Error:
            if conn:
                conn.rollback()
            return False
        finally:
            if conn:
                conn.close()

    def add_coins(self, save_id: int, amount: int) -> bool:
        if amount < 0:
            return False
        if amount == 0:
            return True

        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute("BEGIN IMMEDIATE;")
            cursor.execute(
                "UPDATE save_slots SET coins = coins + ?, updated_at = ? WHERE id = ?;",
                (int(amount), now_str, int(save_id))
            )
            if cursor.rowcount == 0:
                conn.rollback()
                return False
            conn.commit()
            return True
        except sqlite3.Error:
            if conn:
                conn.rollback()
            return False
        finally:
            if conn:
                conn.close()

    def purchase_upgrade(self, save_id: int, upgrade_key: str, price: int) -> Tuple[bool, str]:
        if price < 0:
            return False, "Preço inválido."

        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute("BEGIN IMMEDIATE;")

            cursor.execute("SELECT coins FROM save_slots WHERE id = ?;", (int(save_id),))
            row = cursor.fetchone()
            if not row:
                conn.rollback()
                return False, "Perfil de salvamento não encontrado."

            current_coins = int(row["coins"])

            cursor.execute(
                "SELECT 1 FROM upgrades WHERE save_id = ? AND upgrade_key = ?;",
                (int(save_id), upgrade_key)
            )
            if cursor.fetchone():
                conn.rollback()
                return False, "Esta melhoria já foi desbloqueada neste perfil."

            if current_coins < price:
                conn.rollback()
                return False, f"Saldo insuficiente! Necessário: {price} moedas."

            cursor.execute(
                "UPDATE save_slots SET coins = coins - ?, updated_at = ? WHERE id = ?;",
                (int(price), now_str, int(save_id))
            )
            cursor.execute(
                "INSERT INTO upgrades (save_id, upgrade_key, purchased_at) VALUES (?, ?, ?);",
                (int(save_id), upgrade_key, now_str)
            )
            conn.commit()
            return True, "Melhoria permanente desbloqueada com sucesso!"
        except sqlite3.Error as err:
            if conn:
                conn.rollback()
            return False, f"Erro de banco de dados na transação: {err}"
        finally:
            if conn:
                conn.close()

    def purchase_consumable(
        self,
        save_id: int,
        item_key: str,
        price: int,
        max_quantity: int = EXTRA_LIFE_MAX_UNITS
    ) -> Tuple[bool, str]:
        if price < 0 or max_quantity < 1:
            return False, "Parâmetros de compra inválidos."

        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute("BEGIN IMMEDIATE;")

            cursor.execute("SELECT coins FROM save_slots WHERE id = ?;", (int(save_id),))
            row = cursor.fetchone()
            if not row:
                conn.rollback()
                return False, "Perfil de salvamento não encontrado."

            current_coins = int(row["coins"])

            cursor.execute(
                "SELECT quantity FROM consumables WHERE save_id = ? AND item_key = ?;",
                (int(save_id), item_key)
            )
            c_row = cursor.fetchone()
            current_qty = int(c_row["quantity"]) if c_row else 0

            if current_qty >= max_quantity:
                conn.rollback()
                return False, "Você já possui uma Vida Extra disponível no inventário!"

            if current_coins < price:
                conn.rollback()
                return False, f"Saldo insuficiente! Necessário: {price} moedas."

            cursor.execute(
                "UPDATE save_slots SET coins = coins - ?, updated_at = ? WHERE id = ?;",
                (int(price), now_str, int(save_id))
            )

            if c_row:
                cursor.execute(
                    """
                    UPDATE consumables
                    SET quantity = quantity + 1, updated_at = ?
                    WHERE save_id = ? AND item_key = ?;
                    """,
                    (now_str, int(save_id), item_key)
                )
            else:
                cursor.execute(
                    """
                    INSERT INTO consumables (save_id, item_key, quantity, updated_at)
                    VALUES (?, ?, 1, ?);
                    """,
                    (int(save_id), item_key, now_str)
                )

            conn.commit()
            return True, "Vida Extra adquirida e armazenada no inventário!"
        except sqlite3.Error as err:
            if conn:
                conn.rollback()
            return False, f"Erro de banco de dados na transação: {err}"
        finally:
            if conn:
                conn.close()

    def consume_item(self, save_id: int, item_key: str = EXTRA_LIFE_KEY) -> bool:
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute("BEGIN IMMEDIATE;")

            cursor.execute(
                "SELECT quantity FROM consumables WHERE save_id = ? AND item_key = ?;",
                (int(save_id), item_key)
            )
            row = cursor.fetchone()
            if not row or int(row["quantity"]) <= 0:
                conn.rollback()
                return False

            cursor.execute(
                """
                UPDATE consumables
                SET quantity = quantity - 1, updated_at = ?
                WHERE save_id = ? AND item_key = ?;
                """,
                (now_str, int(save_id), item_key)
            )
            cursor.execute(
                "UPDATE save_slots SET updated_at = ? WHERE id = ?;",
                (now_str, int(save_id))
            )
            conn.commit()
            return True
        except sqlite3.Error:
            if conn:
                conn.rollback()
            return False
        finally:
            if conn:
                conn.close()

    def get_consumable_quantity(self, save_id: int, item_key: str = EXTRA_LIFE_KEY) -> int:
        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute(
                "SELECT quantity FROM consumables WHERE save_id = ? AND item_key = ?;",
                (int(save_id), item_key)
            )
            row = cursor.fetchone()
            return int(row["quantity"]) if row else 0
        except sqlite3.Error:
            return 0
        finally:
            if conn:
                conn.close()

    def get_unlocked_upgrades(self, save_id: int) -> List[str]:
        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute(
                "SELECT upgrade_key FROM upgrades WHERE save_id = ? ORDER BY id ASC;",
                (int(save_id),)
            )
            return [row["upgrade_key"] for row in cursor.fetchall()]
        except sqlite3.Error:
            return []
        finally:
            if conn:
                conn.close()

    # =========================================================================
    # REGISTRO DE PARTIDAS E RANKING
    # =========================================================================

    def record_match_result(
        self,
        save_id: Optional[int],
        player_name: str,
        score: int,
        distance: float,
        asteroids_destroyed: int,
        coins_earned: int = 0,
        ufos_destroyed: int = 0,
        bosses_defeated: int = 0,
        run_id: Optional[str] = None,
        total_match_coins_recorded: Optional[int] = None
    ) -> bool:
        clean_name = (player_name or "").strip()[:20] or "Piloto"
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        pending_coins = max(0, int(coins_earned))
        historical_coins = (
            max(0, int(total_match_coins_recorded))
            if total_match_coins_recorded is not None
            else pending_coins
        )

        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute("BEGIN IMMEDIATE;")

            if save_id is not None:
                cursor.execute(
                    """
                    UPDATE save_slots
                    SET coins = coins + ?,
                        total_score = total_score + ?,
                        max_distance_reached = MAX(max_distance_reached, ?),
                        updated_at = ?
                    WHERE id = ?;
                    """,
                    (
                        pending_coins,
                        max(0, int(score)),
                        round(max(0.0, float(distance)), 2),
                        now_str,
                        int(save_id)
                    )
                )

            cursor.execute(
                """
                INSERT INTO scores (
                    run_id, save_id, player_name, score, distance,
                    asteroids_destroyed, ufos_destroyed, bosses_defeated,
                    coins_earned, played_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    run_id,
                    save_id,
                    clean_name,
                    int(score),
                    round(float(distance), 2),
                    int(asteroids_destroyed),
                    int(ufos_destroyed),
                    int(bosses_defeated),
                    historical_coins,
                    now_str
                )
            )
            conn.commit()
            return True
        except sqlite3.Error as err:
            if conn:
                conn.rollback()
            print(f"[ERRO SQLite] Falha ao registrar partida: {err}")
            return False
        finally:
            if conn:
                conn.close()

    def save_score(
        self,
        player_name: str,
        score: int,
        distance: float,
        asteroids_destroyed: int,
        save_id: Optional[int] = None
    ) -> bool:
        return self.record_match_result(
            save_id=save_id,
            player_name=player_name,
            score=score,
            distance=distance,
            asteroids_destroyed=asteroids_destroyed,
            coins_earned=0
        )

    def get_high_score(self, save_id: Optional[int] = None) -> int:
        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            if save_id is not None:
                cursor.execute(
                    "SELECT MAX(score) AS max_score FROM scores WHERE save_id = ?;",
                    (int(save_id),)
                )
            else:
                cursor.execute("SELECT MAX(score) AS max_score FROM scores;")
            row = cursor.fetchone()
            if row and row["max_score"] is not None:
                return int(row["max_score"])
            return 0
        except sqlite3.Error:
            return 0
        finally:
            if conn:
                conn.close()

    def get_top_scores(
        self, limit: int = 10, save_id: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            if save_id is not None:
                cursor.execute(
                    """
                    SELECT id, run_id, save_id, player_name, score, distance,
                           asteroids_destroyed, ufos_destroyed, bosses_defeated,
                           coins_earned, played_at
                    FROM scores
                    WHERE save_id = ?
                    ORDER BY score DESC, distance DESC, played_at ASC
                    LIMIT ?;
                    """,
                    (int(save_id), int(limit))
                )
            else:
                cursor.execute(
                    """
                    SELECT id, run_id, save_id, player_name, score, distance,
                           asteroids_destroyed, ufos_destroyed, bosses_defeated,
                           coins_earned, played_at
                    FROM scores
                    ORDER BY score DESC, distance DESC, played_at ASC
                    LIMIT ?;
                    """,
                    (int(limit),)
                )
            return [dict(row) for row in cursor.fetchall()]
        except sqlite3.Error:
            return []
        finally:
            if conn:
                conn.close()