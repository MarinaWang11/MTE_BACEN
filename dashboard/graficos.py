"""Figuras Plotly do dashboard.

Cores por função do dado (paleta validada com o validador de CVD do projeto):
- magnitude de risco (inadimplência, % em risco)  -> sequencial de um só matiz, vermelho
- ativo problemático                               -> sequencial laranja (2º contexto sequencial)
- volume (carteira)                                -> sequencial azul, neutro (não é "ruim" nem "bom")
- emprego (saldo / variação, tem sinal)            -> divergente vermelho (perda) · cinza (zero) · azul (ganho)
- identidade (modalidades, grupos)                 -> categórica em ordem fixa; a cor acompanha a entidade
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import plotly.io as pio

from dashboard.dados import MESES_ABREV, ORDEM_MODALIDADE, ORDEM_PORTE

# ----------------------------------------------------------------------------- tokens
TINTA = "#191919"          # texto principal
TINTA_2 = "#666666"        # eixos, legendas, subtítulos
GRADE = "#e7e7e7"          # linhas de grade (hairline)
EIXO = "#c2c2c2"
NEUTRO = "#9a9a9a"         # série de contexto / "Outros"
SUPERFICIE = "#ffffff"
FONTE_SANS = 'system-ui, -apple-system, "Segoe UI", Roboto, sans-serif'

SEQ_RISCO = ["#fdecec", "#f9c9c9", "#f3a0a0", "#ec6b6c", "#dc3c3d", "#b32526", "#7f1718"]
SEQ_PROBLEMATICO = ["#fef0e6", "#fcd2b6", "#f9ad82", "#f4844b", "#e0621f", "#b14a13", "#7a320c"]
SEQ_VOLUME = ["#cce3fd", "#9dc8f7", "#6aabf1", "#338ced", "#2370cd", "#1757ac", "#0e3d7e"]
DIV_EMPREGO = ["#b32526", "#ec6b6c", "#f6bcbc", "#efefef", "#9dc8f7", "#338ced", "#1757ac"]

COR_RISCO = "#dc3c3d"      # série principal de inadimplência
COR_GANHO = "#2370cd"      # saldo positivo
COR_PERDA = "#dc3c3d"      # saldo negativo
COR_SALARIO = "#6a4ce2"
COR_PONTO = "#257de0"

# Ordem validada (CVD ΔE ≥ 11,8 entre vizinhas); a cor é fixa por modalidade
COR_MODALIDADE = dict(zip(ORDEM_MODALIDADE,
                          ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2"]))
COR_GRUPO = {"Com garantia": "#257de0", "Sem garantia": "#f47230", "Outros": NEUTRO}

FONTE = "Fontes: BACEN — SCR.data; MTE — Novo CAGED; IBGE — malhas."

pio.templates["painel"] = go.layout.Template(
    layout=dict(
        font=dict(family=FONTE_SANS, color=TINTA, size=13),
        title=dict(font=dict(size=15, color=TINTA), x=0, xanchor="left"),
        paper_bgcolor=SUPERFICIE, plot_bgcolor=SUPERFICIE,
        xaxis=dict(gridcolor=GRADE, linecolor=EIXO, tickfont=dict(color=TINTA_2), title_font=dict(color=TINTA_2),
                   zeroline=False, automargin=True, showline=True),
        yaxis=dict(gridcolor=GRADE, linecolor=EIXO, tickfont=dict(color=TINTA_2), title_font=dict(color=TINTA_2),
                   zeroline=False, automargin=True),
        legend=dict(font=dict(color=TINTA_2), orientation="h", yanchor="top", y=-0.12, x=0, title_text=""),
        hoverlabel=dict(bgcolor=SUPERFICIE, bordercolor=EIXO, font=dict(color=TINTA, family=FONTE_SANS)),
        coloraxis=dict(colorbar=dict(thickness=12, outlinewidth=0, tickfont=dict(color=TINTA_2))),
        separators=",.",
        bargap=0.25,
        margin=dict(l=10, r=10, t=56, b=20),
    )
)
pio.templates.default = "painel"


def _finaliza(fig: go.Figure, altura: int) -> go.Figure:
    fig.update_layout(height=altura)
    return fig


def _com_mes(df: pd.DataFrame) -> pd.DataFrame:
    """Coluna 'mes' em português ('jan/25'), usada como eixo categórico ordenado (ticks e hover em PT)."""
    d = df.sort_values("data").copy()
    d["mes"] = [f"{MESES_ABREV[t.month - 1]}/{t.year % 100:02d}" for t in d["data"]]
    return d


def _eixo_mes(fig: go.Figure, d: pd.DataFrame) -> None:
    ordem = list(dict.fromkeys(d["mes"]))
    fig.update_xaxes(type="category", categoryorder="array", categoryarray=ordem,
                     dtick=3 if len(ordem) > 12 else 1, tickangle=0, title="")


def _rotulos_finais(fig: go.Figure, df: pd.DataFrame, x: str, y: str, serie: str, fmt: str = "{:.1f}%") -> None:
    """Rótulo direto no fim de cada linha (nome + último valor), com afastamento mínimo entre rótulos."""
    ult = df.sort_values(x).groupby(serie, observed=True).tail(1).sort_values(y)
    if ult.empty:
        return
    faixa = (df[y].max() - df[y].min()) or 1.0
    passo, pos = faixa * 0.06, []
    for v in ult[y]:
        pos.append(max(v, pos[-1] + passo) if pos else v)
    for (_, r), yy in zip(ult.iterrows(), pos):
        fig.add_annotation(x=r[x], y=yy, text=f"{r[serie]} · {fmt.format(r[y]).replace('.', ',')}", showarrow=False,
                           xanchor="left", xshift=8, font=dict(size=11, color=TINTA_2))
    fig.update_layout(margin=dict(r=190))


# ----------------------------------------------------------------------------- mapas
def mapa(df: pd.DataFrame, geojson: dict, coluna: str, titulo: str, rotulo: str,
         escala: list[str], centro_zero: bool = False, formato: str = ".2f") -> go.Figure:
    extra = {}
    if centro_zero:
        lim = float(np.nanmax(np.abs(df[coluna]))) or 1.0
        extra = dict(color_continuous_midpoint=0, range_color=(-lim, lim))
    fig = px.choropleth(
        df, geojson=geojson, locations="uf", featureidkey="properties.sigla",
        color=coluna, color_continuous_scale=escala, hover_name="uf",
        hover_data={"uf": False, "regiao": True, coluna: f":{formato}"},
        labels={coluna: rotulo, "regiao": "Região"}, **extra,
    )
    fig.update_traces(marker_line_color=SUPERFICIE, marker_line_width=0.8)
    fig.update_geos(fitbounds="locations", visible=False, bgcolor=SUPERFICIE)
    fig.update_layout(title=titulo, coloraxis_colorbar=dict(title=rotulo), margin=dict(l=0, r=0, t=50, b=0))
    return _finaliza(fig, 460)


# ----------------------------------------------------------------------------- séries mensais
def taxas_mes(cred_mes: pd.DataFrame) -> go.Figure:
    d = _com_mes(cred_mes).melt(id_vars="mes", value_vars=["taxa_inadimplencia_pct", "taxa_problematico_pct"],
                                var_name="serie", value_name="valor")
    d["serie"] = d["serie"].map({"taxa_inadimplencia_pct": "Inadimplência",
                                 "taxa_problematico_pct": "Ativo problemático"})
    fig = px.line(d, x="mes", y="valor", color="serie", markers=True,
                  color_discrete_map={"Inadimplência": COR_RISCO, "Ativo problemático": NEUTRO},
                  labels={"mes": "", "valor": "% da carteira", "serie": ""},
                  title="Inadimplência e ativo problemático (% da carteira)")
    fig.update_traces(line_width=2, marker_size=7, hovertemplate="%{fullData.name}: %{y:.2f}%<extra></extra>")
    fig.update_traces(line_width=3, selector=dict(name="Inadimplência"))
    fig.update_layout(hovermode="x unified")
    _eixo_mes(fig, d)
    _rotulos_finais(fig, d, "mes", "valor", "serie", "{:.2f}%")
    return _finaliza(fig, 380)


def saldo_mes(emp_mes: pd.DataFrame) -> go.Figure:
    d = _com_mes(emp_mes)
    cores = np.where(d["saldo"] >= 0, COR_GANHO, COR_PERDA)
    fig = go.Figure(go.Bar(x=d["mes"], y=d["saldo"], marker_color=cores,
                           marker_cornerradius=4, hovertemplate="%{x}: %{y:,.0f} vagas<extra></extra>"))
    _eixo_mes(fig, d)
    fig.add_hline(y=0, line_color=EIXO, line_width=1)
    fig.update_layout(title="Saldo de empregos formais por mês (azul = criação, vermelho = perda)",
                      yaxis_title="vagas", xaxis_title="", yaxis_tickformat=",.0f")
    return _finaliza(fig, 340)


def salario_mes(emp_mes: pd.DataFrame) -> go.Figure:
    d = _com_mes(emp_mes)
    fig = go.Figure(go.Scatter(x=d["mes"], y=d["salario_admissao"], mode="lines+markers",
                               line=dict(color=COR_SALARIO, width=2), marker=dict(size=7),
                               hovertemplate="%{x}: R$ %{y:,.0f}<extra></extra>"))
    _eixo_mes(fig, d)
    fig.update_layout(title="Salário médio real de admissão — Brasil (R$)", yaxis_title="R$", xaxis_title="")
    return _finaliza(fig, 340)


# ----------------------------------------------------------------------------- modalidades e renda
def barras_modalidade(df: pd.DataFrame) -> go.Figure:
    d = df.sort_values("taxa_inadimplencia_pct")
    fig = px.bar(d, x="taxa_inadimplencia_pct", y="modalidade", orientation="h", color="grupo_garantia",
                 color_discrete_map=COR_GRUPO, text="taxa_inadimplencia_pct",
                 category_orders={"grupo_garantia": ["Com garantia", "Sem garantia", "Outros"]},
                 custom_data=["carteira_bi"],
                 labels={"taxa_inadimplencia_pct": "Inadimplência (%)", "modalidade": "", "grupo_garantia": ""},
                 title="Inadimplência por modalidade")
    fig.update_traces(texttemplate="%{x:.1f}%", textposition="outside", textfont_color=TINTA_2,
                      marker_cornerradius=4, cliponaxis=False,
                      hovertemplate="%{y}: %{x:.2f}%<br>Carteira (último mês): R$ %{customdata[0]:.1f} bi<extra></extra>")
    fig.update_yaxes(categoryorder="array", categoryarray=d["modalidade"].tolist(), showline=False)
    fig.update_xaxes(showgrid=False, showticklabels=False, showline=False, title="")
    return _finaliza(fig, 420)


def heatmap_modalidade_porte(df: pd.DataFrame) -> go.Figure:
    tab = df.pivot_table(index="modalidade", columns="porte", values="taxa_inadimplencia_pct", observed=True)
    tab = tab.reindex(index=[m for m in ORDEM_MODALIDADE if m in tab.index],
                      columns=[p for p in ORDEM_PORTE if p in tab.columns])
    fig = px.imshow(tab, color_continuous_scale=SEQ_RISCO, text_auto=".1f", aspect="auto",
                    labels=dict(color="Inadimplência (%)", x="Faixa de renda do tomador (salários mínimos)", y=""),
                    title="Inadimplência (%) por modalidade × faixa de renda")
    fig.update_traces(xgap=2, ygap=2, hovertemplate="%{y} · %{x}: %{z:.2f}%<extra></extra>")
    fig.update_xaxes(side="bottom", showline=False)
    fig.update_yaxes(showline=False)
    return _finaliza(fig, 420)


def linhas_modalidade(df: pd.DataFrame) -> go.Figure:
    df = _com_mes(df)
    fig = px.line(df, x="mes", y="taxa_inadimplencia_pct", color="modalidade", markers=True,
                  color_discrete_map=COR_MODALIDADE,
                  category_orders={"modalidade": [m for m in ORDEM_MODALIDADE if m in set(df["modalidade"])]},
                  labels={"mes": "", "taxa_inadimplencia_pct": "Inadimplência (%)", "modalidade": ""},
                  title="Evolução da inadimplência por modalidade")
    fig.update_traces(line_width=2, marker_size=6, hovertemplate="%{fullData.name}: %{y:.2f}%<extra></extra>")
    fig.update_layout(hovermode="x unified")
    _eixo_mes(fig, df)
    _rotulos_finais(fig, df, "mes", "taxa_inadimplencia_pct", "modalidade")
    return _finaliza(fig, 500)


def linhas_grupo(df: pd.DataFrame) -> go.Figure:
    df = _com_mes(df)
    fig = px.line(df, x="mes", y="taxa_inadimplencia_pct", color="grupo_garantia", markers=True,
                  color_discrete_map=COR_GRUPO,
                  labels={"mes": "", "taxa_inadimplencia_pct": "Inadimplência (%)", "grupo_garantia": ""},
                  title="Com garantia × sem garantia")
    fig.update_traces(line_width=2.5, marker_size=7, hovertemplate="%{fullData.name}: %{y:.2f}%<extra></extra>")
    fig.update_layout(hovermode="x unified")
    _eixo_mes(fig, df)
    _rotulos_finais(fig, df, "mes", "taxa_inadimplencia_pct", "grupo_garantia")
    return _finaliza(fig, 500)


# ----------------------------------------------------------------------------- emprego x inadimplência
def dispersao_emprego(df: pd.DataFrame, x: str, y: str, rotulo_x: str, rotulo_y: str, titulo: str) -> go.Figure:
    fig = px.scatter(df, x=x, y=y, size="carteira_bi", text="uf", size_max=38,
                     hover_name="uf", hover_data={"regiao": True, "carteira_bi": ":.1f", "uf": False},
                     labels={x: rotulo_x, y: rotulo_y, "regiao": "Região", "carteira_bi": "Carteira (R$ bi)"},
                     title=titulo)
    fig.update_traces(marker=dict(color=COR_PONTO, opacity=0.75, line=dict(color=SUPERFICIE, width=2)),
                      textposition="top center", textfont=dict(size=11, color=TINTA_2))
    if len(df) >= 3 and df[x].nunique() > 1:
        a, b = np.polyfit(df[x], df[y], 1)
        xs = np.linspace(df[x].min(), df[x].max(), 50)
        fig.add_trace(go.Scatter(x=xs, y=a * xs + b, mode="lines", name="tendência linear",
                                 line=dict(color=NEUTRO, width=2), hoverinfo="skip"))
    fig.update_layout(showlegend=False)
    return _finaliza(fig, 460)


# ----------------------------------------------------------------------------- risco previsto
def histograma_risco(df: pd.DataFrame, limiar: float) -> go.Figure:
    cont, bordas = np.histogram(df["prob_risco_critico"], bins=20, range=(0, 1))
    centros = (bordas[:-1] + bordas[1:]) / 2
    cores = np.where(centros >= limiar, COR_RISCO, "#d5d5d5")
    fig = go.Figure(go.Bar(x=centros, y=cont, width=0.046, marker_color=cores, marker_cornerradius=3,
                           customdata=np.c_[bordas[:-1], bordas[1:]],
                           hovertemplate="%{customdata[0]:.2f}–%{customdata[1]:.2f}: %{y} segmentos<extra></extra>"))
    fig.add_vline(x=limiar, line_color=TINTA_2, line_width=1.5,
                  annotation_text=f"limiar {limiar:.2f}".replace(".", ","), annotation_font_color=TINTA_2)
    fig.update_layout(title="Distribuição da probabilidade prevista (vermelho = acima do limiar)",
                      xaxis_title="Probabilidade de risco crítico", yaxis_title="segmentos")
    fig.update_xaxes(range=[0, 1])
    return _finaliza(fig, 400)
