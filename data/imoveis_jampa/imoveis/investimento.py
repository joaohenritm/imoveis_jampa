"""Análise para investidores: rentabilidade do aluguel, faixas de investimento e oportunidades.

A rentabilidade é calculada por segmento comparável (mesmo bairro, tipo e nº de quartos):
aluguel mediano × 12 ÷ preço de venda mediano. Comparar só o R$/m² médio do bairro mistura
imóveis diferentes (ex.: venda cheia de lançamentos e aluguel de imóveis antigos).
"""
import json
import re
from datetime import datetime
from pathlib import Path

import pandas as pd

from . import banco, tema
from .config import PASTA_RELATORIOS, REGIOES
from .relatorio import brl, carregar, limpar, num

MODELOS = Path(__file__).resolve().parent / "modelos"
REGIAO_DE = {b: r for r, bs in REGIOES.items() for b in bs}

# Premissas da rentabilidade líquida estimada
VACANCIA_MESES = 1        # 1 mês vazio por ano
TAXA_ADM = 0.10           # administração da imobiliária
FATOR_LIQUIDO = (12 - VACANCIA_MESES) / 12 * (1 - TAXA_ADM)

MIN_VENDA_SEG = 8         # anúncios de venda para o segmento valer
MIN_ALUGUEL_SEG = 5       # anúncios de aluguel para o segmento valer
ORCAMENTOS = [(0, 250e3, "Até R$ 250 mil"), (250e3, 500e3, "R$ 250 a 500 mil"), (500e3, 1e12, "Acima de R$ 500 mil")]
TIPOS_SCATTER = ["apartamento", "kitnet/flat", "casa"]


def _r(v, c=2):
    return None if v is None or pd.isna(v) else round(float(v), c)


def confianca(a_n, v_n):
    if a_n >= 20 and v_n >= 50:
        return "alta"
    if a_n >= 10 and v_n >= 20:
        return "média"
    return "baixa"


def segmentos(df):
    d = df.assign(q=df["quartos"].clip(upper=4))
    chave = ["bairro", "tipo", "q"]
    v = d[d.finalidade == "venda"].groupby(chave).agg(v_med=("preco", "median"), v_n=("preco", "size"),
                                                       area=("area_m2", "median"))
    a = d[d.finalidade == "aluguel"].groupby(chave).agg(a_med=("preco", "median"), a_n=("preco", "size"))
    s = v.join(a, how="inner")
    s = s[(s.v_n >= MIN_VENDA_SEG) & (s.a_n >= MIN_ALUGUEL_SEG)].reset_index()
    s["bruta"] = s.a_med * 12 / s.v_med * 100
    s["liquida"] = s.bruta * FATOR_LIQUIDO
    s["payback"] = 100 / s.liquida
    s["peso"] = s[["v_n", "a_n"]].min(axis=1)
    s["confianca"] = [confianca(a, v) for a, v in zip(s.a_n, s.v_n)]
    s["regiao"] = s.bairro.map(REGIAO_DE).fillna("Outros")
    return s


def media_ponderada(g, col="bruta"):
    return (g[col] * g["peso"]).sum() / g["peso"].sum()


def rotulo_seg(r):
    q = int(r.q) if not pd.isna(r.q) else None
    if r.tipo == "kitnet/flat":
        return "Kitnet/flat"
    if q is None:
        return r.tipo.capitalize()
    qs = "4+ quartos" if q >= 4 else ("1 quarto" if q == 1 else ("studio" if q == 0 else f"{q} quartos"))
    return f"{r.tipo.capitalize()} {qs}"


