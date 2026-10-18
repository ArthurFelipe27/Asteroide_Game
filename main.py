"""
Ponto de entrada oficial do jogo Asteroids 2D.
Inicializa e executa a aplicação a partir do pacote modular em src/asteroids.
"""

import sys
import sqlite3
from pathlib import Path
import pygame  

SRC_DIR = Path(__file__).resolve().parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from asteroids.game.game import run_game


if __name__ == "__main__":
    run_game()