"""Gera o relatório (HTML + Excel) a partir do banco."""
import html as h
import json
from datetime import datetime

import pandas as pd

from . import banco, tema
from . import normalizar as norm
from .config import LIMITES, MIN_ANUNCIOS_BAIRRO, PASTA_RELATORIOS, TIPOS_RESIDENCIAIS


# --------------------------------------------------------------------------- dados

def carregar(con):
    """Anúncios ativos: os vistos na coleta mais recente de cada fonte/finalidade."""
    ultimas = pd.read_sql(
        """SELECT fonte, finalidade, MAX(id) AS id FROM coletas
           WHERE status IN ('ok', 'parcial', 'teste') GROUP BY fonte, finalidade""",
        con,
    )
    if ultimas.empty:
        return pd.DataFrame(), ultimas
    ids = ",".join(str(i) for i in ultimas["id"])
    df = pd.read_sql(f"SELECT * FROM anuncios WHERE ultima_coleta_id IN ({ids})", con)
    # Reaplica as regras atuais de tipo e bairro (valem também para coletas antigas).
    df["tipo"] = [norm.tipo_imovel(o) if o else t for o, t in zip(df["tipo_original"], df["tipo"])]
    df["bairro"] = [norm.bairro(b) for b in df["bairro_original"]]
    return df, ultimas


def limpar(df):
    """Mantém residenciais com preço/área plausíveis e remove anúncios repetidos."""
    total = len(df)
    df = df[df["tipo"].isin(TIPOS_RESIDENCIAIS) & df["bairro"].notna()].copy()
    partes = []
    for fin, lim in LIMITES.items():
        d = df[df["finalidade"] == fin]
        # Sem área o anúncio ainda conta na média de preço, só não na de R$/m².
        sem_area = d["area_m2"].isna()
        d = d[d["preco"].between(*lim["preco"])
              & (sem_area | (d["area_m2"].between(*lim["area"]) & d["preco_m2"].between(*lim["m2"])))]
        partes.append(d)
    df = pd.concat(partes)
    # O mesmo imóvel costuma ser anunciado por várias imobiliárias.
    chave = ["finalidade", "bairro", "tipo", "preco", "area_m2", "quartos"]
    antes = len(df)
    df = df.drop_duplicates(subset=chave)
    return df, {"brutos": total, "validos": antes, "sem_repetidos": len(df)}


def resumo(df, por=None):
    g = df.groupby(por) if por else df.groupby(lambda _: "João Pessoa")
    r = g.agg(
        anuncios=("preco", "size"),
        preco_medio=("preco", "mean"),
        preco_mediano=("preco", "median"),
        m2_medio=("preco_m2", "mean"),
        m2_mediano=("preco_m2", "median"),
        area_media=("area_m2", "mean"),
        condominio_medio=("condominio", lambda s: s[s.between(50, 8000)].mean()),
    )
    return r.round(2)


def historico(con):
    return pd.read_sql(
        """SELECT substr(c.iniciada_em, 1, 10) AS data, a.finalidade,
                  COUNT(*) AS anuncios, h.preco, a.area_m2
           FROM historico_precos h
           JOIN coletas c ON c.id = h.coleta_id
           JOIN anuncios a ON a.fonte = h.fonte AND a.id_anuncio = h.id_anuncio
           WHERE c.status IN ('ok', 'parcial') AND a.tipo IN ({})
           GROUP BY h.fonte, h.id_anuncio, h.coleta_id""".format(
            ",".join(f"'{t}'" for t in TIPOS_RESIDENCIAIS)
        ),
        con,
    )


def serie_historica(con):
    d = historico(con)
    if d.empty:
        return pd.DataFrame(columns=["data", "finalidade", "anuncios", "m2_mediano"])
    d["preco_m2"] = d["preco"] / d["area_m2"]
    saida = []
    for fin, lim in LIMITES.items():
        x = d[(d["finalidade"] == fin) & d["preco_m2"].between(*lim["m2"])]
        s = x.groupby("data").agg(anuncios=("preco", "size"), m2_mediano=("preco_m2", "median"))
        s["finalidade"] = fin
        saida.append(s.reset_index())
    return pd.concat(saida)[["data", "finalidade", "anuncios", "m2_mediano"]].round(2)


