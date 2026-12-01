"""
Grafo de similaridade operacional entre os municípios da RMC (saneamento).

Nós:     20 municípios da RMC (ano de referência ANO).
Arestas: similaridade entre perfis operacionais (vetor de 5 indicadores padronizados),
         mantendo apenas os k vizinhos mais parecidos de cada município (kNN).
Direção: não direcionado (similaridade é simétrica), ponderado pela similaridade.
Visual:  mapa (OpenStreetMap) com nós nos municípios; cor = comunidade, tamanho = população,
         espessura da aresta = similaridade.

Dependências: pandas, numpy, networkx, plotly
Uso:          python3 -I grafo_rmc.py  (ajuste ARQUIVO/ANO/K abaixo)
"""
import numpy as np
import pandas as pd
import networkx as nx
import plotly.graph_objects as go
from networkx.algorithms.community import greedy_modularity_communities

# ---------------- Parâmetros ----------------
ARQUIVO = "/mnt/user-data/uploads/dados_RMC_nomes.CSV"
ANO = 2022          # ano mais recente com os 20 municípios completos
K = 3               # vizinhos mais parecidos por município (kNN)
SAIDA_HTML = "grafo_rmc_mapa.html"
SAIDA_ARESTAS = "grafo_rmc_arestas.csv"

# Coordenadas APROXIMADAS (centro urbano). Não estão no CSV.
# CONFIRMAR com a malha municipal do IBGE antes da versão final.
COORD = {
    "Americana": (-22.7392, -47.3314), "Artur Nogueira": (-22.5714, -47.1686),
    "Campinas": (-22.9099, -47.0626), "Cosmópolis": (-22.6389, -47.1544),
    "Engenheiro Coelho": (-22.4847, -47.2175), "Holambra": (-22.6167, -47.0633),
    "Hortolândia": (-22.8581, -47.2203), "Indaiatuba": (-23.0922, -47.2180),
    "Itatiba": (-23.0067, -46.8397), "Jaguariúna": (-22.7025, -46.9847),
    "Monte Mor": (-22.9372, -47.3192), "Morungaba": (-22.9078, -46.7906),
    "Nova Odessa": (-22.7814, -47.2953), "Paulínia": (-22.7608, -47.1544),
    "Pedreira": (-22.7436, -46.8972), "Santa Bárbara d'Oeste": (-22.7547, -47.4142),
    "Santo Antônio de Posse": (-22.5914, -46.9344), "Sumaré": (-22.8219, -47.2669),
    "Valinhos": (-22.9706, -46.9978), "Vinhedo": (-23.0292, -46.9756),
}

# ---------------- 1. Carga e validação ----------------
df = pd.read_csv(ARQUIVO, low_memory=False)
df = df.rename(columns={df.columns[0]: "idx"})  # 1ª coluna do CSV é índice sem nome
base = df[df["ano"] == ANO].set_index("nome_municipio")
assert len(base) == 20, f"Esperados 20 municípios em {ANO}, encontrados {len(base)}"

# ---------------- 2. Indicadores (apenas colunas existentes no CSV) ----------------
perfil = pd.DataFrame({
    # Perdas: quanto maior, pior
    "perda_distribuicao_pct": base["indice_perda_distribuicao_agua"],
    # Cobertura e tratamento de esgoto (%)
    "coleta_esgoto_pct": base["indice_coleta_esgoto"],
    "tratamento_esgoto_pct": base["indice_tratamento_esgoto"],
    # Energia: consumo elétrico do sistema de água por volume produzido (derivado)
    "energia_kwh_m3": base["consumo_eletrico_sistemas_agua"] / base["volume_agua_produzido"],
    # Finanças: arrecadação total / despesa de exploração (derivado)
    "cobertura_despesa_x": base["arrecadacao_total"] / base["despesa_exploracao"],
})

# Imputação explícita (flag para auditoria): mediana para o único nulo
imputados = perfil.columns[perfil.isna().any()].tolist()
perfil = perfil.fillna(perfil.median(numeric_only=True))

