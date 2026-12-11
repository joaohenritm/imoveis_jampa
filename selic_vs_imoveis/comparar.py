"""Tesouro Selic x imóvel residencial em João Pessoa: quanto rendeu cada um em 10 anos.

Uso:
    python comparar.py              # baixa os dados (FipeZAP + Banco Central) e recalcula
    python comparar.py --offline    # usa os arquivos já baixados em dados/

Gera resultados.json (lido pelo relatório) e resultados.xlsx.

Fontes:
- Índice FipeZAP (Fipe/ZAP), série histórica mensal: preço pedido de venda e de aluguel por m².
  João Pessoa: venda desde jan/2018, aluguel desde jan/2022.
  Antes disso usamos uma série de apoio (ver PONTE_* abaixo).
- Banco Central (SGS): 4390 Selic acumulada no mês, 433 IPCA, 7478 IPCA-15 (mês do IPCA ainda não divulgado).
"""
import argparse
import json
import sys
from datetime import date
from pathlib import Path

import pandas as pd

AQUI = Path(__file__).resolve().parent
DADOS = AQUI / "dados"
URL_FIPEZAP = "https://downloads.fipe.org.br/indices/fipezap/fipezap-serieshistoricas.xlsx"
URL_SGS = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{}/dados?formato=json&dataInicial=01/01/2015"

# ---- Premissas --------------------------------------------------------------------------
AREA_M2 = 70                 # apartamento típico usado como exemplo
ITBI = 0.03                  # João Pessoa
ESCRITURA_REGISTRO = 0.015   # cartório + registro (aprox.)
CORRETAGEM_VENDA = 0.06
VACANCIA = 1 / 12            # um mês vazio por ano
ADMINISTRACAO = 0.10         # taxa da imobiliária sobre o aluguel recebido
MANUTENCAO_AA = 0.005        # reserva para reparos/IPTU e condomínio em vacância, % do valor do imóvel ao ano
IR_ALUGUEL = 0.275           # carnê-leão na alíquota marginal de quem já tem salário
IR_GANHO_CAPITAL = 0.15      # com fator de redução FR2 (Lei 11.196/05)
CUSTODIA_B3_AA = 0.0025      # média do período (0,30% até 2019, 0,25%, depois 0,20%)
IR_TESOURO = 0.15            # mais de 720 dias

# Lacunas do FipeZAP João Pessoa: copiamos a variação de outra série no período sem dado
PONTE_VENDA = ["Recife", "Salvador", "Fortaleza"]   # capitais do Nordeste com série em 2016-17
PONTE_ALUGUEL = ["Índice FipeZAP"]                  # índice nacional (50 cidades)


def baixar(offline):
    DADOS.mkdir(exist_ok=True)
    if offline:
        return
    from curl_cffi import requests
    r = requests.get(URL_FIPEZAP, impersonate="chrome", timeout=120)
    r.raise_for_status()
    (DADOS / "fipezap.xlsx").write_bytes(r.content)
    for cod in (4390, 433, 7478):
        r = requests.get(URL_SGS.format(cod), timeout=60)
        r.raise_for_status()
        (DADOS / f"sgs_{cod}.json").write_text(r.text, encoding="utf-8")


def sgs(cod):
    df = pd.DataFrame(json.loads((DADOS / f"sgs_{cod}.json").read_text(encoding="utf-8")))
    return pd.Series(df.valor.astype(float).values / 100, index=pd.to_datetime(df.data, dayfirst=True))


def fipezap():
    x = pd.ExcelFile(DADOS / "fipezap.xlsx")

    def aba(trecho):
        nome = next(n for n in x.sheet_names if _ascii(n) == _ascii(trecho))
        df = pd.read_excel(x, nome, header=None).iloc[4:]
        df = df[pd.to_datetime(df[1], errors="coerce").notna()]
        col = lambda c: pd.to_numeric(df[c], errors="coerce").set_axis(pd.to_datetime(df[1]))
        return {"venda": col(2), "venda_m2": col(17), "aluguel": col(22), "aluguel_m2": col(37), "yield": col(42)}

    return {n: aba(n) for n in ["João Pessoa", *PONTE_VENDA, *PONTE_ALUGUEL]}


def _ascii(s):
    """Só as letras ASCII, minúsculas: 'João Pessoa' e 'Jo?o Pessoa' viram 'jopessoa'."""
    return "".join(c for c in s.lower() if "a" <= c <= "z")


