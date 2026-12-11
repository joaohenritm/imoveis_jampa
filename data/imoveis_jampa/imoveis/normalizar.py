"""Funções para limpar textos e números vindos dos anúncios."""
import re
import unicodedata

from .config import ALIASES_BAIRRO

MINUSCULAS = {"de", "da", "do", "das", "dos", "e"}


def sem_acento(texto):
    return "".join(
        c for c in unicodedata.normalize("NFD", texto) if unicodedata.category(c) != "Mn"
    )


def bairro(nome):
    if not nome:
        return None
    nome = re.sub(r"\s+", " ", str(nome)).strip(" -,")
    chave = sem_acento(nome).lower()
    if chave in ALIASES_BAIRRO:
        return ALIASES_BAIRRO[chave]
    palavras = nome.lower().split(" ")
    return " ".join(
        p if (i > 0 and p in MINUSCULAS) else p[:1].upper() + p[1:]
        for i, p in enumerate(palavras)
    )


def dinheiro(texto):
    """'R$ 1.250.000' -> 1250000.0"""
    if texto is None:
        return None
    if isinstance(texto, (int, float)):
        return float(texto)
    digitos = re.sub(r"[^\d,]", "", str(texto)).replace(",", ".")
    try:
        return float(digitos) if digitos else None
    except ValueError:
        return None


def inteiro(texto):
    """'5 ou mais' -> 5, '120m²' -> 120"""
    if texto is None:
        return None
    m = re.search(r"\d+", str(texto).replace(".", ""))
    return int(m.group()) if m else None


def tipo_imovel(texto, categoria=""):
    t = sem_acento(f"{texto or ''} {categoria or ''}").lower()
    if "cobertura" in t:
        return "cobertura"
    if any(k in t for k in ("kitnet", "kitinete", "kitchenette", "flat", "loft", "studio", "estudio")):
        return "kitnet/flat"
    if "casa" in t or "sobrado" in t:
        return "casa"
    if "apartamento" in t:
        return "apartamento"
    return "outro"