def ranking_bairros(s):
    linhas = []
    for b, g in s.groupby("bairro"):
        a_n, v_n = int(g.a_n.sum()), int(g.v_n.sum())
        melhor = g.sort_values("bruta", ascending=False).iloc[0]
        bruta = media_ponderada(g)
        linhas.append({
            "bairro": b, "regiao": REGIAO_DE.get(b, "Outros"), "bruta": _r(bruta), "liquida": _r(bruta * FATOR_LIQUIDO),
            "payback": _r(100 / (bruta * FATOR_LIQUIDO), 1), "a_n": a_n, "v_n": v_n,
            "ticket": _r((g.v_med * g.peso).sum() / g.peso.sum(), 0),
            "aluguel": _r((g.a_med * g.peso).sum() / g.peso.sum(), 0),
            "melhor": rotulo_seg(melhor), "melhor_bruta": _r(melhor.bruta),
            "confianca": confianca(a_n, v_n), "segs": len(g),
        })
    return sorted(linhas, key=lambda x: -x["bruta"])


def por_dimensao(s, col, ordem=None, rot=None):
    out = []
    for k, g in s.groupby(col):
        out.append({"faixa": rot(k) if rot else str(k), "bruta": _r(media_ponderada(g)), "n": int(g.peso.sum()), "k": k})
    if ordem:
        out.sort(key=lambda x: ordem.index(x["k"]) if x["k"] in ordem else 99)
    for x in out:
        x.pop("k")
    return out


def oportunidades(df, limite=40):
    """Anúncios de venda com R$/m² bem abaixo de imóveis parecidos (mesmo bairro, tipo e quartos).
    Filtra áreas muito fora do padrão do segmento, que quase sempre são erro de digitação."""
    v = df[(df.finalidade == "venda") & df.area_m2.notna()].assign(q=lambda x: x.quartos.clip(upper=4))
    chave = ["bairro", "tipo", "q"]
    g = v.groupby(chave)
    v = v.assign(m2_seg=g.preco_m2.transform("median"), area_seg=g.area_m2.transform("median"),
                 preco_seg=g.preco.transform("median"), n_seg=g.preco.transform("size"))
    v = v[(v.n_seg >= 15) & v.area_m2.between(0.7 * v.area_seg, 1.5 * v.area_seg)
          & (v.preco >= 0.45 * v.preco_seg)]
    v = v.assign(desconto=(1 - v.preco_m2 / v.m2_seg) * 100)
    v = v[v.desconto >= 30].sort_values("desconto", ascending=False).head(limite)
    return [{"bairro": r.bairro, "tipo": rotulo_seg(r), "area": _r(r.area_m2, 0), "preco": _r(r.preco, 0),
             "m2": _r(r.preco_m2, 0), "m2_seg": _r(r.m2_seg, 0), "desconto": _r(r.desconto, 1),
             "url": r.url, "titulo": r.titulo} for r in v.itertuples()]


