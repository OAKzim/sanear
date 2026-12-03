"""Gera o HTML bipartido de desempenho da RMC a partir do CSV do SNIS."""

import argparse
import json
import math
import sys
from html import escape
from pathlib import Path

import pandas as pd

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.config import ANO_GRAFO, GRAFO, SNIS


def formatar(valor, unidade, casas=1):
    return "Sem dado" if pd.isna(valor) else f"{valor:.{casas}f}{unidade}"


def gerar_grafo(indicadores, caminho=GRAFO):
    """Recalcula critérios, nós e arestas de 2022 e grava um HTML Plotly."""
    base = indicadores.loc[indicadores["ano"] == ANO_GRAFO].copy()
    if (base.empty or base[["id_municipio", "nome_municipio"]].isna().any().any()
            or base["id_municipio"].duplicated().any()
            or base["nome_municipio"].duplicated().any()):
        raise ValueError("O grafo exige municípios únicos e identificados em 2022.")

    campos = ["indice_perda_distribuicao_agua", "indice_coleta_esgoto",
              "indice_tratamento_esgoto", "arrecadacao_total", "despesa_exploracao",
              "populacao_atendida_agua"]
    base[campos] = base[campos].apply(pd.to_numeric).replace(
        [float("inf"), float("-inf")], float("nan"))
    perdas = base["indice_perda_distribuicao_agua"]
    coleta = base["indice_coleta_esgoto"]
    tratamento = base["indice_tratamento_esgoto"]
    financas = (base["arrecadacao_total"] / base["despesa_exploracao"].where(
        base["despesa_exploracao"] > 0)).replace([float("inf"), float("-inf")], float("nan"))
    mediana = perdas.median()
    if pd.isna(mediana):
        raise ValueError("Sem índices de perda para calcular a mediana de 2022.")

    criterios = [
        ("Perdas", f"Perda ≤ mediana ({mediana:.1f}%)", "#1f77b4", perdas.le(mediana)),
        ("Cobertura", "Coleta de esgoto ≥ 90%", "#2ca02c", coleta.ge(90)),
        ("Tratamento", "Tratamento de esgoto ≥ 90%", "#9467bd", tratamento.ge(90)),
        ("Finanças", "Arrecadação ≥ despesa de exploração (1.0x)", "#ff7f0e", financas.ge(1)),
    ]
    atingidos = [int(sum(bool(c[3].iloc[i]) for c in criterios)) for i in range(len(base))]
    pos_municipios = [
        (2.6 * math.cos(2 * math.pi * (i + 0.5) / len(base)),
         2.6 * math.sin(2 * math.pi * (i + 0.5) / len(base)))
        for i in range(len(base))
    ]
    pos_criterios = [(1.0, 0.0), (0.0, 1.0), (-1.0, 0.0), (0.0, -1.0)]
    linhas = {"type": "scatter", "mode": "lines", "x": [], "y": [],
              "line": {"color": "rgba(90,90,90,0.4)", "width": 1},
              "hoverinfo": "skip", "showlegend": False}
    series = [linhas]
    for (grupo, descricao, cor, atende), (x, y) in zip(criterios, pos_criterios, strict=True):
        total = int(atende.sum())
        for i, conectado in enumerate(atende):
            if conectado:
                mx, my = pos_municipios[i]
                linhas["x"].extend([mx, x, None])
                linhas["y"].extend([my, y, None])
        series.append({
            "type": "scatter", "mode": "markers+text", "name": grupo,
            "x": [x], "y": [y], "text": [f"{descricao}<br><b>{total}</b> municípios"],
            "hovertext": [descricao], "hoverinfo": "text", "textposition": "middle center",
            "textfont": {"color": "white", "size": 9},
            "marker": {"size": 18 + 3 * total, "color": cor},
        })

    populacao = base["populacao_atendida_agua"].fillna(0).clip(lower=0)
    amplitude = float(populacao.max() - populacao.min())
    tamanhos = ((10 + 22 * (populacao - populacao.min()) / amplitude).tolist()
                if amplitude else [10] * len(base))
    nomes = [escape(nome) for nome in base["nome_municipio"]]
    detalhes = [
        f"<b>{nome}</b><br>Perda: {formatar(perdas.iloc[i], '%')}"
        f"<br>Coleta: {formatar(coleta.iloc[i], '%')}"
        f"<br>Tratamento: {formatar(tratamento.iloc[i], '%')}"
        f"<br>Arrecadação/despesa: {formatar(financas.iloc[i], 'x', casas=2)}"
        f"<br>Critérios atingidos: {atingidos[i]}"
        for i, nome in enumerate(nomes)
    ]
    series.append({
        "type": "scatter", "mode": "markers+text", "name": "Município",
        "x": [p[0] for p in pos_municipios], "y": [p[1] for p in pos_municipios],
        "text": nomes, "hovertext": detalhes, "hoverinfo": "text", "textposition": "top center",
        "textfont": {"size": 9}, "marker": {
            "size": tamanhos, "color": atingidos, "cmin": 0, "cmax": 4,
            "colorscale": "Blues", "colorbar": {"title": {"text": "Critérios"}},
            "line": {"color": "#333", "width": 0.5},
        },
    })
    layout = {
        "title": {"text": f"Municípios da RMC × faixas de desempenho ({ANO_GRAFO})"},
        "xaxis": {"visible": False}, "yaxis": {"visible": False, "scaleanchor": "x"},
        "hovermode": "closest", "showlegend": False,
        "margin": {"l": 40, "r": 40, "t": 70, "b": 40},
    }
    dados = json.dumps(series, allow_nan=False).replace("<", "\\u003c")
    html = f"""<!doctype html>
<html lang="pt-BR">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Grafo de desempenho da RMC — {ANO_GRAFO}</title>
  <script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
</head>
<body>
  <div id="grafo" style="width:100%;height:90vh"></div>
  <script>Plotly.newPlot("grafo", {dados}, {json.dumps(layout)}, {{"responsive": true}});</script>
</body>
</html>
"""
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(html, encoding="utf-8")
    return caminho


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snis", type=Path, default=SNIS, help="CSV de indicadores com nomes municipais.")
    parser.add_argument("--saida", type=Path, default=GRAFO, help="HTML a gerar (sobrescreve se existir).")
    args = parser.parse_args()
    try:
        caminho = gerar_grafo(pd.read_csv(args.snis, encoding="utf-8-sig"), args.saida)
    except (OSError, ValueError, KeyError, TypeError) as erro:
        print(f"Falha ao gerar o grafo: {erro}", file=sys.stderr)
        return 1
    print(f"Grafo gerado em: {caminho}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
