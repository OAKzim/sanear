"""Prepara os dados auditados e publica uma versão completa no MongoDB Atlas."""

import argparse
import base64
import hashlib
import json
import re
import struct
import sys
from datetime import date, datetime, time, timezone
from html import unescape
from pathlib import Path

import numpy as np
import pandas as pd
from bson import BSON
from pymongo import ASCENDING, UpdateOne
from pymongo.errors import PyMongoError

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db import BancoIndisponivel, abrir_mongo
from scripts.config import ANO_GRAFO, GRAFO, POPULACAO, SNIS
from scripts.gerar_grafo import gerar_grafo
from scripts.preparar_dados import normalizar_energia_posse

CHAVES = {
    "indicadores_rmc": ("ano", "id_municipio"),
    "populacao_ibge": ("ano", "id_municipio"),
    "grafo_nos": ("ano", "no_id"),
    "grafo_arestas": ("ano", "municipio", "criterio"),
}
BATCH_SIZE = 5000


def bson_value(value):
    if pd.isna(value):
        return None
    if isinstance(value, np.datetime64):
        return pd.Timestamp(value).to_pydatetime()
    if isinstance(value, np.generic):
        return bson_value(value.item())
    if isinstance(value, pd.Timestamp):
        return value.to_pydatetime()
    if isinstance(value, date) and not isinstance(value, datetime):
        return datetime.combine(value, time.min, tzinfo=timezone.utc)
    return value


def registros(frame):
    return [{campo: bson_value(valor) for campo, valor in row.items()}
            for row in frame.to_dict("records")]


def ler_indicadores(caminho):
    frame = pd.read_csv(caminho, encoding="utf-8-sig")
    if frame.columns[0] == "Unnamed: 0":
        frame = frame.iloc[:, 1:]
    chaves = ["id_municipio", "ano"]
    if frame.empty or frame[chaves + ["nome_municipio"]].isna().any().any():
        raise ValueError("Indicadores sem dados, chaves ou nomes.")
    if frame.duplicated(chaves).any() or not frame["id_municipio"].astype(str).str.fullmatch(r"35\d{5}").all():
        raise ValueError("Chaves repetidas ou geocódigos inválidos nos indicadores.")
    return normalizar_energia_posse(frame)


def ler_populacao(caminho, indicadores):
    frame = pd.read_csv(caminho, encoding="utf-8-sig")
    chaves = ["id_municipio", "ano"]
    campos = [*chaves, "populacao_total", "fonte"]
    if (frame[campos].isna().any().any() or frame.duplicated(chaves).any()
            or (frame["populacao_total"] <= 0).any()
            or not frame["populacao_total"].mod(1).eq(0).all()):
        raise ValueError("Registros populacionais com chaves, fontes ou contagens inválidas.")
    recorte = indicadores[chaves].merge(frame[campos], on=chaves, how="left", validate="one_to_one")
    faltam = recorte["populacao_total"].isna().sum()
    if faltam:
        raise ValueError(f"A série do IBGE está sem {faltam} chaves do SNIS.")
    return recorte


def plotly_array(values):
    if isinstance(values, list):
        return values
    formatos = {"i1": "b", "u1": "B", "i2": "h", "u2": "H", "i4": "i",
                "u4": "I", "f4": "f", "f8": "d"}
    fmt = "<" + formatos[values["dtype"]]
    return [item[0] for item in struct.iter_unpack(fmt, base64.b64decode(values["bdata"]))]


def textos(hover):
    return [unescape(re.sub(r"<[^>]+>", "", parte)) for parte in hover.split("<br>")]


def ler_grafo(caminho, nomes):
    html = caminho.read_text(encoding="utf-8")
    chamadas = list(re.finditer(r'Plotly\.newPlot\(\s*"[^"]+"\s*,\s*(?=\[)', html))
    if not chamadas:
        raise ValueError("Séries do grafo ausentes no HTML.")
    series, _ = json.JSONDecoder().raw_decode(html, chamadas[-1].end())
    linhas = next(s for s in series if s["mode"] == "lines")
    indices = {"Perdas": "perdas", "Cobertura": "coleta", "Tratamento": "tratamento", "Finanças": "financas"}
    posicoes = {}
    for s in (s for s in series if "markers" in s["mode"]):
        grupo = s["name"]
        municipal = grupo == "Município"
        sizes = plotly_array(s["marker"]["size"]) if municipal else [s["marker"]["size"]]
        colors = plotly_array(s["marker"]["color"]) if municipal else [s["marker"]["color"]]
        for x, y, rotulo, hover, size, color in zip(
                s["x"], s["y"], s["text"], s["hovertext"], sizes, colors, strict=True):
            nome = unescape(rotulo) if municipal else textos(hover)[0]
            no = {
                "ano": ANO_GRAFO, "tipo": "municipio" if municipal else "criterio",
                "no_id": str(nomes[nome]) if municipal else indices[grupo],
                "rotulo": nome, "grupo": grupo, "x": x, "y": y, "tamanho": size,
                "detalhes": textos(hover),
            }
            if municipal:
                no.update(id_municipio=nomes[nome], criterios_atingidos=color)
            else:
                no["cor"] = color
            if (x, y) in posicoes:
                raise ValueError("Posições duplicadas nos nós.")
            posicoes[(x, y)] = no

    coordenadas = list(zip(linhas["x"], linhas["y"], strict=True))
    if len(coordenadas) % 3:
        raise ValueError("Série de arestas incompleta.")
    arestas = []
    for inicio, fim, separador in zip(coordenadas[::3], coordenadas[1::3], coordenadas[2::3], strict=True):
        extremos = sorted((posicoes[inicio], posicoes[fim]), key=lambda no: no["tipo"])
        criterio, municipio = extremos
        if separador != (None, None) or [criterio["tipo"], municipio["tipo"]] != ["criterio", "municipio"]:
            raise ValueError("Aresta inválida no grafo bipartido.")
        arestas.append({"ano": ANO_GRAFO, "municipio": municipio["no_id"],
                        "id_municipio": municipio["id_municipio"], "criterio": criterio["no_id"]})

    nos = list(posicoes.values())
    if len({no["no_id"] for no in nos}) != len(nos) or len({
            (a["municipio"], a["criterio"]) for a in arestas}) != len(arestas):
        raise ValueError("Nós ou arestas duplicados.")
    if {no["id_municipio"] for no in nos if no["tipo"] == "municipio"} != set(nomes.values()):
        raise ValueError("Os municípios do grafo e do SNIS divergem para 2022.")
    return nos, arestas


