"""Relatório de insights do mercado imobiliário de João Pessoa (HTML com mapa e gráficos)."""
import json
from datetime import datetime
from pathlib import Path

import pandas as pd

from . import banco, tema
from .config import MIN_ANUNCIOS_BAIRRO, PASTA_RELATORIOS, REGIOES
from .relatorio import brl, carregar, limpar, num

GEOJSON = Path(__file__).resolve().parent / "geo" / "bairros_joao_pessoa.geojson"
REGIAO_DE = {b: r for r, bs in REGIOES.items() for b in bs}
ORDEM_REGIOES = list(REGIOES) + ["Outros"]
TIPOS = ["apartamento", "casa", "cobertura", "kitnet/flat"]

FAIXAS = {
    "venda": ([0, 150e3, 250e3, 400e3, 600e3, 1e6, 2e6, float("inf")],
              ["até 150 mil", "150–250 mil", "250–400 mil", "400–600 mil", "600 mil–1 mi", "1–2 mi", "acima de 2 mi"]),
    "aluguel": ([0, 1000, 1500, 2000, 3000, 5000, 8000, float("inf")],
                ["até 1 mil", "1–1,5 mil", "1,5–2 mil", "2–3 mil", "3–5 mil", "5–8 mil", "acima de 8 mil"]),
}
FAIXAS_AREA = ([0, 40, 60, 80, 120, 200, float("inf")],
               ["até 40 m²", "40–60 m²", "60–80 m²", "80–120 m²", "120–200 m²", "acima de 200 m²"])


def _r(v, c=2):
    return None if v is None or pd.isna(v) else round(float(v), c)


def agregados(d):
    return {
        "n": int(len(d)),
        "preco_medio": _r(d["preco"].mean()), "preco_mediano": _r(d["preco"].median()),
        "m2_medio": _r(d["preco_m2"].mean()), "m2_mediano": _r(d["preco_m2"].median()),
        "m2_p25": _r(d["preco_m2"].quantile(.25)), "m2_p75": _r(d["preco_m2"].quantile(.75)),
        "area_media": _r(d["area_m2"].mean()),
        "condominio": _r(d.loc[d["condominio"].between(50, 8000), "condominio"].mean()),
    }


def por_grupo(df, coluna, minimo=1):
    saida = {}
    for fin in ("venda", "aluguel"):
        d = df[df["finalidade"] == fin]
        for nome, g in d.groupby(coluna):
            if len(g) >= minimo:
                saida.setdefault(nome, {})[fin] = agregados(g)
    return saida


def rentab(v, a):
    if v and a and v.get("m2_medio") and a.get("m2_medio"):
        return round(a["m2_medio"] * 12 / v["m2_medio"] * 100, 2)
    return None


def distribuicao(d, coluna, cortes, rotulos):
    c = pd.cut(d[coluna], cortes, labels=rotulos, right=False).value_counts().reindex(rotulos).fillna(0)
    tot = c.sum() or 1
    return [{"faixa": k, "n": int(v), "pct": round(v / tot * 100, 1)} for k, v in c.items()]


