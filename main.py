from urllib.parse import quote
import mysql.connector
from mysql.connector import Error
from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

app = FastAPI()

app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

DB_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "root",
    "password": "",
    "database": "bd2627",
}


def obter_ligacao():
    return mysql.connector.connect(**DB_CONFIG)


# Redireciona a raiz "/" para "/selecoes"
@app.get("/")
def inicio():
    return RedirectResponse(url="/selecoes", status_code=303)


# PÁGINA 1: SELEÇÕES
@app.get("/selecoes", response_class=HTMLResponse)
def ver_selecoes(request: Request, erro: str | None = None, sucesso: str | None = None):
    conn = None
    selecoes = []
    try:
        conn = obter_ligacao()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT SELECAO_ID, NOME, GRUPO, VITORIAS, EMPATES, DERROTAS, PONTOS
            FROM selecao
            ORDER BY GRUPO ASC, PONTOS DESC, VITORIAS DESC
        """)
        selecoes = cursor.fetchall()
        cursor.close()
    except Error as e:
        erro = e.msg
    finally:
        if conn:
            conn.close()

    return templates.TemplateResponse(
        request=request,
        name="selecoes.html",
        context={"selecoes": selecoes, "erro": erro, "sucesso": sucesso},
    )


# PÁGINA 2: JOGADORES
@app.get("/jogadores", response_class=HTMLResponse)
def ver_jogadores(request: Request, erro: str | None = None, sucesso: str | None = None):
    conn = None
    jogadores = []
    selecoes = []
    comitivas = []
    try:
        conn = obter_ligacao()
        cursor = conn.cursor(dictionary=True)

        cursor.execute("""
            SELECT jg.NUM_SERIE, el.NOME, jg.NUM_CAMISOLA, jg.POSICAO, jg.CLUBE,
                   jg.ESTADO, jg.GOLOS_MARCADOS, s.NOME AS SELECAO
            FROM jogador jg
            JOIN elemento el ON jg.NUM_SERIE = el.NUM_SERIE
            JOIN selecao s ON jg.FK_SELECAO_ID = s.SELECAO_ID
            ORDER BY s.NOME ASC, jg.NUM_CAMISOLA ASC
        """)
        jogadores = cursor.fetchall()

        cursor.execute("SELECT SELECAO_ID, NOME FROM selecao ORDER BY NOME ASC")
        selecoes = cursor.fetchall()

        cursor.execute("SELECT COMITIVA_ID, SIGLA, FEDERACAO FROM comitiva ORDER BY SIGLA ASC")
        comitivas = cursor.fetchall()
        cursor.close()
    except Error as e:
        erro = e.msg
    finally:
        if conn:
            conn.close()

    return templates.TemplateResponse(
        request=request,
        name="jogadores.html",
        context={
            "jogadores": jogadores,
            "selecoes": selecoes,
            "comitivas": comitivas,
            "erro": erro,
            "sucesso": sucesso,
        },
    )


@app.post("/jogadores/adicionar")
def adicionar_jogador(
    num_serie: int = Form(...),
    nome: str = Form(...),
    data_nascimento: str = Form(...),
    nacionalidade: str = Form(...),
    fk_comitiva_id: int = Form(...),
    num_camisola: int = Form(...),
    posicao: str = Form(...),
    clube: str = Form(...),
    internacionalizacoes: int = Form(0),
    estado: str = Form(...),
    golos_marcados: int = Form(0),
    fk_selecao_id: int = Form(...),
):
    conn = None
    try:
        conn = obter_ligacao()
        conn.start_transaction()
        cursor = conn.cursor()

        cursor.execute(
            "INSERT INTO elemento (NUM_SERIE, NOME, DATA_NASCIMENTO, NACIONALIDADE, FK_COMITIVA_ID) VALUES (%s, %s, %s, %s, %s)",
            (num_serie, nome, data_nascimento, nacionalidade, fk_comitiva_id),
        )
        cursor.execute(
            """INSERT INTO jogador (NUM_SERIE, NUM_CAMISOLA, POSICAO, CLUBE, INTERNACIONALIZACOES, ESTADO, GOLOS_MARCADOS, FK_SELECAO_ID)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
            (num_serie, num_camisola, posicao, clube, internacionalizacoes, estado, golos_marcados, fk_selecao_id),
        )
        cursor.execute(
            "INSERT INTO torneio_elemento_participado (FK_TORNEIO_NUM_EDICAO, FK_ELEMENTO_NUM_SERIE) VALUES (23, %s)",
            (num_serie,),
        )

        conn.commit()
        cursor.close()
        return RedirectResponse(url="/jogadores?sucesso=" + quote("Jogador inserido com sucesso"), status_code=303)
    except Error as e:
        if conn:
            conn.rollback()
        return RedirectResponse(url="/jogadores?erro=" + quote(e.msg), status_code=303)
    finally:
        if conn:
            conn.close()


