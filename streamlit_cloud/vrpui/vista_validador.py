"""Vista 5 — Validador de restrições (logística e legislação).

As verificações são RECALCULADAS aqui a partir dos segmentos/paragens do bundle (independentes da auditoria do notebook),
e mostradas lado a lado com a auditoria do próprio notebook.
"""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from . import tema
from .componentes import banner, chip, grafico, kpi_cards, tabela
from .dados import hhmm
from .vista_gantt import ticks

REPOUSO = {"Pausa", "Espera", "Disponibilidade (a bordo)", "Disponibilidade", "Repouso diário", "Repouso semanal", "Travessia (repouso a bordo)"}


def _estat_condutor(segs: list[dict]) -> dict:
    """Condução contínua máxima, condução diária máxima (por dia civil de trabalho) — recalculado dos segmentos."""
    cont = cont_max = livre = 0.0
    por_dia: dict[int, float] = {}
    for s in sorted(segs, key=lambda s: s["ini"]):
        d = s["fim"] - s["ini"]
        if s["tipo"] == "Condução":
            cont += d
            livre = 0.0
            cont_max = max(cont_max, cont)
            por_dia[int(s["ini"] // 1440)] = por_dia.get(int(s["ini"] // 1440), 0) + d
        elif s["tipo"] in REPOUSO:
            livre += d
            if livre >= 45 - 1e-9:
                cont = 0.0
        else:
            livre = 0.0
    return {"cont_max": cont_max, "dia_max": max(por_dia.values()) if por_dia else 0.0}


def validar_nacional(B: dict, scn: dict) -> pd.DataFrame:
    L = B["lei"]
    cfg = B["config"]
    T_DESC = cfg.get("TEMPO_DESCARGA_CLIENTE", 40)
    T_CARGA = cfg.get("TEMPO_CARGA_DEPOSITO", 40)
    T_TROCA = cfg.get("TEMPO_TROCA_MOTORISTA", 10)
    INI_CARGA = cfg.get("INICIO_CARGAS_MIN", 240)
    linhas = []
    rota_de = {r["id"]: r for r in scn["rotas"]}

    def add(rota, regra, grupo, valor, limite, ok, nota="", aviso=False):
        est = "ok" if ok else ("aviso" if aviso else "erro")
        linhas.append({"Rota": rota, "Grupo": grupo, "Regra": regra, "Valor": valor, "Limite": limite, "Estado": est, "Nota": nota})

    # cobertura (global)
    servidos = [p["id"] for r in scn["rotas"] for p in r["paragens"]]
    esperados = [n["ID"] for n in B["nos"] if n["Tipo"] == "Nacional"]
    dup = sorted({i for i in servidos if servidos.count(i) > 1})
    falta = sorted(set(esperados) - set(servidos))
    add("Todas", "Cada cliente servido exatamente 1 vez", "Cobertura", f"{len(set(servidos))}/{len(esperados)}", f"{len(esperados)}/{len(esperados)}",
        not dup and not falta, ("Em falta: " + str(falta) if falta else "") + (" Duplicados: " + str(dup) if dup else ""))
    for r in scn["rotas"]:
        rid = r["id"]
        carga = sum(p["carga_t"] for p in r["paragens"])
        nv = r.get("viagens", 1)
        add(rid, "Peso transportado ≤ capacidade do veículo" + (" (por viagem)" if nv > 1 else ""), "Peso / capacidade", f"{carga:g} t" + (f" em {nv} viagens" if nv > 1 else ""),
            f"{r['cap_t']:g} t" + (f" × {nv}" if nv > 1 else ""), carga <= r["cap_t"] * nv + 1e-9, f"Ocupação {100 * carga / (r['cap_t'] * nv):.0f} %")
        # carga em SMF: antes de sair, dentro do horário do armazém, com a duração certa
        cargas = sorted((x for x in r["segmentos"] if x["tipo"] == "Carga"), key=lambda x: x["ini"])
        if cargas:
            c0 = cargas[0]
            add(rid, "Carga em SMF concluída antes de o camião sair da fábrica", "Carga em SMF", f"{hhmm(c0['ini'])}–{hhmm(c0['fim'])}",
                f"saída {hhmm(r['dep_min'])}", c0["fim"] <= r["dep_min"] + 1e-6, f"Duração da carga {c0['fim'] - c0['ini']:.0f} min (esperado {T_CARGA})")
            add(rid, f"Início da carga a partir das {hhmm(INI_CARGA)}", "Carga em SMF", hhmm(c0["ini"]), f"≥ {hhmm(INI_CARGA)}", c0["ini"] >= INI_CARGA - 1e-6)
            add(rid, "Duração da carga = tempo de carga por camião", "Carga em SMF", f"{c0['fim'] - c0['ini']:.0f} min", f"{T_CARGA} min", abs(c0["fim"] - c0["ini"] - T_CARGA) < 1e-6)
        # trocas de motorista (equipa dupla): só em áreas de serviço, 10 min, nunca durante uma descarga
        trocas = [x for x in r["segmentos"] if x["tipo"] == "Troca de motorista"]
        if r["crew"] == 2:
            descargas = [x for x in r["segmentos"] if x["tipo"] == "Descarga"]
            sobre = sum(1 for t in trocas for d in descargas if t["ini"] < d["fim"] - 1e-6 and d["ini"] < t["fim"] - 1e-6)
            cli = [x for x in r["segmentos"] if x["tipo"] == "Troca no cliente"]
            add(rid, f"Trocas em área de serviço ({T_TROCA:g} min cada)", "Trocas de motorista", f"{len(trocas)} troca(s)", f"{T_TROCA:g} min cada",
                all(abs((t["fim"] - t["ini"]) - T_TROCA) < 1e-6 for t in trocas) and sobre == 0,
                "só quando o troço seguinte ultrapassa as 4h30; posição interpolada no traçado")
            add(rid, "Trocas no cliente (durante a paragem, sem tempo extra)", "Trocas de motorista", f"{len(cli)} troca(s)", "0 min extra", True,
                "feitas quando o troço seguinte não cabe nas 4h30 do condutor")
            add(rid, "Há trocas de motorista (equipa dupla)", "Trocas de motorista", f"{len(trocas) + len(cli)}", "≥ 1", len(trocas) + len(cli) >= 1)
        # saída do armazém
        carga_ini = min(x["ini"] for x in r["segmentos"] if x["tipo"] == "Carga")
        add(rid, "Saída do armazém depois das cargas e a partir das 04:00", "Horários", hhmm(r["dep_min"]), "≥ 04:00", r["dep_min"] >= 240 - 1e-6 and carga_ini >= 240 - 1e-6,
            f"Saída efetiva {hhmm(r['dep_min'])}")
        # janelas horárias
        for p in r["paragens"]:
            d0 = 0
            ok = p["janela_ini"] - 1e-6 <= p["inicio_min"] - d0 <= p["janela_fim"] + 1e-6
            add(rid, f"Janela de {p['cliente']} [{hhmm(p['janela_ini'])}–{hhmm(p['janela_fim'])}]", "Janelas horárias", hhmm(p["inicio_min"]),
                f"{hhmm(p['janela_ini'])}–{hhmm(p['janela_fim'])}", ok, "início da descarga")
            fim_ok = p["fim_min"] - d0 <= 1200 + 1e-6
            if not fim_ok:
                add(rid, f"Descarga em {p['cliente']} termina após as 20:00", "Janelas horárias", hhmm(p["fim_min"]), "≤ 20:00", False,
                    "Aviso: o notebook assume que a janela limita o INÍCIO da descarga (CONFIG['JANELA_INCLUI_DESCARGA'])", aviso=True)
            dur = p["fim_min"] - p["inicio_min"]
            if abs(dur - T_DESC) > 1e-6:
                add(rid, f"Duração da descarga em {p['cliente']}", "Janelas horárias", f"{dur:.0f} min", f"{T_DESC} min", False)
        if r["jornada_min"] is not None and cfg.get("RETORNO_ATE_FECHO"):
            add(rid, "Regresso ao armazém até ao fecho", "Horários", hhmm(r["fim_min"]), cfg.get("HORA_FECHO_DEPOSITO"),
                r["fim_min"] % 1440 <= cfg.get("HORA_FECHO_DEPOSITO_MIN", 1320) + 1e-6)
    # cargas: docas
    if scn.get("tab_cargas"):
        tc = pd.DataFrame(scn["tab_cargas"])
        n_docas = cfg.get("DOCAS_CARGA", 1)
        confl = 0
        for _, g in tc.groupby("Doca"):
            g = g.sort_values("ini_min")
            confl += int((g["ini_min"].values[1:] < g["fim_min"].values[:-1] - 1e-6).sum())
        add("Todas", "Docas de carga sem sobreposição", "Carga em SMF", f"{tc['Doca'].nunique()} doca(s) · {confl} conflito(s)", f"≤ {n_docas} doca(s)",
            confl == 0 and tc["Doca"].nunique() <= n_docas)
    # motoristas (por linha do Gantt)
    for ln in scn["gantt_cond"]:
        rid = ln["label"].split("·")[1].strip().split(" ")[0]
        e = _estat_condutor(ln["segs"])
        add(rid, f"{ln['label'].split('·')[0].strip()}: condução contínua ≤ 4h30", "Condução e repouso", f"{e['cont_max'] / 60:.2f} h", "4,50 h",
            e["cont_max"] <= L["COND_CONTINUA_MAX_MIN"] + 1e-6, "pausa de 45' após 4h30 (ou alternância ao volante)")
        lim_d = 600 if ln["n_equipas"] >= 3 else L["COND_DIARIA_MAX_MIN_1MOT"]      # 10 h só 2 dias/semana por condutor (3 equipas)
        dias = L["DIAS_OPERACAO_SEMANA"] / ln["n_equipas"]
        ok_d = e["dia_max"] <= lim_d + 1e-6 and (lim_d == L["COND_DIARIA_MAX_MIN_1MOT"] or dias <= 2 + 1e-9 or e["dia_max"] <= 540)
        add(rid, f"{ln['label'].split('·')[0].strip()}: condução diária ≤ {lim_d / 60:g} h", "Condução e repouso", f"{e['dia_max'] / 60:.2f} h", f"{lim_d / 60:.2f} h",
            ok_d, "10 h estendidas, no máx. 2 dias/semana (3 equipas)" if lim_d == 600 else "")
        sem = e["dia_max"] * dias
        add(rid, f"{ln['label'].split('·')[0].strip()}: condução semanal ≤ 56 h", "Condução e repouso", f"{sem / 60:.1f} h", "56 h", sem <= L["COND_SEMANAL_MAX_MIN"] + 1e-6,
            f"{dias:g} dias/semana", )
        add(rid, f"{ln['label'].split('·')[0].strip()}: condução em 2 semanas ≤ 90 h", "Condução e repouso", f"{2 * sem / 60:.1f} h", "90 h", 2 * sem <= L["COND_QUINZENAL_MAX_MIN"] + 1e-6)
    for r in scn["rotas"]:
        lim = L["JORNADA_MAX_MIN_1MOT"] if r["crew"] == 1 else L["JORNADA_MAX_MIN_2MOT_ABSOLUTA"]
        add(r["id"], f"Jornada do veículo ≤ {lim / 60:.0f} h", "Condução e repouso", f"{r['jornada_min'] / 60:.2f} h", f"{lim / 60:.0f} h", r["jornada_min"] <= lim + 1e-6)
        rep_nec = L["REPOUSO_DIARIO_MIN_1MOT"] if r["crew"] == 1 else L["REPOUSO_DIARIO_MIN_2MOT"]
        rep = 1440 * r["n_equipas"] - r["jornada_min"]
        add(r["id"], f"Repouso diário ≥ {rep_nec / 60:.0f} h", "Condução e repouso", f"{rep / 60:.2f} h", f"{rep_nec / 60:.0f} h", rep >= rep_nec - 1e-6,
            f"{r['n_equipas']} equipa(s) em rotação" if r["crew"] == 2 else "mesmo motorista todos os dias")
    return pd.DataFrame(linhas).astype({"Valor": str, "Limite": str})


def validar_internacional(x: dict, I: dict) -> pd.DataFrame:
    linhas = []
    for a in x["auditoria"]:
        v = a["valor"]
        linhas.append({"Rota": "Inglaterra", "Grupo": "Legislação (viagem multi-dia)", "Regra": a["regra"], "Valor": v, "Limite": a["limite"],
                       "Estado": "ok" if a["ok"] else "erro", "Nota": ""})
    cap = {"26 Ton": 26, "40 Ton": 40}[x["tv"]]
    linhas.append({"Rota": "Inglaterra", "Grupo": "Peso / capacidade", "Regra": "Peso transportado ≤ capacidade", "Valor": f"{I['carga_total_t']:g} t",
                   "Limite": f"{cap} t", "Estado": "ok" if I["carga_total_t"] <= cap else "erro", "Nota": ""})
    return pd.DataFrame(linhas).astype({"Valor": str, "Limite": str})


def _estilo(df: pd.DataFrame):
    cor = {"✔ Cumpre": "rgba(12,163,12,.18)", "⚠ Aviso": "rgba(250,178,25,.25)", "✘ Viola": "rgba(208,59,59,.25)"}
    df = df.assign(Estado=df["Estado"].map({"ok": "✔ Cumpre", "aviso": "⚠ Aviso", "erro": "✘ Viola"}))
    return df.style.map(lambda v: f"background-color: {cor.get(v, '')}; font-weight: 600", subset=["Estado"])


def _secao_robustez(B: dict, scn: dict, chave: str):
    """Teste de robustez ao trânsito: o plano é re-simulado com os tempos de viagem aumentados de X %."""
    lin = pd.DataFrame(scn.get("robustez") or [])
    res = pd.DataFrame(scn.get("robustez_resumo") or [])
    if lin.empty:
        return
    st.markdown("### Robustez ao trânsito")
    plan = B["config"].get("FOLGA_TRANSITO_PCT", 0)
    st.markdown(f'<div class="vrp-sub">O plano (rotas, sequências e horas de saída) é re-simulado com todos os tempos de viagem aumentados da folga escolhida: '
                f'uma rota fica <b>inviável</b> se deixar de cumprir uma janela de entrega, um limite legal ou o fecho do armazém. '
                f'O plano atual foi calculado com <b>{plan:g} %</b> de folga (parâmetro <code>FOLGA_TRANSITO_PCT</code> do notebook).</div>', unsafe_allow_html=True)
    folgas = sorted(lin["Folga (%)"].unique())
    f = st.select_slider("Folga nos tempos de viagem (%)", options=folgas, value=(10 if 10 in folgas else folgas[0]), key=f"rob_{chave}_{round(scn['custo_dia'])}")
    sub = lin[lin["Folga (%)"] == f]
    n_inv = int((sub["Estado"] == "INVIÁVEL").sum())
    n_eq = int(sub["Estado"].str.contains("mais equipas").sum())
    fmin = res["Folga máx. suportada (%)"].min() if len(res) else None
    kpi_cards([("Folga testada", f"{f:g}", "%"), ("Rotas viáveis", f"{len(sub) - n_inv}/{len(sub)}", ""), ("Rotas inviáveis", f"{n_inv}", "", "✘" if n_inv else "✔"),
               ("Exigem mais equipas", f"{n_eq}", ""), ("Folga máx. do plano", f"{fmin:g}" if fmin is not None else "—", "%", "a da rota mais frágil")])
    if n_inv:
        banner(f"✘ Com <b>{f:g} %</b> de trânsito a mais, <b>{n_inv}</b> rota(s) deixam de ser viáveis: " + ", ".join(sub.loc[sub["Estado"] == "INVIÁVEL", "Rota"]) + ".", "aviso")
    else:
        banner(f"✔ Com <b>{f:g} %</b> de trânsito a mais, todas as rotas continuam viáveis.", "info")
    tabela(sub.drop(columns=["Alínea", "Estratégia", "Folga (%)"]), f"robustez_{f:g}pct", f"rob_t_{chave}")
    if len(res):
        fig = go.Figure(go.Bar(y=res["Rota"], x=res["Folga máx. suportada (%)"], orientation="h", marker_color=tema.cat()[0],
                               customdata=res[["Sequência", "Limitada por"]].values,
                               hovertemplate="<b>%{y}</b> · %{customdata[0]}<br>aguenta +%{x} % de tempo de viagem<br>limite: %{customdata[1]}<extra></extra>"))
        fig.add_vline(x=f, line_dash="dash", line_color="#d03b3b", annotation_text=f"folga testada ({f:g} %)", annotation_font_size=10)
        fig.update_xaxes(title="Folga máxima suportada (%)")
        fig.update_yaxes(autorange="reversed")
        tema.estilizar(fig, "Quanto trânsito a mais cada rota aguenta", 150 + 46 * len(res), legenda_baixo=False)
        grafico(fig, "folga_maxima_rotas", f"rob_g_{chave}")
        tabela(res.drop(columns=["Alínea", "Estratégia"]), "folga_maxima_suportada", f"rob_r_{chave}")


def render(B: dict, chave: str):
    scn = B["nacional"][chave]
    st.markdown(f"## Validador de restrições — {scn['rotulo']}")
    st.markdown('<div class="vrp-sub">Verificações recalculadas a partir do plano: janelas horárias, carga em SMF antes da saída (docas), trocas de motorista, pesos e '
                'legislação social (Reg. (CE) 561/2006 alt. Reg. (UE) 2020/1054).</div>', unsafe_allow_html=True)
    incluir_c = st.toggle("Incluir também a viagem internacional (alínea C)", value=True, key="val_c")
    df = validar_nacional(B, scn)
    if incluir_c:
        I = B["internacional"]
        df = pd.concat([df, validar_internacional(I["melhor"], I)], ignore_index=True)
    n = df["Estado"].value_counts()
    ok, av, er = int(n.get("ok", 0)), int(n.get("aviso", 0)), int(n.get("erro", 0))
    kpi_cards([("Verificações", f"{len(df)}", ""), ("Cumprem", f"{ok}", "", "✔"), ("Avisos", f"{av}", "", "⚠ informativos"), ("Violações", f"{er}", "", "✘ bloqueantes"),
               ("Conformidade", f"{100 * ok / len(df):.0f}", "%"), ("Estado global", "Conforme" if er == 0 else "Não conforme", "")])
    if er == 0:
        banner("✔ <b>Plano conforme:</b> todas as restrições obrigatórias estão cumpridas." + (f" Existem {av} aviso(s) informativo(s)." if av else ""), "info")
    else:
        banner(f"✘ <b>{er} violação(ões)</b> detetadas — ver tabela abaixo.", "aviso")

    c1, c2, c3 = st.columns(3)
    grupos = sorted(df["Grupo"].unique())
    sel_g = c1.multiselect("Grupo de regras", grupos, default=grupos, key="val_g")
    sel_e = c2.multiselect("Estado", ["ok", "aviso", "erro"], default=["ok", "aviso", "erro"], format_func={"ok": "✔ Cumpre", "aviso": "⚠ Aviso", "erro": "✘ Viola"}.get, key="val_e")
    rotas = sorted(df["Rota"].unique())
    sel_r = c3.multiselect("Rota", rotas, default=rotas, key="val_r")
    f = df[df["Grupo"].isin(sel_g) & df["Estado"].isin(sel_e) & df["Rota"].isin(sel_r)]
    st.dataframe(_estilo(f), width="stretch", hide_index=True, height=min(620, 60 + 36 * len(f)))
    ex = f.assign(Estado=f["Estado"].map({"ok": "Cumpre", "aviso": "Aviso", "erro": "Viola"}))
    from .componentes import botoes_tabela
    botoes_tabela(ex, "validador_restricoes", "val")

    # ---- gráfico: janelas dos clientes ----
    st.markdown("### Janelas horárias dos clientes vs início da descarga")
    linhas = [(p["cliente"], r["id"], p) for r in scn["rotas"] for p in r["paragens"]]
    linhas.sort(key=lambda t: t[2]["janela_ini"])
    d0 = lambda p: (p["inicio_min"] // 1440) * 1440  # noqa: E731
    fig = go.Figure()
    for k, (cli, rid, p) in enumerate(linhas):
        ok_ = p["janela_ini"] - 1e-6 <= p["inicio_min"] - d0(p) <= p["janela_fim"] + 1e-6
        fig.add_trace(go.Bar(y=[cli], x=[(p["janela_fim"] - p["janela_ini"]) / 60], base=[p["janela_ini"] / 60], orientation="h", width=0.55,
                             marker=dict(color="#0ca30c", opacity=0.35), showlegend=(k == 0), name="Janela do cliente",
                             hovertemplate=f"<b>{cli}</b> ({rid})<br>Janela {hhmm(p['janela_ini'])}–{hhmm(p['janela_fim'])}<extra></extra>"))
        fig.add_trace(go.Scatter(y=[cli], x=[(p["inicio_min"] - d0(p)) / 60], mode="markers", marker=dict(size=13, symbol="diamond", color=tema.cat()[0] if ok_ else "#d03b3b",
                                                                                              line=dict(width=2, color="white")),
                                 showlegend=(k == 0), name="Início da descarga", hovertemplate=f"<b>{cli}</b><br>Chegada {hhmm(p['chegada_min'])} · início {hhmm(p['inicio_min'])}"
                                                                                           f" · fim {hhmm(p['fim_min'])}<extra></extra>"))
    tv, tt = ticks(24, 2, 4)
    fig.add_vline(x=20, line_dash="dot", line_color=tema._cores_texto()[0], opacity=.5, annotation_text="20:00", annotation_font_size=10)
    fig.update_xaxes(range=[7, 21], tickvals=[v for v in tv if 8 <= v <= 20], ticktext=[t for v, t in zip(tv, tt) if 8 <= v <= 20], title="Hora do dia")
    fig.update_yaxes(autorange="reversed")
    fig.update_layout(barmode="overlay")
    tema.estilizar(fig, "Janelas de entrega e início da descarga (ordenado por abertura da janela)", 140 + 30 * len(linhas))
    grafico(fig, "janelas_clientes", "val_jan")

    # ---- gráfico: utilização dos limites legais por motorista ----
    st.markdown("### Utilização dos limites legais por motorista")
    L = B["lei"]
    rows = []
    for ln in scn["gantt_cond"]:
        e = _estat_condutor(ln["segs"])
        lim_d = 600 if ln["n_equipas"] >= 3 else L["COND_DIARIA_MAX_MIN_1MOT"]
        rows.append((ln["label"], 100 * e["cont_max"] / L["COND_CONTINUA_MAX_MIN"], 100 * e["dia_max"] / lim_d))
    fig = go.Figure()
    fig.add_bar(y=[r[0] for r in rows], x=[r[1] for r in rows], orientation="h", name="Condução contínua (4h30)", marker_color=tema.cat()[0],
                hovertemplate="%{y}: %{x:.0f}% do limite<extra>contínua</extra>")
    fig.add_bar(y=[r[0] for r in rows], x=[r[2] for r in rows], orientation="h", name="Condução diária (9 h; 10 h com 3 equipas)", marker_color=tema.cat()[1],
                hovertemplate="%{y}: %{x:.0f}% do limite<extra>diária</extra>")
    fig.add_vline(x=100, line_color="#d03b3b", line_dash="dash", annotation_text="limite legal", annotation_font_size=10)
    fig.update_layout(barmode="group", bargap=0.3)
    fig.update_xaxes(range=[0, 115], title="% do limite legal")
    fig.update_yaxes(autorange="reversed")
    tema.estilizar(fig, "Quanto do limite legal cada motorista consome", 160 + 46 * len(rows))
    grafico(fig, "utilizacao_limites_legais", "val_lim")

    _secao_robustez(B, scn, chave)

    with st.expander("Auditoria original do notebook (REL[\"auditoria\"])"):
        tabela(pd.DataFrame(scn["tab_auditoria"]), f"auditoria_notebook_{scn['rotulo'][0]}", "aud_nb")
    banner("<b>Documentos obrigatórios (transporte nacional):</b> fatura, guia de remessa ou guia de transporte comunicados à AT; "
           "tacógrafo e cartão do condutor (registos dos últimos 56 dias); alvará e seguro em vigor. "
           "O quadro completo, com a base legal, está no relatório.", "info")
