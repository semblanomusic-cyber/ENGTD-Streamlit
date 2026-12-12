"""Carregamento do bundle exportado pelo notebook + utilitários de tempo/DataFrames.

PASSO 1 DA INTEGRAÇÃO: o notebook grava  app_data/bundle.json  (última célula do notebook).
Aqui esse ficheiro é lido e convertido nos DataFrames usados pelas vistas.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st

RAIZ = Path(__file__).resolve().parent.parent
BUNDLE = RAIZ / "app_data" / "bundle.json"
DEMO = RAIZ / "app_data" / "demo_bundle.json"


def hhmm(m: float) -> str:
    """Minutos desde as 00:00 -> 'HH:MM' (com '+1d' se passar da meia-noite)."""
    if m is None or pd.isna(m):
        return "—"
    m = int(round(m))
    d, r = divmod(m, 1440)
    return f"{r // 60:02d}:{r % 60:02d}" + (f" (+{d}d)" if d else "")


def horas(m: float) -> float:
    return round(float(m) / 60.0, 2)


def fmt_eur(v: float, dec: int = 0) -> str:
    return f"{v:,.{dec}f} €".replace(",", " ").replace(".", ",") if dec else f"{v:,.0f} €".replace(",", " ")


def fmt_num(v: float, dec: int = 0, un: str = "") -> str:
    s = f"{v:,.{dec}f}".replace(",", " ").replace(".", ",")
    return f"{s} {un}".strip()


@st.cache_data(show_spinner=False)
def _ler(caminho: str, mtime: float) -> dict:
    return json.loads(Path(caminho).read_text(encoding="utf-8"))


def carregar(ficheiro_carregado=None):
    """Devolve (bundle, origem). Ordem: upload na barra lateral > bundle.json > demo_bundle.json."""
    if ficheiro_carregado is not None:
        try:
            b = json.loads(ficheiro_carregado.getvalue().decode("utf-8-sig"))
            if isinstance(b, dict) and {"nacional", "internacional", "meta"} <= b.keys():
                return b, "upload"
            st.sidebar.error("O ficheiro carregado não é um bundle.json da última célula do notebook — a usar os dados locais.")
        except (UnicodeDecodeError, json.JSONDecodeError) as e:
            st.sidebar.error(f"bundle.json inválido ({e}) — a usar os dados locais.")
    if BUNDLE.exists():
        return _ler(str(BUNDLE), BUNDLE.stat().st_mtime), "bundle"
    if DEMO.exists():
        return _ler(str(DEMO), DEMO.stat().st_mtime), "demo"
    return None, "nenhum"


# ------------------------------------------------------------------ DataFrames derivados
def df_rotas(scn: dict) -> pd.DataFrame:
    linhas = []
    for r in scn["rotas"]:
        linhas.append({
            "Rota": r["id"], "Veículo": r["veiculo"], "Camião": scn["tv"],
            "Sequência": " → ".join(["Feira"] + [("Feira (recarga)" if n == "Santa Maria da Feira" else n) for n in r["seq_nomes"]] + ["Feira"]),
            "Tipo de rota": ("2 viagens (regressa à fábrica)" if r.get("viagens", 1) > 1
                             else ("Equipa dupla (trocas de 10 min)" if r["crew"] == 2 else "1 motorista, mesmo dia")),
            "Nº paragens": len(r["seq_nomes"]), "Carga (t)": r["carga_t"], "Capacidade (t)": r["cap_t"],
            "Ocupação (%)": round(100 * r["carga_t"] / (r["cap_t"] * r.get("viagens", 1)), 1), "Km": round(r["km"], 1),
            "Saída armazém": hhmm(r["dep_min"]), "Regresso": hhmm(r["fim_min"]),
            "Jornada (h)": horas(r["jornada_min"]), "Condução (h)": horas(r["cond_min"]),
            "Motoristas": r["n_cond"], "Condutores/equipa": r["crew"], "Equipas": r["n_equipas"],
            "Custo rota (€/dia)": round(r["custo_rota"], 2),
        })
    return pd.DataFrame(linhas)


def df_paragens(scn: dict) -> pd.DataFrame:
    linhas = []
    for r in scn["rotas"]:
        for k, p in enumerate(r["paragens"], 1):
            linhas.append({
                "Rota": r["id"], "Veículo": r["veiculo"], "Ordem": k, "Cliente": p["cliente"], "ID": p["id"],
                "Procura (t)": p["carga_t"], "Chegada": hhmm(p["chegada_min"]), "Espera (min)": round(p["espera_min"]),
                "Início descarga": hhmm(p["inicio_min"]), "Fim descarga": hhmm(p["fim_min"]),
                "Janela": f'{hhmm(p["janela_ini"])}–{hhmm(p["janela_fim"])}',
                "Folga até fim da janela (min)": round(p["janela_fim"] - p["inicio_min"] % 1440),
                "_chegada": p["chegada_min"], "_inicio": p["inicio_min"], "_fim": p["fim_min"],
                "_jini": p["janela_ini"], "_jfim": p["janela_fim"],
            })
    return pd.DataFrame(linhas)


def df_segmentos(scn: dict) -> pd.DataFrame:
    linhas = []
    for r in scn["rotas"]:
        for s in r["segmentos"]:
            linhas.append({"Rota": r["id"], "Veículo": r["veiculo"], "Tipo": s["tipo"], "Início": s["ini"],
                           "Fim": s["fim"], "Detalhe": s["detalhe"]})
    return pd.DataFrame(linhas)


def df_custos(scn: dict) -> pd.DataFrame:
    d = pd.DataFrame(scn["tab_custos"])
    return d[d["Rubrica"] != "TOTAL"].reset_index(drop=True)


def df_viagem(v: dict) -> pd.DataFrame:
    """Diário da viagem internacional (1 linha por segmento)."""
    linhas = []
    for s in v["seg"]:
        linhas.append({"Dia": int(s["ini"] // 1440) + 1, "Início": hhmm(s["ini"] % 1440),
                       "Fim": hhmm(s["fim"] % 1440) + (f" (+{int(s['fim'] // 1440 - s['ini'] // 1440)}d)" if s["fim"] // 1440 > s["ini"] // 1440 else ""),
                       "Atividade": s["tipo"], "Detalhe": s["detalhe"], "Duração (h)": horas(s["fim"] - s["ini"]),
                       "_ini": s["ini"], "_fim": s["fim"]})
    return pd.DataFrame(linhas)
