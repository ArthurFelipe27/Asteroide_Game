"""Testes dos 3 Slots de Salvamento, Isolamento de Perfis e Migração Não-Destrutiva."""

import os
import sqlite3
import tempfile
import unittest

from asteroids.database.repository import DatabaseManager
from asteroids.systems.save_manager import SaveManager


class TestSaveSlotsAndMigration(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "test_saves.db")
        self.db = DatabaseManager(self.db_path)
        self.saves = SaveManager(self.db)

    def tearDown(self) -> None:
        try:
            self.temp_dir.cleanup()
        except PermissionError:
            pass

    def test_three_slots_limit_and_explicit_delete_confirmation(self) -> None:
        self.assertTrue(self.saves.create_save(1, "Alfa")[0])
        self.assertTrue(self.saves.create_save(2, "Beta")[0])
        self.assertTrue(self.saves.create_save(3, "Gama")[0])
        self.assertFalse(self.saves.create_save(4, "Delta")[0])

        self.assertFalse(self.saves.delete_slot(1, confirmed=False)[0])
        self.assertTrue(self.saves.delete_slot(1, confirmed=True)[0])
        self.assertIsNone(self.db.get_save_by_slot(1))
        self.assertIsNotNone(self.db.get_save_by_slot(2))

    def test_legacy_database_migration_preserves_records(self) -> None:
        legacy_path = os.path.join(self.temp_dir.name, "legacy.db")
        conn = sqlite3.connect(legacy_path)
        conn.execute(
            "CREATE TABLE scores (id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "player_name TEXT NOT NULL, score INTEGER NOT NULL, distance REAL NOT NULL, "
            "asteroids_destroyed INTEGER NOT NULL, played_at TEXT NOT NULL);"
        )
        conn.execute(
            "INSERT INTO scores (player_name, score, distance, asteroids_destroyed, played_at) "
            "VALUES ('Veterano', 420, 850.0, 45, '2026-10-01 12:00:00');"
        )
        conn.commit()
        conn.close()

        migrated = DatabaseManager(legacy_path)
        self.assertEqual(migrated.get_high_score(), 420)