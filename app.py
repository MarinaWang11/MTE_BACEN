"""Dashboard: Mercado de Trabalho e Inadimplência do Crédito PF (SCR.data × Novo CAGED).

Executar:  streamlit run app.py
"""
from __future__ import annotations

import streamlit as st

from dashboard import graficos as gr
from dashboard.dados import (
    ORDEM_MODALIDADE, ORDEM_PORTE, ORDEM_REGIOES, Filtros, carregar, carregar_geojson, credito_por,
    credito_por_uf_no_periodo, emprego_por_mes, emprego_por_uf_no_periodo, filtrar_credito,
    filtrar_emprego, rotulo_mes, variacao_inadimplencia_por_uf,
)

st.set_page_config(page_title="Emprego × Inadimplência PF", page_icon="📊", layout="wide")
st.markdown(
    """
    <style>
      .block-container {padding-top: 2.2rem;}
      [data-testid="stMetricValue"] {font-size: 1.6rem;}
      [data-testid="stCaptionContainer"] {color: #666666;}
    </style>
    """,
    unsafe_allow_html=True,
)


def fmt_num(v: float, casas: int = 0) -> str:
    """Formata no padrão brasileiro (1.234,5)."""
    return f"{v:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def fmt_reais(v: float) -> str:
    """Valor monetário com a unidade adequada: R$ 4.785,4 bi / R$ 12,3 mi / R$ 850 mil."""
    for div, sufixo, casas in [(1e9, "bi", 1), (1e6, "mi", 1), (1e3, "mil", 0)]:
        if abs(v) >= div:
            return f"R$ {fmt_num(v / div, casas)} {sufixo}"
    return f"R$ {fmt_num(v, 0)}"


def resumo(selecionados: list[str], total: int, nome: str) -> str:
    if not selecionados or len(selecionados) == total:
        return f"{nome}: todas"
    if len(selecionados) <= 3:
        return f"{nome}: {', '.join(selecionados)}"
    return f"{nome}: {len(selecionados)} de {total}"


segmentos, painel_uf, risco = carregar()
geojson = carregar_geojson()
MESES = sorted(int(m) for m in segmentos["data_base"].unique())
CHAVES_FILTRO = ["regioes", "ufs", "modalidades", "portes"]
# O período fica em "periodo"; o slider usa uma chave versionada para poder ser
# reposicionado pelos atalhos sem conflito com o estado do widget.
st.session_state.setdefault("periodo", (MESES[0], MESES[-1]))
st.session_state.setdefault("versao_periodo", 0)


def definir_periodo(inicio: int, fim: int) -> None:
    st.session_state["periodo"] = (inicio, fim)
    st.session_state["versao_periodo"] += 1


def limpar_filtros() -> None:
    for k in CHAVES_FILTRO:
        st.session_state.pop(k, None)
    definir_periodo(MESES[0], MESES[-1])


