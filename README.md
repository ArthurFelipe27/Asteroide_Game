# 🚀 Asteroids 2D — Retro Pixel Art, Boss Fight & Progression Edition

Mini-game espacial 2D inspirado no clássico *Asteroids*, desenvolvido em **Python 3** com **Pygame** e **SQLite**, organizado em arquitetura modular `src/asteroids/` com gráficos em **Pixel Art Retrô**, **Detecção Contínua de Colisão (CCD)**, **3 Slots de Save**, **Loja de Melhorias**, **Vida Extra**, **Poder Sônico [Q]**, **OVNIs** e batalha contra o **Asteroid Boss**.

---

## ✨ Funcionalidades Principais

- **Controle Híbrido (Teclado + Mouse):** Suporte completo ao mouse para guiar a nave suavemente e disparar (botão esquerdo) ou acionar o poder sônico (botão direito), além da jogabilidade clássica por teclado com navegação padronizada em grade 2D.
- **Footer Dedicado de Status:** Barra inferior separada da área de combate (1000x750), exibindo em tempo real o estado do Escudo, Armamento & Temperatura e Vida Extra / Poder Sônico.
- **Modal de Fim de Jogo Redesenhado:** Tela de derrota em estilo arcade retrô com relatório detalhado de combate e opções interativas de navegação.
- **Sistema de Salvamento (3 Slots):** Gerenciador de perfis independentes em banco de dados SQLite com migrações incrementais automáticas, além da personalização da cor da nave (5 opções de pinturas em pixel art) exclusiva por slot.
- **Progressão e Economia:** Loja de melhorias permanentes (Nv.2/Nv.3 de arma, resfriamento térmico e carga máxima de escudo) e consumíveis (Vida Extra).

---

## 📂 Estrutura de Diretórios

```
asteroids_game/
├── main.py                         # Ponto de entrada oficial do jogo
├── pyproject.toml                  # Configuração do pacote Python (src-layout)
├── requirements.txt                # Dependências externas (pygame>=2.5.0)
├── README.md                       # Documentação principal
├── .gitignore                      # Regras de exclusão do Git
├── src/
│   └── asteroids/
│       ├── __init__.py
│       ├── core/
│       │   ├── __init__.py
│       │   ├── paths.py            # Resolução centralizada de caminhos e migração segura do DB
│       │   ├── settings.py         # Constantes de física, economia, loja e combate
│       │   └── asset_manager.py    # Carregamento, Flood-Fill Alpha e cache de Pixel Art
│       ├── game/
│       │   ├── __init__.py
│       │   └── game.py             # Loop principal, máquina de estados, partículas e sons
│       ├── entities/
│       │   ├── __init__.py
│       │   ├── player.py           # Nave do jogador (customizável por cor)
│       │   ├── asteroid.py         # Asteroides Grande, Médio e Pequeno
│       │   ├── projectile.py       # Projéteis do jogador com rastreamento prev_pos
│       │   ├── ufo.py              # OVNIs hostis e UFOSpawner
│       │   ├── enemy_projectile.py # Projéteis plasmáticos hostis
│       │   ├── boss.py             # Asteroid Boss (500 HP, 2 fases)
│       │   ├── boss_debris.py      # Detritos vulcânicos do chefe
│       │   ├── powerup.py          # Power-ups coletáveis no mapa
│       │   ├── coin.py             # Moedas coletáveis e rastreador de sessão
│       │   ├── shield.py           # Escudo recarregável e cargas extras
│       │   ├── weapon.py           # Armamentos Nível 1, 2 e 3 com superaquecimento
│       │   ├── extra_life.py       # Consumível Vida Extra (+2s invulnerabilidade)
│       │   └── sonic_power.py      # Poder Sônico [Tecla Q]
│       ├── systems/
│       │   ├── __init__.py
│       │   ├── collision_system.py # Colisão contínua Segment-to-Circle (CCD) e toroidal
│       │   ├── scoring.py          # Cálculo de pontuação, distância e marcos
│       │   ├── save_manager.py     # Gerenciamento dos 3 slots de salvamento
│       │   ├── campaign_manager.py # Gerenciamento de missões e fases da campanha
│       │   └── achievement_manager.py # Conquistas e fragmentos narrativos
│       ├── ui/
│       │   ├── __init__.py
│       │   ├── hud.py              # Menus, HUD, footer de status, loja e ranking
│       │   ├── shop.py             # Catálogo e validação de compras da loja
│       │   ├── boss_intro.py       # Cinemática de chegada do Boss
│       │   ├── victory.py          # Sequência de vitória e recompensas
│       │   └── story_intro.py      # Introdução narrativa em slides
│       └── database/
│           ├── __init__.py
│           └── repository.py       # Persistência SQLite atômica e migrações de schema
├── assets/
│   ├── sprites/                    # Sprites em pixel art (player, asteroids, enemies, boss)
│   ├── fonts/
│   └── sounds/                     # Trilhas sonoras e efeitos sonoros
├── data/
│   └── asteroids.db                # Banco SQLite persistente (migrado automaticamente)
├── tests/
│   ├── __init__.py
│   ├── test_audio.py
│   ├── test_campaign.py
│   ├── test_collisions.py
│   ├── test_expansion.py
│   ├── test_powerups.py
│   ├── test_saves.py
│   ├── test_scoring.py
│   └── test_shop.py
└── docs/
    └── architecture.md             # Documentação arquitetural detalhada
````


## ⚙️ Instalação e Execução

### 1. Criar e ativar o ambiente virtual (`venv`)

**Windows (PowerShell):**

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1

```

**Linux / macOS:**

```
python3 -m venv venv
source venv/bin/activate

```

### 2. Instalar dependências e pacote em modo editável

```
pip install -r requirements.txt
pip install -e .

```

### 3. Comando Oficial para Executar o Jogo

A partir da raiz do projeto:

```
python main.py

```

### 4. Comando Oficial para Executar os Testes Automatizados

```
python -m unittest discover -s tests -v

```

---

## 🖼️ Localização dos Sprites e Banco de Dados

* **Sprites em Pixel Art:** Localizados em `assets/sprites/{player,asteroids,enemies,boss}/`. O `AssetManager` resolve os caminhos via `pathlib.Path` ancorados na raiz do projeto, funcionando independentemente do diretório atual do terminal.
* **Banco de Dados SQLite:** Armazenado em `data/asteroids.db`. Caso exista um `asteroids.db` legado na raiz do projeto, o módulo `core/paths.py` cria automaticamente um backup (`data/asteroids_backup_pre_refactor.db`) e move o banco original para `data/asteroids.db` na primeira execução, preservando todos os perfis, moedas, melhorias e recordes.
* **Backup Manual Recomendado:** Para fazer backup manual do seu progresso, copie o arquivo `data/asteroids.db` com o jogo fechado.

---

## 👤 Autor e Licença

Desenvolvido por **Arthur Felipe da Silva Matos**.

Distribuído sob a licença **MIT**.

---

> *"A arquitetura de um sistema é a forma como seus componentes conversam com a simplicidade."* — **Edsger W. Dijkstra**