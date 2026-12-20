"""Portal do Administrador (W1): jogadores, estádios, jogos e resultados."""
from datetime import date, time
from typing import Literal
from urllib.parse import urlencode

import mysql.connector
from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from bd import ligar, templates

# Todos os endereços deste ficheiro começam por /admin
router = APIRouter(prefix="/admin")

FASES = ["Grupos", "Oitavos de final", "Quartos de final", "Meias-finais", "3.º lugar", "Final"]
POSICOES = ["Guarda-redes", "Defesa", "Médio", "Avançado"]
ESTADOS = ["Convocado", "Dispensado", "Lesionado", "Castigado"]

# Códigos de erro do MySQL
CHAVE_REPETIDA = 1062
CHAVE_ESTRANGEIRA = 1452
REGISTO_EM_USO = 1451
ERRO_DE_TRIGGER = 1644

MAX_INT = 2147483647  # maior número que cabe numa coluna INT


def voltar(pagina: str, **mensagem):
    """Volta à página com uma mensagem: voltar("/jogos", ok="...") ou erro="..."."""
    return RedirectResponse(url=f"/admin{pagina}?{urlencode(mensagem)}", status_code=303)


@router.get("", response_class=HTMLResponse)
def portal_admin(request: Request):
    return templates.TemplateResponse(request=request, name="admin.html", context={})


# ---------- Jogadores ----------

@router.get("/jogadores", response_class=HTMLResponse)
def pagina_jogadores(request: Request, selecao: int = 0, ok: str = "", erro: str = ""):
    with ligar() as cursor:
        cursor.execute("SELECT SELECAO_ID, NOME FROM selecao ORDER BY NOME")
        selecoes = cursor.fetchall()

        # selecao = 0 significa "todas"
        cursor.execute("""
            SELECT j.NUM_SERIE, e.NOME, s.NOME AS SELECAO, j.NUM_CAMISOLA,
                   j.POSICAO, j.CLUBE, j.ESTADO
            FROM jogador j
            JOIN elemento e ON j.NUM_SERIE = e.NUM_SERIE
            JOIN selecao s ON j.FK_SELECAO_ID = s.SELECAO_ID
            WHERE %s = 0 OR s.SELECAO_ID = %s
            ORDER BY s.NOME, j.NUM_CAMISOLA
        """, (selecao, selecao))
        jogadores = cursor.fetchall()

    return templates.TemplateResponse(
        request=request,
        name="addJogador.html",
        context={
            "selecoes": selecoes, "jogadores": jogadores, "selecao": selecao,
            "posicoes": POSICOES, "estados": ESTADOS, "hoje": date.today(),
            "ok": ok, "erro": erro,
        },
    )