def aplicar_atalho() -> None:
    atalho = st.session_state.get("atalho")
    anos = {"2025": [m for m in MESES if m // 100 == 2025], "2026": [m for m in MESES if m // 100 == 2026]}
    if atalho == "Tudo":
        definir_periodo(MESES[0], MESES[-1])
    elif atalho in anos and anos[atalho]:
        definir_periodo(anos[atalho][0], anos[atalho][-1])
    elif atalho == "Últimos 6 meses":
        definir_periodo(MESES[-6], MESES[-1])
    st.session_state["atalho"] = None


with st.sidebar:
    st.header("Filtros")
    st.button("↺ Limpar filtros", on_click=limpar_filtros, width="stretch")

    st.subheader("Período", divider="gray")
    st.pills("Atalhos", ["Tudo", "2025", "2026", "Últimos 6 meses"], key="atalho",
             on_change=aplicar_atalho, label_visibility="collapsed")
    ini, fim = st.select_slider("Meses", options=MESES, value=st.session_state["periodo"],
                                key=f"periodo_{st.session_state['versao_periodo']}",
                                format_func=rotulo_mes, label_visibility="collapsed")
    st.session_state["periodo"] = (ini, fim)

    st.subheader("Localidade", divider="gray")
    regioes = st.pills("Região", ORDEM_REGIOES, selection_mode="multi", key="regioes") or ORDEM_REGIOES
    ufs_disp = sorted(painel_uf.loc[painel_uf["regiao"].isin(regioes), "uf"].unique())
    if "ufs" in st.session_state:  # descarta UFs que saíram da região escolhida
        st.session_state["ufs"] = [u for u in st.session_state["ufs"] if u in ufs_disp]
    ufs = st.multiselect("UF", ufs_disp, key="ufs", placeholder="Todas as UFs da região") or ufs_disp

    st.subheader("Crédito", divider="gray")
    modalidades = st.pills("Modalidade", ORDEM_MODALIDADE, selection_mode="multi", key="modalidades") \
        or ORDEM_MODALIDADE
    portes = st.pills("Faixa de renda (salários mínimos)", ORDEM_PORTE, selection_mode="multi", key="portes") \
        or ORDEM_PORTE
    st.caption("Sem seleção = todas as opções. Modalidade e faixa de renda filtram só o crédito: "
               "o emprego (CAGED) existe apenas por UF e mês.")

f = Filtros(ini, fim, tuple(ufs), tuple(modalidades), tuple(portes))
cred = filtrar_credito(segmentos, f)
emp = filtrar_emprego(painel_uf, f)
if cred.empty or cred["carteira_ativa"].sum() == 0:
    st.warning("Não há operações de crédito para essa combinação de filtros. Use **↺ Limpar filtros** na barra lateral.")
    st.stop()

st.title("Mercado de trabalho e inadimplência do crédito Pessoa Física")
st.caption(" · ".join([
    f"**{f.rotulo_periodo}**",
    resumo(st.session_state.get("regioes") or [], len(ORDEM_REGIOES), "Regiões"),
    resumo(st.session_state.get("ufs") or [], len(ufs_disp), "UFs"),
    resumo(st.session_state.get("modalidades") or [], len(ORDEM_MODALIDADE), "Modalidades"),
    resumo(st.session_state.get("portes") or [], len(ORDEM_PORTE), "Faixas de renda"),
]))

cred_mes = credito_por(cred, ["data_base", "data"]).sort_values("data_base")
emp_mes = emprego_por_mes(emp).sort_values("data_base")
primeiro, ultimo = cred_mes.iloc[0], cred_mes.iloc[-1]
variacao_txt = "no período" if ini != fim else "mês único"

k = st.columns(6)
k[0].metric("Carteira ativa", fmt_reais(ultimo["carteira_ativa"]),
            f"{fmt_num((ultimo['carteira_ativa'] / primeiro['carteira_ativa'] - 1) * 100, 1)}% {variacao_txt}",
            delta_color="off", border=True, help=f"Saldo da carteira PF em {rotulo_mes(fim)}.")
k[1].metric("Inadimplência", f"{fmt_num(ultimo['taxa_inadimplencia_pct'], 2)}%",
            f"{fmt_num(ultimo['taxa_inadimplencia_pct'] - primeiro['taxa_inadimplencia_pct'], 2)} p.p. {variacao_txt}",
            delta_color="inverse", border=True,
            help=f"Carteira com atraso > 90 dias ÷ carteira ativa, em {rotulo_mes(fim)}. Alta = piora (vermelho).")
k[2].metric("Ativo problemático", f"{fmt_num(ultimo['taxa_problematico_pct'], 2)}%",
            f"{fmt_num(ultimo['taxa_problematico_pct'] - primeiro['taxa_problematico_pct'], 2)} p.p. {variacao_txt}",
            delta_color="inverse", border=True,
            help="Inadimplência + operações reestruturadas ou com indício de não pagamento ÷ carteira ativa.")
saldo_total = emp["saldo"].sum()
k[3].metric("Saldo de empregos", fmt_num(saldo_total), "criação líquida" if saldo_total >= 0 else "perda líquida",
            delta_color="normal" if saldo_total >= 0 else "inverse", border=True,
            help="Admissões − desligamentos no período, nas UFs selecionadas (Novo CAGED).")
k[4].metric("Admissões por desligamento", fmt_num(emp["admissoes"].sum() / emp["desligamentos"].sum(), 3),
            border=True, help="Acima de 1 = o mercado formal contratou mais do que demitiu.")
k[5].metric("Salário de admissão", f"R$ {fmt_num(emp_mes['salario_admissao'].iloc[-1], 0)}",
            f"R$ {fmt_num(emp_mes['salario_admissao'].iloc[-1] - emp_mes['salario_admissao'].iloc[0], 0)} {variacao_txt}",
            border=True, help="Salário médio real de admissão — nível Brasil (o CAGED não publica por UF).")

aba_mapa, aba_mod, aba_emp, aba_risco, aba_sobre = st.tabs(
    ["🗺️ Mapas e evolução", "💳 Modalidades e renda", "📈 Emprego × inadimplência", "🎯 Risco previsto (ML)", "ℹ️ Sobre"]
)

with aba_mapa:
    por_uf = credito_por_uf_no_periodo(cred).merge(emprego_por_uf_no_periodo(emp).drop(columns="regiao"), on="uf")
    metricas_credito = {
        "Inadimplência": ("taxa_inadimplencia_pct", "Inadimplência (%)", gr.SEQ_RISCO, False, ".2f"),
        "Ativo problemático": ("taxa_problematico_pct", "Ativo problemático (%)", gr.SEQ_PROBLEMATICO, False, ".2f"),
        "Carteira": ("carteira_ativa", "Carteira (R$)", gr.SEQ_VOLUME, False, ",.0f"),
    }
    metricas_emprego = {
        "Saldo": ("saldo", "Saldo de empregos", gr.DIV_EMPREGO, True, ",.0f"),
        "Variação %": ("variacao_emprego_pct", "Variação do emprego (%)", gr.DIV_EMPREGO, True, ".2f"),
    }
    c1, c2 = st.columns(2, gap="large")
    with c1:
        nome = st.segmented_control("Indicador de crédito", list(metricas_credito), default="Inadimplência",
                                    key="mapa_credito") or "Inadimplência"
        col, rot, esc, zero, fmt = metricas_credito[nome]
        st.plotly_chart(gr.mapa(por_uf, geojson, col, f"{rot} — {f.rotulo_periodo}", rot, esc, zero, fmt),
                        width="stretch")
    with c2:
        nome = st.segmented_control("Indicador de emprego", list(metricas_emprego), default="Saldo",
                                    key="mapa_emprego") or "Saldo"
        col, rot, esc, zero, fmt = metricas_emprego[nome]
        st.plotly_chart(gr.mapa(por_uf, geojson, col, f"{rot} — {f.rotulo_periodo}", rot, esc, zero, fmt),
                        width="stretch")
    st.caption("Vermelho mais escuro = mais risco. No emprego, azul = criação de vagas, vermelho = perda, cinza ≈ estável. "
               "Taxas: média ponderada pela carteira no período; saldo e variação: acumulados no período.")

    st.plotly_chart(gr.taxas_mes(cred_mes), width="stretch")
    c1, c2 = st.columns(2, gap="large")
    c1.plotly_chart(gr.saldo_mes(emp_mes), width="stretch")
    c2.plotly_chart(gr.salario_mes(emp_mes), width="stretch")

    with st.expander("📋 Tabela por UF"):
        tabela_uf = (por_uf.sort_values("taxa_inadimplencia_pct", ascending=False)
                     .rename(columns={"uf": "UF", "regiao": "Região", "taxa_inadimplencia_pct": "Inadimplência (%)",
                                      "taxa_problematico_pct": "Ativo problemático (%)", "carteira_ativa": "Carteira (R$)",
                                      "saldo": "Saldo empregos", "variacao_emprego_pct": "Variação emprego (%)"})
                     [["UF", "Região", "Inadimplência (%)", "Ativo problemático (%)", "Carteira (R$)",
                       "Saldo empregos", "Variação emprego (%)"]])
        st.dataframe(
            tabela_uf, hide_index=True, width="stretch",
            column_config={
                "Inadimplência (%)": st.column_config.ProgressColumn(
                    format="%.2f%%", min_value=0, max_value=float(tabela_uf["Inadimplência (%)"].max())),
                "Ativo problemático (%)": st.column_config.NumberColumn(format="%.2f"),
                "Carteira (R$)": st.column_config.NumberColumn(format="localized"),
                "Saldo empregos": st.column_config.NumberColumn(format="localized"),
                "Variação emprego (%)": st.column_config.NumberColumn(format="%.2f"),
            },
        )
        st.download_button("⬇️ Baixar CSV", tabela_uf.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig"),
                           file_name="inadimplencia_emprego_por_uf.csv", mime="text/csv")

with aba_mod:
    por_mod = credito_por(cred, ["modalidade", "grupo_garantia"])
    cart_ult = cred[cred["data_base"] == cred["data_base"].max()].groupby("modalidade")["carteira_ativa"].sum() / 1e9
    por_mod["carteira_bi"] = por_mod["modalidade"].map(cart_ult).fillna(0)
    c1, c2 = st.columns([2, 3], gap="large")
    c1.plotly_chart(gr.barras_modalidade(por_mod), width="stretch")
    c2.plotly_chart(gr.heatmap_modalidade_porte(credito_por(cred, ["modalidade", "porte"])), width="stretch")
    st.caption("Barras: azul = com garantia (consignado, habitacional, veículos); laranja = sem garantia (cartão, "
               "pessoal sem consignação); cinza = rural e outros. Mapa de calor: vermelho mais escuro = mais inadimplência.")
    c1, c2 = st.columns([3, 2], gap="large")
    c1.plotly_chart(gr.linhas_modalidade(credito_por(cred, ["data", "modalidade"])), width="stretch")
    grupos = cred[cred["grupo_garantia"] != "Outros"]
    if grupos.empty:
        c2.info("Selecione ao menos uma modalidade com ou sem garantia para comparar os grupos.")
    else:
        c2.plotly_chart(gr.linhas_grupo(credito_por(grupos, ["data", "grupo_garantia"])), width="stretch")

with aba_emp:
    st.info(
        "**O que o notebook mostrou (P1 e P2):** comparando cada estado com ele mesmo no tempo e descontado o "
        "movimento nacional, mais emprego está associado a menos inadimplência 2–3 meses depois "
        "(ρ ≈ −0,16; p < 0,001), sobretudo no **cartão de crédito**. Entre estados, como nos gráficos abaixo, "
        "a relação não é significativa.", icon="💡",
    )
    if ini == fim:
        st.warning("Selecione um período com mais de um mês para comparar variações.")
    else:
        disp = (credito_por_uf_no_periodo(cred)
                .merge(emprego_por_uf_no_periodo(emp).drop(columns="regiao"), on="uf")
                .merge(variacao_inadimplencia_por_uf(cred), on="uf"))
        disp["carteira_bi"] = disp["carteira_ativa"] / 1e9
        c1, c2 = st.columns(2, gap="large")
        c1.plotly_chart(gr.dispersao_emprego(disp, "variacao_emprego_pct", "taxa_inadimplencia_pct",
                                             "Variação acumulada do emprego (%)", "Inadimplência média (%)",
                                             "Nível: emprego × inadimplência por UF"), width="stretch")
        c2.plotly_chart(gr.dispersao_emprego(disp, "variacao_emprego_pct", "delta_inadimplencia_pp",
                                             "Variação acumulada do emprego (%)", "Variação da inadimplência (p.p.)",
                                             "Variação: emprego × mudança da inadimplência"), width="stretch")
        st.caption("Cada círculo é uma UF; o tamanho é a carteira de crédito. A linha cinza é a tendência linear.")
        if len(disp) >= 3:
            rho = disp[["variacao_emprego_pct", "delta_inadimplencia_pp"]].corr(method="spearman").iloc[0, 1]
            st.metric("Correlação de Spearman entre as UFs selecionadas (emprego × variação da inadimplência)",
                      fmt_num(rho, 3), border=True)

with aba_risco:
    mes_base = int(risco["data_base"].iloc[0])
    st.markdown(
        f"Random Forest treinado no notebook (ROC-AUC ≈ 0,93 fora da amostra) com dados até **{rotulo_mes(mes_base)}**. "
        "Ele estima a probabilidade de cada segmento (UF × modalidade × faixa de renda, carteira ≥ R$ 5 mi) estar no "
        "**quartil de maior inadimplência daqui a 3 meses**."
    )
    st.caption("Os filtros de localidade, modalidade e renda se aplicam; o filtro de período não.")
    r = risco[risco["uf"].isin(ufs) & risco["modalidade"].isin(modalidades) & risco["porte"].isin(portes)]
    if r.empty:
        st.warning("Nenhum segmento modelado para esses filtros.")
    else:
        limiar = st.slider("Limiar de risco crítico (probabilidade mínima)", 0.1, 0.9, 0.5, 0.05,
                           help="Segmentos com probabilidade acima do limiar são contados como risco crítico.")
        criticos = r[r["prob_risco_critico"] >= limiar]
        k = st.columns(3)
        k[0].metric("Segmentos em risco crítico", f"{len(criticos)} de {len(r)}", border=True)
        k[1].metric("Carteira nesses segmentos", fmt_reais(criticos["carteira_ativa"].sum()), border=True)
        k[2].metric("Parcela da carteira modelada",
                    f"{fmt_num(criticos['carteira_ativa'].sum() / r['carteira_ativa'].sum() * 100, 1)}%", border=True)

        r_uf = (r.assign(cart_risco=r["carteira_ativa"].where(r["prob_risco_critico"] >= limiar, 0))
                .groupby(["uf", "regiao"], as_index=False)[["cart_risco", "carteira_ativa"]].sum())
        r_uf["pct_carteira_risco"] = r_uf["cart_risco"] / r_uf["carteira_ativa"] * 100
        c1, c2 = st.columns([3, 2], gap="large")
        c1.plotly_chart(gr.mapa(r_uf, geojson, "pct_carteira_risco", "% da carteira em segmentos de risco crítico",
                                "% da carteira", gr.SEQ_RISCO, False, ".1f"), width="stretch")
        c2.plotly_chart(gr.histograma_risco(r, limiar), width="stretch")

        st.subheader("Segmentos com maior probabilidade de risco crítico")
        tabela_r = (r.sort_values("prob_risco_critico", ascending=False)
                    [["uf", "modalidade", "porte", "carteira_ativa", "taxa_inadimplencia_pct", "prob_risco_critico"]]
                    .rename(columns={"uf": "UF", "modalidade": "Modalidade", "porte": "Faixa de renda",
                                     "carteira_ativa": "Carteira (R$)", "taxa_inadimplencia_pct": "Inadimplência atual (%)",
                                     "prob_risco_critico": "Prob. risco crítico"}))
        st.dataframe(
            tabela_r, hide_index=True, width="stretch", height=420,
            column_config={"Carteira (R$)": st.column_config.NumberColumn(format="localized"),
                           "Inadimplência atual (%)": st.column_config.NumberColumn(format="%.2f"),
                           "Prob. risco crítico": st.column_config.ProgressColumn(min_value=0, max_value=1, format="%.2f")},
        )
        st.download_button("⬇️ Baixar CSV", tabela_r.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig"),
                           file_name="risco_previsto_segmentos.csv", mime="text/csv")

with aba_sobre:
    c1, c2 = st.columns(2, gap="large")
    c1.markdown(
        """
**Como usar**
1. Na barra lateral, escolha o período (ou um atalho), a região/UF, as modalidades e as faixas de renda.
   Nada selecionado significa "todas".
2. Todos os indicadores, gráficos e mapas são recalculados com os filtros.
3. Passe o mouse sobre mapas e gráficos para ver os valores; as tabelas podem ser baixadas em CSV.
4. **↺ Limpar filtros** volta ao painel completo.

**Leitura das cores**
- 🟥 escala vermelha: inadimplência e risco (mais escuro = pior);
- 🟧 escala laranja: ativo problemático;
- 🟦 escala azul: volume da carteira (neutro);
- 🟥 ⬜ 🟦 emprego: vermelho = perda de vagas, cinza ≈ zero, azul = criação de vagas;
- modalidades e grupos têm cores fixas, que não mudam ao filtrar.
"""
    )
    c2.markdown(
        """
**Fontes**
- **SCR.data (BACEN):** operações de crédito por UF, modalidade e faixa de renda, jan/2025–set/2026
  (≈ 14 milhões de registros). O layout de 2026 foi harmonizado com o de 2025 por uma tabela de equivalência.
- **Novo CAGED (MTE):** admissões, desligamentos e saldo do emprego formal por UF (Tabela 2) e salário médio
  real de admissão do Brasil (Tabela 9).
- **IBGE:** malha das UFs.

**Definições**
- *Inadimplência:* carteira com atraso acima de 90 dias ÷ carteira ativa.
- *Ativo problemático:* inadimplência + operações reestruturadas ou com indício de não pagamento ÷ carteira ativa.
- *Variação do emprego:* saldo do mês ÷ estoque do mês anterior (soma no período).

O pipeline completo (limpeza, integração, EDA, testes estatísticos e modelo) está no notebook `tp.ipynb`.
"""
    )

st.caption(gr.FONTE)
