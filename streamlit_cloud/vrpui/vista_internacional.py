"""Vista 4 — Alínea C: DAP Inglaterra (rota, custos, tempos, documentação)."""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from . import calculos as C
from . import tema
from .componentes import banner, grafico, kpi_cards, tabela
from .dados import df_viagem, fmt_eur, fmt_num, hhmm
from .vista_gantt import ticks
from .vista_mapa import estilo_mapa


def rotulo(x: dict) -> str:
    return f"{x['op']['nome']} · {x['tv']} · {x['crew']} motorista(s) — {x['total']:,.0f} € · {x['horas']:.0f} h".replace(",", " ")


def tracejado(pts: list, passo: float = 0.18):
    """Traço interrompido ao longo de uma POLILINHA [(lat, lon), ...] (a travessia segue a rota marítima/túnel, nunca uma linha reta).
    'passo' ≈ comprimento (em graus) de cada traço/intervalo."""
    lat, lon, acum, ligado = [], [], 0.0, True
    for (a0, o0), (a1, o1) in zip(pts, pts[1:]):
        d = ((a1 - a0) ** 2 + (o1 - o0) ** 2) ** 0.5
        if d == 0:
            continue
        pos = 0.0
        while pos < d - 1e-12:
            fim = min(d, pos + (passo - acum))
            if ligado:
                for t in (pos / d, fim / d):
                    lat.append(a0 + (a1 - a0) * t)
                    lon.append(o0 + (o1 - o0) * t)
                lat.append(None)
                lon.append(None)
            acum += fim - pos
            pos = fim
            if acum >= passo - 1e-12:
                acum, ligado = 0.0, not ligado
    return lat, lon


def escolher(I: dict):
    cen = sorted(I["cenarios"], key=lambda x: x["total"])
    opc = {"★ Mais barato": I["melhor"], "⚡ Mais rápido": I["rapido"]}
    c1, c2 = st.columns([2, 5])
    pre = c1.radio("Cenário", [*opc, "Escolher…"], key="intl_pre")
    if pre == "Escolher…":
        i = c2.selectbox("Combinação travessia × camião × motoristas", range(len(cen)), format_func=lambda k: rotulo(cen[k]), key="intl_sel")
        return cen[i]
    c2.markdown(f"<div style='padding-top:1.9rem'><b>{rotulo(opc[pre])}</b></div>", unsafe_allow_html=True)
    return opc[pre]


def mapa(I: dict, x: dict) -> go.Figure:
    co, G = I["coords"], I["geom_legs"]
    pc, pu = x["op"]["porto_cont"], x["op"]["porto_uk"]
    cor = tema.cat()
    fig = go.Figure()

    def estrada(a, b, c, nome, legenda=True, grupo=None):
        g = G.get(f"{a}|{b}")
        pts = g["pts"] if g else [co[a], co[b]]
        fig.add_trace(go.Scattermap(lat=[p[0] for p in pts], lon=[p[1] for p in pts], mode="lines", line=dict(width=4, color=c), name=nome,
                                    legendgroup=grupo, showlegend=legenda, hoverinfo="name"))

    estrada("Feira", pc, cor[0], f"Feira → {pc} (corredor)")
    via = (I.get("travessias") or {}).get(x["op"]["nome"]) or [co[pc], co[pu]]        # rota marítima / túnel (polilinha), não uma reta
    lat, lon = tracejado(via)
    fig.add_trace(go.Scattermap(lat=lat, lon=lon, mode="lines", line=dict(width=4, color=cor[4]), name=f"{x['op']['nome']} (rota marítima)", hoverinfo="name"))
    ant = pu
    for k, c in enumerate(x["ordem"]):
        estrada(ant, c, cor[1], "Entregas no Reino Unido" if k == 0 else f"{ant} → {c}", legenda=(k == 0), grupo="uk")
        ant = c
    estrada(ant, pu, "#8a8984", "Regresso ao porto UK")
    nos = [("Armazém (Feira)", co["Feira"], "#111111" if tema.modo() == "light" else "#f0efec", 24, "Armazém · saída 04:40"),
           (pc, co[pc], cor[4], 18, f"Porto/terminal continental<br>{x['op']['nome']}"), (pu, co[pu], cor[4], 18, "Porto/terminal Reino Unido")]
    for n, c, col, s, h in nos:
        fig.add_trace(go.Scattermap(lat=[c[0]], lon=[c[1]], mode="markers+text", text=[n.split(" (")[0]], textposition="bottom right", marker=dict(size=s, color=col),
                                    name=n, showlegend=False, hovertemplate=f"<b>{n}</b><br>{h}<extra></extra>"))
    ent = [s for s in x["seg"] if s["tipo"] == "Descarga"]
    for k, c in enumerate(x["ordem"], 1):
        s = ent[k - 1]
        h = (f"<b>{k}. {c}</b><br>Procura: {I['carga_total_t'] / len(x['ordem']):g} t (DAP)<br>Janela: 08:00–20:00<br>"
             f"Descarga dia {int(s['ini'] // 1440) + 1}: {hhmm(s['ini'] % 1440)} → {hhmm(s['fim'] % 1440)}")
        fig.add_trace(go.Scattermap(lat=[co[c][0]], lon=[co[c][1]], mode="markers+text", text=[str(k)], textfont=dict(color="white", size=12),
                                    marker=dict(size=22, color=cor[1]), name=c, showlegend=False, hovertemplate=h + "<extra></extra>"))
    pts = [co["Feira"], co[pc], co[pu]] + [co[c] for c in x["ordem"]] + [tuple(v) for v in via]
    lat0, lon0 = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
    fig.update_layout(map=dict(style=estilo_mapa(), center=dict(lat=lat0, lon=lon0), zoom=3.4), height=600, margin=dict(l=0, r=0, t=0, b=0),
                      paper_bgcolor="rgba(0,0,0,0)",
                      legend=dict(x=0.01, y=0.99, bgcolor="rgba(255,255,255,.85)" if estilo_mapa() == "open-street-map" else "rgba(20,20,19,.85)",
                                  font=dict(color="#111" if estilo_mapa() == "open-street-map" else "#eee")))
    return fig