# --------------------------------------------------------------------------- formatação

def brl(v, casas=0):
    if v is None or pd.isna(v):
        return "–"
    s = f"{v:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {s}"


def num(v, casas=0):
    if v is None or pd.isna(v):
        return "–"
    return f"{v:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


# --------------------------------------------------------------------------- HTML

CSS = """
/*__TEMA_CSS__*/
*{box-sizing:border-box}
main{max-width:1160px;margin:0 auto}
h2{font-size:24px;margin:56px 0 4px}h3{font-size:15px;margin:0 0 12px}
.sub{color:var(--ink-2);font-size:14px;margin:0 0 16px;line-height:1.5}
.card{border-top:1px solid var(--border);padding:16px 0 0;min-width:0}
.grid2{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr));gap:32px 40px}
/* números principais: régua de valores, sem caixas */
.tiles{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));border-top:1px solid var(--ink)}
.tile{padding:16px 16px 20px;border-bottom:1px solid var(--border);min-width:0}
.tile:nth-child(odd){padding-left:0}.tile:nth-child(even){border-left:1px solid var(--border)}
.tile .k{font-size:13px;color:var(--ink-2)}.tile .v{font-size:30px;font-weight:600;margin-top:8px;font-variant-numeric:tabular-nums;line-height:1.1}
.tile .n{font-size:12px;color:var(--ink-2);margin-top:4px}
.tag{display:inline-flex;align-items:center;gap:8px;font-size:14px;font-weight:600;margin:0 0 12px}
.sw{width:10px;height:10px;border-radius:2px;display:inline-block}
table{width:100%;border-collapse:collapse;font-size:13px}
th,td{padding:7px 8px;text-align:right;border-bottom:1px solid var(--grid);font-variant-numeric:tabular-nums;white-space:nowrap}
th:first-child,td:first-child{text-align:left}
th{color:var(--ink-2);font-weight:600;cursor:pointer;user-select:none;position:sticky;top:0;background:var(--page)}
th:hover{color:var(--ink)}tbody tr:hover{background:var(--wash)}
.scroll{max-height:560px;overflow:auto}
.card:has(> table){overflow-x:auto}
:where(.scroll,.card) :where(th,td):first-child{position:sticky;left:0;background:var(--page)}
th:first-child{z-index:1}
.card > table th{white-space:normal;vertical-align:bottom}
.bars{display:flex;flex-direction:column;gap:2px}
.bar-row{display:grid;grid-template-columns:min(170px,36%) minmax(0,1fr) 92px;align-items:center;gap:10px;font-size:13px;padding:3px 0;border-radius:4px}
.bar-row:hover{background:var(--wash)}
.bar-row .lab{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.bar-row .val{text-align:right;color:var(--ink-2);font-variant-numeric:tabular-nums}
.track{height:14px;border-left:1px solid var(--axis)}
.fill{height:100%;border-radius:0 4px 4px 0}
.controls{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin:0 0 12px}
.controls input,.controls select{font:inherit;font-size:13px;padding:6px 8px;border-radius:4px;border:1px solid var(--campo);background:var(--surface-1);color:var(--ink)}
.seg button{font:inherit;font-size:13px;padding:6px 12px;border:1px solid var(--campo);background:var(--surface-1);color:var(--ink-2);cursor:pointer}
.seg button:first-child{border-radius:4px 0 0 4px}.seg button:last-child{border-radius:0 4px 4px 0}
.seg button.on{color:var(--ink);font-weight:600;background:var(--wash)}
#tip{position:fixed;pointer-events:none;background:var(--surface-1);color:var(--ink);border:1px solid var(--border);
 border-radius:4px;padding:8px 12px;font-size:12px;line-height:1.5;box-shadow:0 4px 16px var(--sombra);display:none;z-index:9}
#tip b{font-size:13px}
.notes{font-size:13px;color:var(--ink-2);line-height:1.6}.notes li{margin-bottom:4px}
"""

