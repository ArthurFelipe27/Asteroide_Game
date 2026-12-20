"""
Módulo de configurações globais e constantes do jogo Asteroids.
Centraliza parâmetros de tela, física, pontuação, escudo, superaquecimento,
power-ups, economia de moedas, slots de salvamento, loja, OVNIs e Asteroid Boss.
"""

from asteroids.core.paths import PROJECT_ROOT as BASE_DIR, DB_PATH

# Configurações de Tela, Arena de Combate e Footer Dedicado
SCREEN_WIDTH = 1000
PLAYFIELD_HEIGHT = 750
SCREEN_HEIGHT = PLAYFIELD_HEIGHT          # Altura lógica da área de combate (0..750)
HUD_FOOTER_HEIGHT = 100                   # Barra inferior exclusiva de status (750..850)
WINDOW_HEIGHT = PLAYFIELD_HEIGHT + HUD_FOOTER_HEIGHT  # Altura total da janela (850px)
FPS = 60
TITLE = "Asteroids 2D - Overheat, Boss 1500 HP & Retro Edition"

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
COLOR_CRIMSON = (220, 20, 60)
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

# Configurações dos Projéteis do Jogador
PROJECTILE_SPEED = 680.0
PROJECTILE_RADIUS = 3
PROJECTILE_LIFETIME = 1.35

# Configurações do Escudo Recarregável
SHIELD_BASE_COOLDOWN = 10.0
SHIELD_MIN_COOLDOWN = 4.0
SHIELD_COOLDOWN_REDUCTION = 2.0
SHIELD_BASE_MAX_CHARGES = 1

# Configurações de Armamento e Superaquecimento
WEAPON_DOUBLE_OFFSET = 10.0
WEAPON_TRIPLE_SPREAD_DEG = 15.0

WEAPON_HEAT_INITIAL = 0.0
WEAPON_HEAT_MAX = 100.0
WEAPON_HEAT_PER_SHOT = 8.0                 # +8% de calor por ação de disparo
WEAPON_COOLING_RATE = 25.0                 # -25% por segundo sem disparar
WEAPON_OVERHEAT_LOCKOUT_DURATION = 2.5     # 2,5 segundos bloqueado ao atingir 100%