@router.post("/jogadores/add")
def criar_jogador(
    num_serie: int = Form(..., ge=1, le=MAX_INT),
    nome: str = Form(..., max_length=255),
    data_nascimento: date = Form(...),
    nacionalidade: str = Form(..., max_length=255),
    fk_selecao_id: int = Form(...),
    num_camisola: int = Form(..., ge=1, le=99),
    posicao: Literal["Guarda-redes", "Defesa", "Médio", "Avançado"] = Form(...),
    clube: str = Form(..., max_length=255),
    internacionalizacoes: int = Form(..., ge=0, le=MAX_INT),
    golos_marcados: int = Form(..., ge=0, le=MAX_INT),
    estado: Literal["Convocado", "Dispensado", "Lesionado", "Castigado"] = Form(...),
):
    try:
        with ligar() as cursor:
            if data_nascimento >= date.today():
                raise ValueError("A data de nascimento tem de ser no passado.")

            # A comitiva é a do país da seleção, por isso não é preciso pedi-la
            cursor.execute("""
                SELECT c.COMITIVA_ID
                FROM selecao s
                JOIN pais p ON p.NOME_PAIS = s.NOME
                JOIN comitiva c ON c.FK_PAIS_ID = p.PAIS_ID
                WHERE s.SELECAO_ID = %s
            """, (fk_selecao_id,))
            comitiva = cursor.fetchone()
            if not comitiva:
                raise ValueError("Essa seleção não existe ou não tem comitiva.")

            cursor.execute(
                "SELECT 1 FROM jogador WHERE FK_SELECAO_ID = %s AND NUM_CAMISOLA = %s LIMIT 1",
                (fk_selecao_id, num_camisola),
            )
            if cursor.fetchone():
                raise ValueError(f"A camisola {num_camisola} já está ocupada nessa seleção.")

            # Primeiro a tabela pai (elemento), depois a filha (jogador)
            cursor.execute("""
                INSERT INTO elemento (NUM_SERIE, NOME, DATA_NASCIMENTO, NACIONALIDADE, FK_COMITIVA_ID)
                VALUES (%s, %s, %s, %s, %s)
            """, (num_serie, nome, data_nascimento, nacionalidade, comitiva["COMITIVA_ID"]))
            cursor.execute("""
                INSERT INTO jogador (NUM_SERIE, NUM_CAMISOLA, POSICAO, CLUBE, INTERNACIONALIZACOES,
                                     ESTADO, GOLOS_MARCADOS, FK_SELECAO_ID)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """, (num_serie, num_camisola, posicao, clube, internacionalizacoes,
                  estado, golos_marcados, fk_selecao_id))
    except ValueError as e:
        return voltar("/jogadores", erro=e)
    except mysql.connector.IntegrityError as e:
        if e.errno != CHAVE_REPETIDA:
            raise
        return voltar("/jogadores", erro=f"Já existe um elemento com o número de série {num_serie}.")

    return voltar("/jogadores", ok=f"{nome} foi adicionado.", selecao=fk_selecao_id)


@router.post("/jogadores/{num_serie}/delete")
def apagar_jogador(num_serie: int):
    try:
        with ligar() as cursor:
            # Dos filhos para o pai, por causa das chaves estrangeiras
            cursor.execute("DELETE FROM jogador WHERE NUM_SERIE = %s", (num_serie,))
            if cursor.rowcount == 0:
                raise ValueError("Esse jogador não existe.")
            cursor.execute(
                "DELETE FROM torneio_elemento_participado WHERE FK_ELEMENTO_NUM_SERIE = %s", (num_serie,))
            cursor.execute("DELETE FROM elemento WHERE NUM_SERIE = %s", (num_serie,))
    except ValueError as e:
        return voltar("/jogadores", erro=e)
    except mysql.connector.IntegrityError as e:
        if e.errno != REGISTO_EM_USO:
            raise
        return voltar("/jogadores", erro="Não é possível apagar: o jogador está convocado para jogos.")

    return voltar("/jogadores", ok="Jogador apagado.")


# ---------- Estádios (1.2) ----------

@router.get("/estadios", response_class=HTMLResponse)
def pagina_estadios(request: Request, ok: str = "", erro: str = ""):
    with ligar() as cursor:
        cursor.execute("""
            SELECT e.ESTADIO_ID, e.DENOMINACAO, e.LOCALIDADE, e.LOTACAO, p.NOME_PAIS
            FROM estadio e
            JOIN pais p ON e.FK_PAIS_ID = p.PAIS_ID
            ORDER BY e.DENOMINACAO
        """)
        estadios = cursor.fetchall()
        cursor.execute("SELECT PAIS_ID, NOME_PAIS FROM pais ORDER BY NOME_PAIS")
        paises = cursor.fetchall()

    return templates.TemplateResponse(
        request=request,
        name="adminEstadios.html",
        context={"estadios": estadios, "paises": paises, "ok": ok, "erro": erro},
    )


