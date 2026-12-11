"""Tema visual comum às páginas: cores inspiradas na bandeira de João Pessoa
(vermelho, branco e preto), azul do mar para o aluguel e dourado do sol.

Projeto independente: não usa brasão nem marca da Prefeitura.
Paleta dos gráficos validada (contraste e daltonismo) nos modos claro e escuro.
"""

PAGINAS = [
    ("insights_atual.html", "Panorama do mercado"),
    ("investimento_atual.html", "Onde investir"),
    ("relatorio_atual.html", "Tabelas por bairro"),
]

CSS = """/* Hallmark · checked: 2026-12-08 · genre: editorial (inferred) · shape: app screen
 * floor: 0 open · fixed: 7a, 26a, 26b, 34, 40, 48, 63, 67, F3, F23, F25 (first column pinned) · structural: printed in the handoff
 * answered 73, 72: the "covered" text is rows clipped inside scrolling lists and tables, not overlapping marks
 * answered 56: the sticky th share one header row, they are one band
 * reworded " · fonte: OLX" to " (fonte: OLX)", the confidence key's " · " to "; ", chart heads "X · venda" to "X (venda)"
 *   and "compra ~ · aluga ~" to commas · 63 names them
 * finish-review: subagent, fix · 4 of 5 resolved (panels flattened, dots, budget cards, clipped tables + scatter labels);
 *   kept the sea-blue rent series: the owner chose it. Also fixed: #vagas lacked .hb, so its bars never drew
 * built: the project · redesign: polish · v2.0.0 */
:root{color-scheme:light;
 --jp-preto:#1f1a17;--jp-vermelho:#da251d;--jp-cinza:#dededd;--jp-branco:#f8f5f1;
 --sobre-escuro:#f8f5f1;--sobre-escuro-2:#cfcac6;--sobre-escuro-3:#bdb7b2;--linha-escuro:rgba(248,245,241,.22);
 --font-texto:system-ui,-apple-system,"Segoe UI",sans-serif;
 --font-titulo:Georgia,"Iowan Old Style","Times New Roman",serif;
 --surface-1:#fffdfa;--page:#f7f5f2;--ink:#1f1a17;--ink-2:#5f5955;--grid:#ebe7e3;--axis:#c4beb8;
 --campo:#8a837d;--foco:#b51d16;--sombra:rgba(31,26,23,.14);
 --border:rgba(31,26,23,.12);--wash:rgba(218,37,29,.06);--nodata:#ebe8e5;
 --venda:#da251d;--aluguel:#257de0;--s1:#da251d;--s2:#257de0;--s3:#d99a1e;--s4:#00a888;--good:#006c10}
@media (prefers-color-scheme:dark){:root{color-scheme:dark;
 --surface-1:#1b1817;--page:#0f0d0c;--ink:#efedeb;--ink-2:#a39d98;--grid:#322d2a;--axis:#4d4743;
 --campo:#857d77;--foco:#f6877d;--sombra:rgba(0,0,0,.5);
 --border:rgba(248,245,241,.10);--wash:rgba(239,75,66,.10);--nodata:#2c2826;
 --venda:#ef4b42;--aluguel:#338ced;--s1:#ef4b42;--s2:#338ced;--s3:#d28e05;--s4:#00a888;--good:#53c556}}
:root[data-theme="dark"]{color-scheme:dark;--surface-1:#1b1817;--page:#0f0d0c;--ink:#efedeb;--ink-2:#a39d98;
 --grid:#322d2a;--axis:#4d4743;--campo:#857d77;--foco:#f6877d;--sombra:rgba(0,0,0,.5);
 --border:rgba(248,245,241,.10);--wash:rgba(239,75,66,.10);--nodata:#2c2826;
 --venda:#ef4b42;--aluguel:#338ced;--s1:#ef4b42;--s2:#338ced;--s3:#d28e05;--s4:#00a888;--good:#53c556}
html,body{overflow-x:clip}
body{margin:0;font-family:var(--font-texto)}
.viz-root{background:var(--page);color:var(--ink);min-height:100vh}
.viz-root>main{padding:0 20px 56px}
.viz-root h1,.viz-root h2{font-family:var(--font-titulo);font-weight:700;text-wrap:balance;overflow-wrap:break-word;min-width:0}
.viz-root h3{text-wrap:balance}
.viz-root p{text-wrap:pretty}
:focus-visible{outline:2px solid var(--foco);outline-offset:2px}
.jp-hero :where(a):focus-visible{outline-color:var(--sobre-escuro)}
:where(button):active{transform:translateY(1px)}
:where(button,select,input):disabled{opacity:.5;cursor:not-allowed}
/* cabeçalho: preto da bandeira, com as listras vermelhas e brancas embaixo */
.jp-hero{background:var(--jp-preto);color:var(--sobre-escuro);position:relative;overflow:clip}
.jp-hero::after{content:"";position:absolute;left:0;right:0;bottom:0;height:4px;
 background:repeating-linear-gradient(90deg,var(--jp-vermelho) 0 64px,var(--jp-branco) 64px 72px)}
.jp-hero-in{max-width:1160px;margin:0 auto;padding:24px 20px 32px;display:grid;grid-template-columns:minmax(0,1fr) auto;gap:28px;align-items:center}
.jp-topo{display:flex;align-items:baseline;justify-content:space-between;gap:16px;flex-wrap:wrap;margin-bottom:24px}
.jp-marca{font-size:14px;color:var(--sobre-escuro-2)}
.jp-marca b{color:var(--sobre-escuro);font-family:var(--font-titulo);font-size:17px;margin-right:8px}
.jp-nav{display:flex;gap:20px;flex-wrap:wrap}
.jp-nav a{font-size:14px;color:var(--sobre-escuro-2);text-decoration:none;padding:4px 0;border-bottom:2px solid transparent}
.jp-nav a:hover{color:var(--sobre-escuro);border-bottom-color:var(--linha-escuro)}
.jp-nav a:active{color:var(--sobre-escuro-3)}
.jp-nav a.on{color:var(--sobre-escuro);border-bottom-color:var(--jp-vermelho);font-weight:600}
.jp-hero h1{font-size:36px;line-height:1.12;margin:0 0 12px;color:var(--sobre-escuro);max-width:760px}
.jp-hero .jp-sub{font-size:15px;line-height:1.6;color:var(--sobre-escuro-2);margin:0;max-width:760px}
.jp-hero .jp-sub b{color:var(--sobre-escuro)}
.jp-bandeira{display:grid;grid-template-columns:1fr 26px 1fr;width:168px;height:107px;background:var(--jp-preto);
 border:1px solid var(--linha-escuro);border-radius:2px;overflow:clip}
.jp-bandeira span{background:repeating-linear-gradient(180deg,var(--jp-branco) 0 14.2857%,var(--jp-vermelho) 14.2857% 28.5714%);
 border-top:1px solid var(--jp-preto)}
.jp-bandeira i{display:flex;align-items:center;justify-content:center}
.jp-bandeira i::before{content:"";width:12px;height:12px;border-radius:50%;background:var(--jp-cinza)}
@media (max-width:720px){.jp-hero-in{grid-template-columns:minmax(0,1fr)}.jp-bandeira{display:none}.jp-hero h1{font-size:28px}}
.jp-conteudo{max-width:1160px;margin:0 auto}
/* títulos de seção: filete fino acima, como num caderno de jornal */
.viz-root main h2{border-top:1px solid var(--ink);padding-top:16px}
/* rodapé */
.jp-rodape{background:var(--jp-preto);color:var(--sobre-escuro-3);font-size:13px;line-height:1.6}
.jp-rodape div{max-width:1160px;margin:0 auto;padding:20px}
.jp-rodape::before{content:"";display:block;height:4px;background:repeating-linear-gradient(90deg,var(--jp-vermelho) 0 64px,var(--jp-branco) 64px 72px)}
"""