def emendar(alvo, apoios):
    """Estende a série 'alvo' para trás com a variação média mensal das séries de apoio."""
    alvo = alvo.dropna()
    var = pd.concat([s.dropna().pct_change() for s in apoios], axis=1, sort=True).mean(axis=1)
    inicio = alvo.index[0]
    s = alvo.copy()
    for d in sorted(var.index[var.index < inicio], reverse=True):
        prox = s.index[0]
        s.loc[d] = s.loc[prox] / (1 + var.loc[prox])
        s = s.sort_index()
    return s, inicio


def simular(f, selic, ipca, inicio, fim, area=AREA_M2):
    """Compra no fim do mês 'inicio' e vende no fim do mês 'fim'. Retorna os dois patrimônios mês a mês."""
    jp = f["João Pessoa"]
    venda, venda_ini_real = emendar(jp["venda"], [f[n]["venda"] for n in PONTE_VENDA])
    aluguel_idx, aluguel_ini_real = emendar(jp["aluguel"], [f[n]["aluguel"] for n in PONTE_ALUGUEL])
    aluguel_idx = aluguel_idx.reindex(venda.index).ffill()   # último mês sem aluguel publicado repete o anterior

    # preço em R$/m², ancorado no primeiro mês com dado real de João Pessoa
    m2_venda = venda / venda[venda_ini_real] * jp["venda_m2"][venda_ini_real]
    # aluguel: rental yield oficial do FipeZAP x preço (é menor que dividir os dois R$/m² médios, por isso
    # é a escolha conservadora). Antes de 2022, o aluguel recua com o índice de apoio.
    rent_yield = jp["yield"].reindex(venda.index).ffill()
    m2_aluguel = rent_yield * m2_venda
    ancora = m2_aluguel[aluguel_ini_real]
    antes = m2_aluguel.index < aluguel_ini_real
    m2_aluguel[antes] = aluguel_idx[antes] / aluguel_idx[aluguel_ini_real] * ancora

    meses = pd.date_range(inicio, fim, freq="MS")
    preco0 = m2_venda[inicio] * area
    custo_compra = preco0 * (ITBI + ESCRITURA_REGISTRO)
    capital = preco0 + custo_compra

    # Tesouro Selic. Bruto: mesmo valor do imóvel, sem custo algum (comparação pura de índices).
    # Líquido: o mesmo dinheiro que a compra exigiu (preço + ITBI + cartório), com custódia e IR.
    tes_bruto = preco0
    tes_liq = capital
    # caixa dos aluguéis reinvestidos no Tesouro Selic
    caixa_bruto = caixa_liq = 0.0
    aportes_liq = 0.0
    linhas = []
    for d in meses[1:]:
        r = selic[d]
        cust = CUSTODIA_B3_AA / 12
        tes_bruto *= 1 + r
        tes_liq *= (1 + r) * (1 - cust)
        aluguel_mes = m2_aluguel[d] * area
        valor_imovel = m2_venda[d] * area
        recebido = aluguel_mes * (1 - VACANCIA)
        admin = recebido * ADMINISTRACAO
        ir = (recebido - admin) * IR_ALUGUEL
        manut = valor_imovel * MANUTENCAO_AA / 12
        liquido = recebido - admin - ir - manut
        caixa_bruto = caixa_bruto * (1 + r) + aluguel_mes
        caixa_liq = caixa_liq * (1 + r) * (1 - cust) + liquido
        aportes_liq += liquido
        linhas.append(dict(mes=d, selic=r, ipca=ipca.get(d), m2_venda=m2_venda[d], m2_aluguel=m2_aluguel[d],
                           valor_imovel=valor_imovel, aluguel_mes=aluguel_mes, aluguel_liquido=liquido,
                           tesouro_bruto=tes_bruto, tesouro_liquido_antes_ir=tes_liq,
                           imovel_bruto=valor_imovel + caixa_bruto, caixa_alugueis_liq=caixa_liq,
                           dado_real_venda=d >= venda_ini_real, dado_real_aluguel=d >= aluguel_ini_real))
    hist = pd.DataFrame(linhas).set_index("mes")

    n = len(meses) - 1
    venda_final = m2_venda[fim] * area
    corretagem = venda_final * CORRETAGEM_VENDA
    fr2 = 1 / 1.0035 ** n
    ganho = max(0.0, venda_final - corretagem - capital)
    ir_ganho = ganho * fr2 * IR_GANHO_CAPITAL
    ir_caixa = max(0.0, caixa_liq - aportes_liq) * IR_TESOURO
    imovel_liq = venda_final - corretagem - ir_ganho + caixa_liq - ir_caixa
    ir_tes = max(0.0, tes_liq - capital) * IR_TESOURO
    tesouro_liq = tes_liq - ir_tes

    inflacao = (1 + ipca[(ipca.index > meses[0]) & (ipca.index <= meses[-1])]).prod() - 1
    anos = n / 12
    aa = lambda total: (1 + total) ** (1 / anos) - 1
    res = dict(
        inicio=meses[0].strftime("%Y-%m"), fim=meses[-1].strftime("%Y-%m"), meses=n,
        usa_ponte_venda=bool(meses[0] < venda_ini_real), usa_ponte_aluguel=bool(meses[0] < aluguel_ini_real),
        area=area, preco_compra=preco0, custo_compra=custo_compra, capital=capital,
        m2_inicio=m2_venda[inicio], m2_fim=m2_venda[fim],
        aluguel_inicio=m2_aluguel[meses[1]] * area, aluguel_fim=m2_aluguel[fim] * area,
        valorizacao=venda_final / preco0 - 1, venda_final=venda_final,
        alugueis_brutos_soma=float(hist.aluguel_mes.sum()), alugueis_liquidos_soma=aportes_liq,
        selic_acum=tes_bruto / preco0 - 1, inflacao=inflacao,
        imovel_bruto=float(hist.imovel_bruto.iloc[-1]), tesouro_bruto=tes_bruto,
        corretagem=corretagem, ir_ganho_capital=ir_ganho, fr2=fr2, ir_caixa_alugueis=ir_caixa,
        caixa_alugueis_final=caixa_liq, imovel_liquido=imovel_liq, ir_tesouro=ir_tes, tesouro_liquido=tesouro_liq,
        # sem vender: imóvel avaliado a mercado, sem corretagem nem IR de ganho
        imovel_sem_vender=venda_final + caixa_liq - ir_caixa,
    )
    for k in ("imovel_bruto", "tesouro_bruto", "imovel_liquido", "tesouro_liquido", "imovel_sem_vender"):
        base = preco0 if k.endswith("bruto") else capital
        tot = res[k] / base - 1
        res[k + "_ret"] = tot
        res[k + "_aa"] = aa(tot)
        res[k + "_real"] = (1 + tot) / (1 + inflacao) - 1
    # rentabilidade do aluguel no início (bruta, ao ano)
    res["yield_inicial_aa"] = res["aluguel_inicio"] * 12 / preco0
    res["yield_final_aa"] = res["aluguel_fim"] * 12 / venda_final
    return res, hist


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true")
    args = ap.parse_args()
    baixar(args.offline)

    f = fipezap()
    selic = sgs(4390)
    ipca = sgs(433)
    ipca15 = sgs(7478)
    for d in ipca15.index.difference(ipca.index):   # meses em que o IPCA ainda não saiu
        ipca.loc[d] = ipca15[d]
    ipca = ipca.sort_index()

    fim = f["João Pessoa"]["venda"].dropna().index[-1]
    inicio = fim - pd.DateOffset(years=10)
    principal, hist = simular(f, selic, ipca, inicio, fim)

    # janelas alternativas: todas as datas de início possíveis (para ver se a conclusão depende do ponto de partida)
    janelas = []
    for ini in pd.date_range("2016-01-01", fim - pd.DateOffset(years=3), freq="6MS"):
        r, _ = simular(f, selic, ipca, ini, fim)
        janelas.append({k: r[k] for k in ("inicio", "fim", "meses", "usa_ponte_venda", "usa_ponte_aluguel",
                                          "imovel_bruto_aa", "tesouro_bruto_aa", "imovel_liquido_aa",
                                          "tesouro_liquido_aa", "imovel_sem_vender_aa", "valorizacao")})

    # sensibilidade: o que muda o resultado líquido de 10 anos
    g = globals()
    cenarios = [
        ("Premissas do relatório", {}),
        ("Administra o imóvel sozinho (sem taxa de 10%)", {"ADMINISTRACAO": 0.0}),
        ("IR do aluguel a 15% em vez de 27,5%", {"IR_ALUGUEL": 0.15}),
        ("Isento de IR na venda (imóvel único até R$ 440 mil ou recompra em 180 dias)", {"IR_GANHO_CAPITAL": 0.0}),
        ("Vacância de 2 meses por ano", {"VACANCIA": 2 / 12}),
        ("Manutenção de 1% do valor ao ano", {"MANUTENCAO_AA": 0.01}),
        ("Preço em 2016–17 igual ao do Brasil (em vez das capitais do NE)", {"PONTE_VENDA": ["Índice FipeZAP"]}),
    ]
    sens = []
    for nome, mud in cenarios:
        velho = {k: g[k] for k in mud}
        g.update(mud)
        r, _ = simular(f, selic, ipca, inicio, fim)   # f já tem a aba nacional (é a ponte do aluguel)
        g.update(velho)
        sens.append(dict(cenario=nome, imovel_aa=r["imovel_liquido_aa"], tesouro_aa=r["tesouro_liquido_aa"],
                         imovel_final=r["imovel_liquido"], tesouro_final=r["tesouro_liquido"]))

    # valorização ano a ano em João Pessoa x Selic x IPCA
    venda_jp, ini_real = emendar(f["João Pessoa"]["venda"], [f[n]["venda"] for n in PONTE_VENDA])
    anual = []
    for ano in range(inicio.year + 1, fim.year + 1):
        a, b = pd.Timestamp(f"{ano - 1}-12-01"), min(pd.Timestamp(f"{ano}-12-01"), fim)
        msk = lambda s: s[(s.index > a) & (s.index <= b)]
        rotulo = str(ano) if b.month == 12 else f"{ano} (até {b.month:02d})"
        anual.append(dict(ano=rotulo, ate=b.strftime("%Y-%m"), imovel=venda_jp[b] / venda_jp[a] - 1,
                          selic=(1 + msk(selic)).prod() - 1, ipca=(1 + msk(ipca)).prod() - 1,
                          estimado=bool(a < ini_real)))

    serie = hist.reset_index()
    serie["mes"] = serie.mes.dt.strftime("%Y-%m")
    saida = dict(gerado=date.today().isoformat(), principal=principal, janelas=janelas, anual=anual, sensibilidade=sens,
                 serie=serie[["mes", "m2_venda", "m2_aluguel", "valor_imovel", "aluguel_mes", "imovel_bruto",
                              "tesouro_bruto", "dado_real_venda", "dado_real_aluguel"]].to_dict("records"),
                 premissas={k: v for k, v in globals().items() if k.isupper() and not k.startswith("URL")
                            and k not in ("AQUI", "DADOS")},
                 selic_meta_atual=None)
    (AQUI / "resultados.json").write_text(json.dumps(saida, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    # um arquivo por tabela do relatório, cada um com o código que o gerou
    p = principal
    nomes = {"imovel_liquido": "Imóvel, vendido no fim (líquido)",
             "imovel_sem_vender": "Imóvel, sem vender (líquido)",
             "tesouro_liquido": "Tesouro Selic, resgatado no fim (líquido)",
             "imovel_bruto": "Imóvel: valorização + aluguéis (bruto)",
             "tesouro_bruto": "Selic acumulada (bruto)"}
    resumo = [dict(id=k, estrategia=v, valor_inicial=p["preco_compra"] if k.endswith("bruto") else p["capital"],
                   valor_final=p[k], retorno_total=p[k + "_ret"], retorno_aa=p[k + "_aa"], ganho_real=p[k + "_real"])
              for k, v in nomes.items()]
    premissas_tab = [
        ("Imóvel de exemplo", f"{AREA_M2} m², preço médio do m² do FipeZAP"),
        ("ITBI + cartório e registro", f"{ITBI:.0%} + {ESCRITURA_REGISTRO:.1%} do preço, pagos na compra"),
        ("Corretagem na venda", f"{CORRETAGEM_VENDA:.0%} do preço de venda"),
        ("Vacância", "1 mês sem inquilino por ano"),
        ("Administração", f"{ADMINISTRACAO:.0%} do aluguel recebido"),
        ("Manutenção e custos em vacância", f"{MANUTENCAO_AA:.1%} do valor do imóvel por ano"),
        ("IR sobre o aluguel", f"{IR_ALUGUEL:.1%} (carnê-leão de quem já tem salário)"),
        ("IR sobre o lucro na venda", "15%, com o redutor FR2 da Lei 11.196/05 (corretagem e custos de compra abatidos)"),
        ("Aluguéis recebidos", "reinvestidos no Tesouro Selic no mês em que entram"),
        ("Custódia da B3 no Tesouro Selic", f"{CUSTODIA_B3_AA:.2%} ao ano (média do período)"),
        ("IR do Tesouro Selic", "15% sobre o rendimento (mais de 2 anos)"),
        ("Preço de venda 2016–2017", "variação média de Recife, Salvador e Fortaleza (FipeZAP de João Pessoa começa em jan/2018)"),
        ("Aluguel 2016–2021", "variação do FipeZAP nacional de aluguel (o de João Pessoa começa em jan/2022)"),
    ]
    tabelas = {
        "resumo": resumo,
        "principal": [p],
        "serie": saida["serie"],
        "anual": anual,
        "janelas": janelas,
        "sensibilidade": sens,
        "premissas": [dict(premissa=a, valor=b) for a, b in premissas_tab],
    }
    meta = [{"label": "comparar.py", "value": Path(__file__).read_text(encoding="utf-8"), "type": "code", "lang": "python"},
            {"label": "Entrada", "value": "Índice FipeZAP, séries históricas (downloads.fipe.org.br); Banco Central, "
                                          "séries SGS 4390 (Selic no mês), 433 (IPCA) e 7478 (IPCA-15)"},
            {"label": "Gerado em", "value": date.today().isoformat()}]
    (AQUI / "saida").mkdir(exist_ok=True)
    for nome, rows in tabelas.items():
        (AQUI / "saida" / f"{nome}.json").write_text(
            json.dumps({"rows": rows, "meta": meta}, ensure_ascii=False, default=float), encoding="utf-8")

    with pd.ExcelWriter(AQUI / "resultados.xlsx") as w:
        pd.DataFrame([principal]).T.rename(columns={0: "valor"}).to_excel(w, sheet_name="Resumo 10 anos")
        hist.to_excel(w, sheet_name="Mês a mês")
        pd.DataFrame(anual).to_excel(w, sheet_name="Ano a ano", index=False)
        pd.DataFrame(janelas).to_excel(w, sheet_name="Outras datas de início", index=False)
        pd.DataFrame(sens).to_excel(w, sheet_name="Sensibilidade", index=False)

    p = principal
    print(f"Período {p['inicio']} → {p['fim']} ({p['meses']} meses)")
    print(f"Imóvel {p['area']} m²: R$ {p['preco_compra']:,.0f} → R$ {p['venda_final']:,.0f} (valorização {p['valorizacao']:.1%})")
    print(f"Aluguel: R$ {p['aluguel_inicio']:,.0f} → R$ {p['aluguel_fim']:,.0f}/mês; yield {p['yield_inicial_aa']:.1%} → {p['yield_final_aa']:.1%}")
    print(f"Selic acumulada {p['selic_acum']:.1%} | IPCA {p['inflacao']:.1%}")
    for k in ("imovel_bruto", "tesouro_bruto", "imovel_liquido", "imovel_sem_vender", "tesouro_liquido"):
        print(f"  {k:18} R$ {p[k]:>12,.0f}  total {p[k+'_ret']:7.1%}  a.a. {p[k+'_aa']:6.2%}  real {p[k+'_real']:7.1%}")
    print()
    for j in janelas:
        print(f"  início {j['inicio']}: imóvel líq {j['imovel_liquido_aa']:6.2%} a.a. | Tesouro líq {j['tesouro_liquido_aa']:6.2%} a.a. | bruto {j['imovel_bruto_aa']:6.2%} x {j['tesouro_bruto_aa']:6.2%}")
    print()
    for s in sens:
        print(f"  {s['cenario'][:60]:60} imóvel {s['imovel_aa']:6.2%}  Tesouro {s['tesouro_aa']:6.2%}")
    print()
    for a in anual:
        print(f"  {a['ano']}{'*' if a['estimado'] else ' '}: imóvel {a['imovel']:6.1%}  Selic {a['selic']:6.1%}  IPCA {a['ipca']:6.1%}")


if __name__ == "__main__":
    main()
