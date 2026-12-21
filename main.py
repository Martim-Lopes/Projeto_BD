from urllib.parse import urlencode

import mysql.connector
from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

import admin
from bd import DB_CONFIG, templates

app = FastAPI()

app.mount("/static", StaticFiles(directory="static"), name="static")

app.include_router(admin.router)


# Mostra erro quando a base de dados não está ligada
@app.exception_handler(mysql.connector.Error)
def erro_bd(request: Request, erro: mysql.connector.Error):
    if erro.errno not in (2002, 2003):  # 2002 e 2003: não foi possível ligar
        raise erro
    return templates.TemplateResponse(request=request, name="erroBD.html", context={}, status_code=503)


# Pagina inicial

# Ao abrir http://127.0.0.1:8000/ redireciona automaticamente para /inicio
@app.get("/")
def raiz():
    return RedirectResponse(url="/inicio", status_code=303)


@app.get("/inicio", response_class=HTMLResponse)
def pagina_inicio(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="inicio.html",
    )


# Portal da consulta do mundial W2

@app.get("/consulta", response_class=HTMLResponse)
def pagina_consulta(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="consulta.html",
    )


# - W2.1 — Consulta das seleções

@app.get("/consulta/selecoes", response_class=HTMLResponse)
def consulta_selecoes(request: Request, grupo: str = "", nome: str = ""):
    grupo = grupo.strip()
    nome = nome.strip()
    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT
            NOME,
            GRUPO,
            COALESCE(VITORIAS, 0) AS VITORIAS,
            COALESCE(EMPATES, 0) AS EMPATES,
            COALESCE(DERROTAS, 0) AS DERROTAS,
            COALESCE(PONTOS, 0) AS PONTOS
        FROM selecao
        WHERE (%s = '' OR GRUPO = %s)
          AND NOME LIKE %s
        ORDER BY COALESCE(PONTOS, 0) DESC, NOME ASC
    """, (grupo, grupo, f"%{nome}%"))
    selecoes = cursor.fetchall()

    cursor.close()
    conn.close()

    return templates.TemplateResponse(
        request=request,
        name="consulta-selecoes.html",
        context={"selecoes": selecoes, "grupo": grupo, "nome": nome},
    )


# - W2.2 — Consulta dos jogos e detalhes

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
        LEFT JOIN jogo_selecao_disputa jsd ON j.NUM_JOGO = jsd.FK_JOGO_NUM_JOGO
        LEFT JOIN selecao s ON jsd.FK_SELECAO_ID = s.SELECAO_ID
        WHERE (%s = '' OR j.DATA = NULLIF(%s, ''))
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


# Portal da equipa tecnica W3

def voltar_tecnico(pagina: str, **params):
    return RedirectResponse(url=f"/tecnico{pagina}?{urlencode(params)}", status_code=303)


@app.get("/tecnico", response_class=HTMLResponse)
def tecnico(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="tecnico.html",
    )


# ---------- W3.1 — Gestão da convocatória ----------

@app.get("/tecnico/convocar", response_class=HTMLResponse)
def tecnico_convocar(request: Request, jogo: int = 0, selecao: int = 0, ok: str = "", erro: str = ""):
    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT
            j.NUM_JOGO,
            j.DATA,
            j.HORA,
            j.FASE,
            j.RESULTADO,
            GROUP_CONCAT(s.NOME ORDER BY s.SELECAO_ID SEPARATOR ' vs ') AS CONFRONTO
        FROM jogo j
        LEFT JOIN jogo_selecao_disputa d ON d.FK_JOGO_NUM_JOGO = j.NUM_JOGO
        LEFT JOIN selecao s ON s.SELECAO_ID = d.FK_SELECAO_ID
        GROUP BY j.NUM_JOGO, j.DATA, j.HORA, j.FASE, j.RESULTADO
        ORDER BY j.DATA ASC, j.HORA ASC
    """)
    jogos = cursor.fetchall()

    selecoes = []
    convocados = []
    disponiveis = []

    if jogo != 0:
        cursor.execute("""
            SELECT s.SELECAO_ID, s.NOME
            FROM jogo_selecao_disputa d
            JOIN selecao s ON s.SELECAO_ID = d.FK_SELECAO_ID
            WHERE d.FK_JOGO_NUM_JOGO = %s
            ORDER BY s.SELECAO_ID ASC
        """, (jogo,))
        selecoes = cursor.fetchall()

        # Se o utilizador trocar de jogo, limpa a seleção caso não participe no novo jogo
        if selecao not in {s["SELECAO_ID"] for s in selecoes}:
            selecao = 0

    if jogo != 0 and selecao != 0:
        cursor.execute("""
            SELECT j.NUM_SERIE, e.NOME, j.NUM_CAMISOLA, j.POSICAO, j.ESTADO
            FROM jogo_jogador_convocado c
            JOIN jogador j ON j.NUM_SERIE = c.FK_JOGADOR_NUM_SERIE
            JOIN elemento e ON e.NUM_SERIE = j.NUM_SERIE
            WHERE c.FK_JOGO_NUM_JOGO = %s
              AND j.FK_SELECAO_ID = %s
            ORDER BY j.NUM_CAMISOLA ASC, e.NOME ASC
        """, (jogo, selecao))
        convocados = cursor.fetchall()

        cursor.execute("""
            SELECT j.NUM_SERIE, e.NOME, j.NUM_CAMISOLA, j.POSICAO, j.ESTADO
            FROM jogador j
            JOIN elemento e ON e.NUM_SERIE = j.NUM_SERIE
            WHERE j.FK_SELECAO_ID = %s
              AND j.NUM_SERIE NOT IN (
                  SELECT FK_JOGADOR_NUM_SERIE
                  FROM jogo_jogador_convocado
                  WHERE FK_JOGO_NUM_JOGO = %s
              )
            ORDER BY j.NUM_CAMISOLA ASC, e.NOME ASC
        """, (selecao, jogo))
        disponiveis = cursor.fetchall()

    cursor.close()
    conn.close()

    return templates.TemplateResponse(
        request=request,
        name="tecnico-convocar.html",
        context={
            "jogos": jogos,
            "selecoes": selecoes,
            "convocados": convocados,
            "disponiveis": disponiveis,
            "jogo": jogo,
            "selecao": selecao,
            "ok": ok,
            "erro": erro,
        },
    )