JS = """
const D = JSON.parse(document.getElementById('dados').textContent);
const fmt = (v, c=0) => v==null||isNaN(v) ? '–' : v.toLocaleString('pt-BR',{minimumFractionDigits:c,maximumFractionDigits:c});
const brl = (v, c=0) => v==null||isNaN(v) ? '–' : 'R$ ' + fmt(v, c);
const tip = document.getElementById('tip');
function showTip(e, html){tip.innerHTML=html;tip.style.display='block';
  const x=Math.min(e.clientX+14, innerWidth-tip.offsetWidth-8), y=Math.min(e.clientY+14, innerHeight-tip.offsetHeight-8);
  tip.style.left=x+'px';tip.style.top=y+'px';}
function hideTip(){tip.style.display='none';}

function tipHtml(fin, b){
  const m2c = fin==='venda'?0:2;
  return `<b>${b.bairro}</b><br>${fin==='venda'?'Venda':'Aluguel'} · ${b.anuncios} anúncios<br>`+
    `R$/m² médio: <b>${brl(b.m2_medio,m2c)}</b> (mediana ${brl(b.m2_mediano,m2c)})<br>`+
    `Preço médio: ${brl(b.preco_medio)} (mediana ${brl(b.preco_mediano)})<br>Área média: ${fmt(b.area_media)} m²`;
}

function bars(el, fin, metric, n){
  const rows = [...D.bairros[fin]].sort((a,b)=>b[metric]-a[metric]).slice(0,n);
  const max = Math.max(...rows.map(r=>r[metric]));
  const c = metric.startsWith('m2') && fin==='aluguel' ? 2 : 0;
  el.innerHTML = rows.map((r,i)=>`<div class="bar-row" data-i="${i}"><span class="lab">${r.bairro}</span>
    <div class="track"><div class="fill" style="width:${(r[metric]/max*100).toFixed(1)}%;background:var(--${fin})"></div></div>
    <span class="val">${brl(r[metric],c)}</span></div>`).join('');
  el.querySelectorAll('.bar-row').forEach(row=>{const r=rows[+row.dataset.i];
    row.onmousemove=e=>showTip(e,tipHtml(fin,r)); row.onmouseleave=hideTip;});
}
document.querySelectorAll('[data-bars]').forEach(el=>{
  const [fin] = el.dataset.bars.split(':');
  const sel = document.querySelector(`[data-metric="${fin}"]`);
  const draw = () => bars(el, fin, sel.value, 20);
  sel.onchange = draw; draw();
});

// tabela por bairro
const COLS = [
 ['bairro','Bairro',null],
 ['v_anuncios','Venda: anúncios',v=>fmt(v)],['v_preco_medio','Venda: preço médio',v=>brl(v)],
 ['v_preco_mediano','Venda: mediana',v=>brl(v)],['v_m2_medio','Venda: R$/m² médio',v=>brl(v)],
 ['a_anuncios','Aluguel: anúncios',v=>fmt(v)],['a_preco_medio','Aluguel: médio',v=>brl(v)],
 ['a_preco_mediano','Aluguel: mediana',v=>brl(v)],['a_m2_medio','Aluguel: R$/m² médio',v=>brl(v,2)],
 ['rentab','Rentab. bruta a.a.',v=>v==null?'–':fmt(v,1)+'%'],
];
let sortKey='v_m2_medio', sortDir=-1;
function table(){
  const q = document.getElementById('busca').value.toLowerCase();
  const rows = D.tabela.filter(r=>r.bairro.toLowerCase().includes(q))
    .sort((a,b)=>{const x=a[sortKey],y=b[sortKey];
      if(typeof x==='string') return sortDir*x.localeCompare(y,'pt-BR');
      return ((x??-Infinity)-(y??-Infinity))*sortDir;});
  document.getElementById('thead').innerHTML='<tr>'+COLS.map(([k,l])=>`<th data-k="${k}">${l}${k===sortKey?(sortDir<0?' ▼':' ▲'):''}</th>`).join('')+'</tr>';
  document.getElementById('tbody').innerHTML=rows.map(r=>'<tr>'+COLS.map(([k,,f])=>`<td>${f?f(r[k]):r[k]}</td>`).join('')+'</tr>').join('');
  document.querySelectorAll('#thead th').forEach(th=>th.onclick=()=>{const k=th.dataset.k;
    sortDir = k===sortKey ? -sortDir : (k==='bairro'?1:-1); sortKey=k; table();});
}
document.getElementById('busca').oninput=table; table();
"""


