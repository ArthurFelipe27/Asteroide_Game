"""
Módulo responsável pela persistência de dados em SQLite.
Gerencia perfis (save_slots), melhorias permanentes (upgrades),
histórico de partidas (scores), migrações não-destrutivas e transações atômicas.
"""

import sqlite3
from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple
from settings import DB_PATH, MAX_SAVE_SLOTS, INITIAL_PROFILE_COINS


class DatabaseManager:
    """Gerencia conexões, migrações e transações SQLite com segurança."""

    def __init__(self, db_path: str = DB_PATH) -> None:
        self.db_path = db_path
        self.initialize_database()

    def _get_connection(self) -> sqlite3.Connection:
        """Cria conexão com suporte a Row e ativa chaves estrangeiras."""
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def initialize_database(self) -> bool:
        """
        Cria as tabelas necessárias e executa migração não-destrutiva
        em bancos de versões anteriores.
        """
        create_saves_sql = """
        CREATE TABLE IF NOT EXISTS save_slots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            slot_number INTEGER NOT NULL UNIQUE CHECK (slot_number BETWEEN 1 AND 3),
            player_name TEXT NOT NULL,
            coins INTEGER NOT NULL DEFAULT 0 CHECK (coins >= 0),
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

        create_scores_sql = """
        CREATE TABLE IF NOT EXISTS scores (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            save_id INTEGER DEFAULT NULL,
            player_name TEXT NOT NULL DEFAULT 'Piloto',
            score INTEGER NOT NULL DEFAULT 0,
            distance REAL NOT NULL DEFAULT 0.0,
            asteroids_destroyed INTEGER NOT NULL DEFAULT 0,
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
            cursor.execute(create_scores_sql)

            # Migração não-destrutiva: verifica se a tabela 'scores' antiga já tem 'save_id'
            cursor.execute("PRAGMA table_info(scores);")
            columns = [row["name"] for row in cursor.fetchall()]
            if "save_id" not in columns:
                cursor.execute(
                    "ALTER TABLE scores ADD COLUMN save_id INTEGER DEFAULT NULL "
                    "REFERENCES save_slots(id) ON DELETE CASCADE;"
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
        """
        Cria um novo perfil em um slot vazio (1 a 3).
        Retorna o ID do save criado ou None se o slot for inválido/ocupado.
        """
        if not (1 <= slot_number <= MAX_SAVE_SLOTS):
            return None

        clean_name = (player_name or "").strip()[:18]
        if not clean_name:
            clean_name = f"Piloto {slot_number}"

        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        insert_sql = """
        INSERT INTO save_slots (slot_number, player_name, coins, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?);
        """
        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute(
                insert_sql,
                (slot_number, clean_name, INITIAL_PROFILE_COINS, now_str, now_str)
            )
            conn.commit()
            return cursor.lastrowid
        except sqlite3.Error:
            return None
        finally:
            if conn:
                conn.close()

    def get_save_by_slot(self, slot_number: int) -> Optional[Dict[str, Any]]:
        """Recupera os dados completos e estatísticas agregadas de um slot (1 a 3)."""
        query_sql = """
        SELECT
            s.id,
            s.slot_number,
            s.player_name,
            s.coins,
            s.created_at,
            s.updated_at,
            COALESCE((SELECT MAX(sc.score) FROM scores sc WHERE sc.save_id = s.id), 0) AS high_score,
            COALESCE((SELECT MAX(sc.distance) FROM scores sc WHERE sc.save_id = s.id), 0.0) AS max_distance,
            COALESCE((SELECT COUNT(sc.id) FROM scores sc WHERE sc.save_id = s.id), 0) AS total_matches,
            COALESCE((SELECT SUM(sc.asteroids_destroyed) FROM scores sc WHERE sc.save_id = s.id), 0) AS total_asteroids,
            COALESCE((SELECT COUNT(u.id) FROM upgrades u WHERE u.save_id = s.id), 0) AS upgrades_count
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
            cursor.execute(
                "SELECT upgrade_key FROM upgrades WHERE save_id = ?;",
                (profile["id"],)
            )
            profile["upgrades"] = [r["upgrade_key"] for r in cursor.fetchall()]
            return profile
        except sqlite3.Error as err:
            print(f"[ERRO SQLite] Falha ao buscar slot {slot_number}: {err}")
            return None
        finally:
            if conn:
                conn.close()

    def get_save_by_id(self, save_id: int) -> Optional[Dict[str, Any]]:
        """Recupera os dados do perfil pelo ID primário."""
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
        """Retorna uma lista de 3 posições representando os Slots 1, 2 e 3."""
        return [self.get_save_by_slot(slot) for slot in range(1, MAX_SAVE_SLOTS + 1)]

    def delete_save_slot(self, slot_number: int) -> bool:
        """
        Exclui permanentemente o perfil do slot informado e todo seu histórico
        de melhorias e partidas (via ON DELETE CASCADE + limpeza explícita).
        """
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
    # OPERAÇÕES DE MOEDAS E LOJA (TRANSAÇÕES ATÔMICAS)
    # =========================================================================

    def add_coins(self, save_id: int, amount: int) -> bool:
        """Adiciona moedas ao saldo persistente de um perfil de forma atômica."""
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
        except sqlite3.Error as err:
            if conn:
                conn.rollback()
            print(f"[ERRO SQLite] Falha ao creditar moedas: {err}")
            return False
        finally:
            if conn:
                conn.close()

    def purchase_upgrade(self, save_id: int, upgrade_key: str, price: int) -> Tuple[bool, str]:
        """
        Realiza a compra atômica de uma melhoria na loja:
        - Verifica existência do save
        - Impede compra duplicada
        - Verifica saldo suficiente (nunca permite saldo negativo)
        - Desconta o valor e grava em 'upgrades' na mesma transação
        """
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
            return True, "Melhoria adquirida com sucesso!"
        except sqlite3.Error as err:
            if conn:
                conn.rollback()
            return False, f"Erro de banco de dados na transação: {err}"
        finally:
            if conn:
                conn.close()

    def get_unlocked_upgrades(self, save_id: int) -> List[str]:
        """Retorna a lista de chaves de melhorias desbloqueadas pelo perfil."""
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
        coins_earned: int = 0
    ) -> bool:
        """
        Registra o resultado da partida e credita as moedas ganhas na sessão
        dentro de uma única transação atômica.
        """
        clean_name = (player_name or "").strip()[:20] or "Piloto"
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        safe_coins = max(0, int(coins_earned))

        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute("BEGIN IMMEDIATE;")

            if save_id is not None:
                cursor.execute(
                    "UPDATE save_slots SET coins = coins + ?, updated_at = ? WHERE id = ?;",
                    (safe_coins, now_str, int(save_id))
                )

            cursor.execute(
                """
                INSERT INTO scores (save_id, player_name, score, distance, asteroids_destroyed, played_at)
                VALUES (?, ?, ?, ?, ?, ?);
                """,
                (
                    save_id,
                    clean_name,
                    int(score),
                    round(float(distance), 2),
                    int(asteroids_destroyed),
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
        """Mantém compatibilidade retroativa direta com chamadas legadas."""
        return self.record_match_result(
            save_id=save_id,
            player_name=player_name,
            score=score,
            distance=distance,
            asteroids_destroyed=asteroids_destroyed,
            coins_earned=0
        )

    def get_high_score(self, save_id: Optional[int] = None) -> int:
        """Retorna a maior pontuação geral ou específica de um perfil."""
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
        """Retorna o Top 10 global ou filtrado por perfil."""
        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            if save_id is not None:
                cursor.execute(
                    """
                    SELECT id, save_id, player_name, score, distance, asteroids_destroyed, played_at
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
                    SELECT id, save_id, player_name, score, distance, asteroids_destroyed, played_at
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