@router.post("/estadios/add")
def criar_estadio(
    denominacao: str = Form(..., max_length=255),
    localidade: str = Form(..., max_length=255),
    lotacao: int = Form(..., ge=1),
    fk_pais_id: int = Form(...),
):
    try:
        with ligar() as cursor:
            cursor.execute("SELECT 1 FROM pais WHERE PAIS_ID = %s", (fk_pais_id,))
            if not cursor.fetchone():
                raise ValueError("O país selecionado não existe.")

            cursor.execute("""
                INSERT INTO estadio (DENOMINACAO, LOCALIDADE, LOTACAO, FK_PAIS_ID)
                VALUES (%s, %s, %s, %s)
            """, (denominacao, localidade, lotacao, fk_pais_id))
    except ValueError as e:
        return voltar("/estadios", erro=e)
    except mysql.connector.IntegrityError as e:
        if e.errno != CHAVE_ESTRANGEIRA:
            raise
        return voltar("/estadios", erro="O país selecionado não existe.")

    return voltar("/estadios", ok=f"{denominacao} foi adicionado.")


@router.post("/estadios/{estadio_id}/delete")
def apagar_estadio(estadio_id: int):
    try:
        with ligar() as cursor:
            cursor.execute("DELETE FROM estadio WHERE ESTADIO_ID = %s", (estadio_id,))
    except mysql.connector.IntegrityError as e:
        if e.errno != REGISTO_EM_USO:
            raise
        return voltar("/estadios", erro="Não é possível apagar: o estádio tem jogos marcados.")
    return voltar("/estadios", ok="Estádio apagado.")


# ---------- Jogos (1.1) ----------

@router.get("/jogos", response_class=HTMLResponse)
def pagina_jogos_admin(request: Request, ok: str = "", erro: str = ""):
    with ligar() as cursor:
        cursor.execute("""
            SELECT j.NUM_JOGO, j.DATA, j.HORA, j.FASE, j.RESULTADO, e.DENOMINACAO,
                   GROUP_CONCAT(s.NOME ORDER BY s.SELECAO_ID SEPARATOR ' vs ') AS CONFRONTO
            FROM jogo j
            JOIN estadio e ON j.FK_ESTADIO_ID = e.ESTADIO_ID
            LEFT JOIN jogo_selecao_disputa d ON d.FK_JOGO_NUM_JOGO = j.NUM_JOGO
            LEFT JOIN selecao s ON s.SELECAO_ID = d.FK_SELECAO_ID
            GROUP BY j.NUM_JOGO, j.DATA, j.HORA, j.FASE, j.RESULTADO, e.DENOMINACAO
            ORDER BY j.DATA, j.HORA
        """)
        jogos = cursor.fetchall()
        cursor.execute("SELECT ESTADIO_ID, DENOMINACAO, LOCALIDADE FROM estadio ORDER BY DENOMINACAO")
        estadios = cursor.fetchall()
        cursor.execute("SELECT SELECAO_ID, NOME FROM selecao ORDER BY NOME")
        selecoes = cursor.fetchall()

    # Sugere o número a seguir ao maior que já existe
    proximo = max((j["NUM_JOGO"] for j in jogos), default=0) + 1

    return templates.TemplateResponse(
        request=request,
        name="adminJogos.html",
        context={"jogos": jogos, "estadios": estadios, "selecoes": selecoes,
                 "fases": FASES, "proximo": proximo, "ok": ok, "erro": erro},
    )


