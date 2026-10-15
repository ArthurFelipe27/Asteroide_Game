# 🚀 Asteroids 2D — Survival & Highscores

Mini-game espacial 2D inspirado no clássico *Asteroids* (Atari, 1979), desenvolvido em **Python 3** com **Pygame** para renderização vetorial e física inercial, integrado ao **SQLite** para armazenamento persistente de pontuações e ranking local.

---

## ✨ Funcionalidades

- **Física Inercial e Propulsão:** Movimentação fluida baseada em *Delta Time* (`dt`), com aceleração, atrito espacial, rotação em 360° e *screen-wrapping* nas bordas do cenário.
- **Geração Procedural de Asteroides:** Três categorias (*Pequeno*, *Médio* e *Grande*) desenhadas via polígonos irregulares gerados em tempo real, com fragmentação progressiva ao serem atingidos.
- **Pontuação Híbrida (Destruição + Marcos de Distância):** Pontuação em tempo real que recompensa tanto a precisão nos disparos quanto a sobrevivência ao longo da distância percorrida.
- **Persistência em SQLite:** Criação automática do banco `asteroids.db`, registro de estatísticas completas da partida e exibição do Ranking Top 10 com critérios de desempate.
- **Zero Assets Externos:** Todos os gráficos (nave, chamas, asteroides, partículas e estrelas) e efeitos sonoros são sintetizados matematicamente pelo código.

---

## 🛠️ Tecnologias e Requisitos

- **Python:** `3.10` ou superior
- **Pygame:** `>= 2.5.0`
- **SQLite3:** Nativo da biblioteca padrão do Python
- **Unittest:** Nativo da biblioteca padrão para execução dos testes automatizados

---

## 📂 Estrutura do Projeto

```text
asteroids_game/
├── main.py             # Inicialização, loop principal, máquina de estados e partículas
├── settings.py         # Resolução, paleta de cores, física, escala métrica e constantes
├── player.py           # Controle da nave, inércia, propulsão animada e disparos
├── asteroid.py         # Categorias de asteroides, geração nas bordas e divisão
├── projectile.py       # Deslocamento e tempo de vida dos projéteis
├── scoring.py          # Cálculo de pontuação, conversão métrica e controle de marcos
├── database.py         # Persistência SQLite segura com consultas parametrizadas
├── ui.py               # Menus, HUD em tempo real, tela de pausa e ranking Top 10
├── test_game.py        # Testes unitários automatizados
├── requirements.txt    # Lista de dependências externas
├── README.md           # Documentação do projeto
└── asteroids.db        # Banco de dados SQLite (gerado automaticamente)
```

---

## ⚙️ Instalação e Execução

### 1. Clonar ou acessar o diretório do projeto

```bash
cd asteroids_game
```

### 2. Criar e ativar o ambiente virtual (`venv`)

**No Windows (PowerShell / CMD):**
```powershell
python -m venv .venv
.venv\Scripts\activate
```

**No Linux / macOS:**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Instalar as dependências

```bash
pip install -r requirements.txt
```

### 4. Executar o jogo

```bash
python main.py
```

---

## 🎮 Controles e Mecânicas

| Tecla | Ação |
|---|---|
| `W` ou `Seta Cima` | Acelera a nave (ativa propulsor principal) |
| `S` ou `Seta Baixo` | Propulsor reverso / frenagem suave |
| `A` / `D` ou `Setas Esq/Dir` | Rotaciona a nave para a esquerda ou direita |
| `ESPAÇO` | Dispara projéteis energéticos |
| `P` ou `ESC` | Pausa e retoma a partida |
| `R` | Reinicia a partida rapidamente (na Pausa ou no Fim de Jogo) |

### Regras de Pontuação

- **Asteroide Pequeno:** `+2 pontos` (destruição definitiva)
- **Asteroide Médio:** `+4 pontos` (divide-se em 2 pequenos)
- **Asteroide Grande:** `+8 pontos` (divide-se em 2 médios)
- **Marcos de Distância:** `+3 pontos` concedidos automaticamente uma única vez a cada novo marco de **50 metros** alcançado (`50m`, `100m`, `150m`...).

---

## 🧪 Executando os Testes Automatizados

Para validar as regras de negócio de pontuação, marcos de distância e persistência SQLite sem abrir a janela gráfica, execute:

```bash
python -m unittest test_game.py -v
```

---

## 👤 Autor e Licença

Desenvolvido por **Arthur Felipe**.  
Distribuído sob a licença MIT.

---

> *"A simplicidade é o último grau de sofisticação."* — **Leonardo da Vinci**