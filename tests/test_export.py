import os
import unittest
from collections import Counter
from datetime import date, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd
from dotenv import load_dotenv
from pymongo.errors import PyMongoError

from app.db import ROOT, BancoIndisponivel, abrir_mongo
from scripts.export_to_mongo import POPULACAO, SNIS, bson_value, preparar_carga


class TestExport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pasta = TemporaryDirectory()
        cls.addClassCleanup(pasta.cleanup)
        cls.conjuntos = preparar_carga(grafo=Path(pasta.name) / "grafo.html")

    def test_contagens_locais(self):
        esperado = {
            "indicadores_rmc": len(pd.read_csv(SNIS)),
            "populacao_ibge": len(pd.read_csv(POPULACAO)),
            "grafo_nos": 24,
            "grafo_arestas": 50,
        }
        self.assertEqual({nome: len(rows) for nome, rows in self.conjuntos.items()}, esperado)
        a, b = (self.conjuntos[nome] for nome in ("indicadores_rmc", "populacao_ibge"))
        chave = lambda r: (r["id_municipio"], r["ano"])
        self.assertEqual(Counter(map(chave, a)), Counter(map(chave, b)))
        self.assertEqual(len(a), len({chave(row) for row in a}))
        self.assertTrue(all("Unnamed: 0" not in r for r in a))

    def test_grafo(self):
        nos = {no["no_id"]: no for no in self.conjuntos["grafo_nos"]}
        arestas = self.conjuntos["grafo_arestas"]
        self.assertEqual(Counter(no["tipo"] for no in nos.values()), {"municipio": 20, "criterio": 4})
        self.assertEqual(Counter(a["criterio"] for a in arestas),
                         {"perdas": 10, "coleta": 10, "tratamento": 15, "financas": 15})
        grau = Counter(a["municipio"] for a in arestas)
        self.assertTrue(all(nos[a["criterio"]]["tipo"] == "criterio" for a in arestas))
        for no in nos.values():
            if no["tipo"] == "municipio":
                self.assertEqual(grau[no["no_id"]], no["criterios_atingidos"])

    def test_valores_bson(self):
        self.assertIsNone(bson_value(np.nan))
        self.assertIsNone(bson_value(pd.NaT))
        self.assertIs(type(bson_value(np.int64(2))), int)
        self.assertIs(type(bson_value(np.float64(2))), float)
        self.assertIs(type(bson_value(pd.Timestamp("2022-01-01"))), datetime)
        self.assertIs(type(bson_value(np.datetime64("2022-01-01"))), datetime)
        self.assertIs(type(bson_value(date(2022, 1, 1))), datetime)

    def test_contagens_da_carga_ativa_no_atlas(self):
        if os.getenv("SANEAR_TEST_ATLAS") != "1":
            self.skipTest("Consulta ao Atlas opcional: defina SANEAR_TEST_ATLAS=1.")
        load_dotenv(ROOT / ".env")
        if not os.getenv("MONGODB_URI"):
            self.skipTest("MONGODB_URI ausente no ambiente local.")
        try:
            client, db = abrir_mongo()
            with client:
                ativa = db.cargas.find_one({"_id": "ativa"}, {"run_id": 1})
                self.assertIsNotNone(ativa, "Execute primeiro a exportação no Atlas.")
                for nome, rows in self.conjuntos.items():
                    with self.subTest(colecao=nome):
                        self.assertEqual(db[nome].count_documents({"run_id": ativa["run_id"]}), len(rows))
        except (BancoIndisponivel, PyMongoError):
            self.fail("Falha ao consultar a versão ativa. Verifique o acesso ao banco.")
