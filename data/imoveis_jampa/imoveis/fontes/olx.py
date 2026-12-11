"""Coletor da OLX (páginas públicas de busca).

A OLX mostra 50 anúncios por página e no máximo 100 páginas por busca.
Quando uma busca passa de 5.000 anúncios, ela é dividida em faixas de preço
até que cada faixa caiba nesse limite.
"""
import json
import random
import re
import time
from datetime import datetime

from curl_cffi import requests

from .. import normalizar as norm
from ..config import CIDADE, PAUSA_MAX, PAUSA_MIN

FONTE = "olx"
BASE = "https://www.olx.com.br/imoveis/{finalidade}/{categoria}/estado-pb/paraiba/joao-pessoa"
CATEGORIAS = ["apartamentos", "casas"]
POR_PAGINA = 50
MAX_PAGINAS = 100
LIMITE_BUSCA = POR_PAGINA * MAX_PAGINAS
PRECO_TETO = {"venda": 100_000_000, "aluguel": 1_000_000}

_PUSH = re.compile(r'self\.__next_f\.push\(\[1,"((?:[^"\\]|\\.)*)"\]\)')


class Bloqueado(Exception):
    pass


class ClienteOLX:
    def __init__(self, log=print):
        self.sessao = requests.Session(impersonate="chrome")
        self.log = log

    def baixar(self, url, params):
        espera = 20
        for tentativa in range(5):
            time.sleep(random.uniform(PAUSA_MIN, PAUSA_MAX))
            try:
                r = self.sessao.get(url, params=params, timeout=40)
            except Exception as e:  # erro de rede
                self.log(f"  rede: {e}; nova tentativa em {espera}s")
                time.sleep(espera)
                espera *= 2
                continue
            if r.status_code == 200 and "__next_f" in r.text:
                return r.text
            self.log(f"  HTTP {r.status_code}; nova tentativa em {espera}s")
            time.sleep(espera)
            espera *= 2
        raise Bloqueado(f"OLX não respondeu após várias tentativas: {url} {params}")

    def pagina(self, finalidade, categoria, pagina=1, preco_min=None, preco_max=None):
        params = {}
        if pagina > 1:
            params["o"] = pagina
        if preco_min is not None:
            params["ps"] = int(preco_min)
        if preco_max is not None:
            params["pe"] = int(preco_max)
        html = self.baixar(BASE.format(finalidade=finalidade, categoria=categoria), params)
        return extrair_dados(html)


def extrair_dados(html):
    """Os anúncios vêm num bloco JSON embutido na página (React Server Components)."""
    texto = "".join(json.loads('"' + c + '"') for c in _PUSH.findall(html))
    i = texto.find('{"ads":[')
    if i < 0:
        return {"ads": [], "totalOfAds": 0}
    dados, _ = json.JSONDecoder().raw_decode(texto, i)
    return dados


def converter(ad, finalidade):
    """Transforma um anúncio cru da OLX no formato do banco."""
    if not ad.get("listId"):
        return None
    local = ad.get("locationDetails") or {}
    if norm.sem_acento(local.get("municipality") or "").lower() != norm.sem_acento(CIDADE).lower():
        return None  # a OLX às vezes "expande" a busca para cidades vizinhas
    props = {p.get("name"): p.get("value") for p in ad.get("properties") or []}
    tipo_original = props.get("real_estate_type") or ad.get("category")
    preco = norm.dinheiro(ad.get("price") or ad.get("priceValue"))
    area = norm.inteiro(props.get("size"))
    publicado = ad.get("date")
    return {
        "fonte": FONTE,
        "id_anuncio": str(ad["listId"]),
        "finalidade": finalidade,
        "tipo": norm.tipo_imovel(tipo_original, ad.get("category")),
        "tipo_original": tipo_original,
        "titulo": ad.get("subject"),
        "bairro": norm.bairro(local.get("neighbourhood")),
        "bairro_original": local.get("neighbourhood"),
        "cidade": local.get("municipality"),
        "uf": local.get("uf"),
        "preco": preco or None,
        "condominio": norm.dinheiro(props.get("condominio")),
        "iptu": norm.dinheiro(props.get("iptu")),
        "area_m2": area,
        "preco_m2": round(preco / area, 2) if preco and area else None,
        "quartos": norm.inteiro(props.get("rooms")),
        "banheiros": norm.inteiro(props.get("bathrooms")),
        "vagas": norm.inteiro(props.get("garage_spaces")),
        "anunciante_profissional": int(bool(ad.get("professionalAd"))),
        "url": ad.get("url"),
        "publicado_em": datetime.fromtimestamp(publicado).isoformat(timespec="seconds")
        if isinstance(publicado, (int, float)) else None,
    }


def faixas_de_preco(cliente, finalidade, categoria, lo, hi):
    """Divide [lo, hi] até cada faixa ter no máximo LIMITE_BUSCA anúncios."""
    dados = cliente.pagina(finalidade, categoria, 1, lo, hi)
    total = dados.get("totalOfAds") or 0
    if total <= LIMITE_BUSCA or hi - lo < 1_000:
        yield lo, hi, total, dados
        return
    meio = int((max(lo, 1) * hi) ** 0.5) if hi / max(lo, 1) > 4 else (lo + hi) // 2
    yield from faixas_de_preco(cliente, finalidade, categoria, lo, meio)
    yield from faixas_de_preco(cliente, finalidade, categoria, meio + 1, hi)


def coletar(finalidade, salvar, log=print, max_paginas=None):
    """Percorre todas as páginas e chama salvar(lista_de_anuncios) a cada página.

    Devolve 'ok' ou 'parcial' (se a OLX bloquear no meio do caminho).
    """
    cliente = ClienteOLX(log)
    vistos = set()
    try:
        for categoria in CATEGORIAS:
            for lo, hi, total, primeira in faixas_de_preco(
                cliente, finalidade, categoria, 0, PRECO_TETO[finalidade]
            ):
                paginas = min(MAX_PAGINAS, -(-total // POR_PAGINA))
                if max_paginas:
                    paginas = min(paginas, max_paginas)
                log(f"[olx {finalidade}/{categoria}] R$ {lo:,}–{hi:,}: {total} anúncios, {paginas} páginas")
                for p in range(1, paginas + 1):
                    dados = primeira if p == 1 else cliente.pagina(finalidade, categoria, p, lo, hi)
                    lote = []
                    for ad in dados.get("ads", []):
                        a = converter(ad, finalidade)
                        if a and a["id_anuncio"] not in vistos:
                            vistos.add(a["id_anuncio"])
                            lote.append(a)
                    salvar(lote)
                    if p % 10 == 0:
                        log(f"   página {p}/{paginas} · {len(vistos)} anúncios únicos até agora")
                    if not dados.get("ads"):
                        break
    except Bloqueado as e:
        log(f"!! {e}")
        return "parcial"
    return "ok"