def tile(rotulo, valor, nota=""):
    return f'<div class="tile"><div class="k">{rotulo}</div><div class="v">{valor}</div><div class="n">{nota}</div></div>'


def bloco_cidade(fin, r, cor):
    if r.empty:
        return f'<div class="card"><p class="sub">Sem dados de {fin}.</p></div>'
    r = r.iloc[0]
    c = 0 if fin == "venda" else 2
    titulo = "Venda" if fin == "venda" else "Aluguel (mensal)"
    return f"""<div><div class="tag"><span class="sw" style="background:var(--{cor})"></span>{titulo}</div>
    <div class="tiles">
      {tile("Preço médio", brl(r.preco_medio), f"mediana {brl(r.preco_mediano)}")}
      {tile("R$/m² médio", brl(r.m2_medio, c), f"mediana {brl(r.m2_mediano, c)}")}
      {tile("Área média", num(r.area_media) + " m²", f"{num(r.anuncios)} anúncios")}
      {tile("Condomínio médio", brl(r.condominio_medio), "quando informado")}
    </div></div>"""


def tabela_html(df, colunas, formatos):
    cab = "".join(f"<th>{h.escape(c)}</th>" for c in colunas.values())
    linhas = []
    for idx, row in df.iterrows():
        rotulo = str(idx)
        tds = [f"<td>{h.escape(rotulo[:1].upper() + rotulo[1:])}</td>"] + [
            f"<td>{formatos.get(k, num)(row[k])}</td>" for k in list(colunas)[1:]
        ]
        linhas.append("<tr>" + "".join(tds) + "</tr>")
    return f"<table><thead><tr>{cab}</tr></thead><tbody>{''.join(linhas)}</tbody></table>"


def gerar_html(ctx):
    cid, tipos, quartos, tab, hist, cont, ultimas = (
        ctx["cidade"], ctx["tipos"], ctx["quartos"], ctx["tabela"], ctx["hist"], ctx["contagem"], ctx["ultimas"]
    )
    data_coleta = ctx["data_coleta"]
    fontes = ", ".join(sorted(set(ultimas["fonte"]))).upper()

    cols_tipo = {"x": "Tipo", "anuncios": "Anúncios", "preco_medio": "Preço médio", "preco_mediano": "Mediana",
                 "m2_medio": "R$/m² médio", "area_media": "Área média (m²)"}
    fm = {"preco_medio": brl, "preco_mediano": brl}
    tipos_html = ""
    for fin in ("venda", "aluguel"):
        if fin in tipos:
            f2 = dict(fm, m2_medio=(lambda v: brl(v)) if fin == "venda" else (lambda v: brl(v, 2)))
            tipos_html += f'<div class="card"><h3>{"Venda" if fin=="venda" else "Aluguel"} por tipo</h3>{tabela_html(tipos[fin], cols_tipo, f2)}</div>'
    cols_q = dict(cols_tipo, x="Quartos")
    quartos_html = ""
    for fin in ("venda", "aluguel"):
        if fin in quartos:
            f2 = dict(fm, m2_medio=(lambda v: brl(v)) if fin == "venda" else (lambda v: brl(v, 2)))
            quartos_html += f'<div class="card"><h3>{"Venda" if fin=="venda" else "Aluguel"} por nº de quartos</h3>{tabela_html(quartos[fin], cols_q, f2)}</div>'

    if hist["data"].nunique() >= 2:
        linhas = "".join(
            f"<tr><td>{r.data}</td><td>{r.finalidade}</td><td>{num(r.anuncios)}</td><td>{brl(r.m2_mediano, 0 if r.finalidade=='venda' else 2)}</td></tr>"
            for r in hist.itertuples()
        )
        hist_html = f'<div class="card"><table><thead><tr><th>Data</th><th>Finalidade</th><th>Anúncios</th><th>R$/m² mediano</th></tr></thead><tbody>{linhas}</tbody></table></div>'
    else:
        hist_html = '<p class="sub">Há só uma coleta no banco. Rode a coleta de novo daqui a algumas semanas para ver a evolução dos preços aqui.</p>'

    seletor = lambda fin: f"""<select data-metric="{fin}">
        <option value="m2_medio">R$/m² médio</option><option value="m2_mediano">R$/m² mediano</option>
        <option value="preco_medio">Preço médio</option><option value="preco_mediano">Preço mediano</option></select>"""

    dados = json.dumps({"bairros": ctx["bairros_json"], "tabela": tab}, ensure_ascii=False)
    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="description" content="Tabelas de preços pedidos em anúncios de imóveis de João Pessoa, por bairro, tipo de imóvel e número de quartos.">
