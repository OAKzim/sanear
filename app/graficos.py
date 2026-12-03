"""Pipelines de agregação dos gráficos anuais."""

from scripts.config import CORRECAO_ENERGIA, ENERGIA_TRATAMENTO, INDICE_ENERGIA, POSSE

INDICADORES = "indicadores_rmc"
AGUA = "populacao_atendida_agua"
ESGOTO = "populacao_atentida_esgoto"
PERDA = "indice_perda_distribuicao_agua"
TRATAMENTO = "indice_tratamento_esgoto"
INVESTIMENTO = "investimento_total_prestador"
POP_URBANA = "populacao_urbana_residente_esgoto"
ENERGIA = "consumo_eletrico_sistemas_agua"
VOLUME = "volume_agua_produzido"
ARRECADACAO = "arrecadacao_total"
DESPESA = "despesa_exploracao"


def numero(campo):
    return {"$isNumber": f"${campo}"}


def contagem(campo):
    return {"$sum": {"$cond": [numero(campo), 1, 0]}}


def no_ano(campo, ano):
    return {"$max": {"$cond": [{"$eq": ["$ano", ano]}, f"${campo}", None]}}


def cobertura(filtro):
    campos = {"agua": AGUA, "esgoto": ESGOTO, "total": "ibge.populacao_total"}
    somas = {chave: {"$sum": f"${campo}"} for chave, campo in campos.items()}
    contagens = {f"n_{chave}": contagem(campo) for chave, campo in campos.items()}
    valores = {chave: {"$cond": [f"$n_{chave}", f"${chave}", None]} for chave in campos}
    return [
        {"$match": filtro},
        {"$lookup": {
            "from": "populacao_ibge",
            "let": {"ano": "$ano", "codigo": "$id_municipio"},
            "pipeline": [
                {"$match": {"run_id": filtro["run_id"], "$expr": {"$and": [
                    {"$eq": ["$ano", "$$ano"]}, {"$eq": ["$id_municipio", "$$codigo"]},
                ]}}},
                {"$project": {"_id": 0, "populacao_total": 1, "fonte": 1}},
            ],
            "as": "ibge",
        }},
        {"$unwind": {"path": "$ibge", "preserveNullAndEmptyArrays": True}},
        {"$group": {"_id": "$ano", **somas, **contagens, "fontes": {"$addToSet": "$ibge.fonte"}}},
        {"$project": {"_id": 0, "ano": "$_id", **valores, "n_agua": 1,
                      "n_esgoto": 1, "n_total": 1, "fontes": 1}},
        {"$sort": {"ano": 1}},
    ]


def perdas(filtro):
    return [
        {"$match": filtro},
        {"$group": {"_id": {"ano": "$ano", "id_municipio": "$id_municipio"},
                    "municipio": {"$first": "$nome_municipio"}, "perda": {"$avg": f"${PERDA}"}}},
        {"$project": {"_id": 0, "ano": "$_id.ano", "id_municipio": "$_id.id_municipio",
                      "municipio": 1, "perda": 1}},
        {"$sort": {"municipio": 1, "ano": 1}},
    ]


def investimentos(filtro, inicio, fim):
    periodo = {"$gt": ["$ano", inicio]}
    return [
        {"$match": filtro},
        {"$group": {
            "_id": "$id_municipio", "municipio": {"$first": "$nome_municipio"},
            "inicio": no_ano(TRATAMENTO, inicio), "fim": no_ano(TRATAMENTO, fim),
            "populacao": no_ano(POP_URBANA, fim),
            "investimento": {"$sum": {"$cond": [periodo, f"${INVESTIMENTO}", None]}},
            "anos_validos": {"$sum": {"$cond": [{"$and": [periodo, numero(INVESTIMENTO)]}, 1, 0]}},
        }},
        {"$match": {"inicio": {"$type": "number"}, "fim": {"$type": "number"},
                    "anos_validos": {"$gt": 0}}},
        {"$project": {"_id": 0, "id_municipio": "$_id", "municipio": 1, "investimento": 1,
                      "populacao": 1, "anos_validos": 1, "inicio": 1, "fim": 1,
                      "avanco": {"$subtract": ["$fim", "$inicio"]}}},
        {"$sort": {"municipio": 1}},
    ]


