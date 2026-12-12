"""Vista 3 — Escalas e cronogramas de trabalho (Gantt interativo)."""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from . import tema
from .componentes import grafico, kpi_cards, tabela
from .dados import df_segmentos, fmt_num, hhmm


def ticks(xmax: float, passo: int = 2, x0: int = 0):
    vals = list(range(x0, int(xmax) + 1, passo))
    txt = [f"{v % 24:02d}h" + (f" (+{v // 24}d)" if v >= 24 else "") for v in vals]
    return vals, txt


def _barras(fig, linhas: list[tuple], y: float, cores: dict, mostrados: set):
    """linhas = (tipo, ini_h, fim_h, detalhe) — acrescenta barras agrupadas por tipo (legenda curta)."""
    por_tipo: dict[str, list] = {}
    for t in linhas:
        por_tipo.setdefault(t[0], []).append(t)
    for tipo, lst in por_tipo.items():
        if tipo == "Troca no cliente":              # evento sem duração: troca de motorista durante a paragem (0 min extra)
            fig.add_trace(go.Scatter(x=[i for _, i, _, _ in lst], y=[y - 0.37] * len(lst), mode="markers", name="Troca de motorista no cliente (0 min)",
                                     legendgroup=tipo, showlegend=tipo not in mostrados, marker=dict(symbol="diamond", size=14, color="#e0409a", line=dict(color="white", width=1.5)),
                                     customdata=[[d, hhmm(i * 60)] for _, i, _, d in lst], hovertemplate="<b>Troca de motorista</b> · %{customdata[0]}<br>%{customdata[1]}<extra></extra>"))
            mostrados.add(tipo)
            continue
        fig.add_trace(go.Bar(
            y=[y] * len(lst), x=[(f - i) for _, i, f, _ in lst], base=[i for _, i, _, _ in lst], orientation="h", width=0.56,
            marker=dict(color=cores.get(tipo, "#999"), line=dict(color="rgba(255,255,255,.85)", width=1)),
            name=tipo, legendgroup=tipo, showlegend=tipo not in mostrados,
            customdata=[[tipo, d, hhmm(i * 60), hhmm(f * 60), round((f - i) * 60)] for _, i, f, d in lst],
            hovertemplate="<b>%{customdata[0]}</b> · %{customdata[1]}<br>%{customdata[2]} → %{customdata[3]} (%{customdata[4]} min)<extra></extra>"))
        mostrados.add(tipo)


def gantt_veiculos(scn: dict, so_rotas: list[str] | None = None) -> go.Figure:
    cores = tema.ativ()
    veics = sorted({r["veiculo"] for r in scn["rotas"]})
    fig, mostrados, xmax = go.Figure(), set(), 24
    janela_ok = {"ok": 0, "x": 0}
    rotulos_y, textos = [], ([], [], [])
    for yi, v in enumerate(veics):
        rotas = [r for r in scn["rotas"] if r["veiculo"] == v and (not so_rotas or r["id"] in so_rotas)]
        rotulos_y.append(f"{v} · " + " + ".join(r["id"] for r in rotas))
        for r in rotas:
            segs = [(s["tipo"], s["ini"] / 60, s["fim"] / 60, s["detalhe"]) for s in r["segmentos"]]
            xmax = max(xmax, max(f for _, _, f, _ in segs) + 1)
            _barras(fig, segs, yi, cores, mostrados)
            # janela de entrega de cada cliente (faixa fina por baixo) — verde se o início da descarga a cumpre
            for p in r["paragens"]:
                dia0 = 0
                ok = p["janela_ini"] - 1e-6 <= p["inicio_min"] - dia0 <= p["janela_fim"] + 1e-6
                janela_ok["ok" if ok else "x"] += 1
                fig.add_trace(go.Bar(y=[yi + 0.40], x=[(p["janela_fim"] - p["janela_ini"]) / 60], base=[(dia0 + p["janela_ini"]) / 60], orientation="h", width=0.14,
                                     marker=dict(color="#0ca30c" if ok else "#d03b3b", opacity=0.55), showlegend=False,
                                     hovertemplate=f"<b>Janela de {p['cliente']}</b><br>{hhmm(p['janela_ini'])}–{hhmm(p['janela_fim'])}<br>"
                                                   f"Início da descarga {hhmm(p['inicio_min'])} → {'cumprida' if ok else 'VIOLADA'}<extra></extra>"))
                textos[0].append((p["inicio_min"] + p["fim_min"]) / 120)
                textos[1].append(yi - (0.43 if len(textos[2]) % 2 == 0 else 0.62))
                textos[2].append(p["cliente"])
    fig.add_trace(go.Scatter(x=textos[0], y=textos[1], text=textos[2], mode="text", textfont=dict(size=11), showlegend=False, hoverinfo="skip"))
    # legendas das faixas de janela
    fig.add_trace(go.Bar(x=[None], y=[None], marker_color="#0ca30c", opacity=.55, name="Janela do cliente (cumprida)", orientation="h"))
    if janela_ok["x"]:
        fig.add_trace(go.Bar(x=[None], y=[None], marker_color="#d03b3b", opacity=.55, name="Janela do cliente (violada)", orientation="h"))
    fig.add_vrect(x0=8, x1=20, fillcolor="rgba(128,128,128,.10)", line_width=0, layer="below",
                  annotation_text="entregas 08–20 h", annotation_position="bottom left", annotation_font_size=10)
    fig.add_vline(x=4, line_dash="dot", line_color=tema._cores_texto()[0], opacity=.55, annotation_text="saída ≥ 04:00",
                  annotation_position="bottom right", annotation_font_size=10)
    tv, tt = ticks(xmax)
    fig.update_xaxes(range=[3, xmax], tickvals=tv, ticktext=tt, title="Hora do dia")
    fig.update_yaxes(tickvals=list(range(len(veics))), ticktext=rotulos_y, autorange="reversed", range=[len(veics) - 0.3, -0.85])
    fig.update_layout(barmode="overlay", bargap=0)
    return tema.estilizar(fig, f"Dia de cada veículo — {scn['rotulo']}", 150 + 120 * len(veics))


