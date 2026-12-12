"""Tema visual: paleta validada (dataviz), CSS executivo e template Plotly claro/escuro."""
from __future__ import annotations

import copy

import plotly.graph_objects as go
import streamlit as st

# Categórica (ordem fixa, nunca rodada): azul, laranja, aqua, amarelo, magenta, verde, violeta, vermelho
CAT_LIGHT = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
CAT_DARK = ["#3987e5", "#d95926", "#199e70", "#c98500", "#d55181", "#008300", "#9085e9", "#e66767"]
STATUS = {"ok": "#0ca30c", "aviso": "#fab219", "erro": "#d03b3b"}

# Cor por tipo de atividade (Gantt) — identidade estável em todas as vistas
ATIV_LIGHT = {"Carga": "#8a8984", "Condução": "#2a78d6", "Descarga": "#eb6834", "Outros trabalhos": "#eb6834",
              "Pausa": "#1baf7a", "Espera": "#eda100", "Disponibilidade (a bordo)": "#9ec5f4", "Disponibilidade": "#9ec5f4",
              "Repouso diário": "#6250d6", "Repouso semanal": "#4a3aa7", "Travessia": "#e87ba4",
              "Travessia (repouso a bordo)": "#e87ba4", "Troca de motorista": "#c13a8f"}
ATIV_DARK = {**ATIV_LIGHT, "Condução": "#3987e5", "Descarga": "#d95926", "Pausa": "#199e70", "Espera": "#c98500",
             "Repouso diário": "#9085e9", "Repouso semanal": "#7a6cdc", "Travessia": "#d55181",
             "Travessia (repouso a bordo)": "#d55181", "Carga": "#9a9993", "Troca de motorista": "#e870bd"}


def modo() -> str:
    """'light' | 'dark' conforme o tema ativo do Streamlit (⋮ > Settings > Theme)."""
    try:
        return st.context.theme.type or "light"
    except Exception:   # versões antigas
        return "light"


def cat() -> list:
    return CAT_DARK if modo() == "dark" else CAT_LIGHT


def ativ() -> dict:
    return ATIV_DARK if modo() == "dark" else ATIV_LIGHT


def cor_veiculo(vid: str) -> str:
    """Cor estável por veículo ('V1' -> slot 1 ...). Segue a entidade, não a ordem de filtragem."""
    try:
        k = int(str(vid).lstrip("V")) - 1
    except ValueError:
        k = 0
    return cat()[k % len(cat())]