@app.post("/tecnico/convocar/add")
def adicionar_convocado(
    num_jogo: int = Form(...),
    num_serie: int = Form(...),
    selecao: int = Form(...),
):
    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            INSERT INTO jogo_jogador_convocado (FK_JOGO_NUM_JOGO, FK_JOGADOR_NUM_SERIE)
            VALUES (%s, %s)
        """, (num_jogo, num_serie))
        conn.commit()
    except mysql.connector.Error as e:
        conn.rollback()
        if e.errno == admin.ERRO_DE_TRIGGER:
            return voltar_tecnico("/convocar", jogo=num_jogo, selecao=selecao, erro=e.msg)
        if e.errno == admin.CHAVE_REPETIDA:
            return voltar_tecnico("/convocar", jogo=num_jogo, selecao=selecao, erro="Esse jogador já está convocado para este jogo.")
        if e.errno == admin.CHAVE_ESTRANGEIRA:
            return voltar_tecnico("/convocar", jogo=num_jogo, selecao=selecao, erro="O jogo ou o jogador selecionado não existe.")
        raise
    finally:
        cursor.close()
        conn.close()

    return voltar_tecnico("/convocar", jogo=num_jogo, selecao=selecao, ok="Jogador convocado.")


@app.post("/tecnico/convocar/remove")
def remover_convocado(
    num_jogo: int = Form(...),
    num_serie: int = Form(...),
    selecao: int = Form(...),
):
    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT RESULTADO
            FROM jogo
            WHERE NUM_JOGO = %s
        """, (num_jogo,))
        jogo_info = cursor.fetchone()
        if not jogo_info:
            return voltar_tecnico("/convocar", jogo=num_jogo, selecao=selecao, erro="Esse jogo não existe.")
        if jogo_info["RESULTADO"] is not None:
            return voltar_tecnico("/convocar", jogo=num_jogo, selecao=selecao, erro="Não é possível retirar jogadores de um jogo que já tem resultado.")

        cursor.execute("""
            DELETE FROM jogo_jogador_convocado
            WHERE FK_JOGO_NUM_JOGO = %s
              AND FK_JOGADOR_NUM_SERIE = %s
        """, (num_jogo, num_serie))
        conn.commit()
    except mysql.connector.Error as e:
        conn.rollback()
        if e.errno == admin.ERRO_DE_TRIGGER:
            return voltar_tecnico("/convocar", jogo=num_jogo, selecao=selecao, erro=e.msg)
        raise
    finally:
        cursor.close()
        conn.close()

    return voltar_tecnico("/convocar", jogo=num_jogo, selecao=selecao, ok="Jogador retirado da convocatória.")


# ---------- W3.2 — Atualização do estado dos jogadores ----------

@app.get("/tecnico/estados", response_class=HTMLResponse)
def tecnico_estados(request: Request, selecao: int = 0, ok: str = "", erro: str = ""):
    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT SELECAO_ID, NOME
        FROM selecao
        ORDER BY NOME ASC
    """)
    selecoes = cursor.fetchall()

    jogadores = []
    if selecao != 0:
        cursor.execute("""
            SELECT j.NUM_SERIE, e.NOME, j.NUM_CAMISOLA, j.POSICAO, j.CLUBE, j.ESTADO
            FROM jogador j
            JOIN elemento e ON j.NUM_SERIE = e.NUM_SERIE
            WHERE j.FK_SELECAO_ID = %s
            ORDER BY j.NUM_CAMISOLA ASC, e.NOME ASC
        """, (selecao,))
        jogadores = cursor.fetchall()

    cursor.close()
    conn.close()

    return templates.TemplateResponse(
        request=request,
        name="tecnico-estado.html",
        context={
            "selecoes": selecoes,
            "jogadores": jogadores,
            "selecao": selecao,
            "estados": admin.ESTADOS,
            "ok": ok,
            "erro": erro,
        },
    )


@app.post("/tecnico/estados/{num_serie}")
def atualizar_estado_jogador(
    num_serie: int,
    estado: str = Form(...),
    selecao: int = Form(...),
):
    if estado not in admin.ESTADOS:
        return voltar_tecnico("/estados", selecao=selecao, erro="Estado inválido.")

    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT 1
            FROM jogador
            WHERE NUM_SERIE = %s AND FK_SELECAO_ID = %s
        """, (num_serie, selecao))
        if not cursor.fetchone():
            return voltar_tecnico("/estados", selecao=selecao, erro="Esse jogador não existe nessa seleção.")

        cursor.execute("""
            UPDATE jogador
            SET ESTADO = %s
            WHERE NUM_SERIE = %s
        """, (estado, num_serie))
        conn.commit()
    except mysql.connector.Error as e:
        conn.rollback()
        if e.errno == admin.ERRO_DE_TRIGGER:
            return voltar_tecnico("/estados", selecao=selecao, erro=e.msg)
        raise
    finally:
        cursor.close()
        conn.close()

    return voltar_tecnico("/estados", selecao=selecao, ok="Estado atualizado com sucesso.")


# run no servidor

if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)