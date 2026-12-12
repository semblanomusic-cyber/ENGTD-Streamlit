"""KPIs e métricas comparativas (tudo derivado do bundle)."""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

@dataclass
class KPIs:
    custo_dia: float
    custo_ano: float
    km: float
    veiculos: int
    motoristas: int
    ocupacao_pct: float
    horas_conducao: float
    custo_fixo_dia: float
    custo_var_dia: float
    custo_por_t: float
    viagens: int = 0


def kpis_nacional(scn: dict, procura_t: float) -> KPIs:
    rotas = scn["rotas"]
    ocup = sum(100 * r["carga_t"] / (r["cap_t"] * r.get("viagens", 1)) for r in rotas) / len(rotas)
    custos = pd.DataFrame(scn["tab_custos"])
    custos = custos[custos["Rubrica"] != "TOTAL"]
    fixo = float(custos.loc[custos["Tipo"] == "Fixo", "€/dia"].sum())
    var = float(custos.loc[custos["Tipo"] == "Variável", "€/dia"].sum())
    return KPIs(
        custo_dia=scn["custo_dia"], custo_ano=scn["custo_ano"], km=scn["km"], veiculos=scn["n_veiculos"],
        motoristas=scn["n_motoristas"], ocupacao_pct=ocup,
        horas_conducao=sum(r["cond_min"] for r in rotas) / 60.0,
        custo_fixo_dia=fixo, custo_var_dia=var, custo_por_t=scn["custo_dia"] / procura_t,
        viagens=sum(r.get("viagens", 1) for r in rotas))


def tabela_comparativa(a: dict, b: dict, ka: KPIs, kb: KPIs) -> pd.DataFrame:
    ca, cb = pd.DataFrame(a["tab_custos"]), pd.DataFrame(b["tab_custos"])
    val = lambda c, rub: float(c.loc[c["Rubrica"] == rub, "€/dia"].sum())  # noqa: E731
    linhas = [
        ("Custo total (€/dia)", ka.custo_dia, kb.custo_dia),
        ("Custo total (€/ano)", ka.custo_ano, kb.custo_ano),
        ("Custo por tonelada (€/t)", ka.custo_por_t, kb.custo_por_t),
        ("Custos fixos (€/dia)", ka.custo_fixo_dia, kb.custo_fixo_dia),
        ("   dos quais pessoal (€/dia)", val(ca, "Pessoal (motoristas)"), val(cb, "Pessoal (motoristas)")),
        ("Custos variáveis (€/dia)", ka.custo_var_dia, kb.custo_var_dia),
        ("   combustível (€/dia)", val(ca, "Combustível"), val(cb, "Combustível")),
        ("   pneus (€/dia)", val(ca, "Pneus"), val(cb, "Pneus")),
        ("   manutenção (€/dia)", val(ca, "Manutenção"), val(cb, "Manutenção")),
        ("Distância total (km/dia)", ka.km, kb.km),
        ("Veículos", ka.veiculos, kb.veiculos),
        ("Motoristas", ka.motoristas, kb.motoristas),
        ("Ocupação média da carga (%)", ka.ocupacao_pct, kb.ocupacao_pct),
        ("Horas de condução (h/dia)", ka.horas_conducao, kb.horas_conducao),
    ]
    df = pd.DataFrame(linhas, columns=["Indicador", a["rotulo"], b["rotulo"]])
    df["Δ (B − A)"] = df[b["rotulo"]] - df[a["rotulo"]]
    df["Δ (%)"] = (df["Δ (B − A)"] / df[a["rotulo"]].replace(0, pd.NA) * 100).astype(float).round(1)
    return df


def classificar_tipo(t: str) -> str:
    """Agrupa os tipos de atividade para os gráficos de repartição do tempo."""
    return {"Descarga": "Descarga", "Carga": "Carga", "Condução": "Condução", "Pausa": "Pausa 45'",
            "Espera": "Espera", "Troca de motorista": "Troca de motorista", "Repouso diário": "Repouso diário", "Repouso semanal": "Repouso semanal",
            "Travessia": "Travessia", "Travessia (repouso a bordo)": "Travessia (repouso a bordo)"}.get(t, t)
