# Documentação Técnica e Arquitetural — Asteroids 2D

## 1. Visão Geral
O projeto **Asteroids 2D** adota o padrão **src-layout** (`src/asteroids/`), separando rigorosamente infraestrutura (`core`), ciclo de vida (`game`), objetos do mundo (`entities`), regras transversais (`systems`), apresentação (`ui`) e camada de dados (`database`).

## 2. Tecnologias
- **Linguagem:** Python 3.10+
- **Motor Gráfico e Áudio:** Pygame (`>= 2.5.0`)
- **Persistência:** SQLite3 nativo com `PRAGMA foreign_keys = ON` e transações `BEGIN IMMEDIATE`
- **Testes:** `unittest` nativo dividido em 5 suites temáticas em `tests/`

## 3. Arquitetura e Responsabilidades dos Subpacotes

- **`asteroids.core`**:
  - `paths.py`: Ancora todos os diretórios via `pathlib.Path` a partir de `PROJECT_ROOT` e realiza a migração física segura do banco `asteroids.db` para `data/asteroids.db`.
  - `settings.py`: Constantes globais de física, preços da loja, categorias de asteroides e balanceamento.
  - `asset_manager.py`: Singleton que carrega os sprites em Pixel Art (`assets/sprites/...`), aplica Flood-Fill nas bordas para transparência sem afetar contornos internos e mantém cache em memória.
- **`asteroids.database`**:
  - `repository.py`: Gerencia as tabelas `save_slots`, `upgrades`, `consumables`, `reward_events` e `scores`, garantindo migrações não-destrutivas (`ALTER TABLE` condicional) e fechamento explícito de conexões (`try...finally`).
- **`asteroids.entities`**:
  - Entidades independentes baseadas em `pygame.sprite.Sprite` e subsistemas acoplados à nave (`Player`, `Asteroid`, `Projectile`, `UFO`, `EnemyProjectile`, `AsteroidBoss`, `BossDebris`, `PowerUp`, `Coin`, `ShieldSystem`, `WeaponSystem`, `ExtraLifeSystem`, `SonicPowerSystem`).
- **`asteroids.systems`**:
  - `collision_system.py`: Geometria contínua *Segment-to-Circle* (CCD) e cálculo de distância toroidal.
  - `scoring.py`: Contabilização de pontos, conversão métrica ($50\text{ px} = 1\text{ m}$), marcos de distância e recompensas idempotentes.
  - `save_manager.py`: Controle dos 3 slots independentes de salvamento.
- **`asteroids.ui`**:
  - `hud.py`, `shop.py`, `boss_intro.py` e `victory.py`: Renderização de menus, loja, barra de vida do Boss, cinemáticas e HUD.
- **`asteroids.game`**:
  - `game.py`: Máquina de estados (`MENU`, `SAVE_SLOTS`, `CREATE_SAVE`, `SHOP`, `PLAYING`, `BOSS_INTRO`, `BOSS_FIGHT`, `BOSS_DEFEATED`, `VICTORY`, `PAUSED`, `GAME_OVER`, `HIGH_SCORES`), partículas e síntese sonora.

## 4. Fluxo de Dependências (Sem Imports Circulares)
`core` $\leftarrow$ `database` $\leftarrow$ `entities` / `systems` $\leftarrow$ `ui` $\leftarrow$ `game` $\leftarrow$ `main.py`

## 5. Segurança e Integridade de Dados
- Todas as queries SQL utilizam parâmetros vinculados (`?`).
- Restrições de integridade no schema: `CHECK (slot_number BETWEEN 1 AND 3)`, `CHECK (coins >= 0)`, `CHECK (quantity >= 0 AND quantity <= 1)` e `UNIQUE(run_id, event_key)` em `reward_events`.