def montar(df):
    s = segmentos(df)
    V = df[df.finalidade == "venda"]
    A = df[df.finalidade == "aluguel"]
    bairros = ranking_bairros(s)
    confiaveis = [b for b in bairros if b["confianca"] != "baixa"]

    # melhores segmentos por orçamento (só confiança média ou alta)
    orc = []
    sc = s[s.confianca != "baixa"]
    for lo, hi, nome in ORCAMENTOS:
        g = sc[(sc.v_med >= lo) & (sc.v_med < hi)].sort_values("bruta", ascending=False).head(6)
        orc.append({"nome": nome, "itens": [{"bairro": r.bairro, "seg": rotulo_seg(r), "preco": _r(r.v_med, 0),
                                              "aluguel": _r(r.a_med, 0), "bruta": _r(r.bruta), "liquida": _r(r.liquida),
                                              "a_n": int(r.a_n), "v_n": int(r.v_n)} for r in g.itertuples()]})

    scatter = [{"bairro": r.bairro, "seg": rotulo_seg(r), "tipo": r.tipo, "preco": _r(r.v_med, 0), "aluguel": _r(r.a_med, 0),
                "bruta": _r(r.bruta), "a_n": int(r.a_n), "v_n": int(r.v_n), "conf": r.confianca}
               for r in s[s.tipo.isin(TIPOS_SCATTER)].itertuples()]

    # anunciante: particular x imobiliária no mesmo segmento
    vv = V.dropna(subset=["preco_m2"]).assign(q=lambda x: x.quartos.clip(upper=4))
    vv = vv.assign(rel=vv.preco_m2 / vv.groupby(["bairro", "tipo", "q"]).preco_m2.transform("median"))
    part = vv.groupby("anunciante_profissional").rel.median()
    vagas = (vv[vv.tipo == "apartamento"].assign(vg=lambda x: x.vagas.clip(upper=3)).dropna(subset=["vg"])
             .groupby("vg").rel.agg(["median", "size"]))
    # acréscimo em relação a apartamentos de 1 vaga (a maioria); "sem vaga" fica de fora porque mistura
    # flats compactos de praia com imóveis populares e não é comparável
    base = vagas["median"].get(1)
    vagas = [{"faixa": "3+ vagas" if k >= 3 else f"{int(k)} vagas", "rel": _r((r["median"] / base - 1) * 100, 1), "n": int(r["size"])}
             for k, r in vagas.iterrows() if base and k >= 2]

    a2 = A[A.condominio.between(50, 8000)].assign(reg=lambda x: x.bairro.map(REGIAO_DE).fillna("Outros"))
    a2 = a2.assign(pc=a2.condominio / a2.preco * 100)
    condo = [{"nome": k, "pc": _r(v.median(), 1), "condo": _r(a2.loc[v.index, "condominio"].median(), 0), "n": int(v.size)}
             for k, v in a2.groupby("reg").pc if v.size >= 10]
    condo.sort(key=lambda x: -x["pc"])

    dois = V[(V.tipo == "apartamento") & (V.quartos == 2)].groupby("bairro").preco.agg(["median", "size"])
    dois = [{"nome": b, "preco": _r(r["median"], 0), "n": int(r["size"])} for b, r in dois[dois["size"] >= 10].iterrows()]
    dois.sort(key=lambda x: x["preco"])

    disp = V.groupby("bairro").preco_m2.agg(p25=lambda x: x.quantile(.25), p75=lambda x: x.quantile(.75), n="size")
    disp = disp[disp.n >= 40].assign(spread=lambda x: x.p75 / x.p25).sort_values("spread", ascending=False)
    disp = [{"nome": b, "p25": _r(r.p25, 0), "p75": _r(r.p75, 0), "spread": _r(r.spread), "n": int(r.n)}
            for b, r in disp.head(12).iterrows()]

    D = {
        "premissas": {"vacancia": VACANCIA_MESES, "adm": TAXA_ADM * 100, "fator": round(FATOR_LIQUIDO, 4),
                      "min_v": MIN_VENDA_SEG, "min_a": MIN_ALUGUEL_SEG},
        "cidade": {"bruta": _r(media_ponderada(s)), "liquida": _r(media_ponderada(s) * FATOR_LIQUIDO),
                   "segs": len(s), "selic_ref": None},
        "bairros": bairros, "orcamentos": orc, "scatter": scatter,
        "por_tipo": por_dimensao(s, "tipo", ["apartamento", "kitnet/flat", "casa", "cobertura"],
                                 lambda k: {"kitnet/flat": "Kitnet/flat"}.get(k, k.capitalize())),
        "por_quartos": por_dimensao(s[s.tipo == "apartamento"], "q", [1, 2, 3, 4],
                                    lambda k: "4+ quartos" if k >= 4 else ("1 quarto" if k == 1 else f"{int(k)} quartos")),
        "por_regiao": sorted(por_dimensao(s, "regiao"), key=lambda x: -x["bruta"]),
        "por_faixa": por_dimensao(s.assign(f=pd.cut(s.v_med, [0, 200e3, 300e3, 450e3, 700e3, 1e6, 1e12],
                                                     labels=["até 200 mil", "200–300 mil", "300–450 mil", "450–700 mil", "700 mil–1 mi", "acima de 1 mi"])),
                                  "f", ["até 200 mil", "200–300 mil", "300–450 mil", "450–700 mil", "700 mil–1 mi", "acima de 1 mi"]),
        "particular": {"particular": _r((part.get(0, 1) - 1) * 100, 1), "imobiliaria": _r((part.get(1, 1) - 1) * 100, 1),
                       "n_part": int((vv.anunciante_profissional == 0).sum()), "n_imob": int((vv.anunciante_profissional == 1).sum())},
        "vagas": vagas, "condominio": condo, "dois_quartos": dois, "dispersao": disp,
        "oportunidades": oportunidades(df),
    }
    D["conclusoes"] = conclusoes(D, confiaveis, s)
    return D, s


