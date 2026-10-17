"""
Módulo central de resolução de caminhos do projeto (paths.py).
Ancora diretórios via pathlib.Path independentemente do diretório de execução (CWD)
e protege o banco SQLite existente e o diretório de configurações.
"""

import shutil
from pathlib import Path

# src/asteroids/core/paths.py -> parents[3] é a raiz do repositório (asteroids_game/)
PROJECT_ROOT: Path = Path(__file__).resolve().parents[3]
SRC_DIR: Path = PROJECT_ROOT / "src"
ASSETS_DIR: Path = PROJECT_ROOT / "assets"
SPRITES_DIR: Path = ASSETS_DIR / "sprites"
FONTS_DIR: Path = ASSETS_DIR / "fonts"
SOUNDS_DIR: Path = ASSETS_DIR / "sounds"
MUSIC_DIR: Path = SOUNDS_DIR / "music"
SFX_DIR: Path = SOUNDS_DIR / "sfx"
DATA_DIR: Path = PROJECT_ROOT / "data"
CONFIG_DIR: Path = PROJECT_ROOT / "config"
DOCS_DIR: Path = PROJECT_ROOT / "docs"

AUDIO_SETTINGS_PATH: Path = CONFIG_DIR / "audio_settings.json"


def resolve_and_migrate_database_path() -> str:
    """
    Garante que o diretório 'data/' exista e preserva o banco 'asteroids.db'
    caso ele ainda esteja na raiz do projeto.
    """
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    target_db = DATA_DIR / "asteroids.db"
    legacy_root_db = PROJECT_ROOT / "asteroids.db"

    if legacy_root_db.exists() and not target_db.exists():
        backup_db = DATA_DIR / "asteroids_backup_pre_refactor.db"
        try:
            shutil.copy2(legacy_root_db, backup_db)
            shutil.move(str(legacy_root_db), str(target_db))
        except OSError:
            return str(legacy_root_db)

    return str(target_db)


DB_PATH: str = resolve_and_migrate_database_path()