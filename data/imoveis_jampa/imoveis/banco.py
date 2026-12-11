"""Banco SQLite: anúncios, coletas e histórico de preços."""
import sqlite3
from datetime import datetime

from .config import ARQUIVO_BANCO, PASTA_DADOS

ESQUEMA = """
CREATE TABLE IF NOT EXISTS coletas (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    fonte           TEXT NOT NULL,
    finalidade      TEXT NOT NULL,          -- venda | aluguel
    iniciada_em     TEXT NOT NULL,
    finalizada_em   TEXT,
    anuncios        INTEGER DEFAULT 0,
    status          TEXT DEFAULT 'em andamento'  -- ok | parcial | erro
);

CREATE TABLE IF NOT EXISTS anuncios (
    fonte               TEXT NOT NULL,
    id_anuncio          TEXT NOT NULL,
    finalidade          TEXT NOT NULL,
    tipo                TEXT,           -- apartamento, casa, cobertura, kitnet/flat, outro
    tipo_original       TEXT,
    titulo              TEXT,
    bairro              TEXT,           -- normalizado
    bairro_original     TEXT,
    cidade              TEXT,
    uf                  TEXT,
    preco               REAL,
    condominio          REAL,
    iptu                REAL,
    area_m2             REAL,
    preco_m2            REAL,
    quartos             INTEGER,
    banheiros           INTEGER,
    vagas               INTEGER,
    anunciante_profissional INTEGER,
    url                 TEXT,
    publicado_em        TEXT,
    primeira_coleta_em  TEXT,
    ultima_coleta_em    TEXT,
    ultima_coleta_id    INTEGER,
    PRIMARY KEY (fonte, id_anuncio)
);

CREATE TABLE IF NOT EXISTS historico_precos (
    fonte       TEXT NOT NULL,
    id_anuncio  TEXT NOT NULL,
    coleta_id   INTEGER NOT NULL,
    data        TEXT NOT NULL,
    preco       REAL,
    condominio  REAL,
    PRIMARY KEY (fonte, id_anuncio, coleta_id)
);

CREATE INDEX IF NOT EXISTS ix_anuncios_bairro ON anuncios (finalidade, bairro);
CREATE INDEX IF NOT EXISTS ix_anuncios_coleta ON anuncios (ultima_coleta_id);
"""

CAMPOS = [
    "fonte", "id_anuncio", "finalidade", "tipo", "tipo_original", "titulo", "bairro",
    "bairro_original", "cidade", "uf", "preco", "condominio", "iptu", "area_m2", "preco_m2",
    "quartos", "banheiros", "vagas", "anunciante_profissional", "url", "publicado_em",
]


def agora():
    return datetime.now().isoformat(timespec="seconds")


def conectar():
    PASTA_DADOS.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(ARQUIVO_BANCO)
    con.executescript(ESQUEMA)
    return con


def abrir_coleta(con, fonte, finalidade):
    cur = con.execute(
        "INSERT INTO coletas (fonte, finalidade, iniciada_em) VALUES (?, ?, ?)",
        (fonte, finalidade, agora()),
    )
    con.commit()
    return cur.lastrowid


def fechar_coleta(con, coleta_id, status):
    n = con.execute(
        "SELECT COUNT(*) FROM anuncios WHERE ultima_coleta_id = ?", (coleta_id,)
    ).fetchone()[0]
    con.execute(
        "UPDATE coletas SET finalizada_em = ?, anuncios = ?, status = ? WHERE id = ?",
        (agora(), n, status, coleta_id),
    )
    con.commit()
    return n


def salvar_anuncios(con, coleta_id, anuncios):
    """Insere ou atualiza anúncios e registra o preço desta coleta no histórico."""
    data = agora()
    cols = ", ".join(CAMPOS)
    marcadores = ", ".join("?" for _ in CAMPOS)
    atualiza = ", ".join(f"{c} = excluded.{c}" for c in CAMPOS[2:])
    sql = f"""
        INSERT INTO anuncios ({cols}, primeira_coleta_em, ultima_coleta_em, ultima_coleta_id)
        VALUES ({marcadores}, ?, ?, ?)
        ON CONFLICT (fonte, id_anuncio) DO UPDATE SET {atualiza},
            ultima_coleta_em = excluded.ultima_coleta_em,
            ultima_coleta_id = excluded.ultima_coleta_id
    """
    for a in anuncios:
        con.execute(sql, [a.get(c) for c in CAMPOS] + [data, data, coleta_id])
        con.execute(
            "INSERT OR REPLACE INTO historico_precos VALUES (?, ?, ?, ?, ?, ?)",
            (a["fonte"], a["id_anuncio"], coleta_id, data, a.get("preco"), a.get("condominio")),
        )
    con.commit()