def conclusoes(D, conf, s):
    out = []
    top = conf[:5]
    if top:
        out.append(("Melhores bairros para investir em aluguel",
            "Com dados suficientes de venda e aluguel, os maiores retornos estão em " +
            ", ".join(f"<b>{b['bairro']}</b> ({num(b['bruta'], 1)}%)" for b in top) +
            f" ao ano, brutos. A média da cidade é {num(D['cidade']['bruta'], 1)}% bruto, ou cerca de "
            f"{num(D['cidade']['liquida'], 1)}% líquido, descontando vacância e administração."))
    caros = [b for b in conf if b["ticket"] and b["ticket"] >= 800e3]
    if caros:
        pior = min(caros, key=lambda b: b["bruta"])
        out.append(("Bairro caro não é sinônimo de bom aluguel",
            f"Nos bairros de ticket alto o retorno cai: <b>{pior['bairro']}</b> rende {num(pior['bruta'], 1)}% bruto ao ano. "
            f"Lá, quem compra está pagando por localização e valorização, não por renda mensal."))
    t = {x["faixa"]: x for x in D["por_tipo"]}
    if "Kitnet/flat" in t and "Apartamento" in t and D["por_quartos"]:
        mq = max(D["por_quartos"], key=lambda x: x["bruta"])
        out.append(("Kitnet/flat x apartamento",
            f"Kitnets e flats rendem em média <b>{num(t['Kitnet/flat']['bruta'], 1)}%</b> ao ano, contra "
            f"{num(t['Apartamento']['bruta'], 1)}% dos apartamentos. Entre os apartamentos, o de <b>{mq['faixa']}</b> "
            f"é o que mais rende ({num(mq['bruta'], 1)}%)."))
    fx = [x for x in D["por_faixa"] if x["bruta"]]
    if fx:
        m = max(fx, key=lambda x: x["bruta"])
        alto = [x for x in fx if x["faixa"] in ("700 mil–1 mi", "acima de 1 mi")]
        extra = ""
        if alto:
            ma = sum(x["bruta"] * x["n"] for x in alto) / sum(x["n"] for x in alto)
            extra = f" Acima de R$ 700 mil, a média é {num(ma, 1)}%."
        out.append(("Faixa de preço com melhor retorno",
            f"Imóveis de <b>{m['faixa']}</b> têm a maior rentabilidade média ({num(m['bruta'], 1)}% bruto)." + extra))
    p = D["particular"]
    if p["particular"] is not None:
        out.append(("Particular pede menos que imobiliária",
            f"Anúncios de <b>particulares</b> pedem em média {num(abs(p['particular']), 0)}% "
            f"{'menos' if p['particular'] < 0 else 'mais'} por m² do que o típico de imóveis iguais no mesmo bairro. "
            f"Vale filtrar por proprietário direto ao procurar."))
    if D["condominio"]:
        c = D["condominio"]
        out.append(("Peso do condomínio",
            f"O condomínio equivale a {num(c[-1]['pc'], 0)}–{num(c[0]['pc'], 0)}% do aluguel, conforme a região. "
            f"É maior em <b>{c[0]['nome']}</b>. Condomínio alto reduz o aluguel que o inquilino aceita pagar."))
    vg = {x["faixa"]: x["rel"] for x in D["vagas"]}
    if "2 vagas" in vg:
        out.append(("Vaga de garagem conta",
            f"Apartamentos com 2 vagas pedem {num(vg['2 vagas'], 0)}% a mais por m² que os de 1 vaga, "
            f"no mesmo bairro e com o mesmo número de quartos"
            + (f"; com 3 ou mais vagas, {num(vg['3+ vagas'], 0)}% a mais." if "3+ vagas" in vg else ".")))
    if D["dispersao"]:
        d = D["dispersao"][:3]
        out.append(("Onde pesquisar mais",
            "Os preços por m² variam muito dentro de " + ", ".join(f"<b>{x['nome']}</b>" for x in d) +
            ": o m² dos 25% mais caros é mais de " + num(min(x["spread"] for x in d), 1) +
            " vezes o dos 25% mais baratos. Há mais espaço para achar boas compras e negociar."))
    return [{"titulo": a, "texto": b} for a, b in out]


