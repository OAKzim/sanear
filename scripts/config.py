"""Caminhos e geocódigos usados no recorte original da RMC."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ORIGINAL = ROOT / "br_mdr_snis_municipio_agua_esgoto.csv"
GERADOS = ROOT / "data" / "generated"
SNIS = GERADOS / "indicadores_rmc.csv"
POPULACAO = ROOT / "data" / "populacao_ibge_rmc.csv"
GRAFO = GERADOS / "grafo_bipartito.html"
ANO_GRAFO = 2022
POSSE = 3548005
INDICE_ENERGIA = "indice_consumo_energia_agua"
ENERGIA_ORIGINAL = f"{INDICE_ENERGIA}_original"
ENERGIA_TRATAMENTO = f"{INDICE_ENERGIA}_tratamento"
CORRECAO_ENERGIA = "corrigido_mediana_historica"

RMC = {
    "Americana": 3501608, "Artur Nogueira": 3503802,
    "Campinas": 3509502, "Cosmópolis": 3512803,
    "Engenheiro Coelho": 3515152, "Holambra": 3519055,
    "Hortolândia": 3519071, "Indaiatuba": 3520509,
    "Itatiba": 3523404, "Jaguariúna": 3524709,
    "Monte Mor": 3531803, "Morungaba": 3532009,
    "Nova Odessa": 3533403, "Paulínia": 3536505,
    "Pedreira": 3537107, "Santa Bárbara d'Oeste": 3545803,
    "Santo Antônio de Posse": 3548005, "Sumaré": 3552403,
    "Valinhos": 3556206, "Vinhedo": 3556701,
}
