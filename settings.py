"""
Módulo de configurações globais e constantes do jogo Asteroids.
Centraliza parâmetros de tela, física, pontuação, escudo, power-ups,
economia de moedas, slots de salvamento e catálogo da loja.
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
TITLE = "Asteroids 2D - Survival, Upgrades & Highscores"

# Paleta de Cores (R, G, B)
COLOR_BG = (10, 12, 22)
COLOR_WHITE = (240, 240, 245)
COLOR_GRAY = (140, 145, 160)
COLOR_DARK_GRAY = (50, 55, 70)
COLOR_CYAN = (0, 220, 255)
COLOR_YELLOW = (255, 215, 0)
COLOR_GOLD = (255, 195, 15)
COLOR_ORANGE = (255, 130, 30)
COLOR_RED = (255, 65, 65)
COLOR_GREEN = (50, 225, 110)
COLOR_PURPLE = (180, 70, 255)
COLOR_BLUE = (60, 130, 255)

# Configurações da Nave (Player)
PLAYER_RADIUS = 16
PLAYER_ROTATION_SPEED = 240.0
PLAYER_ACCELERATION = 340.0
PLAYER_FRICTION = 0.985
PLAYER_MAX_SPEED = 420.0
PLAYER_SHOOT_COOLDOWN = 0.20

# Configurações dos Projéteis
PROJECTILE_SPEED = 680.0
PROJECTILE_RADIUS = 3
PROJECTILE_LIFETIME = 1.35

# Configurações do Escudo Recarregável
SHIELD_BASE_COOLDOWN = 10.0
SHIELD_MIN_COOLDOWN = 4.0
SHIELD_COOLDOWN_REDUCTION = 2.0
SHIELD_BASE_MAX_CHARGES = 1

# Configurações de Armamento
WEAPON_DOUBLE_OFFSET = 10.0
WEAPON_TRIPLE_SPREAD_DEG = 15.0

# Configurações dos Power-ups Coletáveis
POWERUP_RADIUS = 15
POWERUP_LIFETIME = 12.0
POWERUP_SPAWN_INTERVAL = 14.0
POWERUP_SPAWN_CHANCE = 0.85
POWERUP_TYPES = ["shield_upgrade", "double_shot", "triple_shot"]
POWERUP_WEIGHTS = [0.35, 0.45, 0.20]

# Escala de Distância e Recompensas de Marcos de Pontuação
PIXELS_PER_METER = 50.0
BASE_CRUISE_SPEED_METERS = 2.5
DISTANCE_MILESTONE_STEP = 50
DISTANCE_MILESTONE_POINTS = 3

# Configuração das Categorias de Asteroides (Pontuação e Moedas)
ASTEROID_CATEGORIES = {
    "large": {
        "radius": 46,
        "min_speed": 55.0,
        "max_speed": 105.0,
        "points": 8,
        "coins": 4,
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
        "coins": 2,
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
        "coins": 1,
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

# =====================================================================
# SEÇÃO 12: SISTEMA DE SAVES, MOEDAS E LOJA DE MELHORIAS PERMANENTES
# =====================================================================

MAX_SAVE_SLOTS = 3
INITIAL_PROFILE_COINS = 0

# Recompensas de Moedas
COIN_MAP_VALUE = 1                  # Moeda comum coletada no mapa: +1 moeda
COIN_DISTANCE_MILESTONE_STEP = 100  # A cada 100 metros percorridos
COIN_DISTANCE_REWARD = 2            # +2 moedas por marco de 100m
COIN_MATCH_COMPLETION_BONUS = 0     # Bônus opcional de fim de partida (configurável)

# Configurações das Moedas Físicas no Mapa
COIN_ITEM_RADIUS = 12
COIN_ITEM_LIFETIME = 11.0
COIN_SPAWN_INTERVAL = 7.5
COIN_SPAWN_CHANCE = 0.80
MAX_ACTIVE_COINS = 4

# Catálogo de Melhorias Permanentes da Loja
SHOP_CATALOG = {
    "extra_shield": {
        "key": "extra_shield",
        "name": "Escudo Extra",
        "description": "Inicia cada partida com +1 carga defensiva adicional.",
        "effect_text": "Capacidade inicial: 2 cargas de escudo",
        "price": 50
    },
    "starter_double_shot": {
        "key": "starter_double_shot",
        "name": "Disparo Duplo Inicial",
        "description": "Inicia todas as partidas com o canhão duplo equipado.",
        "effect_text": "Armamento inicial Nível 2 (2 projéteis paralelos)",
        "price": 75
    },
    "starter_triple_shot": {
        "key": "starter_triple_shot",
        "name": "Disparo Triplo Inicial",
        "description": "Inicia todas as partidas com o canhão triplo em leque.",
        "effect_text": "Armamento inicial Nível 3 (3 projéteis em 15°)",
        "price": 150
    }
}