def cabecalho(ativo, titulo, subtitulo_html="", sub_id=None):
    marca = ' class="on"'
    nav = "".join(f'<a href="{href}"{marca if href == ativo else ""}>{rot}</a>' for href, rot in PAGINAS)
    sid = f' id="{sub_id}"' if sub_id else ""
    return f"""<header class="jp-hero"><div class="jp-hero-in"><div>
  <div class="jp-topo"><div class="jp-marca"><b>Imóveis JP</b>João Pessoa, Paraíba</div><nav class="jp-nav">{nav}</nav></div>
  <h1>{titulo}</h1><p class="jp-sub"{sid}>{subtitulo_html}</p></div>
  <div class="jp-bandeira" aria-hidden="true" title="Cores da bandeira de João Pessoa"><span></span><i></i><span></span></div>
</div></header>"""


RODAPE = """<footer class="jp-rodape"><div>Projeto independente de análise de anúncios imobiliários de João Pessoa, feito com dados públicos de anúncios
e a malha de bairros do IBGE. Não é um site oficial da Prefeitura de João Pessoa nem de nenhum portal de anúncios.
As cores fazem referência à bandeira do município.</div></footer>"""


def aplicar(pagina, ativo, titulo, subtitulo_html="", sub_id=None):
    """Substitui os marcadores do tema num modelo HTML."""
    return (pagina.replace("/*__TEMA_CSS__*/", CSS)
            .replace("<!--__CABECALHO__-->", cabecalho(ativo, titulo, subtitulo_html, sub_id))
            .replace("<!--__RODAPE__-->", RODAPE))
