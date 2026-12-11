# Imóveis em João Pessoa

Análise do mercado imobiliário residencial de João Pessoa (PB) em duas frentes: o que está sendo anunciado hoje e se o imóvel rendeu mais que o Tesouro Selic nos últimos 10 anos.

## 1. Coleta e relatórios de anúncios

Pasta [`data/imoveis_jampa`](data/imoveis_jampa)

Coleta anúncios de venda e aluguel na OLX, guarda em um banco SQLite com histórico de preços e gera:

- **Médias por bairro** (HTML e Excel)
- **Panorama com mapa**: preços por bairro e região, faixas de preço, tamanho e tipo
- **Investimento**: rentabilidade do aluguel e anúncios com preço por m² abaixo de imóveis parecidos

```powershell
cd data/imoveis_jampa
pip install -r requirements.txt
python coletar.py --teste   # coleta curta, para conferir se funciona
python coletar.py           # coleta completa, cerca de 30 minutos
```

## 2. Tesouro Selic x imóvel (10 anos)

Pasta [`selic_vs_imoveis`](selic_vs_imoveis)

Simula quanto rendeu cada investimento, considerando custos e impostos, com dados do FipeZAP e do Banco Central.

```powershell
cd selic_vs_imoveis
python comparar.py
```

Usa as mesmas dependências da pasta anterior. O FipeZAP de João Pessoa começa em 2018 (venda) e 2022 (aluguel); antes disso, a conta usa séries de apoio.

## Limitações

- Os valores dos anúncios são preços **pedidos**, não preços de fechamento.
- A remoção de anúncios repetidos é aproximada.
- A base de anúncios e os relatórios gerados não estão no repositório. É preciso rodar a coleta para tê-los.
- É um estudo pessoal, não uma recomendação de investimento.