def gantt_motoristas(scn: dict) -> go.Figure:
    cores = tema.ativ()
    L = scn["gantt_cond"]
    ndias = max([ln["n_equipas"] for ln in L] + [2])
    fig, mostrados, xmax = go.Figure(), set(), 24 * ndias
    for yi, ln in enumerate(L):
        dias = [ln["equipa"]] if ln["n_equipas"] > 1 else [0, 1]      # equipas em rotação: cada uma trabalha 1 dia em n
        for d in dias:
            segs = [(s["tipo"], (s["ini"] + 1440 * d) / 60, (s["fim"] + 1440 * d) / 60, s["detalhe"]) for s in ln["segs"] if not s["tipo"].startswith("Repouso")]
            xmax = max(xmax, max([f for _, _, f, _ in segs] + [0]) + 1)
            _barras(fig, segs, yi, cores, mostrados)
    for d in range(ndias):
        fig.add_vrect(x0=8 + 24 * d, x1=20 + 24 * d, fillcolor="rgba(128,128,128,.10)", line_width=0, layer="below")
        fig.add_vline(x=24 * d, line_color=tema._cores_texto()[0], opacity=.35)
        fig.add_annotation(x=12 + 24 * d, y=-0.55, text=f"Dia {d + 1}", showarrow=False, font_size=11, opacity=.7)
    anot = [dict(xref="paper", x=1.005, y=yi, yref="y", xanchor="left", showarrow=False, font_size=11,
                 text=f"cond. {ln['cond'] / 60:.1f} h · trab. {ln['trab'] / 60:.1f} h") for yi, ln in enumerate(L)]
    fig.update_layout(annotations=list(fig.layout.annotations) + anot, barmode="overlay", margin=dict(r=150))
    tv, tt = ticks(xmax, 4)
    fig.update_xaxes(range=[0, xmax], tickvals=tv, ticktext=tt, title="Horas desde as 00:00 do dia 1 (zona cinzenta = entregas 08–20 h)")
    fig.update_yaxes(tickvals=list(range(len(L))), ticktext=[ln["label"] for ln in L], autorange="reversed", range=[len(L) - 0.4, -0.8])
    fig = tema.estilizar(fig, f"Dia de cada motorista ({ndias} dias consecutivos) — {scn['rotulo']}", 150 + 52 * len(L))
    fig.update_layout(margin=dict(r=150))
    return fig


def gantt_cargas(scn: dict) -> go.Figure:
    """Plano de cargas em SMF: uma linha por doca; cada barra é um camião a ser carregado (40 min) antes de sair."""
    cores = tema.cat()
    c = pd.DataFrame(scn["tab_cargas"])
    docas = sorted(c["Doca"].unique())
    fig = go.Figure()
    veics = sorted(c["Veículo"].unique())
    for _, r in c.iterrows():
        k = veics.index(r["Veículo"])
        fig.add_trace(go.Bar(y=[f"Doca {r['Doca']}"], x=[(r["fim_min"] - r["ini_min"]) / 60], base=[r["ini_min"] / 60], orientation="h", width=0.5,
                             marker=dict(color=cores[k % len(cores)], line=dict(color="rgba(255,255,255,.85)", width=1)), showlegend=False,
                             text=f"{r['Veículo']} · {r['Rota']}", textposition="inside", insidetextanchor="middle", textfont=dict(color="white", size=11),
                             hovertemplate=f"<b>{r['Veículo']} · {r['Rota']}</b> ({r['Carga']})<br>Carga {r['Início carga']} → {r['Fim carga (saída)']}"
                                           f"<br>{r['Carga (t)']:g} t · {r['Paletes']} paletes<br>Só sai do armazém depois de carregado<extra></extra>"))
    xmax = max(c["fim_min"]) / 60 + 1
    fig.add_vline(x=4, line_dash="dot", line_color=tema._cores_texto()[0], opacity=.55, annotation_text="saída ≥ 04:00", annotation_font_size=10, annotation_position="top right")
    tv, tt = ticks(xmax, 1, 3)
    fig.update_xaxes(range=[3, xmax], tickvals=tv, ticktext=tt, title="Hora do dia")
    fig.update_yaxes(categoryorder="array", categoryarray=[f"Doca {d}" for d in docas], autorange="reversed")
    fig.update_layout(barmode="overlay")
    return tema.estilizar(fig, "Plano de cargas no armazém de SMF (cada camião é carregado antes de sair)", 120 + 62 * len(docas), legenda_baixo=False)