CSS = """
<style>
/* ---- tipografia e espaçamento (herda as cores do tema claro/escuro do Streamlit) ---- */
.block-container {padding-top: 4rem; padding-bottom: 3rem; max-width: 1500px;}
h1, h2, h3 {letter-spacing: -0.01em;}
h1 {font-size: 1.75rem !important; font-weight: 650 !important;}
h2 {font-size: 1.25rem !important; font-weight: 600 !important;}
h3 {font-size: 1.05rem !important; font-weight: 600 !important;}
[data-testid="stSidebar"] {border-right: 1px solid color-mix(in srgb, currentColor 10%, transparent);}
.vrp-sub {opacity: .65; font-size: .92rem; margin: -0.4rem 0 1.1rem 0;}
.vrp-brand {font-weight: 700; font-size: 1.05rem; letter-spacing: .01em;}
.vrp-brand small {display:block; font-weight: 400; opacity: .6; font-size: .75rem; letter-spacing: 0;}

/* ---- KPI cards (estilo "vidro" com tom azul para A e laranja para B) ---- */
.kpi-grid {display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 12px; margin: .2rem 0 1.2rem 0;}
@media (max-width: 1200px) {.kpi-grid {grid-template-columns: repeat(3, minmax(0, 1fr));}}
@media (max-width: 700px)  {.kpi-grid {grid-template-columns: repeat(2, minmax(0, 1fr));}}
.kpi {position: relative; box-sizing: border-box; min-height: 104px; border: 1px solid color-mix(in srgb, currentColor 13%, transparent); border-radius: 14px; padding: 13px 52px 11px 16px;
      background: linear-gradient(160deg, color-mix(in srgb, currentColor 6%, transparent), color-mix(in srgb, currentColor 2%, transparent));}
.kpi .ico {position: absolute; top: 11px; right: 12px; width: 32px; height: 32px; border-radius: 10px; display: flex; align-items: center; justify-content: center;
           background: color-mix(in srgb, var(--kc, #2a78d6) 16%, transparent); color: var(--kc, #2a78d6);}
.kpi .ico .ic {width: 18px; height: 18px;}
.kpi .l {font-size: .72rem; text-transform: uppercase; letter-spacing: .07em; opacity: .62; font-weight: 600; min-height: 1.1em; line-height: 1.25; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;}
.kpi .v {font-size: 1.5rem; font-weight: 650; line-height: 1.25; margin-top: 4px; font-variant-numeric: tabular-nums; white-space: nowrap;}
.kpi .v small {font-size: .8rem; font-weight: 500; opacity: .6; margin-left: 3px;}
.kpi .d {font-size: .76rem; margin-top: 2px; opacity: .75; font-variant-numeric: tabular-nums; min-height: 1.2em; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;}
.kpi-tag {font-size: .78rem; font-weight: 600; opacity: .7; margin: .3rem 0 .15rem 0; letter-spacing: .03em;}
.tom-a .kpi, .painel.a .kpi {--kc: #2a78d6;}
.tom-b .kpi, .painel.b .kpi {--kc: #eb6834;}
.tom-a .kpi {border-color: rgba(42,120,214,.40); background: linear-gradient(160deg, rgba(42,120,214,.16), rgba(42,120,214,.04));}
.tom-b .kpi {border-color: rgba(235,104,52,.42); background: linear-gradient(160deg, rgba(235,104,52,.16), rgba(235,104,52,.04));}

/* ---- painéis A / B (KPIs empilhados na vertical) ---- */
.painel {border-radius: 18px; padding: 14px 14px 6px 14px; border: 1px solid; height: 100%;}
.painel.a {border-color: rgba(42,120,214,.45); background: linear-gradient(170deg, rgba(42,120,214,.20), rgba(42,120,214,.05));}
.painel.b {border-color: rgba(235,104,52,.48); background: linear-gradient(170deg, rgba(235,104,52,.20), rgba(235,104,52,.05));}
.painel .p-t {font-weight: 700; font-size: .95rem; letter-spacing: .03em; margin: 0 2px 10px 2px;}
.painel .kpi {margin-bottom: 8px; background: color-mix(in srgb, currentColor 5%, transparent); border-color: color-mix(in srgb, currentColor 12%, transparent);}

/* ---- navegação lateral em botões ---- */
.st-key-nav [data-testid="stRadioGroup"] {gap: .45rem; width: 100%; align-items: stretch;}
.st-key-nav [data-testid="stRadioGroup"] > div {width: 100%;}
.st-key-nav [data-testid="stRadioOption"] {width: 100%; box-sizing: border-box; display: flex; border: 1px solid color-mix(in srgb, currentColor 14%, transparent); border-radius: 11px;
      padding: .55rem .8rem; background: color-mix(in srgb, currentColor 4%, transparent); transition: background .15s; cursor: pointer;}
.st-key-nav [data-testid="stRadioOption"]:hover {background: color-mix(in srgb, currentColor 9%, transparent);}
.st-key-nav [data-testid="stRadioOption"] > div > div:first-child {display: none;}
.st-key-nav [data-testid="stRadioOption"][data-selected="true"] {background: color-mix(in srgb, #2a78d6 26%, transparent); border-color: rgba(42,120,214,.75);}
.explica-estr {font-size: .8rem; line-height: 1.35; opacity: .8; border-left: 3px solid rgba(42,120,214,.7); padding: 4px 0 4px 10px; margin: .1rem 0 .8rem 0;}
.explica-estr b {opacity: 1;}

/* ---- banners e chips ---- */
.banner {border-radius: 10px; padding: 10px 14px; margin: 0 0 1rem 0; font-size: .88rem; border: 1px solid;}
.banner.aviso {background: color-mix(in srgb, #fab219 16%, transparent); border-color: color-mix(in srgb, #fab219 55%, transparent);}
.banner.info  {background: color-mix(in srgb, #2a78d6 12%, transparent); border-color: color-mix(in srgb, #2a78d6 40%, transparent);}
.chip {display:inline-block; padding: 2px 10px; border-radius: 999px; font-size: .78rem; font-weight: 600; border: 1px solid;}
.chip.ok {background: color-mix(in srgb, #0ca30c 16%, transparent); border-color: color-mix(in srgb, #0ca30c 50%, transparent);}
.chip.aviso {background: color-mix(in srgb, #fab219 20%, transparent); border-color: color-mix(in srgb, #fab219 60%, transparent);}
.chip.erro {background: color-mix(in srgb, #d03b3b 18%, transparent); border-color: color-mix(in srgb, #d03b3b 55%, transparent);}
.legenda-nota {font-size: .8rem; opacity: .65; margin-top: -.3rem;}
div[data-testid="stPlotlyChart"] {border: 1px solid color-mix(in srgb, currentColor 10%, transparent); border-radius: 12px; padding: 6px 4px 2px 4px;}
</style>
"""


