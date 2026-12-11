# Tesouro Selic x imóvel em João Pessoa (10 anos)

```powershell
python comparar.py            # baixa FipeZAP + Banco Central de novo e recalcula
python comparar.py --offline  # recalcula com o que já está em dados/
```

| Caminho | O que tem |
|---|---|
| `comparar.py` | Simulação inteira; premissas no topo do arquivo |
| `dados/` | FipeZAP (`fipezap.xlsx`) e séries do Banco Central (`sgs_*.json`) baixados |
| `resultados.xlsx` | Resumo, mês a mês, ano a ano, outras datas de início, sensibilidade |
| `saida/*.json` | Os mesmos números, no formato que o relatório online lê |
| `pagina/index.html` | Cópia da página do relatório |

Lacunas: o FipeZAP de João Pessoa começa em jan/2018 (venda) e jan/2022 (aluguel). Antes disso, o preço segue a
média de Recife, Salvador e Fortaleza, e o aluguel segue o FipeZAP nacional.