def _plano_cargas(scn: dict, chave: str):
    if not scn.get("tab_cargas"):
        return
    st.markdown("### Plano de cargas em SMF")
    d = scn.get("docas") or {}
    st.markdown(f'<div class="vrp-sub">Cada camião é carregado (40 min) <b>antes</b> de sair da fábrica; o armazém tem {d.get("n", "?")} doca(s) de carga, '
                'por isso as cargas são escalonadas e a saída só é atrasada quando a rota tem folga para isso.</div>', unsafe_allow_html=True)
    grafico(gantt_cargas(scn), f"plano_cargas_{scn['rotulo'][0]}", f"gc_{chave}")
    tabela(pd.DataFrame(scn["tab_cargas"]).drop(columns=["ini_min", "fim_min"]), f"plano_cargas_{scn['rotulo'][0]}", f"tc_{chave}")


def render(B: dict, chave: str):
    scn = B["nacional"][chave]
    st.markdown(f"## Escalas e cronogramas de trabalho — {scn['rotulo']}")
    st.markdown('<div class="vrp-sub">Viagem Feira → cliente, descargas de 40 min, janelas de entrega, pausas obrigatórias e regresso ao armazém.</div>',
                unsafe_allow_html=True)
    seg = df_segmentos(scn)
    seg["dur"] = seg["Fim"] - seg["Início"]
    tot = lambda t: seg.loc[seg["Tipo"] == t, "dur"].sum()  # noqa: E731
    n_pausas = int((seg["Tipo"] == "Pausa").sum())
    n_trocas = int((seg["Tipo"] == "Troca de motorista").sum())
    n_cli = int((seg["Tipo"] == "Troca no cliente").sum())
    kpi_cards([("Condução", fmt_num(tot("Condução") / 60, 1), "h"), ("Descargas", fmt_num(tot("Descarga") / 60, 1), "h",
               f"{int((seg['Tipo'] == 'Descarga').sum())} × 40 min"),
               ("Pausas 45'", f"{n_pausas}", "", "1 condutor"), ("Trocas", f"{n_trocas + n_cli}", "", f"{n_cli} cliente · {n_trocas} serviço"),
               ("Espera total", fmt_num(tot("Espera"), 0), "min"), ("Regresso máx.", hhmm(max(r['fim_min'] for r in scn['rotas'])), "")])

    modo = st.radio("Vista", ["Por veículo / rota", "Por motorista (dias em rotação)"], horizontal=True, key=f"gm_{chave}")
    if modo.startswith("Por veículo"):
        rotas = [r["id"] for r in scn["rotas"]]
        sel = st.multiselect("Rotas", rotas, default=rotas, key=f"gr_{chave}_{round(scn['custo_dia'])}")
        grafico(gantt_veiculos(scn, sel), f"gantt_veiculos_{scn['rotulo'][0]}", f"gv_{chave}")
        st.markdown('<div class="legenda-nota">Faixa fina por baixo = janela horária do cliente (verde = início da descarga dentro da janela). '
                    'Em equipas de 2 condutores os condutores alternam ao volante e a troca faz-se no cliente (losango rosa, sem tempo extra) sempre que o troço seguinte cabe nas 4h30 do novo condutor; se o troço seguinte, por si só, ultrapassa as 4h30, para numa área de serviço (barra rosa, 10 min).</div>', unsafe_allow_html=True)
    else:
        grafico(gantt_motoristas(scn), f"gantt_motoristas_{scn['rotulo'][0]}", f"gm_{chave}")
        st.markdown('<div class="legenda-nota">Equipas em rotação (A/B, ou A/B/C quando a jornada é muito longa) trabalham 1 dia em cada n, garantindo o repouso diário regulamentar.</div>', unsafe_allow_html=True)

    _plano_cargas(scn, chave)
    st.markdown("### Escala de motoristas")
    tabela(pd.DataFrame(scn["tab_motoristas"]), f"escala_motoristas_{scn['rotulo'][0]}", f"esc_{chave}")
    with st.expander("Cronograma detalhado (todos os segmentos)"):
        d = seg.assign(**{"Início (hh:mm)": seg["Início"].map(hhmm), "Fim (hh:mm)": seg["Fim"].map(hhmm), "Duração (min)": seg["dur"].round()})
        tabela(d[["Rota", "Veículo", "Tipo", "Detalhe", "Início (hh:mm)", "Fim (hh:mm)", "Duração (min)"]], f"segmentos_{scn['rotulo'][0]}", f"seg_{chave}")