def preparar_carga(snis=SNIS, populacao=POPULACAO, grafo=GRAFO):
    indicadores = ler_indicadores(snis)
    serie_ibge = ler_populacao(populacao, indicadores)
    nomes = {r["nome_municipio"]: r["id_municipio"]
             for r in registros(indicadores.loc[indicadores.ano == ANO_GRAFO,
                                                  ["nome_municipio", "id_municipio"]])}
    gerar_grafo(indicadores, grafo)
    nos, arestas = ler_grafo(grafo, nomes)
    return {"indicadores_rmc": registros(indicadores), "populacao_ibge": registros(serie_ibge),
            "grafo_nos": nos, "grafo_arestas": arestas}


def publicar(db, conjuntos):
    # O mesmo conteúdo produz a mesma versão e as mesmas chaves em toda tentativa.
    run_id = hashlib.sha256(BSON.encode(conjuntos)).hexdigest()
    contagens = {}
    for nome, rows in conjuntos.items():
        colecao = db[nome]
        chaves = CHAVES[nome]
        colecao.create_index(
            [("run_id", ASCENDING), *((campo, ASCENDING) for campo in chaves)],
            unique=True, partialFilterExpression={"run_id": {"$exists": True}},
        )
        colecao.create_index([("run_id", ASCENDING), ("id_municipio", ASCENDING), ("ano", ASCENDING)])
        for offset in range(0, len(rows), BATCH_SIZE):
            operacoes = []
            for row in rows[offset:offset + BATCH_SIZE]:
                doc_id = ":".join([run_id, *(str(row[campo]) for campo in chaves)])
                operacoes.append(UpdateOne({"_id": doc_id}, {"$setOnInsert": {"run_id": run_id, **row}},
                                           upsert=True))
            colecao.bulk_write(operacoes, ordered=False)
        total = colecao.count_documents({"run_id": run_id})
        if total != len(rows):
            raise BancoIndisponivel(f"Contagem da versão não confere para {nome}.")
        contagens[nome] = total
    db.cargas.replace_one({"_id": "ativa"}, {"_id": "ativa", "run_id": run_id,
                                            "exportado_em": datetime.now(timezone.utc),
                                            "contagens": contagens}, upsert=True)
    return contagens


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="Prepara e conta os registros localmente.")
    parser.add_argument("--snis", type=Path, default=SNIS)
    parser.add_argument("--populacao", type=Path, default=POPULACAO)
    parser.add_argument("--grafo", type=Path, default=GRAFO,
                        help="Destino do HTML gerado antes da leitura (sobrescreve se existir).")
    args = parser.parse_args()
    try:
        conjuntos = preparar_carga(args.snis, args.populacao, args.grafo)
    except (OSError, ValueError, KeyError, TypeError, StopIteration, struct.error):
        print("Falha ao preparar as fontes locais. Execute scripts/preparar_dados.py, "
              "confira o CSV do IBGE e a permissão para gerar o HTML.",
              file=sys.stderr)
        return 1

    if args.dry_run:
        contagens = {nome: len(rows) for nome, rows in conjuntos.items()}
    else:
        try:
            client, db = abrir_mongo()
            with client:
                contagens = publicar(db, conjuntos)
        except BancoIndisponivel as erro:
            print(erro, file=sys.stderr)
            return 1
        except (PyMongoError, OSError):
            print("Falha ao publicar no Atlas. Verifique o acesso, as permissões e os índices.",
                  file=sys.stderr)
            return 1
    for nome, total in contagens.items():
        print(f"{nome}: {total} documentos")
    return 0


if __name__ == "__main__":
    sys.exit(main())
