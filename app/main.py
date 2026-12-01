from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import Field
from pymongo.errors import PyMongoError

from app import graficos
from app.db import BancoIndisponivel, abrir_mongo

STATIC = Path(__file__).resolve().parent / "static"
Ano = Annotated[int, Query(ge=1995, le=2022)]
Geocodigo = Annotated[int, Field(ge=3500000, le=3599999)]
Municipios = Annotated[list[Geocodigo] | None, Query(max_length=20)]


@asynccontextmanager
async def lifespan(app):
    client = None
    try:
        client, app.state.db = abrir_mongo()
    except BancoIndisponivel as erro:
        app.state.db = None
        app.state.banco_msg = str(erro)
    try:
        yield
    finally:
        if client is not None:
            client.close()


app = FastAPI(title="SANEAR", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.exception_handler(BancoIndisponivel)
async def falha_configuracao(_request, erro):
    return JSONResponse({"detail": str(erro)}, status_code=503)


@app.exception_handler(PyMongoError)
async def falha_atlas(_request, _erro):
    return JSONResponse(
        {"detail": "O Atlas está inacessível. Confira a conexão e o IP autorizado em Network Access."},
        status_code=503,
    )


def carga_ativa(request: Request):
    db = request.app.state.db
    if db is None:
        raise BancoIndisponivel(request.app.state.banco_msg)
    carga = db.cargas.find_one({"_id": "ativa"}, {"run_id": 1})
    if not carga:
        raise BancoIndisponivel("O Atlas está acessível. Execute a exportação para ativar os dados.")
    return db, carga["run_id"]


def parametros_periodo(ano_inicio: Ano = 1995, ano_fim: Ano = 2022, municipio: Municipios = None):
    if ano_inicio > ano_fim:
        raise HTTPException(422, "O ano inicial deve ser anterior ou igual ao ano final.")
    return ano_inicio, ano_fim, municipio


def periodo_comparacao(ano_inicio: Ano = 1995, ano_fim: Ano = 2022, municipio: Municipios = None):
    if ano_inicio >= ano_fim:
        raise HTTPException(422, "Escolha dois anos distintos em ordem cronológica.")
    return ano_inicio, ano_fim, municipio


Periodo = Annotated[tuple, Depends(parametros_periodo)]
Comparacao = Annotated[tuple, Depends(periodo_comparacao)]


def filtro_periodo(run_id, periodo):
    inicio, fim, municipios = periodo
    filtro = {"run_id": run_id, "ano": {"$gte": inicio, "$lte": fim}}
    if municipios:
        filtro["id_municipio"] = {"$in": municipios}
    return filtro


def agregar(db, colecao, pipeline):
    return list(db[colecao].aggregate(pipeline, maxTimeMS=7000))


@app.get("/", include_in_schema=False)
def inicio():
    return FileResponse(STATIC / "index.html")


@app.get("/api/metadados")
def metadados(request: Request):
    db, run_id = carga_ativa(request)
    rows = agregar(db, graficos.INDICADORES, [
        {"$match": {"run_id": run_id}},
        {"$group": {"_id": "$id_municipio", "nome": {"$first": "$nome_municipio"},
                    "anos": {"$addToSet": "$ano"}}},
        {"$project": {"_id": 0, "id": "$_id", "nome": 1, "anos": 1}},
        {"$sort": {"nome": 1}},
    ])
    anos_grafo = agregar(db, "grafo_nos", [{"$match": {"run_id": run_id}},
                                          {"$group": {"_id": "$ano"}}, {"$sort": {"_id": 1}}])
    anos = sorted({ano for row in rows for ano in row.pop("anos")})
    return {"municipios": rows, "anos": anos, "anos_grafo": [r["_id"] for r in anos_grafo]}


@app.get("/api/cobertura")
def cobertura(request: Request, periodo: Periodo):
    db, run_id = carga_ativa(request)
    return agregar(db, graficos.INDICADORES, graficos.cobertura(filtro_periodo(run_id, periodo)))


@app.get("/api/perdas")
def perdas(request: Request, periodo: Periodo):
    db, run_id = carga_ativa(request)
    return agregar(db, graficos.INDICADORES, graficos.perdas(filtro_periodo(run_id, periodo)))


@app.get("/api/investimentos")
def investimentos(request: Request, periodo: Comparacao):
    db, run_id = carga_ativa(request)
    pipeline = graficos.investimentos(filtro_periodo(run_id, periodo), periodo[0], periodo[1])
    return agregar(db, graficos.INDICADORES, pipeline)


@app.get("/api/redes")
def redes(request: Request, periodo: Comparacao):
    db, run_id = carga_ativa(request)
    pipeline = graficos.redes(filtro_periodo(run_id, periodo), periodo[0], periodo[1])
    return agregar(db, graficos.INDICADORES, pipeline)


@app.get("/api/energia")
def energia(request: Request, periodo: Periodo):
    db, run_id = carga_ativa(request)
    return agregar(db, graficos.INDICADORES, graficos.energia(filtro_periodo(run_id, periodo)))


@app.get("/api/financas")
def financas(request: Request, periodo: Periodo):
    db, run_id = carga_ativa(request)
    return agregar(db, graficos.INDICADORES, graficos.financas(filtro_periodo(run_id, periodo)))


@app.get("/api/grafo")
def grafo(request: Request, municipio: Municipios = None):
    db, run_id = carga_ativa(request)
    filtro_nos = {"run_id": run_id}
    filtro_arestas = {"run_id": run_id}
    if municipio:
        filtro_nos["$or"] = [{"tipo": "criterio"}, {"id_municipio": {"$in": municipio}}]
        filtro_arestas["id_municipio"] = {"$in": municipio}
    projecao = {"$project": {"_id": 0, "run_id": 0}}
    nos = agregar(db, "grafo_nos", [{"$match": filtro_nos}, projecao])
    arestas = agregar(db, "grafo_arestas", [{"$match": filtro_arestas}, projecao])
    return {"nos": nos, "arestas": arestas, "ano": nos[0]["ano"] if nos else None}