def redes(filtro, inicio, fim):
    series = {}
    for nome in ("agua", "esgoto"):
        campo = f"extensao_rede_{nome}"
        series[nome] = [
            {"$group": {"_id": "$id_municipio", "inicio": no_ano(campo, inicio), "fim": no_ano(campo, fim)}},
            {"$match": {"inicio": {"$type": "number"}, "fim": {"$type": "number"}}},
            {"$group": {"_id": None, "inicio": {"$sum": "$inicio"}, "fim": {"$sum": "$fim"},
                        "municipios": {"$sum": 1}}},
            {"$project": {"_id": 0, "rede": {"$literal": nome}, "inicio": 1, "fim": 1,
                          "variacao": {"$subtract": ["$fim", "$inicio"]}, "municipios": 1}},
        ]
    return [{"$match": {**filtro, "ano": {"$in": [inicio, fim]}}},
            {"$facet": series},
            {"$project": {"redes": {"$concatArrays": ["$agua", "$esgoto"]}}},
            {"$unwind": "$redes"}, {"$replaceWith": "$redes"}]


def energia(filtro):
    corrigido = {"$and": [
        {"$eq": ["$id_municipio", POSSE]},
        {"$eq": [f"${ENERGIA_TRATAMENTO}", CORRECAO_ENERGIA]},
        numero(INDICE_ENERGIA),
        {"$gte": [f"${INDICE_ENERGIA}", 0]},
    ]}
    # A estimativa afeta apenas registros corrigidos de Posse, sem mudar o consumo armazenado.
    consumo = {"$cond": [corrigido, {"$multiply": [f"${INDICE_ENERGIA}", f"${VOLUME}"]},
                         f"${ENERGIA}"]}
    return [
        {"$match": {**filtro, ENERGIA: {"$gte": 0}, VOLUME: {"$gt": 0}}},
        {"$group": {"_id": "$id_municipio", "municipio": {"$first": "$nome_municipio"},
                    "consumo": {"$sum": consumo}, "volume": {"$sum": f"${VOLUME}"},
                    "anos_corrigidos": {"$sum": {"$cond": [corrigido, 1, 0]}},
                    "anos_validos": {"$sum": 1}}},
        {"$project": {"_id": 0, "id_municipio": "$_id", "municipio": 1, "anos_validos": 1,
                      "intensidade": {"$divide": ["$consumo", "$volume"]}, "anos_corrigidos": 1}},
        {"$sort": {"intensidade": 1, "municipio": 1}},
    ]


def quantil(fracao):
    # Índices dos vizinhos e distância fracionária no vetor ordenado.
    return {"$let": {
        "vars": {"pos": {"$multiply": [fracao, {"$subtract": ["$n", 1]}]}},
        "in": {"$let": {
            "vars": {"baixo": {"$toInt": {"$floor": "$$pos"}},
                     "alto": {"$toInt": {"$ceil": "$$pos"}}},
            "in": {"$add": [
                {"$arrayElemAt": ["$razoes", "$$baixo"]},
                {"$multiply": [
                    {"$subtract": ["$$pos", "$$baixo"]},
                    {"$subtract": [{"$arrayElemAt": ["$razoes", "$$alto"]},
                                   {"$arrayElemAt": ["$razoes", "$$baixo"]}]},
                ]},
            ]},
        }},
    }}


def financas(filtro):
    return [
        {"$match": {**filtro, ARRECADACAO: {"$type": "number"}, DESPESA: {"$gt": 0}}},
        {"$project": {"id_municipio": 1, "nome_municipio": 1,
                      "razao": {"$divide": [f"${ARRECADACAO}", f"${DESPESA}"]}}},
        {"$sort": {"razao": 1}},
        {"$group": {"_id": "$id_municipio", "municipio": {"$first": "$nome_municipio"},
                    "razoes": {"$push": "$razao"}, "n": {"$sum": 1}}},
        {"$set": {"q1": quantil(0.25), "mediana": quantil(0.50), "q3": quantil(0.75)}},
        {"$set": {"margem": {"$multiply": [1.5, {"$subtract": ["$q3", "$q1"]}]}}},
        {"$set": {"dentro": {"$filter": {"input": "$razoes", "as": "r", "cond": {"$and": [
            {"$gte": ["$$r", {"$subtract": ["$q1", "$margem"]}]},
            {"$lte": ["$$r", {"$add": ["$q3", "$margem"]}]},
        ]}}}}},
        {"$project": {"_id": 0, "id_municipio": "$_id", "municipio": 1, "n": 1,
                      "q1": 1, "mediana": 1, "q3": 1,
                      "bigode_inferior": {"$arrayElemAt": ["$dentro", 0]},
                      "bigode_superior": {"$arrayElemAt": ["$dentro", -1]},
                      "extremos": {"$subtract": ["$n", {"$size": "$dentro"}]}}},
        {"$sort": {"municipio": 1}},
    ]
