"""Carga, filtragem e agregação dos dados tratados pelo notebook (data/processed)."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import streamlit as st

RAIZ = Path(__file__).resolve().parent.parent
PROCESSADOS = RAIZ / "data" / "processed"
GEOJSON_UF = RAIZ / "data" / "geo" / "br_uf.geojson"

MESES_ABREV = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]
ORDEM_REGIOES = ["Norte", "Nordeste", "Centro-Oeste", "Sudeste", "Sul"]

# Nomes curtos para exibição (os longos não cabem em legendas, eixos e botões)
MODALIDADE_CURTA = {
    "Empréstimo com consignação em folha": "Consignado",
    "Empréstimo sem consignação em folha": "Pessoal sem consignação",
}
# Ordem fixa = ordem das cores categóricas (a cor acompanha a modalidade, nunca a posição)
ORDEM_MODALIDADE = [
    "Consignado", "Cartão de crédito", "Habitacional", "Pessoal sem consignação",
    "Veículos", "Rural e agroindustrial", "Outros créditos",
]
PORTE_CURTO = {
    "Sem rendimento": "Sem rendimento",
    "Até 1 salário mínimo": "Até 1 SM",
    "Mais de 1 a 2 salários mínimos": "1 a 2 SM",
    "Mais de 2 a 3 salários mínimos": "2 a 3 SM",
    "Mais de 3 a 5 salários mínimos": "3 a 5 SM",
    "Mais de 5 a 10 salários mínimos": "5 a 10 SM",
    "Mais de 10 a 20 salários mínimos": "10 a 20 SM",
    "Acima de 20 salários mínimos": "Acima de 20 SM",
    "Indisponível": "Não informada",
}
ORDEM_PORTE = list(PORTE_CURTO.values())
SOMAS_CREDITO = ["carteira_ativa", "carteira_inadimplida", "ativo_problematico"]


def rotulo_mes(data_base: int) -> str:
    """202609 -> 'set/2026'."""
    return f"{MESES_ABREV[data_base % 100 - 1]}/{data_base // 100}"


def _nomes_curtos(df: pd.DataFrame) -> pd.DataFrame:
    return df.assign(
        modalidade=df["modalidade"].replace(MODALIDADE_CURTA),
        porte=df["porte"].replace(PORTE_CURTO),
    )


@st.cache_data(show_spinner="Carregando dados...")
def carregar() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    segmentos = _nomes_curtos(pd.read_parquet(PROCESSADOS / "painel_segmentos.parquet"))
    painel_uf = pd.read_parquet(PROCESSADOS / "painel_uf.parquet")
    risco = _nomes_curtos(pd.read_parquet(PROCESSADOS / "risco_previsto.parquet"))
    regiao_uf = painel_uf.drop_duplicates("uf").set_index("uf")["regiao"]
    risco["regiao"] = risco["uf"].map(regiao_uf)
    for df in (segmentos, painel_uf):
        df["data"] = pd.to_datetime(df["data_base"].astype(str), format="%Y%m")
    return segmentos, painel_uf, risco


@st.cache_data
def carregar_geojson() -> dict:
    with open(GEOJSON_UF, encoding="utf-8") as f:
        return json.load(f)


@dataclass(frozen=True)
class Filtros:
    mes_inicio: int
    mes_fim: int
    ufs: tuple[str, ...]
    modalidades: tuple[str, ...]
    portes: tuple[str, ...]

    @property
    def rotulo_periodo(self) -> str:
        if self.mes_inicio == self.mes_fim:
            return rotulo_mes(self.mes_inicio)
        return f"{rotulo_mes(self.mes_inicio)} a {rotulo_mes(self.mes_fim)}"


def filtrar_credito(segmentos: pd.DataFrame, f: Filtros, periodo: bool = True) -> pd.DataFrame:
    m = (
        segmentos["uf"].isin(f.ufs)
        & segmentos["modalidade"].isin(f.modalidades)
        & segmentos["porte"].isin(f.portes)
    )
    if periodo:
        m &= segmentos["data_base"].between(f.mes_inicio, f.mes_fim)
    return segmentos[m]


def filtrar_emprego(painel_uf: pd.DataFrame, f: Filtros) -> pd.DataFrame:
    """CAGED é por UF: só os filtros de período e localidade se aplicam."""
    m = painel_uf["uf"].isin(f.ufs) & painel_uf["data_base"].between(f.mes_inicio, f.mes_fim)
    return painel_uf[m]


def com_taxas(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["taxa_inadimplencia_pct"] = df["carteira_inadimplida"] / df["carteira_ativa"] * 100
    df["taxa_problematico_pct"] = df["ativo_problematico"] / df["carteira_ativa"] * 100
    return df


def credito_por(df: pd.DataFrame, chaves: list[str]) -> pd.DataFrame:
    """Soma carteiras e recalcula taxas (média ponderada pela carteira)."""
    return com_taxas(df.groupby(chaves, as_index=False, observed=True)[SOMAS_CREDITO].sum())


def credito_por_uf_no_periodo(df: pd.DataFrame) -> pd.DataFrame:
    """Taxas ponderadas no período e carteira do último mês, por UF."""
    taxas = credito_por(df, ["uf", "regiao"])
    ultimo = df[df["data_base"] == df["data_base"].max()].groupby("uf", as_index=False)["carteira_ativa"].sum()
    return taxas.drop(columns="carteira_ativa").merge(ultimo, on="uf")


def emprego_por_uf_no_periodo(df: pd.DataFrame) -> pd.DataFrame:
    return df.groupby(["uf", "regiao"], as_index=False).agg(
        saldo=("saldo", "sum"),
        admissoes=("admissoes", "sum"),
        desligamentos=("desligamentos", "sum"),
        variacao_emprego_pct=("variacao_emprego_pct", "sum"),
    )


def emprego_por_mes(df: pd.DataFrame) -> pd.DataFrame:
    return df.groupby(["data_base", "data"], as_index=False).agg(
        saldo=("saldo", "sum"),
        admissoes=("admissoes", "sum"),
        desligamentos=("desligamentos", "sum"),
        salario_admissao=("salario_admissao", "first"),
    )


def variacao_inadimplencia_por_uf(df: pd.DataFrame) -> pd.DataFrame:
    """Diferença (p.p.) entre a taxa do último e a do primeiro mês do período, por UF."""
    m = credito_por(df, ["uf", "data_base"])
    ini = m[m["data_base"] == m["data_base"].min()].set_index("uf")["taxa_inadimplencia_pct"]
    fim = m[m["data_base"] == m["data_base"].max()].set_index("uf")["taxa_inadimplencia_pct"]
    return (fim - ini).rename("delta_inadimplencia_pp").reset_index()