def gantt_dias(x: dict) -> go.Figure:
    cores = tema.ativ()
    n = int(-(-x["fim_min"] // 1440))
    fig, vistos = go.Figure(), set()
    por_tipo: dict = {}
    for s in x["seg"]:
        i = s["ini"]
        while i < s["fim"] - 1e-9:
            d = int(i // 1440)
            f = min(s["fim"], (d + 1) * 1440)
            por_tipo.setdefault(s["tipo"], []).append((d, (i - d * 1440) / 60, (f - d * 1440) / 60, s["detalhe"]))
            i = f
    for tipo, lst in por_tipo.items():
        fig.add_trace(go.Bar(y=[d for d, *_ in lst], x=[f - i for _, i, f, _ in lst], base=[i for _, i, _, _ in lst], orientation="h", width=0.6,
                             marker_color=cores.get(tipo, "#999"), name=tipo,
                             customdata=[[tipo, dt, hhmm(i * 60), hhmm(f * 60)] for _, i, f, dt in lst],
                             hovertemplate="<b>%{customdata[0]}</b> · %{customdata[1]}<br>%{customdata[2]} → %{customdata[3]}<extra></extra>"))
    fig.add_vrect(x0=8, x1=20, fillcolor="rgba(128,128,128,.10)", line_width=0, layer="below")
    tv, tt = ticks(24, 2)
    fig.update_xaxes(range=[0, 24], tickvals=tv, ticktext=tt, title="Hora do dia (zona cinzenta = entregas 08–20 h)")
    fig.update_yaxes(tickvals=list(range(n)), ticktext=[f"Dia {d + 1}" for d in range(n)], autorange="reversed")
    fig.update_layout(barmode="overlay")
    return tema.estilizar(fig, "Cronograma da viagem por dia", 160 + 62 * n)


def render(B: dict):
    I = B["internacional"]
    st.markdown("## Cenário internacional DAP — Inglaterra (alínea C)")
    st.markdown('<div class="vrp-sub">3 t em cada um de 5 clientes no Reino Unido, entrega DAP a partir de Feira. Valores económicos da travessia, '
                'portagens e ajudas de custo são <b>pressupostos</b> do painel INTL do notebook. O alojamento não é uma rubrica própria: já está incluído em «Outros» dos custos fixos.</div>', unsafe_allow_html=True)
    x = escolher(I)
    d = df_viagem(x)
    horas_cond = d.loc[d["Atividade"] == "Condução", "Duração (h)"].sum()
    cap = {"26 Ton": 26, "40 Ton": 40}[x["tv"]]
    kpi_cards([("Custo total", fmt_num(x["total"], 0), "€", f"{x['total'] / I['carga_total_t']:,.0f} €/t".replace(",", " ")),
               ("Km totais", fmt_num(x["km"], 0), "km"), ("Veículos", "1", "", x["tv"]), ("Motoristas", f"{x['crew']}", ""),
               ("Ocupação da carga", fmt_num(100 * I["carga_total_t"] / cap, 1), "%", f"{I['carga_total_t']:g} t de {cap} t"),
               ("Condução total", fmt_num(horas_cond, 1), "h", f"{x['dias']} dias · {x['horas']:.0f} h porta-a-porta")])
    if not all(a["ok"] for a in x["auditoria"]):
        banner("Este cenário viola pelo menos uma regra legal — ver Vista 5.", "aviso")

    grafico(mapa(I, x), "mapa_rota_inglaterra", "map_c")
    st.markdown('<div class="legenda-nota">Troço tracejado = travessia, desenhada pela rota marítima real (os ferries de Espanha contornam a Bretanha e sobem o Canal; o Eurotúnel segue o túnel) — nunca em linha reta. Passe o rato nos clientes para ver a hora prevista de descarga.</div>', unsafe_allow_html=True)

    c1, c2 = st.columns(2)
    cores = tema.cat()
    with c1:
        cu = pd.Series(x["custos"]).sort_values()
        fig = go.Figure(go.Bar(y=cu.index, x=cu.values, orientation="h", marker_color=cores[0], text=[f"{v:,.0f} €".replace(",", " ") for v in cu.values],
                               textposition="outside", hovertemplate="%{y}: %{x:,.2f} €<extra></extra>"))
        fig.update_xaxes(range=[0, cu.max() * 1.22], title="€")
        tema.estilizar(fig, "Custos da expedição por rubrica", 420, legenda_baixo=False)
        grafico(fig, "custos_inglaterra", "cu_c")
    with c2:
        t = d.assign(h=d["Duração (h)"]).groupby("Atividade")["h"].sum().sort_values()
        cat_ = tema.ativ()
        fig = go.Figure(go.Bar(y=t.index, x=t.values, orientation="h", marker_color=[cat_.get(k, "#999") for k in t.index],
                               text=[f"{v:.1f} h" for v in t.values], textposition="outside", hovertemplate="%{y}: %{x:.1f} h<extra></extra>"))
        fig.update_xaxes(range=[0, t.max() * 1.2], title="horas")
        tema.estilizar(fig, "Repartição do tempo da viagem", 420, legenda_baixo=False)
        grafico(fig, "tempos_inglaterra", "t_c")

    # custos aduaneiros / travessia destacados
    adu = {k: v for k, v in x["custos"].items() if k.startswith(("Travessias", "Despacho", "Portagens"))}
    st.markdown("### Travessia, aduanas e portagens")
    cA, cB, cC = st.columns(3)
    cA.metric("Travessias (ida + volta)", fmt_eur(adu.get("Travessias (ida + volta)", 0)), help=f"{x['op']['nome']}: {x['op']['tarifa_eur']:,.0f} € por sentido (pressuposto)".replace(",", " "))
    cB.metric("Despacho de exportação + documentação", fmt_eur(adu.get("Despacho de exportação + documentação", 0)))
    cC.metric("Portagens do corredor", fmt_eur(adu.get("Portagens (corredor)", 0)))

    st.markdown("### Comparação das opções de travessia")
    melhores = {}
    for c in I["cenarios"]:
        k = c["op"]["nome"]
        if k not in melhores or c["total"] < melhores[k]["total"]:
            melhores[k] = c
    rubricas = list(next(iter(melhores.values()))["custos"].keys())
    fig = go.Figure()
    for i, rub in enumerate(rubricas):
        fig.add_bar(x=list(melhores), y=[m["custos"][rub] for m in melhores.values()],
                    name=rub, marker_color=cores[i % len(cores)], hovertemplate=f"{rub}<br>%{{y:,.0f}} €<extra></extra>")
    fig.update_layout(barmode="stack", yaxis_title="€", bargap=0.5)
    tema.estilizar(fig, "Custo total por opção de travessia (melhor camião/equipa de cada uma)", 460)
    grafico(fig, "comparacao_travessias", "cmp_c")
    tab = pd.DataFrame([{"Travessia": c["op"]["nome"], "Camião": c["tv"], "Motoristas": c["crew"], "Ordem de entrega": " → ".join(c["ordem"]),
                         "Duração (h)": round(c["horas"], 1), "Dias": c["dias"], "Km": round(c["km"]), "Custo total (€)": round(c["total"]),
                         "€/t": round(c["total"] / I["carga_total_t"]), "Cumpre a lei": "✔" if all(a["ok"] for a in c["auditoria"]) else "✘"}
                        for c in sorted(I["cenarios"], key=lambda c: c["total"])])
    tabela(tab, "cenarios_inglaterra", "tab_c")

    grafico(gantt_dias(x), "gantt_inglaterra", "g_c")
    with st.expander("Diário de viagem e custos (tabelas)"):
        tabela(d, "diario_viagem_inglaterra", "diario_c")
        tabela(pd.DataFrame({"Rubrica": list(x["custos"]), "€": [round(v, 2) for v in x["custos"].values()]}), "custos_inglaterra", "custos_c")
    with st.expander("Pressupostos económicos (painel INTL do notebook)"):
        p = I["params"]
        st.dataframe(pd.DataFrame([(k, str(v)) for k, v in p.items()], columns=["Parâmetro", "Valor"]), hide_index=True, width="stretch")
        st.dataframe(pd.DataFrame(I["opcoes"]), hide_index=True, width="stretch")
    T = B["texto"]
    banner("<b>Documentos obrigatórios (transporte internacional, DAP):</b> CMR (ou e-CMR); tacógrafo e registos de condução; "
           "licença comunitária; declaração aduaneira de exportação; GMR/GVMS e declaração de segurança para a travessia; seguro válido no Reino Unido. "
           "O quadro completo, com a base legal, está no relatório.", "info")
    with st.expander("Incoterm DAP — responsabilidades e desalfandegamento"):
        t1, t2 = st.tabs(["Responsabilidades DAP", "Desalfandegamento"])
        with t1:
            tabela(pd.DataFrame(T["dap"]), "dap_responsabilidades", "dap")
        with t2:
            tabela(pd.DataFrame(T["aduanas"]), "aduanas", "adu")