<title>Preços de imóveis em João Pessoa · {data_coleta}</title><style>{CSS}</style></head>
<body><div class="viz-root">
<!--__CABECALHO__-->
<main>

<h2>Cidade toda</h2>
<p class="sub">A média é puxada para cima por imóveis de alto padrão; a mediana (o valor do meio) mostra melhor o imóvel “típico”.</p>
<div class="grid2">{bloco_cidade("venda", cid.get("venda", pd.DataFrame()), "venda")}{bloco_cidade("aluguel", cid.get("aluguel", pd.DataFrame()), "aluguel")}</div>

<h2>Por tipo de imóvel</h2><p class="sub">&nbsp;</p>
<div class="grid2">{tipos_html}</div>

<h2>Bairros mais caros</h2>
<p class="sub">Os 20 primeiros bairros com pelo menos {MIN_ANUNCIOS_BAIRRO} anúncios. Passe o mouse numa barra para ver os detalhes.</p>
<div class="grid2">
 <div class="card"><div class="controls"><span class="tag" style="margin:0"><span class="sw" style="background:var(--venda)"></span>Venda</span>{seletor("venda")}</div><div class="bars" data-bars="venda"></div></div>
 <div class="card"><div class="controls"><span class="tag" style="margin:0"><span class="sw" style="background:var(--aluguel)"></span>Aluguel</span>{seletor("aluguel")}</div><div class="bars" data-bars="aluguel"></div></div>
</div>

<h2>Todos os bairros</h2>
<p class="sub">Clique no título de uma coluna para ordenar. A rentabilidade bruta é o aluguel anual dividido pelo preço de venda, comparando o R$/m² médio de cada um no mesmo bairro (antes de impostos, vacância e condomínio).</p>
<div class="card"><div class="controls"><input id="busca" placeholder="Buscar bairro…"></div>
<div class="scroll"><table><thead id="thead"></thead><tbody id="tbody"></tbody></table></div></div>

<h2>Por número de quartos</h2><p class="sub">&nbsp;</p>
<div class="grid2">{quartos_html}</div>

<h2>Evolução</h2>
{hist_html}

<h2>Como os números foram feitos</h2>
<ul class="notes">
<li>Os preços são os <b>pedidos nos anúncios</b>, não os valores de fechamento; costumam ficar acima do preço real de venda.</li>
<li>Entram nas médias só imóveis residenciais com preço e área preenchidos. Saem anúncios com valores fora de faixas plausíveis
 (venda: R$ 40 mil a R$ 40 milhões e R$ 800 a R$ 40.000 por m²; aluguel: R$ 300 a R$ 80 mil por mês e R$ 5 a R$ 300 por m²; área de 15 a 2.000 m²),
 que quase sempre são erros de digitação. Anúncios sem área entram na média de preço, mas não na de R$/m².</li>