COOLING_LVL1_KEY = "cooling_level_1"
COOLING_LVL2_KEY = "cooling_level_2"
COOLING_LVL1_MULTIPLIER = 0.75             # Reduz em 25% (8% -> 6% por tiro)
COOLING_LVL2_MULTIPLIER = 0.50             # Reduz em 50% (8% -> 4% por tiro)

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
        "points": 15,
        "coins": 8,
        "next_category": "medium",
        "split_count": 2,
        "color": (175, 180, 195),
        "vertices": 11
    },
    "medium": {
        "radius": 26,
        "min_speed": 110.0,
        "max_speed": 175.0,
        "points": 9,
        "coins": 5,
        "next_category": "small",
        "split_count": 2,
        "color": (210, 195, 165),
        "vertices": 9
    },
    "small": {
        "radius": 13,
        "min_speed": 180.0,
        "max_speed": 265.0,
        "points": 3,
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

# Sistema de Saves e Moedas
MAX_SAVE_SLOTS = 3
INITIAL_PROFILE_COINS = 0

COIN_MAP_VALUE = 50
COIN_DISTANCE_MILESTONE_STEP = 100
COIN_DISTANCE_REWARD = 2
COIN_MATCH_COMPLETION_BONUS = 0

COIN_ITEM_RADIUS = 12
COIN_ITEM_LIFETIME = 11.0
COIN_SPAWN_INTERVAL = 7.5
COIN_SPAWN_CHANCE = 0.80
MAX_ACTIVE_COINS = 4

# Preços Oficiais Unificados da Loja (Única Fonte de Verdade)
PRICE_EXTRA_SHIELD = 100
PRICE_STARTER_DOUBLE_SHOT = 430
PRICE_STARTER_TRIPLE_SHOT = 835
PRICE_EXTRA_LIFE = 600
PRICE_SONIC_POWER = 1000
PRICE_COOLING_LVL1 = 500
PRICE_COOLING_LVL2 = 1355
PRICE_SHIP_SKIN_USA = 10000
PRICE_SHIP_SKIN_CHINA = 10000

SHOP_HOLD_BUY_DURATION = 1.25  # Duração (segundos) para confirmar compra segurando

SHIP_SKIN_USA_SHOP_KEY = "ship_skin_usa"
SHIP_SKIN_CHINA_SHOP_KEY = "ship_skin_china"
SHIP_JAPAN_UNLOCK_SCORE = 5000
SHIP_RUSSIA_UNLOCK_DISTANCE = 1500.0
SHIP_EU_UNLOCK_FRAGMENTS = 5

# Configurações da Vida Extra
EXTRA_LIFE_KEY = "extra_life"
EXTRA_LIFE_PRICE = PRICE_EXTRA_LIFE
EXTRA_LIFE_MAX_UNITS = 1
EXTRA_LIFE_INVULNERABILITY_DURATION = 2.0

# Configurações do Poder Sônico
SONIC_POWER_KEY = "sonic_power"
SONIC_POWER_PRICE = PRICE_SONIC_POWER
SONIC_COOLDOWN = 60.0
SONIC_RADIUS = 300.0
SONIC_BOSS_DAMAGE = 100
SONIC_WAVE_DURATION = 0.65

# Catálogo Completo da Loja (7 Itens)
SHOP_CATALOG = {
    "extra_shield": {
        "key": "extra_shield",
        "type": "permanent",
        "requires": None,
        "name": "Escudo Extra",
        "description": "Inicia cada partida com +1 carga defensiva adicional.",
        "effect_text": "Capacidade inicial: 2 cargas de escudo",
        "price": PRICE_EXTRA_SHIELD
    },
    "starter_double_shot": {
        "key": "starter_double_shot",
        "type": "permanent",
        "requires": None,
        "name": "Disparo Duplo Inicial",
        "description": "Inicia todas as partidas com o canhão duplo equipado.",
        "effect_text": "Armamento inicial Nível 2 (2 projéteis paralelos)",
        "price": PRICE_STARTER_DOUBLE_SHOT
    },
    "starter_triple_shot": {
        "key": "starter_triple_shot",
        "type": "permanent",
        "requires": None,
        "name": "Disparo Triplo Inicial",
        "description": "Inicia todas as partidas com o canhão triplo em leque.",
        "effect_text": "Armamento inicial Nível 3 (3 projéteis em 15°)",
        "price": PRICE_STARTER_TRIPLE_SHOT
    },
    "extra_life": {
        "key": EXTRA_LIFE_KEY,
        "type": "consumable",
        "requires": None,
        "max_quantity": EXTRA_LIFE_MAX_UNITS,
        "name": "Vida Extra (Consumível)",
        "description": "Sobrevive automaticamente a um impacto fatal quando sem escudo.",
        "effect_text": "Uso único (Máx: 1 no inventário) + 2s invulnerável",
        "price": PRICE_EXTRA_LIFE
    },
    "sonic_power": {
        "key": SONIC_POWER_KEY,
        "type": "permanent",
        "requires": None,
        "name": "Poder Sônico [Tecla Q]",
        "description": "Libera onda circular que destrói asteroides e causa dano ao Boss.",
        "effect_text": f"Alcance: {int(SONIC_RADIUS)}px | Boss: -{SONIC_BOSS_DAMAGE} HP | Recarga: {int(SONIC_COOLDOWN)}s",
        "price": PRICE_SONIC_POWER
    },
    "cooling_level_1": {
        "key": COOLING_LVL1_KEY,
        "type": "permanent",
        "requires": None,
        "name": "Resfriamento Térmico — Nível 1",
        "description": "Reduz o aquecimento gerado por cada disparo em 25%.",
        "effect_text": "Aquecimento por disparo cai de 8% para 6%",
        "price": PRICE_COOLING_LVL1
    },
    "cooling_level_2": {
        "key": COOLING_LVL2_KEY,
        "type": "permanent",
        "requires": COOLING_LVL1_KEY,
        "name": "Resfriamento Térmico — Nível 2",
        "description": "Reduz o aquecimento gerado por cada disparo em 50% (Requer Nível 1).",
        "effect_text": "Aquecimento por disparo cai de 8% para 4%",
        "price": PRICE_COOLING_LVL2
    },
    SHIP_SKIN_USA_SHOP_KEY: {
        "key": SHIP_SKIN_USA_SHOP_KEY,
        "type": "cosmetic",
        "requires": None,
        "ship_color_key": "ship_vanguard_usa.png",
        "name": "Nave Especial — Estados Unidos",
        "description": "Desbloqueia a pintura especial dos Estados Unidos no Hangar.",
        "effect_text": "Skin exclusiva: Estados Unidos (Personalizar Nave)",
        "price": PRICE_SHIP_SKIN_USA
    },
    SHIP_SKIN_CHINA_SHOP_KEY: {
        "key": SHIP_SKIN_CHINA_SHOP_KEY,
        "type": "cosmetic",
        "requires": None,
        "ship_color_key": "ship_vanguard_china.png",
        "name": "Nave Especial — China",
        "description": "Desbloqueia a pintura especial da China no Hangar.",
        "effect_text": "Skin exclusiva: China (Personalizar Nave)",
        "price": PRICE_SHIP_SKIN_CHINA
    }
}

# OVNIs Inimigos e Batalha contra o Asteroid Boss
UFO_RADIUS = 20
UFO_SPEED = 135.0
UFO_MAX_LIFETIME = 24.0
UFO_SPAWN_MIN_INTERVAL = 7.0
UFO_SPAWN_MAX_INTERVAL = 14.0
MAX_ACTIVE_UFOS = 2
UFO_SHOOT_BASE_INTERVAL = 2.1
UFO_SHOOT_MIN_INTERVAL = 1.05
UFO_POINTS_REWARD = 50
UFO_COINS_REWARD = 20

ENEMY_PROJECTILE_SPEED = 330.0
ENEMY_PROJECTILE_RADIUS = 5
ENEMY_PROJECTILE_LIFETIME = 3.2
MAX_ENEMY_PROJECTILES = 16

# Asteroid Boss — Vida aumentada de 500 HP para 1500 HP (Fase 2 <= 750 HP)
BOSS_TRIGGER_DISTANCE = 500.0
BOSS_MAX_HEALTH = 1500
BOSS_PROJECTILE_DAMAGE = 10
BOSS_RADIUS = 88
BOSS_TARGET_Y = 165.0
BOSS_HORIZONTAL_SPEED = 85.0
BOSS_PHASE2_SPEED_MULT = 1.45

BOSS_INTRO_DURATION = 4.0
BOSS_VICTORY_DURATION = 4.0

BOSS_DEBRIS_RADIUS = 11
BOSS_DEBRIS_SPEED_MIN = 185.0
BOSS_DEBRIS_SPEED_MAX = 255.0
MAX_ACTIVE_BOSS_DEBRIS = 18

BOSS_PHASE1_ATTACK_INTERVAL = 2.1
BOSS_PHASE1_DEBRIS_COUNT = 2

BOSS_PHASE2_ATTACK_INTERVAL = 1.3
BOSS_PHASE2_DEBRIS_COUNT = 4

BOSS_REWARD_POINTS = 850
BOSS_REWARD_COINS = 500
BOSS_REWARD_EVENT_KEY = "boss_defeated"

# =====================================================================
# CONFIGURAÇÕES DE ÁUDIO E TRILHA SONORA
# =====================================================================

DEFAULT_MUSIC_VOLUME_LEVEL = 7      # 7/10 (0.7)
DEFAULT_SHOT_VOLUME_LEVEL = 8       # 8/10 (0.8)
DEFAULT_IMPACT_VOLUME_LEVEL = 8     # 8/10 (0.8)
MIN_VOLUME_LEVEL = 0
MAX_VOLUME_LEVEL = 10

LOBBY_MUSIC_FILENAME = "Waiting_for_the_Burn.mp3"
PROLOGUE_MUSIC_FILENAME = "Gravity_of_the_Titan.mp3"

LOBBY_MUSIC_TITLE = "WAITING FOR THE BURN"
LOBBY_MUSIC_AUTHOR = "Tutu"
MUSIC_NOTIFICATION_DURATION = 4.0   # Segundos de exibição do modal de créditos

# =====================================================================
# PARÂMETROS CENTRALIZADOS DE CONQUISTAS (DANÇA DOS ESCOMBROS E LIMITES)
# =====================================================================

DEBRIS_DANCE_TARGET_DODGES = 50
DEBRIS_DANCE_MIN_ASTEROID_SPEED = 110.0     # Ignora asteroides lentos (< 110 px/s)
DEBRIS_DANCE_PROXIMITY_MARGIN = 48.0        # Margem de quase-colisão além da soma dos raios (px)
DEBRIS_DANCE_EXIT_HYSTERESIS = 28.0         # Margem extra de afastamento para concluir a passagem

# =====================================================================
# PERSONALIZAÇÃO DE CORES E SKINS ESPECIAIS DA NAVE (12 OPÇÕES OFICIAIS)
# =====================================================================

DEFAULT_SHIP_COLOR_KEY = "Nave.png"

SHIP_COLOR_OPTIONS = [
    {
        "key": "Nave.png",
        "name": "Laranja Padrão",
        "filename": "ship_vanguard_orange.png",
        "preview_rgb": (255, 130, 30),
        "unlock_type": "free",
        "unlock_desc": "Disponível desde o início."
    },
    {
        "key": "Nave_Vermlho.png",
        "name": "Vermelho",
        "filename": "ship_vanguard_red.png",
        "preview_rgb": (255, 65, 65),
        "unlock_type": "free",
        "unlock_desc": "Disponível desde o início."
    },
    {
        "key": "Nave_Azul.png",
        "name": "Azul",
        "filename": "ship_vanguard_blue.png",
        "preview_rgb": (60, 150, 255),
        "unlock_type": "free",
        "unlock_desc": "Disponível desde o início."
    },
    {
        "key": "Nave_Verde.png",
        "name": "Verde",
        "filename": "ship_vanguard_green.png",
        "preview_rgb": (50, 225, 110),
        "unlock_type": "free",
        "unlock_desc": "Disponível desde o início."
    },
    {
        "key": "Nave_Roxo.png",
        "name": "Roxo",
        "filename": "ship_vanguard_purple.png",
        "preview_rgb": (185, 80, 255),
        "unlock_type": "free",
        "unlock_desc": "Disponível desde o início."
    },
    {
        "key": "Nave_Amarelo.png",
        "name": "Amarelo",
        "filename": "ship_vanguard_yellow.png",
        "preview_rgb": (255, 215, 0),
        "unlock_type": "free",
        "unlock_desc": "Disponível desde o início."
    },
    {
        "key": "ship_vanguard_japan.png",
        "name": "Japão",
        "filename": "ship_vanguard_japan.png",
        "preview_rgb": (235, 65, 85),
        "unlock_type": "total_score",
        "unlock_target": SHIP_JAPAN_UNLOCK_SCORE,
        "unlock_desc": "Desbloqueia ao somar 5.000 pontos acumulados."
    },
    {
        "key": "ship_vanguard_usa.png",
        "name": "Estados Unidos",
        "filename": "ship_vanguard_usa.png",
        "preview_rgb": (70, 130, 255),
        "unlock_type": "shop",
        "shop_key": SHIP_SKIN_USA_SHOP_KEY,
        "unlock_desc": "Compra na Loja por 10.000 moedas."
    },
    {
        "key": "ship_vanguard_china.png",
        "name": "China",
        "filename": "ship_vanguard_china.png",
        "preview_rgb": (255, 70, 50),
        "unlock_type": "shop",
        "shop_key": SHIP_SKIN_CHINA_SHOP_KEY,
        "unlock_desc": "Compra na Loja por 10.000 moedas."
    },
    {
        "key": "ship_vanguard_brazil.png",
        "name": "Brasil",
        "filename": "ship_vanguard_brazil.png",
        "preview_rgb": (45, 220, 105),
        "unlock_type": "boss_defeat",
        "unlock_target": 1,
        "unlock_desc": "Desbloqueia ao derrotar o Asteroid Boss."
    },
    {
        "key": "ship_vanguard_russia.png",
        "name": "Rússia",
        "filename": "ship_vanguard_russia.png",
        "preview_rgb": (110, 175, 255),
        "unlock_type": "distance",
        "unlock_target": SHIP_RUSSIA_UNLOCK_DISTANCE,
        "unlock_desc": "Desbloqueia ao atingir 1.500m de distância."
    },
    {
        "key": "ship_vanguard_eu.png",
        "name": "União Europeia",
        "filename": "ship_vanguard_eu.png",
        "preview_rgb": (255, 210, 55),
        "unlock_type": "all_fragments",
        "unlock_target": SHIP_EU_UNLOCK_FRAGMENTS,
        "unlock_desc": "Desbloqueia ao coletar todos os 5 fragmentos."
    }
]

SHIP_COLOR_BY_KEY = {opt["key"]: opt for opt in SHIP_COLOR_OPTIONS}
FREE_SHIP_COLOR_KEYS = {
    opt["key"] for opt in SHIP_COLOR_OPTIONS if opt.get("unlock_type") == "free"
}
VALID_SHIP_COLOR_KEYS = {opt["key"] for opt in SHIP_COLOR_OPTIONS}