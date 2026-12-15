import mysql.connector
from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles

app = FastAPI()

app.mount("/static", StaticFiles(directory="static"), name="static")

# Indica ao FastAPI onde estão os ficheiros HTML
templates = Jinja2Templates(directory="templates")

# Dados de acesso ao MySQL do XAMPP
DB_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "root",
    "password": "",
    "database": "bd2627",
}


# ao abrir http://127.0.0.1:8000/ redireciona automaticamente para /inicio
@app.get("/")
def raiz():
    return RedirectResponse(url="/inicio", status_code=303)


@app.get("/menu", response_class=HTMLResponse)
def pagina_menu(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="menu.html"
    )

@app.get("/consulta", response_class=HTMLResponse)
def pagina_consulta(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="consulta.html"
    )


@app.get("/inicio", response_class=HTMLResponse)
def pagina_inicio(request: Request):
    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor(dictionary=True)

    # O JOIN junta cada jogador ao seu registo correspondente na tabela elemento
    cursor.execute("""
        SELECT
            j.*,
            e.NOME,
            e.DATA_NASCIMENTO,
            e.NACIONALIDADE,
            TIMESTAMPDIFF(YEAR, e.DATA_NASCIMENTO, CURDATE()) AS IDADE
        FROM jogador j
        JOIN elemento e ON j.NUM_SERIE = e.NUM_SERIE
        ORDER BY j.NUM_SERIE ASC
    """)
    dados = cursor.fetchall()

    cursor.close()
    conn.close()

    return templates.TemplateResponse(
        request=request,
        name="inicio.html",
        context={"inicio": dados, "search": ""},
    )