def montar_dados(df, data_coleta, fontes):
    df = df.copy()
    df["regiao"] = df["bairro"].map(REGIAO_DE).fillna("Outros")
    V, A = df[df["finalidade"] == "venda"], df[df["finalidade"] == "aluguel"]

    bairros = por_grupo(df, "bairro")
    regioes = por_grupo(df, "regiao")
    for nome, x in bairros.items():
        x["regiao"] = REGIAO_DE.get(nome, "Outros")
        x["rentab"] = rentab(x.get("venda"), x.get("aluguel"))
    for x in regioes.values():
        x["rentab"] = rentab(x.get("venda"), x.get("aluguel"))

    tipos_regiao = []
    for reg in ORDEM_REGIOES:
        d = V[V["regiao"] == reg]
        if len(d) < MIN_ANUNCIOS_BAIRRO:
            continue
        cont = d["tipo"].value_counts()
        tipos_regiao.append({"regiao": reg, "n": int(len(d)),
                             **{t: round(cont.get(t, 0) / len(d) * 100, 1) for t in TIPOS}})

    area = []
    for fin, d in (("venda", V), ("aluguel", A)):
        g = d.dropna(subset=["area_m2"]).assign(f=lambda x: pd.cut(x["area_m2"], FAIXAS_AREA[0], labels=FAIXAS_AREA[1], right=False))
        s = g.groupby("f", observed=False)["preco_m2"].agg(["mean", "size"])
        area.append({"fin": fin, "linhas": [{"faixa": k, "m2": _r(r["mean"]), "n": int(r["size"])} for k, r in s.iterrows()]})

    quartos = []
    for fin, d in (("venda", V), ("aluguel", A)):
        q = d.dropna(subset=["quartos"]).assign(q=lambda x: x["quartos"].clip(upper=4).astype(int))
        s = q.groupby("q").agg(preco=("preco", "mean"), mediana=("preco", "median"), n=("preco", "size"),
                               m2=("preco_m2", "mean"))
        rot = {0: "Studio", 1: "1 quarto", 4: "4+ quartos"}
        quartos.append({"fin": fin, "linhas": [{"faixa": rot.get(k, f"{k} quartos"),
                                                "preco": _r(r.preco), "mediana": _r(r.mediana), "m2": _r(r.m2), "n": int(r.n)}
                                               for k, r in s.iterrows()]})

    tipos = []
    for t in TIPOS:
        v, a = V[V["tipo"] == t], A[A["tipo"] == t]
        tipos.append({"tipo": t, "v_n": len(v), "v_m2": _r(v["preco_m2"].mean()), "v_preco": _r(v["preco"].mean()),
                      "a_n": len(a), "a_m2": _r(a["preco_m2"].mean()), "a_preco": _r(a["preco"].mean())})

    scatter = [
        {"bairro": b, "regiao": x["regiao"], "v_m2": x["venda"]["m2_medio"], "a_m2": x["aluguel"]["m2_medio"],
         "rentab": x["rentab"], "n": x["venda"]["n"] + x["aluguel"]["n"]}
        for b, x in bairros.items()
        if x.get("venda", {}).get("n", 0) >= MIN_ANUNCIOS_BAIRRO and x.get("aluguel", {}).get("n", 0) >= MIN_ANUNCIOS_BAIRRO
        and x["rentab"]
    ]

    return {
        "meta": {"data": data_coleta, "fontes": fontes, "n_venda": len(V), "n_aluguel": len(A),
                 "min_bairro": MIN_ANUNCIOS_BAIRRO, "gerado": datetime.now().strftime("%d/%m/%Y %H:%M")},
        "cidade": {"venda": agregados(V) if len(V) else None, "aluguel": agregados(A) if len(A) else None},
        "bairros": bairros, "regioes": regioes, "ordem_regioes": [r for r in ORDEM_REGIOES if r in regioes],
        "faixas": {fin: distribuicao(d, "preco", *FAIXAS[fin]) for fin, d in (("venda", V), ("aluguel", A))},
        "area": area, "quartos": quartos, "tipos": tipos, "tipos_regiao": tipos_regiao, "scatter": scatter,
        "oferta_bairro": [{"bairro": b, "v": x.get("venda", {}).get("n", 0), "a": x.get("aluguel", {}).get("n", 0)}
                          for b, x in bairros.items()],
    }


# --------------------------------------------------------------------------- textos

def pct(v):
    return f"{v:+.0f}%".replace("+", "+").replace(".", ",")


