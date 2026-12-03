"""Exercita HTTP/ASGI com a conexão do Atlas substituída em memória."""

import json
import unittest
from unittest.mock import MagicMock, patch
from urllib.parse import urlsplit

from app.db import BancoIndisponivel
from app import graficos
from app.main import app
from scripts.config import CORRECAO_ENERGIA, ENERGIA_TRATAMENTO, INDICE_ENERGIA, POSSE


async def requisitar(url):
    partes = urlsplit(url)
    mensagens = []
    scope = {
        "type": "http", "asgi": {"version": "3.0", "spec_version": "2.4"},
        "http_version": "1.1", "method": "GET", "scheme": "http",
        "path": partes.path, "raw_path": partes.path.encode(), "root_path": "",
        "query_string": partes.query.encode(), "headers": [],
        "client": ("127.0.0.1", 1234), "server": ("localhost", 8000),
    }

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(mensagem):
        mensagens.append(mensagem)

    await app(scope, receive, send)
    status = next(m["status"] for m in mensagens if m["type"] == "http.response.start")
    corpo = b"".join(m.get("body", b"") for m in mensagens if m["type"] == "http.response.body")
    return status, corpo


class TestAplicacao(unittest.IsolatedAsyncioTestCase):
    def test_agregacao_de_energia_restringe_estimativa_ao_municipio_marcado(self):
        pipeline = graficos.energia({"run_id": "teste"})
        grupo = pipeline[1]["$group"]
        condicao, estimativa, observado = grupo["consumo"]["$sum"]["$cond"]
        self.assertIn({"$eq": ["$id_municipio", POSSE]}, condicao["$and"])
        self.assertIn({"$eq": [f"${ENERGIA_TRATAMENTO}", CORRECAO_ENERGIA]}, condicao["$and"])
        self.assertIn({"$isNumber": f"${INDICE_ENERGIA}"}, condicao["$and"])
        self.assertEqual(estimativa, {"$multiply": [f"${INDICE_ENERGIA}", "$volume_agua_produzido"]})
        self.assertEqual(observado, "$consumo_eletrico_sistemas_agua")
        self.assertEqual(grupo["anos_corrigidos"], {"$sum": {"$cond": [condicao, 1, 0]}})
        self.assertEqual(pipeline[2]["$project"]["intensidade"], {"$divide": ["$consumo", "$volume"]})

    async def test_interface_e_documentacao_sem_banco(self):
        with patch("app.main.abrir_mongo", side_effect=BancoIndisponivel("Sem configuração")):
            async with app.router.lifespan_context(app):
                for caminho, trecho in (("/", b"SANEAR"), ("/static/dashboard.js", b"fetchJSON"),
                                        ("/static/dashboard.css", b".graph-frame"),
                                        ("/openapi.json", b"/api/grafo"), ("/docs", b"swagger")):
                    with self.subTest(caminho=caminho):
                        status, corpo = await requisitar(caminho)
                        self.assertEqual(status, 200)
                        self.assertIn(trecho, corpo)
                status, corpo = await requisitar("/api/metadados")
                self.assertEqual(status, 503)
                self.assertEqual(json.loads(corpo)["detail"], "Sem configuração")

    async def test_filtros_invalidos_nao_consultam_banco(self):
        with patch("app.main.abrir_mongo", side_effect=BancoIndisponivel("Sem configuração")):
            async with app.router.lifespan_context(app):
                for url in ("/api/perdas?ano_inicio=2022&ano_fim=2021",
                            "/api/investimentos?ano_inicio=2022&ano_fim=2022",
                            "/api/energia?ano_inicio=1900", "/api/grafo?municipio=1"):
                    with self.subTest(url=url):
                        status, _ = await requisitar(url)
                        self.assertEqual(status, 422)

    async def test_endpoints_e_filtros_com_dados_simulados(self):
        client, db = MagicMock(), MagicMock()
        db.cargas.find_one.return_value = {"run_id": "teste-local"}
        with patch("app.main.abrir_mongo", return_value=(client, db)):
            async with app.router.lifespan_context(app):
                for endpoint in ("cobertura", "perdas", "investimentos", "redes", "energia", "financas"):
                    with self.subTest(endpoint=endpoint), patch("app.main.agregar", return_value=[]) as agregar:
                        status, corpo = await requisitar(
                            f"/api/{endpoint}?ano_inicio=2020&ano_fim=2022&municipio=3509502")
                        self.assertEqual((status, json.loads(corpo)), (200, []))
                        filtro = agregar.call_args.args[2][0]["$match"]
                        self.assertEqual(filtro["run_id"], "teste-local")
                        self.assertEqual(filtro["id_municipio"], {"$in": [3509502]})
                with patch("app.main.agregar", side_effect=[
                        [{"id": 3509502, "nome": "Campinas", "anos": [2022]}], [{"_id": 2022}]]):
                    status, corpo = await requisitar("/api/metadados")
                    self.assertEqual(status, 200)
                    self.assertEqual(json.loads(corpo)["anos"], [2022])
                with patch("app.main.agregar", side_effect=[
                        [{"ano": 2022, "no_id": "3509502", "tipo": "municipio"}], []]) as agregar:
                    status, corpo = await requisitar("/api/grafo?municipio=3509502")
                    self.assertEqual(status, 200)
                    self.assertEqual(json.loads(corpo)["ano"], 2022)
                    self.assertEqual(agregar.call_args.args[2][0]["$match"]["id_municipio"],
                                     {"$in": [3509502]})
        client.close.assert_called_once()
