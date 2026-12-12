"""Vista 2 — Mapa interativo das rotas (Plotly + MapLibre, sem token)."""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from . import tema
from .componentes import grafico, tabela
from .dados import df_paragens, hhmm


def estilo_mapa() -> str:
    return "carto-darkmatter" if tema.modo() == "dark" else "open-street-map"


def render(B: dict, chave: str):
    scn = B["nacional"][chave]
    nos = pd.DataFrame(B["nos"])
    pt = nos[nos["Tipo"].isin(["Depósito", "Nacional"])].set_index("ID")
    st.markdown(f"## Mapa interativo de rotas — {scn['rotulo']}")
    st.markdown('<div class="vrp-sub">Depósito em Santa Maria da Feira e 15 clientes. O plano repete-se em todos os dias úteis; '
                'as trocas de motorista (equipas duplas) fazem-se no cliente, durante a paragem (halo verde, 0 min extra), e só em áreas de serviço (rosa, 10 min) quando o troço seguinte ultrapassa as 4h30. O '
                'camião parte só depois de carregado (plano de cargas na Vista 3).</div>', unsafe_allow_html=True)
    rot = [f"{r['id']}: " + (f"{r['viagens']} viagens" if r.get("viagens", 1) > 1 else ("equipa dupla" if r["crew"] == 2 else "1 motorista"))
           + f" · carga {hhmm(next((x['ini'] for x in r['segmentos'] if x['tipo'] == 'Carga'), r['dep_min']))}–{hhmm(r['dep_min'])}" for r in scn["rotas"]]
    st.caption(" · ".join(rot))

    veics = sorted({r["veiculo"] for r in scn["rotas"]})
    c1, c2, c3 = st.columns([2, 2, 2])
    sel_v = c1.multiselect("Veículo", veics, default=veics, key=f"mv_{chave}_{round(scn['custo_dia'])}")
    rotas_disp = [r["id"] for r in scn["rotas"] if r["veiculo"] in sel_v]
    sel_r = c2.multiselect("Rota", rotas_disp, default=rotas_disp, key=f"mr_{chave}_{round(scn['custo_dia'])}_{'_'.join(sel_v)}")
    base = c3.radio("Base cartográfica", ["Automática", "Claro", "Escuro"], horizontal=True, key="mapbase")
    estilo = estilo_mapa() if base == "Automática" else ("open-street-map" if base == "Claro" else "carto-darkmatter")
    rotas = [r for r in scn["rotas"] if r["id"] in sel_r]

    fig = go.Figure()
    visitados = {p["id"] for r in rotas for p in r["paragens"]}
    cinza = nos[nos["ID"].isin([i for i in pt.index if i != 0 and i not in visitados])]
    if len(cinza):
        fig.add_trace(go.Scattermap(lat=cinza["Latitude"], lon=cinza["Longitude"], mode="markers+text", text=cinza["Nome"],
                                    textposition="top right", marker=dict(size=9, color="#8a8984"), name="Fora do filtro",
                                    hovertemplate="%{text}<extra>fora do filtro</extra>"))
    for r in rotas:
        cor = tema.cor_veiculo(r["veiculo"])
        nome = f"{r['id']} · {r['veiculo']} · {r['km']:.0f} km"
        lat, lon, txt = [], [], []
        for leg in r["geometria"]:
            pts = leg["pts"]
            lat += [p[0] for p in pts] + [None]
            lon += [p[1] for p in pts] + [None]
        fig.add_trace(go.Scattermap(lat=lat, lon=lon, mode="lines", line=dict(width=4.5, color=cor), name=nome, legendgroup=r["id"],
                                    hoverinfo="skip"))
        # ponto médio de cada troço com tooltip (km/tempo)
        mid = [leg["pts"][len(leg["pts"]) // 2] for leg in r["geometria"]]
        fig.add_trace(go.Scattermap(lat=[m[0] for m in mid], lon=[m[1] for m in mid], mode="markers", marker=dict(size=14, color=cor, opacity=0.01),
                                    legendgroup=r["id"], showlegend=False,
                                    text=[f"{r['id']}: {g['de']} → {g['para']}<br>{g['km']:.0f} km · {g['min']:.0f} min de condução" for g in r["geometria"]],
                                    hovertemplate="%{text}<extra></extra>"))
        # trocas de motorista (áreas de serviço, 10 min) — posição ao longo do traçado
        tr = r.get("trocas") or []
        for onde, cor_t in (("servico", "#e0409a"), ("cliente", "#2a9d8f")):
            sel = [t for t in tr if t.get("onde", "servico") == onde]
            if not sel:
                continue
            fig.add_trace(go.Scattermap(lat=[t["lat"] for t in sel], lon=[t["lon"] for t in sel], mode="markers", legendgroup=r["id"], showlegend=False,
                                        marker=dict(size=15 if onde == "servico" else 30, color=cor_t, opacity=1 if onde == "servico" else 0.45),
                                        hovertext=[(f"<b>Troca de motorista · área de serviço</b><br>{r['id']} · {hhmm(t['ini'])} → {hhmm(t['fim'])} (10 min)<br>entre {t['de']} e {t['para']}"
                                                    if onde == "servico" else f"<b>Troca de motorista · no cliente {t['de']}</b><br>{r['id']} · {hhmm(t['ini'])} · durante a paragem, 0 min extra")
                                                   for t in sel], hovertemplate="%{hovertext}<extra></extra>"))
        # paragens numeradas
        pr = r["paragens"]
        hover = [(f"<b>{r['id']}.{k} · {p['cliente']}</b><br>Veículo {r['veiculo']}<br>Procura: {p['carga_t']:g} t<br>"
                  f"Janela de entrega: {hhmm(p['janela_ini'])}–{hhmm(p['janela_fim'])}<br>"
                  f"Chegada prevista: {hhmm(p['chegada_min'])}" + (f" (espera {p['espera_min']:.0f} min)" if p['espera_min'] > 0.5 else "") +
                  f"<br>Descarga: {hhmm(p['inicio_min'])} → <b>partida {hhmm(p['fim_min'])}</b>")
                 for k, p in enumerate(pr, 1)]
        fig.add_trace(go.Scattermap(lat=[pt.loc[p["id"], "Latitude"] for p in pr], lon=[pt.loc[p["id"], "Longitude"] for p in pr],
                                    mode="markers+text", text=[str(k) for k in range(1, len(pr) + 1)], textfont=dict(color="white", size=12),
                                    marker=dict(size=22, color=cor), legendgroup=r["id"], showlegend=False, hovertext=hover,
                                    hovertemplate="%{hovertext}<extra></extra>"))
    d = pt.loc[0]
    fig.add_trace(go.Scattermap(lat=[d["Latitude"]], lon=[d["Longitude"]], mode="markers+text", text=["Armazém"], textposition="bottom right",
                                marker=dict(size=26, color="#111111" if estilo == "open-street-map" else "#f0efec", symbol="circle"),
                                name="Armazém (Feira)", hovertemplate="<b>Armazém · Santa Maria da Feira</b><br>Cargas a partir das 04:00; o camião só sai depois de carregado<extra></extra>"))
    if any(t.get("onde", "servico") == "servico" for r in rotas for t in (r.get("trocas") or [])):
        fig.add_trace(go.Scattermap(lat=[None], lon=[None], mode="markers", marker=dict(size=13, color="#e0409a"), name="Troca em área de serviço (10 min)"))
    if any(t.get("onde") == "cliente" for r in rotas for t in (r.get("trocas") or [])):
        fig.add_trace(go.Scattermap(lat=[None], lon=[None], mode="markers", marker=dict(size=13, color="#2a9d8f"), name="Troca no cliente (0 min extra)"))
    fig.update_layout(map=dict(style=estilo, center=dict(lat=39.6, lon=-8.0), zoom=5.35), height=640,
                      margin=dict(l=0, r=0, t=0, b=0), paper_bgcolor="rgba(0,0,0,0)",
                      legend=dict(x=0.01, y=0.99, bgcolor="rgba(255,255,255,.85)" if estilo == "open-street-map" else "rgba(20,20,19,.85)",
                                  font=dict(color="#111" if estilo == "open-street-map" else "#eee")),
                      font=dict(family="Inter, Segoe UI, sans-serif"))
    grafico(fig, f"mapa_rotas_{scn['rotulo'][0]}", f"map_{chave}")
    st.markdown('<div class="legenda-nota">Passe o rato sobre cada cliente (procura, janela, chegada/partida) e sobre o meio de cada troço (km, tempo). '
                'Exportar PNG exige ligação à internet (mosaicos do mapa).</div>', unsafe_allow_html=True)

    st.markdown("### Paragens das rotas selecionadas")
    dfp = df_paragens(scn)
    dfp = dfp[dfp["Rota"].isin(sel_r)]
    tabela(dfp.drop(columns=["ID"]), f"paragens_{scn['rotulo'][0]}", f"par_{chave}")
    if any(g["reta"] for r in rotas for g in r["geometria"]):
        st.caption("⚠ Alguns troços estão a linha reta (sem traçado OSRM no bundle). Corre o notebook com internet para obter o traçado real.")