def gerar_insights(D):
    """Frases com os achados principais, calculadas a partir dos dados."""
    out = []
    cv, ca = D["cidade"]["venda"], D["cidade"]["aluguel"]
    B, R = D["bairros"], D["regioes"]
    ok = lambda fin, m=10: {b: x[fin] for b, x in B.items() if x.get(fin, {}).get("n", 0) >= m}

    if cv:
        bv = ok("venda")
        if len(bv) >= 2:
            caro = max(bv, key=lambda b: bv[b]["m2_medio"])
            barato = min(bv, key=lambda b: bv[b]["m2_medio"])
            out.append(("Distância entre bairros",
                f"O m² mais caro para comprar está em <b>{caro}</b> ({brl(bv[caro]['m2_medio'])}/m²), "
                f"{num(bv[caro]['m2_medio'] / bv[barato]['m2_medio'], 1)} vezes o de <b>{barato}</b> "
                f"({brl(bv[barato]['m2_medio'])}/m²). A mediana da cidade é {brl(cv['m2_mediano'])}/m²."))
        orla = R.get("Orla", {}).get("venda")
        if orla:
            resto = [x["venda"] for r, x in R.items() if r != "Orla" and x.get("venda")]
            m_resto = sum(x["m2_medio"] * x["n"] for x in resto) / max(sum(x["n"] for x in resto), 1)
            out.append(("O peso da orla",
                f"Na Orla (Bessa a Cabo Branco) o m² anunciado custa em média {brl(orla['m2_medio'])}, "
                f"<b>{pct((orla['m2_medio'] / m_resto - 1) * 100)}</b> em relação ao resto da cidade ({brl(m_resto)}/m²). "
                f"A Orla concentra {num(orla['n'] / cv['n'] * 100)}% dos anúncios de venda."))
        top5 = sorted(((b, x["venda"]["n"]) for b, x in B.items() if x.get("venda")), key=lambda t: -t[1])[:5]
        out.append(("Onde está a oferta",
            f"Cinco bairros reúnem <b>{num(sum(n for _, n in top5) / cv['n'] * 100)}%</b> dos anúncios de venda: "
            + ", ".join(f"{b} ({num(n)})" for b, n in top5) + "."))
        fx = max(D["faixas"]["venda"], key=lambda f: f["n"])
        rel = cv["preco_medio"] / cv["preco_mediano"]
        comparacao = (
            f"O preço médio ({brl(cv['preco_medio'])}) fica {num((rel - 1) * 100)}% acima da mediana "
            f"({brl(cv['preco_mediano'])}), puxado pelos imóveis de alto padrão." if rel > 1.1 else
            f"O preço médio ({brl(cv['preco_medio'])}) e a mediana ({brl(cv['preco_mediano'])}) estão próximos."
        )
        out.append(("Faixa de preço mais comum",
            f"A faixa com mais imóveis à venda é <b>{fx['faixa']}</b> ({num(fx['pct'])}% dos anúncios). " + comparacao))
        lin = [l for l in D["area"][0]["linhas"] if l["m2"] and l["n"] >= 20]
        if len(lin) >= 2:
            out.append(("Imóvel pequeno custa mais por m²",
                f"Para comprar, o m² de imóveis de {lin[0]['faixa']} sai em média por {brl(lin[0]['m2'])}, "
                f"contra {brl(lin[-1]['m2'])} nos de {lin[-1]['faixa']}. Compactos, como studios e flats perto da praia, "
                f"têm o m² mais caro."))
    if ca:
        out.append(("Aluguel na cidade",
            f"O aluguel anunciado tem média de <b>{brl(ca['preco_medio'])}</b> e mediana de {brl(ca['preco_mediano'])} por mês "
            f"({brl(ca['m2_medio'], 2)}/m²). O condomínio médio informado é {brl(ca['condominio'])}."))
    sc = [s for s in D["scatter"] if s["n"] >= 20]
    if cv and ca and sc:
        hi = max(sc, key=lambda s: s["rentab"])
        lo = min(sc, key=lambda s: s["rentab"])
        cidade_r = ca["m2_medio"] * 12 / cv["m2_medio"] * 100
        out.append(("Rentabilidade do aluguel",
            f"Pelo R$/m² médio, o aluguel rende cerca de <b>{num(cidade_r, 1)}% ao ano</b> do valor do imóvel na cidade "
            f"(bruto). O maior retorno aparece em <b>{hi['bairro']}</b> ({num(hi['rentab'], 1)}% a.a.) e o menor em "
            f"{lo['bairro']} ({num(lo['rentab'], 1)}% a.a.). Bairros mais caros costumam render menos em proporção ao preço."))
    t = {x["tipo"]: x for x in D["tipos"]}
    if t["apartamento"]["v_m2"] and t["casa"]["v_m2"]:
        out.append(("Apartamento x casa",
            f"O m² do apartamento à venda ({brl(t['apartamento']['v_m2'])}) é "
            f"{pct((t['apartamento']['v_m2'] / t['casa']['v_m2'] - 1) * 100)} em relação ao da casa "
            f"({brl(t['casa']['v_m2'])}). Apartamentos são {num(t['apartamento']['v_n'] / max(cv['n'], 1) * 100)}% da oferta de venda."))
    return [{"titulo": a, "texto": b} for a, b in out]


# --------------------------------------------------------------------------- página

def gerar(log=print):
    con = banco.conectar()
    bruto, ultimas = carregar(con)
    con.close()
    if bruto.empty:
        raise SystemExit("O banco está vazio: rode a coleta primeiro (python coletar.py).")
    df, _ = limpar(bruto)
    data_coleta = pd.to_datetime(bruto["ultima_coleta_em"]).max().strftime("%d/%m/%Y")
    fontes = ", ".join(sorted(set(ultimas["fonte"]))).upper()
    D = montar_dados(df, data_coleta, fontes)
    D["insights"] = gerar_insights(D)
    D["geo"] = json.loads(GEOJSON.read_text(encoding="utf-8"))
    D["regiao_de"] = REGIAO_DE

    modelo = (Path(__file__).resolve().parent / "modelos" / "insights.html").read_text(encoding="utf-8")
    dados = json.dumps(D, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    pagina = modelo.replace("/*__DADOS__*/null", dados).replace("__TITULO__", f"Mercado imobiliário de João Pessoa · {data_coleta}")
    pagina = tema.aplicar(pagina, "insights_atual.html", "Mercado imobiliário de João Pessoa", sub_id="intro")
    PASTA_RELATORIOS.mkdir(parents=True, exist_ok=True)
    arq = PASTA_RELATORIOS / f"insights_{datetime.now():%Y-%m-%d}.html"
    arq.write_text(pagina, encoding="utf-8")
    # cópia com nome fixo, para o atalho da Área de Trabalho sempre abrir a versão mais nova
    (PASTA_RELATORIOS / "insights_atual.html").write_text(pagina, encoding="utf-8")
    return arq