@router.post("/jogos/add")
def criar_jogo(
    num_jogo: int = Form(..., ge=1, le=MAX_INT),
    data: date = Form(...),
    hora: time = Form(...),
    fase: str = Form(...),
    fk_estadio_id: int = Form(...),
    selecao_1: int = Form(...),
    selecao_2: int = Form(...),
):
    if selecao_1 == selecao_2:
        return voltar("/jogos", erro="Escolha duas seleções diferentes.")
    if fase not in FASES:
        return voltar("/jogos", erro="Essa fase não existe.")

    try:
        with ligar() as cursor:
            cursor.execute("SELECT 1 FROM estadio WHERE ESTADIO_ID = %s", (fk_estadio_id,))
            if not cursor.fetchone():
                raise ValueError("O estádio selecionado não existe.")

            cursor.execute("""
                SELECT SELECAO_ID FROM selecao
                WHERE SELECAO_ID IN (%s, %s)
            """, (selecao_1, selecao_2))
            selecoes_existentes = {x["SELECAO_ID"] for x in cursor.fetchall()}
            if selecao_1 not in selecoes_existentes:
                raise ValueError("A primeira seleção selecionada não existe.")
            if selecao_2 not in selecoes_existentes:
                raise ValueError("A segunda seleção selecionada não existe.")

            cursor.execute("""
                INSERT INTO jogo (NUM_JOGO, DATA, HORA, FASE, FK_ESTADIO_ID)
                VALUES (%s, %s, %s, %s, %s)
            """, (num_jogo, data, hora, fase, fk_estadio_id))
            # Uma linha por cada seleção que disputa o jogo
            for selecao_id in (selecao_1, selecao_2):
                cursor.execute("""
                    INSERT INTO jogo_selecao_disputa (FK_JOGO_NUM_JOGO, FK_SELECAO_ID)
                    VALUES (%s, %s)
                """, (num_jogo, selecao_id))
    except ValueError as e:
        return voltar("/jogos", erro=e)
    except mysql.connector.IntegrityError as e:
        if e.errno == CHAVE_REPETIDA:
            return voltar("/jogos", erro=f"Já existe um jogo com o número {num_jogo}.")
        if e.errno == CHAVE_ESTRANGEIRA:
            return voltar("/jogos", erro="O estádio ou uma das seleções selecionadas não existe.")
        raise

    return voltar("/jogos", ok=f"Jogo {num_jogo} registado.")


@router.post("/jogos/{num_jogo}/delete")
def apagar_jogo(num_jogo: int):
    try:
        with ligar() as cursor:
            # FOR UPDATE: ninguém regista um resultado enquanto estamos a apagar
            cursor.execute("SELECT RESULTADO FROM jogo WHERE NUM_JOGO = %s FOR UPDATE", (num_jogo,))
            jogo = cursor.fetchone()
            if not jogo:
                raise ValueError("Esse jogo não existe.")
            if jogo["RESULTADO"]:
                raise ValueError("Não é possível apagar: o jogo já tem resultado.")

            # Primeiro os registos associados, só depois o jogo
            cursor.execute("DELETE FROM jogo_jogador_convocado WHERE FK_JOGO_NUM_JOGO = %s", (num_jogo,))
            cursor.execute("DELETE FROM jogo_arbitro_participa WHERE FK_JOGO_NUM_JOGO = %s", (num_jogo,))
            cursor.execute("DELETE FROM jogo_selecao_disputa WHERE FK_JOGO_NUM_JOGO = %s", (num_jogo,))
            cursor.execute("DELETE FROM jogo WHERE NUM_JOGO = %s", (num_jogo,))
    except ValueError as e:
        return voltar("/jogos", erro=e)

    return voltar("/jogos", ok=f"Jogo {num_jogo} apagado.")


# ---------- Resultados (1.3) ----------

def selecoes_do_jogo(cursor, num_jogo: int):
    """As seleções do jogo, por ordem de ID.

    A ordem importa: no resultado 'x-y', o x é da seleção com o ID mais baixo.
    """
    cursor.execute("""
        SELECT s.SELECAO_ID, s.NOME
        FROM jogo_selecao_disputa d
        JOIN selecao s ON s.SELECAO_ID = d.FK_SELECAO_ID
        WHERE d.FK_JOGO_NUM_JOGO = %s
        ORDER BY s.SELECAO_ID
    """, (num_jogo,))
    return cursor.fetchall()