@app.post("/jogadores/add")
def criar_jogador(
    num_serie: int = Form(...),
    nome: str = Form(...),
    data_nascimento: str = Form(...),
    nacionalidade: str = Form(...),
    fk_comitiva_id: int = Form(...),
    num_camisola: int = Form(...),
    posicao: str = Form(...),
    clube: str = Form(...),
    internacionalizacoes: int = Form(...),
    estado: str = Form(...),
    golos_marcados: int = Form(...),
    fk_selecao_id: int = Form(...),
):
    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor()

    # Passo A: Inserir na tabela pai (ELEMENTO)
    cursor.execute(
        """INSERT INTO elemento (NUM_SERIE, NOME, DATA_NASCIMENTO, NACIONALIDADE, FK_COMITIVA_ID)
           VALUES (%s, %s, %s, %s, %s)""",
        (num_serie, nome, data_nascimento, nacionalidade, fk_comitiva_id),
    )

    # Passo B: Inserir na tabela filha (JOGADOR) com os nomes exatos das colunas
    cursor.execute(
        """INSERT INTO jogador (NUM_SERIE, NUM_CAMISOLA, POSICAO, CLUBE, INTERNACIONALIZACOES, ESTADO, GOLOS_MARCADOS, FK_SELECAO_ID)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
        (num_serie, num_camisola, posicao, clube, internacionalizacoes, estado, golos_marcados, fk_selecao_id),
    )

    conn.commit()
    cursor.close()
    conn.close()
    return RedirectResponse(url="/inicio", status_code=303)


@app.get("/addJogador", response_class=HTMLResponse)
def pagina_add_jogador(request: Request):
    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor(dictionary=True)

    # Carrega as comitivas e seleções reais da BD para os menus <select>
    cursor.execute("SELECT COMITIVA_ID, SIGLA, FEDERACAO FROM comitiva ORDER BY SIGLA ASC")
    comitivas = cursor.fetchall()

    cursor.execute("SELECT SELECAO_ID, NOME FROM selecao ORDER BY NOME ASC")
    selecoes = cursor.fetchall()

    cursor.close()
    conn.close()
    return templates.TemplateResponse(
        request=request,
        name="addJogador.html",
        context={"comitivas": comitivas, "selecoes": selecoes},
    )


@app.get("/jogadores/search", response_class=HTMLResponse)
def pesquisar_jogador(request: Request, search: str = ""):
    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor(dictionary=True)

    termo = f"%{search}%"
    cursor.execute("""
        SELECT
            j.*,
            e.NOME,
            e.DATA_NASCIMENTO,
            e.NACIONALIDADE,
            TIMESTAMPDIFF(YEAR, e.DATA_NASCIMENTO, CURDATE()) AS IDADE
        FROM jogador j
        JOIN elemento e ON j.NUM_SERIE = e.NUM_SERIE
        WHERE e.NOME LIKE %s OR j.CLUBE LIKE %s OR j.POSICAO LIKE %s OR e.NACIONALIDADE LIKE %s
        ORDER BY j.NUM_SERIE ASC
    """, (termo, termo, termo, termo))
    dados = cursor.fetchall()

    cursor.close()
    conn.close()

    return templates.TemplateResponse(
        request=request,
        name="inicio.html",
        context={"inicio": dados, "search": search},
    )


@app.get("/stadiumByCountry", response_class=HTMLResponse)
def pagina_stadiumByContry(request: Request):

    # 1. Ligar à base de dados
    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor(dictionary=True)

    # 2. Pedir os dados ao MySQL
    cursor.execute("""SELECT p.NOME_PAIS, COUNT(e.FK_PAIS_ID) AS estadios
    FROM pais p
    INNER JOIN estadio e
    ON p.PAIS_ID = e.FK_PAIS_ID
    GROUP BY p.NOME_PAIS, p.PAIS_ID
    ORDER BY estadios DESC, p.NOME_PAIS""")
    dados = cursor.fetchall()

    # 3. Fechar a ligação
    cursor.close()
    conn.close()

    # 4. Enviar os dados para o ficheiro inicio.html com o nome "inicio"
    return templates.TemplateResponse(
        request=request,
        name="stadiumByCountry.html",
        context={"stadiumByCountry": dados},
    )

@app.get("/jogos", response_class=HTMLResponse)
def pagina_jogos(request: Request):
    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT
            j.NUM_JOGO,
            j.DATA,
            j.HORA,
            j.FASE,
            e.DENOMINACAO AS ESTADIO,
            e.LOCALIDADE,
            GROUP_CONCAT(s.NOME ORDER BY s.SELECAO_ID SEPARATOR ' vs ') AS CONFRONTO,
            COALESCE(j.RESULTADO, 'Por disputar') AS RESULTADO
        FROM jogo j
        JOIN estadio e ON j.FK_ESTADIO_ID = e.ESTADIO_ID
        JOIN jogo_selecao_disputa jsd ON j.NUM_JOGO = jsd.FK_JOGO_NUM_JOGO
        JOIN selecao s ON jsd.FK_SELECAO_ID = s.SELECAO_ID
        GROUP BY j.NUM_JOGO, j.DATA, j.HORA, j.FASE, e.DENOMINACAO, e.LOCALIDADE, j.RESULTADO
        ORDER BY j.DATA ASC, j.HORA ASC
    """)
    dados = cursor.fetchall()

    cursor.close()
    conn.close()

    return templates.TemplateResponse(
        request=request,
        name="jogos.html",
        context={"jogos": dados},
    )


@app.get("/incio", response_class=HTMLResponse)
def portal_consulta(request: Request):
    return templates.TemplateResponse(request=request, name="inicio.html", context={})

