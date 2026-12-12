"""
VENDE&TUDO · Painel VRPTW — interface Streamlit
================================================
Arranque:   streamlit run app.py

Fluxo de dados (3 passos)
  1) No notebook, depois de TODAS as células:      from exportar_bundle import exportar_bundle; exportar_bundle(globals())
  2) Isto grava  app_data/bundle.json  (rotas, custos, escalas, geometria OSRM, cenário UK…).
  3) Esta app lê esse ficheiro (ou um que carregues na barra lateral) e desenha as 5 vistas.
"""
from __future__ import annotations

import io

import pandas as pd
import streamlit as st

st.set_page_config(page_title="VENDE&TUDO · Painel VRP", page_icon="🚚", layout="wide", initial_sidebar_state="expanded")

from vrpui import calculos as C  # noqa: E402
from vrpui import dados, tema  # noqa: E402
from vrpui import vista_comparativo, vista_gantt, vista_internacional, vista_mapa, vista_validador  # noqa: E402
from vrpui.componentes import banner, kpi_cards  # noqa: E402

tema.injetar_css()

VISTAS = ["1 · Comparação de cenários", "2 · Mapa de rotas", "3 · Escalas e Gantt", "4 · Inglaterra (DAP)", "5 · Validador"]

# ------------------------------------------------------------------ barra lateral
with st.sidebar:
    st.markdown('<div class="vrp-brand">🚚 VENDE&amp;TUDO<small>Painel VRPTW · ENGTD 2026/27 · MEGCA-ISEP</small></div>', unsafe_allow_html=True)
    st.write("")
    ICONES = [":material/compare_arrows:", ":material/map:", ":material/calendar_view_week:", ":material/public:", ":material/rule:"]
    with st.container(key="nav"):
        vista = st.radio("Navegação", VISTAS, label_visibility="collapsed",
                         format_func=lambda v: f"{ICONES[VISTAS.index(v)]} {v.split(' · ', 1)[1]}")
    st.divider()
    cenario = st.radio("Cenário nacional ativo", ["A", "B"], format_func={"A": "A) Frota 26 t", "B": "B) Frota 40 t"}.get, horizontal=False,
                       help="Usado nas vistas 2, 3 e 5. A vista 1 compara sempre os dois.")
    anual = st.toggle("Mostrar custos por ano", value=False, help="Os KPIs passam de €/dia para €/ano (250 dias úteis).")
    with st.expander("Dados (bundle do notebook)"):
        up = st.file_uploader("Carregar bundle.json", type="json", help="Opcional: sobrepõe app_data/bundle.json")
    B, origem = dados.carregar(up)

if B is None:
    st.title("Painel VRPTW")
    banner("Ainda não há dados. No notebook, corre a <b>última célula</b> (<code>exportar_bundle(globals())</code>) e recarrega esta página, "
           "ou carrega um <code>bundle.json</code> na barra lateral.", "aviso")
    st.stop()

with st.sidebar:
    st.caption(f"Dados: **{origem}** · gerados em {B['gerado_em']}")
    # exportação global
    if st.button("📦 Preparar Excel com todas as tabelas", width="stretch"):
        buf = io.BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as xw:
            pd.DataFrame(B["cenarios_resumo"]).to_excel(xw, sheet_name="Cenarios", index=False)
            for k in ("A", "B"):
                s = B["nacional"][k]
                dados.df_rotas(s).to_excel(xw, sheet_name=f"{k}_rotas", index=False)
                par = dados.df_paragens(s)
                par.drop(columns=[c for c in par.columns if c.startswith("_")]).to_excel(xw, sheet_name=f"{k}_paragens", index=False)
                pd.DataFrame(s["tab_motoristas"]).to_excel(xw, sheet_name=f"{k}_motoristas", index=False)
                pd.DataFrame(s["tab_custos"]).to_excel(xw, sheet_name=f"{k}_custos", index=False)
                pd.DataFrame(s["tab_auditoria"]).to_excel(xw, sheet_name=f"{k}_auditoria", index=False)
                if s.get("tab_cargas"):
                    pd.DataFrame(s["tab_cargas"]).drop(columns=["ini_min", "fim_min"], errors="ignore").to_excel(xw, sheet_name=f"{k}_plano_cargas", index=False)
                if s.get("alternativas"):
                    pd.DataFrame(s["alternativas"]).to_excel(xw, sheet_name=f"{k}_alternativas", index=False)
            I = B["internacional"]
            dados.df_viagem(I["melhor"]).drop(columns=["_ini", "_fim"]).to_excel(xw, sheet_name="C_diario", index=False)
            pd.DataFrame({"Rubrica": list(I["melhor"]["custos"]), "€": list(I["melhor"]["custos"].values())}).to_excel(xw, sheet_name="C_custos", index=False)
        st.session_state["xlsx_tudo"] = buf.getvalue()
    if "xlsx_tudo" in st.session_state:
        st.download_button("⬇ Descarregar Excel", st.session_state["xlsx_tudo"], "vrp_resultados_completos.xlsx",
                           "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", width="stretch")

# ------------------------------------------------------------------ avisos globais
if origem == "demo":
    banner("<b>DADOS DE DEMONSTRAÇÃO</b> — ainda não correste a última célula do notebook; estes números são ilustrativos.", "aviso")
if B["meta"].get("aproximado"):
    banner("<b>Distâncias APROXIMADAS</b> (haversine × 1,30), não do OSRM. Volta a correr o notebook com internet e exporta de novo "
           "antes de usar números ou gráficos no relatório.", "aviso")

st.title("Painel de distribuição VENDE&TUDO")
st.markdown(f'<div class="vrp-sub">Procura diária {B["meta"]["procura_total_t"]:g} t · 15 clientes · depósito em Santa Maria da Feira · '
            f'{B["meta"]["dias_uteis"]:g} dias úteis/ano</div>', unsafe_allow_html=True)

# ------------------------------------------------------------------ KPIs globais + vista
if vista == VISTAS[0]:
    vista_comparativo.render(B, anual)
else:
    scn = B["nacional"][cenario]
    if vista != VISTAS[3]:
        k = C.kpis_nacional(scn, B["meta"]["procura_total_t"])
        custo = (k.custo_ano, "€/ano") if anual else (k.custo_dia, "€/dia")
        kpi_cards([("Custo total", dados.fmt_num(custo[0], 0), custo[1]), ("Km totais", dados.fmt_num(k.km, 0), "km/dia"),
                   ("Veículos", f"{k.veiculos}", ""), ("Motoristas", f"{k.motoristas}", ""),
                   ("Ocupação média", dados.fmt_num(k.ocupacao_pct, 1), "%"), ("Condução total", dados.fmt_num(k.horas_conducao, 1), "h/dia")],
                  scn["rotulo"].upper(), tom=cenario.lower())
    if vista == VISTAS[1]:
        vista_mapa.render(B, cenario)
    elif vista == VISTAS[2]:
        vista_gantt.render(B, cenario)
    elif vista == VISTAS[3]:
        vista_internacional.render(B)
    else:
        vista_validador.render(B, cenario)
