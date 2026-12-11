"""Coleta anúncios de imóveis de João Pessoa e gera o relatório.

Uso:
    python coletar.py                  # coleta venda e aluguel e gera o relatório
    python coletar.py --so-relatorio   # só refaz o relatório com o que já está no banco
    python coletar.py --finalidade aluguel
    python coletar.py --teste          # coleta só 2 páginas por busca (para conferir se funciona)
"""
import argparse
import sys
from datetime import datetime

from imoveis import banco
from imoveis.fontes import FONTES


def log(msg):
    linha = f"{datetime.now():%H:%M:%S} {msg}"
    print(linha, flush=True)


def coletar(finalidades, fontes, max_paginas=None):
    con = banco.conectar()
    for nome in fontes:
        fonte = FONTES[nome]
        for finalidade in finalidades:
            coleta_id = banco.abrir_coleta(con, nome, finalidade)
            log(f"== {nome} · {finalidade} (coleta {coleta_id}) ==")
            try:
                status = fonte.coletar(
                    finalidade,
                    lambda lote: banco.salvar_anuncios(con, coleta_id, lote),
                    log=log,
                    max_paginas=max_paginas,
                )
            except Exception as e:
                log(f"!! erro: {e!r}")
                status = "erro"
            if max_paginas and status == "ok":
                status = "teste"
            n = banco.fechar_coleta(con, coleta_id, status)
            log(f"== {nome} · {finalidade}: {n} anúncios salvos (status: {status}) ==")
    con.close()


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--finalidade", choices=["venda", "aluguel"], help="coletar só uma finalidade")
    ap.add_argument("--fonte", choices=sorted(FONTES), help="coletar só uma fonte")
    ap.add_argument("--so-relatorio", action="store_true", help="não coleta, só gera o relatório")
    ap.add_argument("--teste", action="store_true", help="coleta só 2 páginas por busca")
    args = ap.parse_args()

    if not args.so_relatorio:
        finalidades = [args.finalidade] if args.finalidade else ["venda", "aluguel"]
        fontes = [args.fonte] if args.fonte else list(FONTES)
        coletar(finalidades, fontes, max_paginas=2 if args.teste else None)

    from imoveis import insights, investimento, relatorio
    html, xlsx = relatorio.gerar(log=log)
    log(f"Relatório HTML:  {html}")
    log(f"Relatório Excel: {xlsx}")
    log(f"Insights + mapa: {insights.gerar(log=log)}")
    log(f"Investimento:    {investimento.gerar(log=log)}")


if __name__ == "__main__":
    main()