@router.get("/resultado", response_class=HTMLResponse)
def pagina_resultado(request: Request, jogo: int = 0, ok: str = "", erro: str = ""):
    with ligar() as cursor:
        # Só os jogos que já se realizaram e ainda não têm resultado
        cursor.execute("""
            SELECT j.NUM_JOGO, j.DATA, j.HORA, j.FASE,
                   GROUP_CONCAT(s.NOME ORDER BY s.SELECAO_ID SEPARATOR ' vs ') AS CONFRONTO
            FROM jogo j
            JOIN jogo_selecao_disputa d ON d.FK_JOGO_NUM_JOGO = j.NUM_JOGO
            JOIN selecao s ON s.SELECAO_ID = d.FK_SELECAO_ID
            WHERE j.RESULTADO IS NULL AND TIMESTAMP(j.DATA, j.HORA) <= NOW()
            GROUP BY j.NUM_JOGO, j.DATA, j.HORA, j.FASE
            ORDER BY j.DATA, j.HORA
        """)
        jogos = cursor.fetchall()

        # O jogo escolhido na lista, se houver
        escolhido = next((j for j in jogos if j["NUM_JOGO"] == jogo), None)
        equipas = selecoes_do_jogo(cursor, jogo) if escolhido else []

    return templates.TemplateResponse(
        request=request,
        name="adminResultado.html",
        context={"jogos": jogos, "escolhido": escolhido, "equipas": equipas, "ok": ok, "erro": erro},
    )


@router.post("/resultado/{num_jogo}")
def registar_resultado(
    num_jogo: int,
    golos_1: int = Form(..., ge=0, le=99),
    golos_2: int = Form(..., ge=0, le=99),
    vencedora: int = Form(...),  # ID da seleção, ou 0 se for empate
):
    try:
        with ligar() as cursor:
            # FOR UPDATE: evita que o mesmo resultado conte duas vezes na classificação
            cursor.execute("""
                SELECT RESULTADO, TIMESTAMP(DATA, HORA) <= NOW() AS REALIZADO
                FROM jogo WHERE NUM_JOGO = %s FOR UPDATE
            """, (num_jogo,))
            jogo = cursor.fetchone()
            if not jogo:
                raise ValueError("Esse jogo não existe.")
            if jogo["RESULTADO"]:
                raise ValueError("Esse jogo já tem resultado.")
            if not jogo["REALIZADO"]:
                raise ValueError("Esse jogo ainda não se realizou.")

            equipas = selecoes_do_jogo(cursor, num_jogo)
            if len(equipas) != 2:
                raise ValueError("Esse jogo não tem duas seleções.")
            equipa_1, equipa_2 = equipas

            # A vencedora indicada tem de bater certo com os golos
            if golos_1 == golos_2:
                certa = None
            else:
                certa = equipa_1 if golos_1 > golos_2 else equipa_2
            if vencedora != (certa["SELECAO_ID"] if certa else 0):
                raise ValueError("A seleção vencedora não corresponde aos golos indicados.")

            cursor.execute(
                "UPDATE jogo SET RESULTADO = %s, VENCEDORA = %s WHERE NUM_JOGO = %s",
                (f"{golos_1}-{golos_2}", certa["NOME"] if certa else None, num_jogo),
            )

            # Atualiza a classificação das duas seleções
            for equipa in equipas:
                if certa is None:
                    vitoria, empate, derrota, pontos = 0, 1, 0, 1
                elif equipa is certa:
                    vitoria, empate, derrota, pontos = 1, 0, 0, 3
                else:
                    vitoria, empate, derrota, pontos = 0, 0, 1, 0
                # COALESCE: trata um campo vazio (NULL) como 0
                cursor.execute("""
                    UPDATE selecao
                    SET VITORIAS = COALESCE(VITORIAS, 0) + %s,
                        EMPATES = COALESCE(EMPATES, 0) + %s,
                        DERROTAS = COALESCE(DERROTAS, 0) + %s,
                        PONTOS = COALESCE(PONTOS, 0) + %s
                    WHERE SELECAO_ID = %s
                """, (vitoria, empate, derrota, pontos, equipa["SELECAO_ID"]))
    except ValueError as e:
        return voltar("/resultado", jogo=num_jogo, erro=e)
    except mysql.connector.Error as e:
        # Mensagem enviada por um trigger (por exemplo, o T2)
        if e.errno != ERRO_DE_TRIGGER:
            raise
        return voltar("/resultado", jogo=num_jogo, erro=e.msg)

    return voltar("/resultado", ok=f"Resultado do jogo {num_jogo} registado e classificação atualizada.")
