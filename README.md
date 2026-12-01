# ♣ Truco Paulista (Python + Frontend Web & Desktop)

Jogo completo de **Truco Paulista** para 4 jogadores (2 duplas), com motor de regras desacoplado em Python, jogadores controlados por Inteligência Artificial heurística, **Frontend Web** moderno (HTML5/CSS3/JS servido por Python) e versão **Desktop** em Tkinter.

---

## ✨ Funcionalidades

- **Regras oficiais do Truco Paulista**:
  - Baralho limpo de 40 cartas (`4` até `3`), cálculo automático da **Manilha** a partir da **Vira** e ordem dos naipes `♦ Ouros < ♠ Espadas < ♥ Copas < ♣ Paus (Zap)`.
  - Sequência de jogo **anti-horária** (`Você → Leste/Direita → Parceira/Norte → Oeste/Esquerda`).
  - Regras completas de **cangada (empates)** nas 3 vazas.
  - Progressão de apostas: `1 → 3 (Truco) → 6 (Seis) → 9 (Nove) → 12 (Doze)`.
  - **Mão de 11**: a dupla com 11 pontos vê as cartas do parceiro para decidir se vai (valendo 3 pontos) ou corre (cedendo 1 ponto).
  - **Mão de Ferro (`11 × 11`)**: disputada às cegas até definir o vencedor.
  - **Carta coberta (escondida)**: permitida a partir da 2ª vaza, sem revelar o valor.
- **Inteligência Artificial & Interação com a Parceira**:
  - IA heurística tática (economia de cartas quando o parceiro já vence, matar na menor carta vencedora, blefe controlado, avaliação de 6 cartas na Mão de 11).
  - **Troca de sinais clássicos** com janela dedicada antes da 1ª carta: `Mão Cheia (2+ Manilhas)`, `Zap`, `Copas`, `Espadas`, `Ouros`, `Três`, `Dois` e `Mão fraca`, com suporte a **múltiplos sinais** (ex.: `Zap + Três`).
  - **Conversa tática com a parceira**: *Jogue a mais forte*, *Segure*, *Não truque* e *Não peça retruco*.
  - **Consulta interativa**: na vez da parceira (Marina), ela pergunta *"E aí, o que eu faço agora?"* e aguarda a sua orientação antes de jogar.
- **Interface Web em 3 colunas** (mesa quadrada centralizada, Placar/Ranking/Histórico à esquerda, Ações/Conversa/Sinais à direita, modal de fim de partida e **Console de Depuração** recolhível com filtros e comandos).
- **Ranking persistente**: contabiliza partidas jogadas, vitórias e aproveitamento de cada dupla em `data/ranking.json`.

---

## 📁 Estrutura do Projeto

```text
projeto-truco/
├── run_web.py                # Atalho para iniciar o servidor Web
├── run_desktop.py            # Atalho para iniciar a versão Desktop (Tkinter)
├── requirements.txt          # Dependências (somente biblioteca padrão do Python)
├── truco/
│   ├── engine/               # Motor de regras puro (rules, deck, game_state, game_engine, signals, ranking)
│   ├── ai/                   # Agentes de IA heurística (base, heuristic_ai)
│   ├── models/               # Modelos de cartas, jogadores e assentos
│   ├── web/                  # Servidor HTTP Python + API JSON + Frontend HTML/CSS/JS
│   │   ├── session.py
│   │   ├── server.py
│   │   └── static/
│   │       ├── index.html
│   │       ├── styles.css
│   │       └── app.js
│   └── ui/                   # Componentes da versão Desktop em Tkinter
└── tests/
    ├── test_engine_and_ai.py # Testes unitários de regras, fluxo de jogo e simulações IA x IA
    └── test_web_server.py    # Testes automatizados da API HTTP e arquivos estáticos
```

---

## 🚀 Como Executar

### Requisitos
- **Python 3.10+** (não requer bibliotecas externas obrigatórias).

### 1. Criar e ativar o ambiente virtual (opcional, recomendado)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Iniciar a versão Web (recomendado)

```powershell
python run_web.py
```

Acesse no navegador: **http://127.0.0.1:8085** *(caso a porta esteja ocupada, o servidor escolhe automaticamente a próxima porta livre e exibe o endereço no terminal)*.
<img width="1906" height="903" alt="image" src="https://github.com/user-attachments/assets/19fddfac-dda6-44de-8751-fb3706f9d07a" />


### 3. Iniciar a versão Desktop (Tkinter)

```powershell
python run_desktop.py
```

---

## 🧪 Testes Automatizados

Execute toda a suíte de testes unitários (regras, IA, 20 partidas completas IA × IA, Mão de 11, sinais, diretivas, ranking e servidor HTTP):

```powershell
python -m unittest discover -s tests -v
```
