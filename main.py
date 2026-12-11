import mysql.connector
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

app = FastAPI()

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
    return RedirectResponse(url="/inicio")


# Rota que corresponde ao link <a href="/inicio">
@app.get("/inicio", response_class=HTMLResponse)
def pagina_inicio(request: Request):
    # 1. Ligar à base de dados
    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor(dictionary=True)

    # 2. Pedir os dados ao MySQL
    cursor.execute("SELECT NUM_CAMISOLA, CLUBE, POSICAO FROM jogador")
    dados = cursor.fetchall()

    # 3. Fechar a ligação
    cursor.close()
    conn.close()

    # 4. Enviar os dados para o ficheiro inicio.html com o nome "inicio"
    return templates.TemplateResponse(
        request=request,
        name="inicio.html",
        context={"inicio": dados},
    )