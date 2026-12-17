"""
Módulo central de resolução de caminhos do projeto (paths.py).
Compatível com execução local (Python) e empacotamento PyInstaller (frozen).
"""

import sys
import shutil
from pathlib import Path

# Se estiver rodando como executável compilado pelo PyInstaller:
if getattr(sys, "frozen", False):
    # Pasta onde está o próprio .exe (para gravar data/ e config/)
    PROJECT_ROOT: Path = Path(sys.executable).resolve().parent
    # Pasta temporária interna onde o PyInstaller extrai os assets embutidos
    BUNDLE_DIR: Path = Path(getattr(sys, "_MEIPASS", PROJECT_ROOT))
else:
    # Execução normal via interpretador Python:
    # src/asteroids/core/paths.py -> parents[3] é a raiz do repositório
    PROJECT_ROOT = Path(__file__).resolve().parents[3]
    BUNDLE_DIR = PROJECT_ROOT

SRC_DIR: Path = PROJECT_ROOT / "src"

# Busca assets primeiro na pasta do executável; se não achar, busca no pacote embutido
ASSETS_DIR: Path = PROJECT_ROOT / "assets" if (PROJECT_ROOT / "assets").exists() else (BUNDLE_DIR / "assets")
SPRITES_DIR: Path = ASSETS_DIR / "sprites"
SPRITES_NAVES_DIR: Path = SPRITES_DIR / "naves"
SPRITES_ASTEROIDES_DIR: Path = SPRITES_DIR / "asteroides"
SPRITES_UFOS_DIR: Path = SPRITES_DIR / "ufos"
SPRITES_BOSS_DIR: Path = SPRITES_DIR / "boss"
SPRITES_ITENS_DIR: Path = SPRITES_DIR / "itens_e_fragmentos"
SPRITES_CENAS_DIR: Path = SPRITES_DIR / "cenas_historia"
FONTS_DIR: Path = ASSETS_DIR / "fonts"
AUDIO_DIR: Path = ASSETS_DIR / "audio"
SOUNDS_DIR: Path = ASSETS_DIR / "sounds"
MUSIC_DIR: Path = (
    AUDIO_DIR / "music"
    if (AUDIO_DIR / "music").exists()
    else (ASSETS_DIR / "music" if (ASSETS_DIR / "music").exists() else (SOUNDS_DIR / "music"))
)
SFX_DIR: Path = AUDIO_DIR / "sfx" if (AUDIO_DIR / "sfx").exists() else (SOUNDS_DIR / "sfx")

# data/ e config/ devem SEMPRE ficar gravados na pasta real do .exe
DATA_DIR: Path = PROJECT_ROOT / "data"
CONFIG_DIR: Path = PROJECT_ROOT / "config"
DOCS_DIR: Path = PROJECT_ROOT / "docs"

AUDIO_SETTINGS_PATH: Path = CONFIG_DIR / "audio_settings.json"


def resolve_and_migrate_database_path() -> str:
    """
    Garante a criação da pasta data/ junto ao executável e realiza a migração
    do banco asteroids.db caso ele ainda esteja na raiz.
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