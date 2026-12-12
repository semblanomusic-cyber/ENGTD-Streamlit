"""Componentes reutilizáveis: KPI cards, banners, exportação de tabelas e gráficos."""
from __future__ import annotations

import io

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from . import tema

CONFIG_PLOTLY = {
    "displaylogo": False,
    # botão da câmara do próprio gráfico: PNG a 3x (funciona sempre, mesmo sem kaleido)
    "toImageButtonOptions": {"format": "png", "scale": 3, "filename": "grafico_vrp"},
    "modeBarButtonsToRemove": ["lasso2d", "select2d"],
}


# ícones (traço, 24×24) escolhidos pelo rótulo do KPI; aparecem no canto superior direito de cada quadrado
_P = {
    "euro":    '<circle cx="12" cy="12" r="9"/><path d="M15.5 8.6a4.2 4.2 0 1 0 0 6.8M7.5 10.8h6M7.5 13.2h6"/>',
    "pin":     '<path d="M12 21s-6.5-5.6-6.5-11a6.5 6.5 0 0 1 13 0c0 5.4-6.5 11-6.5 11z"/><circle cx="12" cy="10" r="2.3"/>',
    "camiao":  '<path d="M2.5 6.5h11v9.5h-11zM13.5 9.5h4l3 3.2V16h-7"/><circle cx="7" cy="17.5" r="1.9"/><circle cx="17" cy="17.5" r="1.9"/>',
    "pessoa":  '<circle cx="12" cy="8" r="3.6"/><path d="M5 20c.6-3.8 3.4-5.8 7-5.8s6.4 2 7 5.8"/>',
    "pessoas": '<circle cx="9" cy="8.5" r="3"/><circle cx="17" cy="9.5" r="2.4"/><path d="M3 19.5c.5-3.3 2.8-5 6-5s5.5 1.7 6 5M16 14.6c2.6-.2 4.5 1.2 5 4.4"/>',
    "gauge":   '<path d="M4 17a8.5 8.5 0 1 1 16 0"/><path d="M12 17l4-5.5"/><circle cx="12" cy="17" r="1.1"/>',
    "relogio": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5.2l3.4 2"/>',
    "caixa":   '<path d="M3.5 7.5 12 3l8.5 4.5v9L12 21l-8.5-4.5z"/><path d="M3.5 7.5 12 12l8.5-4.5M12 12v9"/>',
    "pausa":   '<rect x="6" y="5" width="4" height="14" rx="1"/><rect x="14" y="5" width="4" height="14" rx="1"/>',
    "troca":   '<path d="M4 8h14l-3.5-3.5M20 16H6l3.5 3.5"/>',
    "check":   '<circle cx="12" cy="12" r="9"/><path d="M7.8 12.4l3 3 5.6-6.2"/>',
    "alerta":  '<path d="M12 3.5 21.5 20h-19z"/><path d="M12 10v4.5M12 17.2v.2"/>',
    "lista":   '<path d="M8 6.5h12M8 12h12M8 17.5h12M4 6.5h.1M4 12h.1M4 17.5h.1"/>',
    "barra":   '<path d="M5 20V11M12 20V5M19 20v-7"/>',
    "navio":   '<path d="M3 15.5 12 19l9-3.5-2-5H5zM12 10V4h4"/><path d="M3 21c2 0 2-1 4-1s2 1 4 1 2-1 4-1 2 1 4 1"/>',
    "folga":   '<path d="M4 12h16M4 12l3-3M4 12l3 3M20 12l-3-3M20 12l-3 3"/>',
}
_CHAVES = [("inviá", "alerta"), ("viola", "alerta"), ("equipa", "pessoas"), ("conform", "check"), ("estado", "check"), ("custo", "euro"), ("€", "euro"), ("km", "pin"), ("veículo", "camiao"), ("camiõ", "camiao"), ("motorista", "pessoa"),
           ("ocupação", "pessoas"), ("condução", "gauge"), ("descarga", "caixa"), ("pausa", "pausa"), ("troca", "troca"),
           ("espera", "relogio"), ("regresso", "relogio"), ("duração", "relogio"), ("tempo", "relogio"), ("prazo", "relogio"),
           ("cumprem", "check"), ("viáve", "check"), ("aviso", "alerta"), ("falh", "alerta"), ("verifica", "lista"),
           ("folga", "folga"), ("porto", "navio"), ("trav", "navio"), ("carga", "caixa"), ("dias", "relogio")]


def _icone(rotulo: str) -> str:
    r = rotulo.lower()
    nome = next((p for k, p in _CHAVES if k in r), "barra")
    return ('<svg class="ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" '
            f'stroke-linejoin="round" aria-hidden="true">{_P[nome]}</svg>')


def _kpi_html(it, reservar_detalhe: bool = True) -> str:
    """Quadrado de KPI: ícone no canto, rótulo, valor e linha de detalhe (sempre reservada, para todos os quadrados terem o mesmo tamanho)."""
    l, v, u = it[0], it[1], it[2] if len(it) > 2 else ""
    d = it[3] if len(it) > 3 else ""
    return (f'<div class="kpi"><div class="ico">{_icone(l)}</div><div class="l" title="{l}">{l}</div><div class="v">{v}<small>{u}</small></div>'
            f'<div class="d" title="{d}">{d or "&nbsp;"}</div></div>')


