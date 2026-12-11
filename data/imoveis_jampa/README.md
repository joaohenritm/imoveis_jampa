# Imóveis em João Pessoa

Coleta anúncios de venda e aluguel de imóveis residenciais em João Pessoa, guarda tudo num banco
SQLite com histórico e gera um relatório (HTML + Excel) com preços médios da cidade e por bairro.

## Como usar

```powershell
pip install -r requirements.txt

python coletar.py                  # coleta tudo (~30 min) e gera o relatório
python coletar.py --so-relatorio   # só refaz o relatório com o que já está no banco
python coletar.py --finalidade aluguel
python coletar.py --teste          # coleta só 2 páginas por busca, para ver se está funcionando
```

Rodando a coleta de tempos em tempos (por exemplo, uma vez por mês), o banco acumula o histórico
e a seção "Evolução" do relatório passa a mostrar como o R$/m² mudou.

## Pastas

| Caminho | O que tem |
|---|---|
| `coletar.py` | Programa principal |
| `imoveis/fontes/olx.py` | Coletor da OLX |
| `imoveis/config.py` | Ajustes: pausas, faixas de preço plausíveis, mínimo de anúncios por bairro, nomes de bairros unificados |
| `imoveis/relatorio.py` | Cálculos e geração do relatório |
| `dados/imoveis.db` | Banco SQLite |
| `relatorios/` | Relatórios gerados: `relatorio_*` (médias por bairro, HTML + Excel), `insights_*` (panorama com mapa), `investimento_*` (rentabilidade e oportunidades, HTML + Excel). Os arquivos `*_atual.html` são sempre a versão mais recente |
| `imoveis/insights.py`, `imoveis/investimento.py` | Cálculos dos relatórios de panorama e de investimento |
| `imoveis/geo/` | Contornos dos bairros (IBGE, Censo 2022), gerados por `ferramentas/gerar_geojson_bairros.py` |

## Banco de dados (`dados/imoveis.db`)

- **anuncios**: um registro por anúncio, com fonte, finalidade, tipo, bairro, preço, área, R$/m², quartos,
  banheiros, vagas, condomínio, IPTU, link, data de publicação, e quando foi visto pela primeira e pela última vez.
- **historico_precos**: o preço de cada anúncio em cada coleta. Mostra baixas de preço e serve para a evolução.
- **coletas**: cada execução, com data, quantidade de anúncios e status (`ok`, `parcial` ou `erro`).

Dá para abrir o banco com o [DB Browser for SQLite](https://sqlitebrowser.org/) ou pelo pandas:

```python
import sqlite3, pandas as pd
df = pd.read_sql("SELECT * FROM anuncios", sqlite3.connect("dados/imoveis.db"))
```

## Como as médias são calculadas

- Só entram imóveis residenciais (apartamento, casa, cobertura e kitnet/flat). Os demais tipos continuam no banco.
- Saem anúncios com preço ou área implausíveis (as faixas estão em `config.py`).
- O mesmo imóvel anunciado várias vezes (mesmo bairro, tipo, preço, área e quartos) conta uma vez só.
- São preços **pedidos** nos anúncios, não os valores de fechamento.

## Acrescentar outra fonte

Crie um módulo em `imoveis/fontes/` com `FONTE = "nome"` e uma função
`coletar(finalidade, salvar, log, max_paginas)` que chame `salvar(lista)` com dicionários nos campos da tabela
`anuncios`. Depois registre o módulo em `imoveis/fontes/__init__.py`.