def gerar(log=print):
    con = banco.conectar()
    bruto, ultimas = carregar(con)
    con.close()
    if bruto.empty:
        raise SystemExit("O banco está vazio: rode a coleta primeiro.")
    df, _ = limpar(bruto)
    D, s = montar(df)
    D["meta"] = {"data": pd.to_datetime(bruto["ultima_coleta_em"]).max().strftime("%d/%m/%Y"),
                 "fontes": ", ".join(sorted(set(ultimas["fonte"]))).upper(),
                 "gerado": datetime.now().strftime("%d/%m/%Y %H:%M"),
                 "n_venda": int((df.finalidade == "venda").sum()), "n_aluguel": int((df.finalidade == "aluguel").sum())}

    css = re.search(r"<style>(.*?)</style>", (MODELOS / "insights.html").read_text(encoding="utf-8"), re.S).group(1)
    modelo = (MODELOS / "investimento.html").read_text(encoding="utf-8")
    dados = json.dumps(D, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    pagina = (modelo.replace("/*__CSS__*/", css).replace("/*__DADOS__*/null", dados)
              .replace("__TITULO__", f"Investimento em imóveis em João Pessoa · {D['meta']['data']}"))
    pagina = tema.aplicar(pagina, "investimento_atual.html", "Onde investir em imóveis em João Pessoa", sub_id="intro")
    PASTA_RELATORIOS.mkdir(parents=True, exist_ok=True)
    arq = PASTA_RELATORIOS / f"investimento_{datetime.now():%Y-%m-%d}.html"
    arq.write_text(pagina, encoding="utf-8")
    (PASTA_RELATORIOS / "investimento_atual.html").write_text(pagina, encoding="utf-8")

    # planilha com os segmentos e as oportunidades, para filtrar
    xlsx = PASTA_RELATORIOS / f"investimento_{datetime.now():%Y-%m-%d}.xlsx"
    seg = s.assign(segmento=[rotulo_seg(r) for r in s.itertuples()])[
        ["regiao", "bairro", "segmento", "v_med", "a_med", "bruta", "liquida", "payback", "v_n", "a_n", "confianca"]
    ].rename(columns={"regiao": "Região", "bairro": "Bairro", "segmento": "Segmento", "v_med": "Preço mediano (R$)",
                      "a_med": "Aluguel mediano (R$)", "bruta": "Rentab. bruta (% a.a.)", "liquida": "Rentab. líquida est. (% a.a.)",
                      "payback": "Retorno em anos", "v_n": "Anúncios venda", "a_n": "Anúncios aluguel", "confianca": "Confiança"})
    with pd.ExcelWriter(xlsx, engine="openpyxl") as xw:
        pd.DataFrame(D["bairros"]).to_excel(xw, sheet_name="Bairros", index=False)
        seg.sort_values("Rentab. bruta (% a.a.)", ascending=False).round(2).to_excel(xw, sheet_name="Segmentos", index=False)
        pd.DataFrame(D["oportunidades"]).to_excel(xw, sheet_name="Oportunidades", index=False)
        for ws in xw.sheets.values():
            ws.freeze_panes = "A2"
            ws.auto_filter.ref = ws.dimensions
            for col in ws.columns:
                ws.column_dimensions[col[0].column_letter].width = 18
    return arq