@app.get("/consulta/selecoes", response_class=HTMLResponse)
def consulta_selecoes(request: Request, grupo: str = "", nome: str = ""):
    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT NOME, GRUPO, VITORIAS, EMPATES, DERROTAS, PONTOS
        FROM selecao
        WHERE (%s = '' OR GRUPO = %s) AND NOME LIKE %s
        ORDER BY PONTOS DESC, NOME ASC
    """, (grupo, grupo, f"%{nome}%"))
    selecoes = cursor.fetchall()

    cursor.close()
    conn.close()

    return templates.TemplateResponse(
        request=request,
        name="selecoes.html",
        context={"selecoes": selecoes, "grupo": grupo, "nome": nome},
    )


@app.get("/jogos/{num_jogo}", response_class=HTMLResponse)
def detalhes_jogo(request: Request, num_jogo: int):
    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor(dictionary=True)

    # O jogo e o estádio
    cursor.execute("""
        SELECT j.*, e.DENOMINACAO, e.LOCALIDADE, e.LOTACAO
        FROM jogo j
        JOIN estadio e ON j.FK_ESTADIO_ID = e.ESTADIO_ID
        WHERE j.NUM_JOGO = %s
    """, (num_jogo,))
    jogo = cursor.fetchone()

    # As duas seleções
    cursor.execute("""
        SELECT s.NOME
        FROM jogo_selecao_disputa d
        JOIN selecao s ON d.FK_SELECAO_ID = s.SELECAO_ID
        WHERE d.FK_JOGO_NUM_JOGO = %s
        ORDER BY s.SELECAO_ID
    """, (num_jogo,))
    selecoes = cursor.fetchall()

    # Os jogadores convocados
    cursor.execute("""
        SELECT e.NOME, j.POSICAO, s.NOME AS SELECAO
        FROM jogo_jogador_convocado c
        JOIN jogador j ON c.FK_JOGADOR_NUM_SERIE = j.NUM_SERIE
        JOIN elemento e ON j.NUM_SERIE = e.NUM_SERIE
        JOIN selecao s ON j.FK_SELECAO_ID = s.SELECAO_ID
        WHERE c.FK_JOGO_NUM_JOGO = %s
        ORDER BY s.SELECAO_ID, e.NOME
    """, (num_jogo,))
    convocados = cursor.fetchall()

    # Os árbitros
    cursor.execute("""
        SELECT e.NOME, a.TIPO
        FROM jogo_arbitro_participa p
        JOIN arbitro a ON p.FK_ARBITRO_NUM_SERIE = a.NUM_SERIE
        JOIN elemento e ON a.NUM_SERIE = e.NUM_SERIE
        WHERE p.FK_JOGO_NUM_JOGO = %s
    """, (num_jogo,))
    arbitros = cursor.fetchall()

    cursor.close()
    conn.close()

    return templates.TemplateResponse(
        request=request,
        name="detalhesJogo.html",
        context={"jogo": jogo, "selecoes": selecoes, "convocados": convocados, "arbitros": arbitros},
    )


# Arranca o site ao carregar no botão de correr
if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)


@app.get("/admin", response_class=HTMLResponse)
def portal_admin(request: Request):
    return templates.TemplateResponse(request=request, name="admin.html", context={})


# Mostra o formulário e a lista de estádios
@app.get("/admin/estadios", response_class=HTMLResponse)
def admin_estadios(request: Request, erro: str = ""):
    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT e.ESTADIO_ID, e.DENOMINACAO, e.LOCALIDADE, e.LOTACAO, p.NOME_PAIS
        FROM estadio e
        JOIN pais p ON e.FK_PAIS_ID = p.PAIS_ID
        ORDER BY e.DENOMINACAO
    """)
    estadios = cursor.fetchall()

    cursor.execute("SELECT PAIS_ID, NOME_PAIS FROM pais ORDER BY NOME_PAIS")
    paises = cursor.fetchall()

    cursor.close()
    conn.close()

    return templates.TemplateResponse(
        request=request,
        name="adminEstadios.html",
        context={"estadios": estadios, "paises": paises, "erro": erro},
    )


# Grava um estádio novo
@app.post("/admin/estadios/add")
def criar_estadio(
    denominacao: str = Form(...),
    localidade: str = Form(...),
    lotacao: int = Form(...),
    fk_pais_id: int = Form(...),
):
    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor()
    cursor.execute(
        """INSERT INTO estadio (DENOMINACAO, LOCALIDADE, LOTACAO, FK_PAIS_ID)
           VALUES (%s, %s, %s, %s)""",
        (denominacao, localidade, lotacao, fk_pais_id),
    )
    conn.commit()
    cursor.close()
    conn.close()
    return RedirectResponse(url="/admin/estadios", status_code=303)


# Apaga um estádio, se não tiver jogos
@app.post("/admin/estadios/{estadio_id}/delete")
def apagar_estadio(estadio_id: int):
    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor()
    url = "/admin/estadios"
    try:
        cursor.execute("DELETE FROM estadio WHERE ESTADIO_ID = %s", (estadio_id,))
        conn.commit()
    except mysql.connector.IntegrityError:
        url = "/admin/estadios?erro=1"
    finally:
        cursor.close()
        conn.close()
    return RedirectResponse(url=url, status_code=303)
