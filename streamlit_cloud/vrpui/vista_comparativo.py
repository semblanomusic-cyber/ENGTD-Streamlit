"""Vista 1 — Análise comparativa A (26 t) vs B (40 t)."""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from . import calculos as C
from . import tema
from .componentes import banner, botoes_tabela, grafico, kpi_cards, kpi_painel, tabela
from .dados import df_custos, df_rotas, fmt_eur, fmt_num


def kpis_de(k: C.KPIs, ref: C.KPIs | None = None, anual: bool = False):
    def d(v, r, un="", dec=1):
        if ref is None:
            return ""
        dif = v - r
        return f"{'+' if dif >= 0 else '−'}{fmt_num(abs(dif), dec)}{un} vs A"
    custo, custo_ref, un_custo = (k.custo_ano, ref.custo_ano if ref else 0, "€/ano") if anual else (k.custo_dia, ref.custo_dia if ref else 0, "€/dia")
    return [
        ("Custo total", fmt_num(custo, 0), un_custo, d(custo, custo_ref, " €", 0 if anual else 1)),
        ("Km totais", fmt_num(k.km, 0), "km/dia", d(k.km, ref.km if ref else 0, " km")),
        ("Veículos", f"{k.veiculos}", "", d(k.veiculos, ref.veiculos if ref else 0, dec=0)),
        ("Motoristas", f"{k.motoristas}", "", d(k.motoristas, ref.motoristas if ref else 0, dec=0)),
        ("Ocupação média", fmt_num(k.ocupacao_pct, 1), "%", d(k.ocupacao_pct, ref.ocupacao_pct if ref else 0, " pp")),
        ("Condução total", fmt_num(k.horas_conducao, 1), "h/dia", d(k.horas_conducao, ref.horas_conducao if ref else 0, " h")),
    ]


def _secao_alternativas(B: dict):
    """Porque é esta a solução escolhida: as melhores formas alternativas de repartir os clientes pelas rotas (notebook, escolha das rotas e regresso ao armazém)."""
    alt = {k: B["nacional"][k].get("alternativas") for k in ("A", "B") if B["nacional"][k].get("alternativas")}
    st.markdown("### Porque é esta a melhor solução?")
    st.markdown('<div class="vrp-sub">O notebook testa muitas formas de repartir os 15 clientes pelas rotas e fica com a mais barata que cumpre '
                'janelas e legislação. Testou-se também regressar à fábrica a meio do dia para fazer uma 2.ª rota: não compensa, '
                'porque todas as rotas têm de sair de manhã e nenhuma 2.ª viagem cabe no dia.</div>', unsafe_allow_html=True)
    if not alt:
        return
    ka_ = st.radio("Alínea", list(alt), horizontal=True, key="alt_k", format_func={"A": "A) 26 t", "B": "B) 40 t"}.get)
    tabela(pd.DataFrame(alt[ka_]), f"alternativas_{ka_}", f"alt_{ka_}")
    st.caption("Cada linha é uma forma diferente de repartir os clientes pelas rotas. «Custo com escala» já conta a partilha de camiões e o plano de cargas. "
               "A solução escolhida é a nº 1.")


