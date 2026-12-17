"""Código partilhado pelos portais: ligação à base de dados e templates."""
from contextlib import contextmanager

import mysql.connector
from fastapi.templating import Jinja2Templates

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


@contextmanager
def ligar():
    """Abre a ligação, entrega o cursor e fecha tudo no fim.

    Se correr bem, grava (commit). Se houver um erro a meio, desfaz tudo
    (rollback), para nunca ficar metade de uma operação guardada.
    """
    conn = mysql.connector.connect(**DB_CONFIG)
    cursor = conn.cursor(dictionary=True)
    try:
        yield cursor
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        conn.close()
