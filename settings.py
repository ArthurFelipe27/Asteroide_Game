"""
Módulo de configurações globais e constantes do jogo Asteroids.
Centraliza parâmetros de tela, física, pontuação, escudo e power-ups.
"""

import os
from pathlib import Path

# Diretório base e caminho do Banco de Dados
BASE_DIR = Path(__file__).resolve().parent
DB_PATH = os.path.join(BASE_DIR, "asteroids.db")

# Configurações de Tela e Performance
SCREEN_WIDTH = 1000
SCREEN_HEIGHT = 750
FPS = 60
TITLE = "Asteroids 2D - Survival & Highscores"

# Paleta de Cores (R, G, B)
COLOR_BG = (10, 12, 22)
COLOR_WHITE = (240, 240, 245)
COLOR_GRAY = (140, 145, 160)
COLOR_DARK_GRAY = (50, 55, 70)
COLOR_CYAN = (0, 220, 255)
COLOR_YELLOW = (255, 215, 0)
COLOR_ORANGE = (255, 130, 30)
COLOR_RED = (255, 65, 65)
COLOR_GREEN = (50, 225, 110)
COLOR_PURPLE = (180, 70, 255)
COLOR_BLUE = (60, 130, 255)

# Configurações da Nave (Player)
PLAYER_RADIUS = 16
PLAYER_ROTATION_SPEED = 240.0   # Graus por segundo
PLAYER_ACCELERATION = 340.0     # Pixels por segundo ao quadrado
PLAYER_FRICTION = 0.985         # Fator de amortecimento inercial
PLAYER_MAX_SPEED = 420.0        # Velocidade máxima em pixels/segundo
PLAYER_SHOOT_COOLDOWN = 0.20    # Intervalo mínimo entre rajadas (segundos)

# Configurações dos Projéteis
PROJECTILE_SPEED = 680.0        # Pixels por segundo
PROJECTILE_RADIUS = 3
PROJECTILE_LIFETIME = 1.35      # Segundos

# Configurações do Escudo Recarregável
SHIELD_BASE_COOLDOWN = 10.0     # Tempo inicial de recarga em segundos
SHIELD_MIN_COOLDOWN = 4.0       # Teto mínimo inquebrável de recarga
SHIELD_COOLDOWN_REDUCTION = 2.0 # Redução por power-up coletado

# Configurações de Armamento
WEAPON_DOUBLE_OFFSET = 10.0     # Afastamento lateral dos canos no disparo duplo (px)
WEAPON_TRIPLE_SPREAD_DEG = 15.0 # Abertura angular do leque no disparo triplo (graus)

# Configurações dos Power-ups Coletáveis
POWERUP_RADIUS = 15
POWERUP_LIFETIME = 12.0         # Tempo máximo no cenário antes de sumir (segundos)
POWERUP_SPAWN_INTERVAL = 14.0   # Intervalo médio entre tentativas de spawn
POWERUP_SPAWN_CHANCE = 0.85     # Chance de gerar ao concluir o timer
POWERUP_TYPES = ["shield_upgrade", "double_shot", "triple_shot"]
POWERUP_WEIGHTS = [0.35, 0.45, 0.20]  # Duplo mais comum, escudo intermediário, triplo raro

# Escala de Distância e Recompensas de Marcos
PIXELS_PER_METER = 50.0
BASE_CRUISE_SPEED_METERS = 2.5
DISTANCE_MILESTONE_STEP = 50
DISTANCE_MILESTONE_POINTS = 3

# Configuração das Categorias de Asteroides
ASTEROID_CATEGORIES = {
    "large": {
        "radius": 46,
        "min_speed": 55.0,
        "max_speed": 105.0,
        "points": 8,
        "next_category": "medium",
        "split_count": 2,
        "color": (175, 180, 195),
        "vertices": 11
    },
    "medium": {
        "radius": 26,
        "min_speed": 110.0,
        "max_speed": 175.0,
        "points": 4,
        "next_category": "small",
        "split_count": 2,
        "color": (210, 195, 165),
        "vertices": 9
    },
    "small": {
        "radius": 13,
        "min_speed": 180.0,
        "max_speed": 265.0,
        "points": 2,
        "next_category": None,
        "split_count": 0,
        "color": (245, 165, 135),
        "vertices": 7
    }
}

# Geração de Asteroides
INITIAL_SPAWN_INTERVAL = 2.2
MIN_SPAWN_INTERVAL = 0.55
MAX_ACTIVE_ASTEROIDS = 28
SAFE_SPAWN_RADIUS = 180.0