<li>Quando o mesmo imóvel aparece mais de uma vez (mesmo bairro, tipo, preço, área e quartos), ele é contado uma vez só.</li>
<li>O R$/m² médio é a média do R$/m² de cada anúncio. Bairros com menos de {MIN_ANUNCIOS_BAIRRO} anúncios ficam fora do ranking e da tabela, mas continuam no banco e no Excel.</li>
<li>O bairro é o informado pelo anunciante; alguns nomes foram unificados (ex.: “Altiplano” e “Altiplano Cabo Branco”).</li>
</ul>
</main><!--__RODAPE__--><div id="tip" role="tooltip"></div></div>
<script type="application/json" id="dados">{dados.replace("</", "<\\/")}</script>
<script>{JS}</script></body></html>"""


# --------------------------------------------------------------------------- Excel

def gerar_excel(caminho, ctx, df):
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    nomes = {"anuncios": "Anúncios", "preco_medio": "Preço médio (R$)", "preco_mediano": "Preço mediano (R$)",
             "m2_medio": "R$/m² médio", "m2_mediano": "R$/m² mediano", "area_media": "Área média (m²)",
             "condominio_medio": "Condomínio médio (R$)"}
    abas = {}
    cid = pd.concat({k: v for k, v in ctx["cidade"].items()}, names=["Finalidade", "Cidade"]).rename(columns=nomes)
    abas["Resumo cidade"] = cid.reset_index()
    for fin in ("venda", "aluguel"):
        if fin in ctx["bairros_todos"]:
            b = ctx["bairros_todos"][fin].sort_values("m2_medio", ascending=False).rename(columns=nomes)
            abas[f"{fin.capitalize()} por bairro"] = b.reset_index().rename(columns={"bairro": "Bairro"})
    abas["Comparativo bairros"] = pd.DataFrame(ctx["tabela"]).rename(columns={
        "bairro": "Bairro", "v_anuncios": "Venda: anúncios", "v_preco_medio": "Venda: preço médio",
        "v_preco_mediano": "Venda: preço mediano", "v_m2_medio": "Venda: R$/m² médio",
        "a_anuncios": "Aluguel: anúncios", "a_preco_medio": "Aluguel: preço médio",
        "a_preco_mediano": "Aluguel: preço mediano", "a_m2_medio": "Aluguel: R$/m² médio",
        "rentab": "Rentabilidade bruta a.a. (%)"})
    for chave, rot in (("tipos", "tipo"), ("quartos", "quartos")):
        partes = {f: t for f, t in ctx[chave].items()}
        if partes:
            abas[f"Por {rot}"] = pd.concat(partes, names=["Finalidade", rot.capitalize()]).rename(columns=nomes).reset_index()
    abas["Evolução"] = ctx["hist"].rename(columns={"data": "Data", "finalidade": "Finalidade",
                                                   "anuncios": "Anúncios", "m2_mediano": "R$/m² mediano"})
    cols = ["fonte", "finalidade", "tipo", "bairro", "preco", "area_m2", "preco_m2", "quartos", "banheiros",
            "vagas", "condominio", "iptu", "titulo", "url", "publicado_em"]
    abas["Anúncios usados"] = df[cols].sort_values(["finalidade", "bairro", "preco"])

    with pd.ExcelWriter(caminho, engine="openpyxl") as xw:
        for nome, d in abas.items():
            d.to_excel(xw, sheet_name=nome[:31], index=False)
            ws = xw.sheets[nome[:31]]
            ws.freeze_panes = "A2"
            ws.auto_filter.ref = ws.dimensions
            for cel in ws[1]:
                cel.font = Font(bold=True, color="FFFFFF")
                cel.fill = PatternFill("solid", fgColor="2370CD")
                cel.alignment = Alignment(wrap_text=True, vertical="center")
            ws.row_dimensions[1].height = 32
            for i, col in enumerate(d.columns, 1):
                letra = get_column_letter(i)
                nome_col = str(col)
                largura = max(len(nome_col) * 0.9, 10)
                if nome_col in ("Bairro", "bairro", "Cidade"):
                    largura = 28
                if nome_col == "titulo":
                    largura = 50
                if nome_col == "url":
                    largura = 40
                ws.column_dimensions[letra].width = min(largura, 50)
                if pd.api.types.is_float_dtype(d[col]):
                    fmt = '#,##0.00' if ("m²" in nome_col and "Área" not in nome_col) or nome_col in ("preco_m2",) else '#,##0'
                    if "%" in nome_col:
                        fmt = '0.0'
                    for cel in ws[letra][1:]:
                        cel.number_format = fmt


# --------------------------------------------------------------------------- principal

def gerar(log=print):
    con = banco.conectar()
    bruto, ultimas = carregar(con)
    if bruto.empty:
        raise SystemExit("O banco está vazio: rode a coleta primeiro (python coletar.py).")
    df, contagem = limpar(bruto)
    data_coleta = pd.to_datetime(bruto["ultima_coleta_em"]).max().strftime("%d/%m/%Y")

    ctx = {"cidade": {}, "tipos": {}, "quartos": {}, "bairros_todos": {}, "bairros_json": {},
           "contagem": contagem, "ultimas": ultimas, "data_coleta": data_coleta}
    for fin in ("venda", "aluguel"):
        d = df[df["finalidade"] == fin]
        if d.empty:
            ctx["bairros_json"][fin] = []
            continue
        ctx["cidade"][fin] = resumo(d)
        t = resumo(d, "tipo").sort_values("anuncios", ascending=False)
        ctx["tipos"][fin] = t
        q = d.assign(q=d["quartos"].clip(upper=4).map(lambda x: "4 ou mais" if x == 4 else ("sem info" if pd.isna(x) else str(int(x)))))
        ctx["quartos"][fin] = resumo(q[q["q"] != "sem info"], "q")
        b = resumo(d, "bairro")
        ctx["bairros_todos"][fin] = b
        ok = b[b["anuncios"] >= MIN_ANUNCIOS_BAIRRO].reset_index()
        ctx["bairros_json"][fin] = json.loads(ok.to_json(orient="records"))

    # comparativo venda x aluguel por bairro
    v = ctx["bairros_todos"].get("venda", pd.DataFrame())
    a = ctx["bairros_todos"].get("aluguel", pd.DataFrame())
    v = v[v["anuncios"] >= MIN_ANUNCIOS_BAIRRO].add_prefix("v_") if not v.empty else v
    a = a[a["anuncios"] >= MIN_ANUNCIOS_BAIRRO].add_prefix("a_") if not a.empty else a
    comp = v.join(a, how="outer") if not v.empty and not a.empty else (v if not v.empty else a)
    if "v_m2_medio" in comp and "a_m2_medio" in comp:
        comp["rentab"] = (comp["a_m2_medio"] * 12 / comp["v_m2_medio"] * 100).round(2)
    comp = comp.reset_index().rename(columns={"index": "bairro"})
    keep = ["bairro", "v_anuncios", "v_preco_medio", "v_preco_mediano", "v_m2_medio",
            "a_anuncios", "a_preco_medio", "a_preco_mediano", "a_m2_medio", "rentab"]
    comp = comp[[c for c in keep if c in comp]]
    ctx["tabela"] = json.loads(comp.to_json(orient="records"))
    for t in (ctx["tipos"], ctx["quartos"]):
        for fin in t:
            t[fin].index.name = "x"
    ctx["hist"] = serie_historica(con)
    con.close()

    PASTA_RELATORIOS.mkdir(parents=True, exist_ok=True)
    carimbo = datetime.now().strftime("%Y-%m-%d")
    arq_html = PASTA_RELATORIOS / f"relatorio_{carimbo}.html"
    arq_xlsx = PASTA_RELATORIOS / f"relatorio_{carimbo}.xlsx"
    cont = ctx["contagem"]
    sub = (f"Anúncios residenciais (apartamentos, casas, coberturas e kitnets/flats) coletados em {data_coleta} "
           f"(fonte: {', '.join(sorted(set(ultimas['fonte']))).upper()}). {num(cont['sem_repetidos'])} anúncios usados nas médias, "
           f"de {num(cont['brutos'])} coletados (os demais eram repetidos, de outros tipos ou tinham preço/área implausíveis).")
    pagina = tema.aplicar(gerar_html(ctx), "relatorio_atual.html", "Preços de imóveis por bairro", sub)
    arq_html.write_text(pagina, encoding="utf-8")
    (PASTA_RELATORIOS / "relatorio_atual.html").write_text(pagina, encoding="utf-8")
    gerar_excel(arq_xlsx, ctx, df)
    log(f"Anúncios coletados: {contagem['brutos']} · usados nas médias: {contagem['sem_repetidos']}")
    return arq_html, arq_xlsx
