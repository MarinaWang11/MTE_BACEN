# Mercado de Trabalho e Inadimplência do Crédito Pessoa Física no Brasil (2025–2026)

Trabalho Prático Final — **Tecnologias para Data Science** (UFSJ / DCOMP, Prof.ª Carolina Xavier).

Integração de **SCR.data (Banco Central)** e **Novo CAGED (Ministério do Trabalho e Emprego)** por UF e mês,
de jan/2025 a set/2026, para investigar se o mercado de trabalho formal ajuda a explicar e prever a
inadimplência do crédito às famílias.

## Links

- **Repositório:** https://github.com/MarinaWang11/MTE_BACEN.git
- **Dashboard publicado:** [mercado-trabalho-inadimplencia-credito-pf.streamlit.app](https://mercado-trabalho-inadimplencia-credito-pf.streamlit.app/)

## Perguntas de pesquisa e principais achados

| # | Pergunta | Achado |
|---|---|---|
| 1 | Há correlação significativa entre a variação do emprego formal / salário de admissão e a inadimplência PF nos estados? | Sim, fraca e negativa **dentro de cada UF ao longo do tempo** (efeitos fixos de UF e mês): mais emprego → menos inadimplência 2–3 meses depois (ρ ≈ −0,16; p < 0,001). Entre UFs não há relação; a correlação com o salário médio de admissão desaparece quando se remove a tendência. |
| 2 | O efeito difere entre crédito com garantia e sem garantia? | Sim. Só o crédito **sem garantia** responde (sobretudo o **cartão**, ρ ≈ −0,13); consignado, habitacional e veículos não. Diferença significativa (z de Fisher, p = 0,005). |
| 3 | É possível classificar segmentos estaduais em risco crítico com Random Forest? | Sim (ROC-AUC ≈ 0,94 fora da amostra), mas o poder preditivo vem do **perfil da carteira** (modalidade, faixa de renda, tamanho); os indicadores do CAGED não acrescentam desempenho. |

## Fontes de dados

| Fonte | Conteúdo | Onde obter | Pasta local |
|---|---|---|---|
| BACEN — SCR.data | Operações de crédito por UF, modalidade, porte etc. (CSV mensal, ≈ 14 milhões de linhas no período) | [dadosabertos.bcb.gov.br — SCR.data](https://dadosabertos.bcb.gov.br/dataset/scr_data) | `data/scrdata_2025/`, `data/scrdata_2026/` |
| MTE — Novo CAGED | Tabelas mensais (`3-tabelas_<Mês> de <Ano>.xlsx`): saldo por UF (Tabela 2) e salário médio de admissão (Tabela 9) | [PDET / Novo CAGED](https://www.gov.br/trabalho-e-emprego/pt-br/assuntos/estatisticas-trabalho/novo-caged) | `data/CAGED_2025/`, `data/CAGED_2026/` |
| IBGE — Malhas territoriais | Limites das UFs (GeoJSON) para o mapa | [API de malhas do IBGE](https://servicodados.ibge.gov.br/api/docs/malhas?versao=3) | `data/geo/br_uf.geojson` |

Os dados brutos (≈ 5,5 GB) **não** estão no repositório. Os dados tratados que alimentam o dashboard estão
em `data/processed/` (gerados pelo notebook).

## Estrutura

```
├── tp.ipynb               # pipeline completo: carga, limpeza, integração, EDA, P1–P3, ML
├── app.py                 # dashboard Streamlit
├── dashboard/
│   ├── dados.py           # carga, filtros e agregações
│   └── graficos.py        # figuras Plotly (mapas, séries, heatmaps)
├── data/
│   ├── processed/         # parquets gerados pelo notebook (versionados)
│   └── geo/br_uf.geojson  # malha das UFs (IBGE)
└── requirements.txt
```

## Como reproduzir

```bash
python -m venv .venv            # ou: conda create -n tp python=3.12
.venv\Scripts\activate          # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```

1. **Dashboard** (usa só `data/processed/`):
   ```bash
   streamlit run app.py
   ```
2. **Notebook** (precisa dos dados brutos nas pastas da tabela acima): abra `tp.ipynb` e execute todas as
   células. Ele regrava `data/processed/`.

## Dashboard

Filtros: período (ano/mês), região, UF, modalidade de crédito e porte (faixa de renda). Todos os KPIs,
gráficos e mapas são recalculados conforme os filtros.

- **Mapas e evolução:** mapas coropléticos estaduais da inadimplência / ativo problemático / carteira e do
  saldo / variação do emprego; série temporal de crédito e emprego.
- **Modalidades e renda:** inadimplência por modalidade, heatmap modalidade × faixa de renda, com × sem garantia.
- **Emprego × inadimplência:** dispersão por UF com tendência e correlação de Spearman.
- **Risco previsto (ML):** probabilidade de risco crítico por segmento (Random Forest), mapa da carteira em risco.