def kpi_cards(itens: list[tuple], etiqueta: str | None = None, tom: str | None = None):
    """itens = [(rótulo, valor_formatado, unidade, detalhe_opcional), ...]; tom = 'a' (azul) | 'b' (laranja) | None"""
    html = f'<div class="kpi-tag">{etiqueta}</div>' if etiqueta else ""
    html += f'<div class="kpi-grid{f" tom-{tom}" if tom else ""}">' + "".join(_kpi_html(it) for it in itens)
    st.markdown(html + "</div>", unsafe_allow_html=True)


def kpi_painel(itens: list[tuple], titulo: str, tom: str):
    """Painel com os KPIs empilhados na vertical (azul = cenário A, laranja = cenário B)."""
    st.markdown(f'<div class="painel {tom}"><div class="p-t">{titulo}</div>' + "".join(_kpi_html(it) for it in itens) + "</div>",
                unsafe_allow_html=True)


def banner(texto: str, tipo: str = "aviso"):
    st.markdown(f'<div class="banner {tipo}">{texto}</div>', unsafe_allow_html=True)


def chip(estado: str) -> str:
    rot = {"ok": "✔ Cumpre", "aviso": "⚠ Aviso", "erro": "✘ Viola"}[estado]
    return f'<span class="chip {estado}">{rot}</span>'


def _limpar(df: pd.DataFrame) -> pd.DataFrame:
    df = df[[c for c in df.columns if not str(c).startswith("_")]].copy()
    for c in df.columns:                      # colunas com tipos misturados (ex.: 'inviável' + números) -> texto
        if df[c].dtype == object and df[c].map(type).nunique() > 1:
            df[c] = df[c].astype(str)
    return df


def botoes_tabela(df: pd.DataFrame, nome: str, key: str, larg=(1, 1, 6)):
    """Descarregar uma tabela em CSV (UTF-8 com BOM, abre bem no Excel PT) e Excel."""
    df = _limpar(df)
    c1, c2, _ = st.columns(list(larg))
    c1.download_button("⬇ CSV", df.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig"), f"{nome}.csv",
                       "text/csv", key=f"csv_{key}", width="stretch")
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        df.to_excel(xw, index=False, sheet_name=nome[:31])
    c2.download_button("⬇ Excel", buf.getvalue(), f"{nome}.xlsx",
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", key=f"xls_{key}",
                       width="stretch")


def tabela(df: pd.DataFrame, nome: str, key: str, **kw):
    """st.dataframe + botões de exportação."""
    st.dataframe(_limpar(df), width="stretch", hide_index=True, **kw)
    botoes_tabela(df, nome, key)


def grafico(fig: go.Figure, nome: str, key: str, exportar: bool = True):
    """Mostra o gráfico e oferece exportação em alta resolução (PNG 300 dpi-equivalente / PDF / SVG / HTML)."""
    st.plotly_chart(fig, width="stretch", config={**CONFIG_PLOTLY, "toImageButtonOptions": {
        **CONFIG_PLOTLY["toImageButtonOptions"], "filename": nome}}, key=f"fig_{key}")
    if not exportar:
        return
    with st.popover("⬇ Exportar gráfico", width="content"):
        st.caption("Exporta com fundo branco e texto escuro (pronto para Word/PDF), independentemente do tema.")
        fmt = st.radio("Formato", ["PNG (alta resolução)", "PDF", "SVG", "HTML interativo"], horizontal=True, key=f"fmt_{key}")
        if st.button("Gerar ficheiro", key=f"gen_{key}"):
            st.session_state[f"exp_{key}"] = _gerar(fig, fmt)
        res = st.session_state.get(f"exp_{key}")
        if res and res["fmt"] == fmt:
            if res.get("erro"):
                st.warning(res["erro"])
            else:
                st.download_button(f"Descarregar {res['ext'].upper()}", res["dados"], f"{nome}.{res['ext']}", res["mime"],
                                   key=f"dl_{key}")


def _gerar(fig, fmt):
    rel = tema.para_relatorio(fig)
    try:
        if fmt.startswith("PNG"):
            return {"fmt": fmt, "ext": "png", "mime": "image/png", "dados": rel.to_image(format="png", scale=3)}
        if fmt == "PDF":
            return {"fmt": fmt, "ext": "pdf", "mime": "application/pdf", "dados": rel.to_image(format="pdf")}
        if fmt == "SVG":
            return {"fmt": fmt, "ext": "svg", "mime": "image/svg+xml", "dados": rel.to_image(format="svg")}
        return {"fmt": fmt, "ext": "html", "mime": "text/html", "dados": rel.to_html(include_plotlyjs="cdn").encode("utf-8")}
    except Exception as e:  # noqa: BLE001
        return {"fmt": fmt, "erro": "Não foi possível gerar a imagem (o kaleido precisa de Chrome/Chromium instalado: "
                f"`plotly_get_chrome`). Use o ícone da câmara no canto do gráfico ou o formato HTML. Detalhe: {str(e)[:160]}"}