# ---------------- 3. Padronização e similaridade ----------------
z = (perfil - perfil.mean()) / perfil.std(ddof=0)
nomes = z.index.tolist()
dist = np.sqrt(((z.values[:, None, :] - z.values[None, :, :]) ** 2).sum(axis=2))
sim = 1.0 / (1.0 + dist)                       # 1 = idênticos, cai com a distância
np.fill_diagonal(sim, 0.0)

# ---------------- 4. Grafo kNN (não direcionado) ----------------
G = nx.Graph()
for m in nomes:
    G.add_node(m)
for i, a in enumerate(nomes):
    vizinhos = np.argsort(-sim[i])[:K]        # K mais parecidos
    for j in vizinhos:
        G.add_edge(a, nomes[j], weight=float(sim[i, j]))

# Comunidades (grupos de perfis operacionais semelhantes)
comunidades = greedy_modularity_communities(G, weight="weight")
cor_comunidade = {}
for c_id, grupo in enumerate(comunidades):
    for m in grupo:
        cor_comunidade[m] = c_id

# ---------------- 5. Exportação de arestas (auditoria) ----------------
arestas = pd.DataFrame(
    [(u, v, d["weight"]) for u, v, d in G.edges(data=True)],
    columns=["origem", "destino", "similaridade"],
).sort_values("similaridade", ascending=False)
arestas.to_csv(SAIDA_ARESTAS, index=False)

# ---------------- 6. Mapa com o grafo ----------------
pop = base["populacao_atendida_agua"].reindex(nomes)
tam = 12 + 28 * (pop - pop.min()) / (pop.max() - pop.min())  # 12 a 40 px

fig = go.Figure()

# Arestas: uma linha por aresta; espessura ~ similaridade
for u, v, d in G.edges(data=True):
    (lat1, lon1), (lat2, lon2) = COORD[u], COORD[v]
    fig.add_trace(go.Scattermap(
        lat=[lat1, lat2], lon=[lon1, lon2], mode="lines",
        line=dict(width=1 + 5 * d["weight"], color="rgba(60,60,60,0.45)"),
        hoverinfo="text", text=f"{u} ↔ {v}<br>similaridade: {d['weight']:.2f}",
        showlegend=False,
    ))

# Nós: um trace por comunidade (legenda)
for c_id in sorted(set(cor_comunidade.values())):
    membros = [m for m in nomes if cor_comunidade[m] == c_id]
    fig.add_trace(go.Scattermap(
        lat=[COORD[m][0] for m in membros],
        lon=[COORD[m][1] for m in membros],
        mode="markers+text",
        marker=dict(size=[tam[m] for m in membros], opacity=0.9),
        text=membros, textposition="top center",
        textfont=dict(size=11),
        hovertext=[
            f"<b>{m}</b><br>"
            f"Perda distrib.: {perfil.loc[m,'perda_distribuicao_pct']:.1f}%<br>"
            f"Coleta esgoto: {perfil.loc[m,'coleta_esgoto_pct']:.1f}%<br>"
            f"Tratamento esgoto: {perfil.loc[m,'tratamento_esgoto_pct']:.1f}%<br>"
            f"Energia: {perfil.loc[m,'energia_kwh_m3']:.2f} kWh/m³<br>"
            f"Arrecadação/despesa: {perfil.loc[m,'cobertura_despesa_x']:.2f}x"
            + ("<br><i>(energia imputada)</i>" if m in imputados else "")
            for m in membros
        ],
        hoverinfo="text",
        name=f"Grupo {c_id + 1}",
    ))

fig.update_layout(
    title=dict(text=f"Municípios da RMC com perfil operacional semelhante ({ANO})", x=0.01),
    map=dict(style="open-street-map", center=dict(lat=-22.85, lon=-47.05), zoom=8.4),
    margin=dict(l=0, r=0, t=50, b=0),
    legend=dict(title="Comunidades"),
)
fig.write_html(SAIDA_HTML)

# ---------------- 7. Resumo no terminal ----------------
print(f"Nós: {G.number_of_nodes()} | Arestas: {G.number_of_edges()} | K={K}")
print("Imputados:", imputados or "nenhum")
for c_id, grupo in enumerate(comunidades):
    print(f"Grupo {c_id + 1}: {sorted(grupo)}")
print(f"\nArquivos: {SAIDA_HTML}, {SAIDA_ARESTAS}")
