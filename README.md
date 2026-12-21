# Mundial 2026 — FIFAIS (Bases de Dados, Parte 2)

Protótipo web do Sistema de Informação para a gestão do Mundial de Futebol (FIFAIS), desenvolvido para a Parte 2 do projeto de Bases de Dados (ISCTE, 2026-2027).

A aplicação usa a base de dados MariaDB de referência fornecida pelos docentes e divide-se em três portais:

- **Portal do Administrador** (W1): jogos, estádios, resultados e jogadores.
- **Portal de Consulta** (W2): seleções, classificações e jogos.
- **Portal da Equipa Técnica** (W3): convocatórias e estado dos jogadores.

## Tecnologias

- Python 3 com [FastAPI](https://fastapi.tiangolo.com/) e Uvicorn *(framework sugerida pelo docente numa aula prática, em alternativa a PHP)*
- Templates HTML com Jinja2
- `mysql-connector-python` para a ligação à base de dados
- MariaDB/MySQL (XAMPP)

## Requisitos

- Python 3.10 ou superior
- XAMPP (ou outro servidor MariaDB/MySQL) a correr em `localhost:3306`
- Base de dados `bd2627` importada, com os triggers `T1` e `T2` criados

## Instalação

```powershell
# 1. Criar e ativar um ambiente virtual (opcional, recomendado)
python -m venv .venv
.venv\Scripts\Activate.ps1

# 2. Instalar as dependências
pip install -r requirements.txt
```

## Configuração da base de dados

1. Iniciar o MySQL no painel do XAMPP.
2. Importar o backup `.sql` da base de dados `bd2627` (por exemplo, através do phpMyAdmin).
3. Confirmar os dados de acesso em [`bd.py`](bd.py):

```python
DB_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "root",
    "password": "",
    "database": "bd2627",
}
```

## Execução

```powershell
python main.py
```

ou

```powershell
uvicorn main:app --reload
```

Depois, abrir http://127.0.0.1:8000 no browser (redireciona para `/inicio`).

Se o MySQL estiver desligado, o site mostra uma página de erro a pedir para ligar o servidor.

## Estrutura do projeto

```
Projeto_BD/
├── main.py              # Aplicação FastAPI: página inicial, Portal de Consulta (W2) e Portal da Equipa Técnica (W3)
├── admin.py             # Portal do Administrador (W1), rotas /admin/...
├── bd.py                # Configuração da ligação à BD e dos templates
├── requirements.txt     # Dependências Python
├── static/
│   └── style.css        # Estilos do site
└── templates/           # Páginas HTML (Jinja2)
    ├── inicio.html
    ├── admin.html, addJogador.html, adminEstadios.html,
    │   adminJogos.html, adminResultado.html, adminMensagens.html
    ├── consulta.html, consulta-selecoes.html, consulta-jogos.html, detalhesJogo.html
    ├── tecnico.html, tecnico-convocar.html, tecnico-estado.html
    └── erroBD.html
```

## Funcionalidades e rotas

### W1 — Portal do Administrador (`/admin`)

| Rota | Descrição |
| --- | --- |
| `/admin/jogos` | Registar um jogo (data, hora, fase, estádio e as duas seleções) e apagar jogos sem resultado, incluindo convocatórias, árbitros e seleções associadas. |
| `/admin/estadios` | Registar estádios (denominação, localidade, lotação e país escolhido da BD) e apagar estádios sem jogos. |
| `/admin/resultado` | Registar o resultado de um jogo já realizado e a seleção vencedora (ou empate). Atualiza vitórias, empates, derrotas e pontos das seleções. |
| `/admin/jogadores` | Adicionar e remover jogadores (extra). |

### W2 — Portal de Consulta (`/consulta`)

| Rota | Descrição |
| --- | --- |
| `/consulta/selecoes` | Seleções por ordem decrescente de pontos (desempate por nome), com filtro por grupo e/ou nome. |
| `/consulta/jogos` | Lista de jogos com data, hora, fase, estádio, localização, seleções e resultado, com filtros por fase, seleção e data. |
| `/jogos/{num_jogo}` | Detalhes de um jogo: número, data e hora, fase, resultado e vencedora, estádio (denominação, localidade e lotação), seleções, convocados e árbitros. |

### W3 — Portal da Equipa Técnica (`/tecnico`)

| Rota | Descrição |
| --- | --- |
| `/tecnico/convocar` | Escolher um jogo e uma das duas seleções que o disputam, para convocar jogadores, retirá-los da convocatória e ver os já convocados. |
| `/tecnico/estados` | Escolher uma seleção e alterar o estado dos seus jogadores (Convocado, Dispensado, Lesionado ou Castigado). |

## Regras e triggers

A aplicação conta com os triggers da base de dados para algumas validações e mostra as mensagens que eles enviam (`SIGNAL`, erro MySQL 1644):

- **T1**: impede convocar um jogador para um jogo que já tenha resultado, ou que não pertença a uma das duas seleções do jogo.
- **T2**: ao atualizar um jogo, impede indicar vencedora sem resultado, indicar vencedora num empate, ou indicar uma vencedora que não disputou o jogo.

Para além disso, a aplicação também valida:

- Um jogo só pode ser apagado se ainda não tiver resultado.
- A vencedora indicada tem de corresponder aos golos introduzidos.
- Só se regista o resultado de jogos cuja data e hora já passaram.
- Não se podem retirar jogadores da convocatória de um jogo que já tem resultado.

> **Nota:** os triggers `T1` e `T2` têm de estar criados na base de dados. Sem eles, as validações da convocatória (T1) não são aplicadas.
