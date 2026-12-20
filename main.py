import mysql.connector
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

import admin
from bd import DB_CONFIG, templates

app = FastAPI()

app.mount("/static", StaticFiles(directory="static"), name="static")

# Portal do Administrador: as páginas /admin/... estão no ficheiro admin.py
app.include_router(admin.router)


# Mostra uma página com a explicação quando o MySQL está desligado
@app.exception_handler(mysql.connector.Error)
def erro_bd(request: Request, erro: mysql.connector.Error):
    if erro.errno not in (2002, 2003):  # 2002 e 2003: não foi possível ligar
        raise erro
    return templates.TemplateResponse(request=request, name="erroBD.html", context={}, status_code=503)


# ao abrir http://127.0.0.1:8000/ redireciona automaticamente para /inicio
@app.get("/")
def raiz():
    return RedirectResponse(url="/inicio", status_code=303)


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


# Endereço antigo do formulário, que agora está no portal do administrador
@app.get("/addJogador")
def pagina_add_jogador():
    return RedirectResponse(url="/admin/jogadores", status_code=303)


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

@app.get("/consulta/jogos", response_class=HTMLResponse)
def consulta_jogos(request: Request, fase: str = "", data: str = "", selecao: str = ""):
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
        WHERE (%s = '' OR j.DATA = %s)
            AND j.FASE LIKE %s
            AND (%s = '' OR j.NUM_JOGO IN (
                SELECT d.FK_JOGO_NUM_JOGO
                FROM jogo_selecao_disputa d
                JOIN selecao s2 ON d.FK_SELECAO_ID = s2.SELECAO_ID
                WHERE s2.NOME LIKE %s    
            ))
        GROUP BY j.NUM_JOGO, j.DATA, j.HORA, j.FASE, e.DENOMINACAO, e.LOCALIDADE, j.RESULTADO
        ORDER BY j.DATA ASC, j.HORA ASC
    """, (data, data, f"%{fase}%", selecao, f"%{selecao}%"))
    dados = cursor.fetchall()

    cursor.close()
    conn.close()

    return templates.TemplateResponse(
        request=request,
        name="consulta-jogos.html",
        context={"jogos": dados, "fase": fase, "data": data, "selecao": selecao},
    )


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
        name="consulta-selecoes.html",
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

@app.get("/teste", response_class=HTMLResponse)
def pagina_teste(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="teste.html"
    )

# Arranca o site ao carregar no botão de correr
if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)



    