@app.post("/jogadores/atualizar/{num_serie}")
def atualizar_jogador(num_serie: int, estado: str = Form(...), golos_marcados: int = Form(...)):
    conn = None
    try:
        conn = obter_ligacao()
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE jogador SET ESTADO = %s, GOLOS_MARCADOS = %s WHERE NUM_SERIE = %s",
            (estado, golos_marcados, num_serie),
        )
        conn.commit()
        cursor.close()
        return RedirectResponse(url="/jogadores?sucesso=" + quote("Jogador atualizado"), status_code=303)
    except Error as e:
        return RedirectResponse(url="/jogadores?erro=" + quote(e.msg), status_code=303)
    finally:
        if conn:
            conn.close()


@app.post("/jogadores/eliminar/{num_serie}")
def eliminar_jogador(num_serie: int):
    conn = None
    try:
        conn = obter_ligacao()
        conn.start_transaction()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM torneio_elemento_participado WHERE FK_ELEMENTO_NUM_SERIE = %s", (num_serie,))
        cursor.execute("DELETE FROM jogador WHERE NUM_SERIE = %s", (num_serie,))
        cursor.execute("DELETE FROM elemento WHERE NUM_SERIE = %s", (num_serie,))
        conn.commit()
        cursor.close()
        return RedirectResponse(url="/jogadores?sucesso=" + quote("Jogador eliminado"), status_code=303)
    except Error as e:
        if conn:
            conn.rollback()
        return RedirectResponse(url="/jogadores?erro=" + quote(e.msg), status_code=303)
    finally:
        if conn:
            conn.close()


# PÁGINA 3: JOGOS
@app.get("/jogos", response_class=HTMLResponse)
def ver_jogos(request: Request, erro: str | None = None, sucesso: str | None = None):
    conn = None
    jogos = []
    try:
        conn = obter_ligacao()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("""
            SELECT j.NUM_JOGO, j.DATA, j.HORA, j.FASE, j.RESULTADO, j.VENCEDORA,
                   e.DENOMINACAO AS ESTADIO, e.LOCALIDADE,
                   GROUP_CONCAT(s.NOME ORDER BY s.SELECAO_ID SEPARATOR ' vs ') AS EQUIPAS
            FROM jogo j
            JOIN estadio e ON j.FK_ESTADIO_ID = e.ESTADIO_ID
            LEFT JOIN jogo_selecao_disputa jsd ON j.NUM_JOGO = jsd.FK_JOGO_NUM_JOGO
            LEFT JOIN selecao s ON jsd.FK_SELECAO_ID = s.SELECAO_ID
            GROUP BY j.NUM_JOGO, j.DATA, j.HORA, j.FASE, j.RESULTADO, j.VENCEDORA, e.DENOMINACAO, e.LOCALIDADE
            ORDER BY j.NUM_JOGO ASC
        """)
        jogos = cursor.fetchall()
        cursor.close()
    except Error as e:
        erro = e.msg
    finally:
        if conn:
            conn.close()

    return templates.TemplateResponse(
        request=request,
        name="jogos.html",
        context={"jogos": jogos, "erro": erro, "sucesso": sucesso},
    )


@app.post("/jogos/atualizar/{num_jogo}")
def atualizar_jogo(num_jogo: int, resultado: str = Form(""), vencedora: str = Form("")):
    conn = None
    try:
        conn = obter_ligacao()
        cursor = conn.cursor()
        res_valor = resultado.strip() or None
        venc_valor = vencedora.strip() or None
        cursor.execute(
            "UPDATE jogo SET RESULTADO = %s, VENCEDORA = %s WHERE NUM_JOGO = %s",
            (res_valor, venc_valor, num_jogo),
        )
        conn.commit()
        cursor.close()
        return RedirectResponse(url="/jogos?sucesso=" + quote("Jogo atualizado"), status_code=303)
    except Error as e:
        return RedirectResponse(url="/jogos?erro=" + quote(e.msg), status_code=303)
    finally:
        if conn:
            conn.close()