def injetar_css():
    st.markdown(CSS, unsafe_allow_html=True)


# ------------------------------------------------------------------ Plotly
def _cores_texto():
    return ("#e9e8e4", "rgba(255,255,255,.10)") if modo() == "dark" else ("#1c1c1b", "rgba(0,0,0,.09)")


def estilizar(fig: go.Figure, titulo: str | None = None, altura: int | None = 420, legenda_baixo: bool = True) -> go.Figure:
    """Aplica o estilo corporativo (fundo transparente, grelha recessiva, fonte)."""
    txt, grelha = _cores_texto()
    fig.update_layout(
        title=dict(text=titulo, x=0.01, xanchor="left", font=dict(size=15)) if titulo else None,
        font=dict(family="Inter, Segoe UI, system-ui, sans-serif", size=12.5, color=txt),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        margin=dict(l=12, r=12, t=52 if titulo else 18, b=12), colorway=cat(),
        hoverlabel=dict(font_size=12.5), height=altura,
        legend=dict(orientation="h", yanchor="top", y=-0.14, x=0, bgcolor="rgba(0,0,0,0)") if legenda_baixo else dict(bgcolor="rgba(0,0,0,0)"),
    )
    fig.update_xaxes(gridcolor=grelha, zerolinecolor=grelha, linecolor=grelha, automargin=True)
    fig.update_yaxes(gridcolor=grelha, zerolinecolor=grelha, linecolor=grelha, automargin=True)
    return fig


def para_relatorio(fig: go.Figure, largura: int = 1200) -> go.Figure:
    """Cópia do gráfico com fundo branco e texto escuro — para colar no Word/PDF, qualquer que seja o tema da app."""
    f = copy.deepcopy(fig)
    f.update_layout(template="plotly_white", paper_bgcolor="white", plot_bgcolor="white",
                    font=dict(color="#1c1c1b", family="Times New Roman, serif", size=14), width=largura,
                    height=fig.layout.height or 520, margin=dict(l=60, r=30, t=70, b=70))
    f.update_xaxes(gridcolor="rgba(0,0,0,.10)", linecolor="rgba(0,0,0,.35)")
    f.update_yaxes(gridcolor="rgba(0,0,0,.10)", linecolor="rgba(0,0,0,.35)")
    if f.layout.map and f.layout.map.style in ("carto-darkmatter", "dark"):
        f.update_layout(map_style="open-street-map")
    return f