def render(B: dict, anual: bool):
    A, Bn = B["nacional"]["A"], B["nacional"]["B"]
    procura = B["meta"]["procura_total_t"]
    ka, kb = C.kpis_nacional(A, procura), C.kpis_nacional(Bn, procura)

    st.markdown("## Análise comparativa de cenários — Alínea A vs Alínea B")
    st.markdown('<div class="vrp-sub">Frota exclusiva de 26 t face a frota exclusiva de 40 t, mesma procura, mesmas janelas e mesma legislação.</div>',
                unsafe_allow_html=True)
    tab = C.tabela_comparativa(A, Bn, ka, kb)
    fmt = {c: "{:,.2f}" for c in tab.columns[1:4]}
    fmt["Δ (%)"] = "{:+.1f}"
    # painéis A e B à esquerda (KPIs na vertical) e, ao lado, a tabela comparativa
    cA_, cB_, cT_ = st.columns([1, 1, 2.4], gap="medium")
    with cA_:
        kpi_painel(kpis_de(ka, anual=anual), "A) FROTA 26 t", "a")
    with cB_:
        kpi_painel(kpis_de(kb, ka, anual), "B) FROTA 40 t", "b")
    with cT_:
        st.markdown("### Tabela comparativa")
        st.dataframe(tab.style.format(fmt, na_rep="—"), width="stretch", hide_index=True, height=36 * (len(tab) + 1) + 4)
        botoes_tabela(tab, "comparativo_A_vs_B", "cmp", larg=(1.3, 1.3, 1.4))

    dif = ka.custo_dia - kb.custo_dia
    mais_barata = "26 t" if dif < 0 else "40 t"
    st.info(f"**Leitura rápida:** a frota de **{mais_barata}** é mais barata em **{fmt_eur(abs(dif), 2)}/dia** "
            f"({fmt_eur(abs(dif) * B['meta']['dias_uteis'])}/ano). Custo por tonelada: {fmt_eur(ka.custo_por_t, 2)} (26 t) vs {fmt_eur(kb.custo_por_t, 2)} (40 t).")

    cores = tema.cat()
    cA, cB = st.columns(2)
    # ---- 1. custos por rubrica (empilhado) ----
    with cA:
        ca, cb = df_custos(A), df_custos(Bn)
        rubricas = ca["Rubrica"].tolist()
        fig = go.Figure()
        for i, rub in enumerate(rubricas):
            va, vb = float(ca.loc[ca["Rubrica"] == rub, "€/dia"].iloc[0]), float(cb.loc[cb["Rubrica"] == rub, "€/dia"].iloc[0])
            fig.add_bar(x=["26 t", "40 t"], y=[va, vb], name=rub, marker=dict(color=cores[i % len(cores)], line=dict(color="rgba(0,0,0,0)", width=0)),
                        hovertemplate=f"{rub}<br>%{{x}}: %{{y:,.2f}} €/dia<extra></extra>")
        fig.update_layout(barmode="stack", yaxis_title="€/dia", bargap=0.45)
        tema.estilizar(fig, "Custos diários por rubrica", 440)
        fig.update_traces(marker_line_width=2, marker_line_color="rgba(128,128,128,0)")
        grafico(fig, "custos_por_rubrica_A_vs_B", "rub")
    # ---- 2. fixo vs variável ----
    with cB:
        fig = go.Figure()
        for nome, vals, c in (("Custos fixos", [ka.custo_fixo_dia, kb.custo_fixo_dia], cores[0]),
                              ("Custos variáveis", [ka.custo_var_dia, kb.custo_var_dia], cores[1])):
            fig.add_bar(x=["26 t", "40 t"], y=vals, name=nome, marker_color=c, text=[f"{v:,.0f}".replace(",", " ") for v in vals],
                        textposition="outside", hovertemplate=f"{nome}<br>%{{x}}: %{{y:,.2f}} €/dia<extra></extra>")
        fig.update_layout(barmode="group", yaxis_title="€/dia", bargap=0.35)
        tema.estilizar(fig, "Custos fixos vs variáveis", 440)
        fig.update_yaxes(range=[0, max(ka.custo_fixo_dia, kb.custo_fixo_dia, ka.custo_var_dia, kb.custo_var_dia) * 1.18])
        grafico(fig, "fixos_vs_variaveis_A_vs_B", "fv")

    cC, cD = st.columns(2)
    # ---- 3. radar (índice relativo ao máximo dos dois cenários) ----
    with cC:
        eixos = [("Custo total", ka.custo_dia, kb.custo_dia), ("Custos fixos", ka.custo_fixo_dia, kb.custo_fixo_dia),
                 ("Custos variáveis", ka.custo_var_dia, kb.custo_var_dia), ("Distância", ka.km, kb.km),
                 ("Horas de condução", ka.horas_conducao, kb.horas_conducao),
                 ("Ocupação da carga", ka.ocupacao_pct, kb.ocupacao_pct)]
        nomes = [e[0] for e in eixos]
        idx = lambda i: [100 * e[i] / max(e[1], e[2], 1e-9) for e in eixos]  # noqa: E731
        fig = go.Figure()
        for nome, i, c in (("26 t", 1, cores[0]), ("40 t", 2, cores[1])):
            v = idx(i)
            fig.add_trace(go.Scatterpolar(r=v + v[:1], theta=nomes + nomes[:1], name=nome, fill="toself", opacity=0.55,
                                          line=dict(color=c, width=2), marker=dict(size=7),
                                          hovertemplate="%{theta}: %{r:.0f} (máx = 100)<extra>" + nome + "</extra>"))
        fig.update_layout(polar=dict(radialaxis=dict(range=[0, 105], showticklabels=True, tickfont_size=10, gridcolor=tema._cores_texto()[1]),
                                     angularaxis=dict(gridcolor=tema._cores_texto()[1]), bgcolor="rgba(0,0,0,0)"))
        tema.estilizar(fig, "Radar — índice relativo (máximo dos dois cenários = 100)", 440)
        grafico(fig, "radar_A_vs_B", "radar")
        st.markdown('<div class="legenda-nota">Nos eixos de custo, distância e horas, «menos é melhor»; na ocupação, «mais é melhor».</div>',
                    unsafe_allow_html=True)
    # ---- 4. ocupação por rota ----
    with cD:
        fig = go.Figure()
        for sc, nome, c in ((A, "26 t", cores[0]), (Bn, "40 t", cores[1])):
            d = df_rotas(sc)
            fig.add_bar(x=d["Rota"], y=d["Ocupação (%)"], name=nome, marker_color=c,
                        text=[f"{v:.0f}%" for v in d["Ocupação (%)"]], textposition="outside",
                        customdata=d[["Carga (t)", "Capacidade (t)"]].values,
                        hovertemplate=nome + " · %{x}<br>Ocupação %{y:.1f}%<br>%{customdata[0]} t de %{customdata[1]} t<extra></extra>")
        fig.add_hline(y=100, line_dash="dot", line_color=tema._cores_texto()[0], opacity=.5, annotation_text="capacidade")
        fig.update_layout(barmode="group", yaxis_title="% da capacidade", bargap=0.3)
        fig.update_yaxes(range=[0, 120])
        tema.estilizar(fig, "Taxa de ocupação da carga por rota", 440)
        grafico(fig, "ocupacao_por_rota", "ocup")

    _secao_alternativas(B)

    # ---- cenários adicionais ----
    with st.expander("Cenários adicionais e primeira solução (Clarke-Wright vs ótimo)", expanded=False):
        st.markdown("**Cenários de referência** (1 só motorista, sem legislação…)")
        tabela(pd.DataFrame(B["cenarios_resumo"]), "cenarios_referencia", "cenref")
        st.markdown("**Primeira solução (heurística de poupanças) vs ótimo do modelo**")
        ps = pd.DataFrame(B["primeira_solucao"])
        tabela(ps, "primeira_solucao_vs_otimo", "ps")
        linhas = []
        for k, rs in B["primeira_solucao_rotas"].items():
            for i, r in enumerate(rs, 1):
                linhas.append({"Alínea": k, "Rota": f"R{i}", "Sequência": " → ".join(["Feira"] + r["seq_nomes"] + ["Feira"]),
                               "Km": round(r["km"], 1), "Motoristas": r["n_cond"]})
        tabela(pd.DataFrame(linhas), "primeira_solucao_rotas", "psr")
