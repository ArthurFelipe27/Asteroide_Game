"""
Módulo responsável pela persistência de dados em SQLite.
Gerencia criação automática da tabela, inserção de partidas e leitura de recordes.
"""

import sqlite3
from datetime import datetime
from typing import List, Dict, Any
from settings import DB_PATH


class DatabaseManager:
    """Gerencia a conexão e as operações SQL do banco de dados local."""

    def __init__(self, db_path: str = DB_PATH) -> None:
        self.db_path = db_path
        self.initialize_database()

    def _get_connection(self) -> sqlite3.Connection:
        """Cria e retorna uma conexão configurada com row_factory."""
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        conn.row_factory = sqlite3.Row
        return conn

    def initialize_database(self) -> bool:
        """
        Cria o arquivo do banco e a tabela 'scores' caso ainda não existam.
        Cria também um índice composto para otimizar a consulta do ranking.
        """
        create_table_sql = """
        CREATE TABLE IF NOT EXISTS scores (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            player_name TEXT NOT NULL DEFAULT 'Piloto',
            score INTEGER NOT NULL DEFAULT 0,
            distance REAL NOT NULL DEFAULT 0.0,
            asteroids_destroyed INTEGER NOT NULL DEFAULT 0,
            played_at TEXT NOT NULL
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
            cursor.execute(create_table_sql)
            cursor.execute(create_index_sql)
            conn.commit()
            return True
        except sqlite3.Error as err:
            print(f"[ERRO SQLite] Falha ao inicializar banco de dados: {err}")
            return False
        finally:
            if conn:
                conn.close()

    def save_score(
        self,
        player_name: str,
        score: int,
        distance: float,
        asteroids_destroyed: int
    ) -> bool:
        """
        Registra o resultado de uma partida finalizada utilizando query parametrizada.
        """
        clean_name = (player_name or "").strip()[:20]
        if not clean_name:
            clean_name = "Piloto"

        played_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        insert_sql = """
        INSERT INTO scores (player_name, score, distance, asteroids_destroyed, played_at)
        VALUES (?, ?, ?, ?, ?);
        """
        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute(
                insert_sql,
                (
                    clean_name,
                    int(score),
                    round(float(distance), 2),
                    int(asteroids_destroyed),
                    played_at
                )
            )
            conn.commit()
            return True
        except sqlite3.Error as err:
            print(f"[ERRO SQLite] Falha ao salvar pontuação: {err}")
            return False
        finally:
            if conn:
                conn.close()

    def get_high_score(self) -> int:
        """Retorna a maior pontuação já registrada no banco de dados."""
        query_sql = "SELECT MAX(score) AS max_score FROM scores;"
        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute(query_sql)
            row = cursor.fetchone()
            if row and row["max_score"] is not None:
                return int(row["max_score"])
            return 0
        except sqlite3.Error as err:
            print(f"[ERRO SQLite] Falha ao recuperar recorde: {err}")
            return 0
        finally:
            if conn:
                conn.close()

    def get_top_scores(self, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Retorna as melhores partidas ordenadas por:
        1. Maior pontuação (DESC)
        2. Maior distância percorrida (DESC)
        3. Data da partida (ASC)
        """
        query_sql = """
        SELECT id, player_name, score, distance, asteroids_destroyed, played_at
        FROM scores
        ORDER BY score DESC, distance DESC, played_at ASC
        LIMIT ?;
        """
        conn = None
        try:
            conn = self._get_connection()
            cursor = conn.cursor()
            cursor.execute(query_sql, (int(limit),))
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
        except sqlite3.Error as err:
            print(f"[ERRO SQLite] Falha ao carregar ranking: {err}")
            return []
        finally:
            if conn:
                conn.close()