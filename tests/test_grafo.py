import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pandas as pd

from scripts.export_to_mongo import SNIS, ler_grafo, preparar_carga
from scripts.gerar_grafo import gerar_grafo


class TestGeracaoGrafo(unittest.TestCase):
    def test_carga_gera_html_ausente_e_substitui_html_antigo(self):
        with TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "subpasta" / "grafo.html"
            primeira = preparar_carga(grafo=caminho)
            self.assertTrue(caminho.is_file())
            caminho.write_text("HTML antigo inválido", encoding="utf-8")
            segunda = preparar_carga(grafo=caminho)
            self.assertEqual(primeira, segunda)

    def test_conexoes_recalculadas_com_csv_informado(self):
        frame = pd.read_csv(SNIS)
        recorte = frame.ano == 2022
        frame.loc[recorte, "indice_coleta_esgoto"] = 0
        with TemporaryDirectory() as pasta:
            csv = Path(pasta) / "indicadores.csv"
            frame.to_csv(csv, index=False)
            conjuntos = preparar_carga(snis=csv, grafo=Path(pasta) / "grafo.html")
        self.assertFalse(any(a["criterio"] == "coleta" for a in conjuntos["grafo_arestas"]))
        self.assertEqual(len(conjuntos["grafo_arestas"]), 40)

    def test_limites_ausencias_e_despesa_zero(self):
        frame = pd.DataFrame({
            "ano": [2022, 2022], "id_municipio": [3500001, 3500002],
            "nome_municipio": ["A & B", "Outro"],
            "indice_perda_distribuicao_agua": [10.0, 30.0],
            "indice_coleta_esgoto": [90.0, 89.0],
            "indice_tratamento_esgoto": [90.0, None],
            "arrecadacao_total": [10.0, 10.0], "despesa_exploracao": [10.0, 0.0],
            "populacao_atendida_agua": [100.0, 100.0],
        })
        with TemporaryDirectory() as pasta:
            caminho = gerar_grafo(frame, Path(pasta) / "grafo.html")
            nos, arestas = ler_grafo(caminho, {"A & B": 3500001, "Outro": 3500002})
        self.assertEqual(len(nos), 6)
        self.assertEqual({(a["municipio"], a["criterio"]) for a in arestas},
                         {("3500001", c) for c in ("perdas", "coleta", "tratamento", "financas")})
        self.assertTrue(all(no["tamanho"] == 10 for no in nos if no["tipo"] == "municipio"))

    def test_rejeita_ano_ausente(self):
        frame = pd.read_csv(SNIS)
        frame = frame.loc[frame.ano != 2022]
        with TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "grafo.html"
            with self.assertRaisesRegex(ValueError, "2022"):
                gerar_grafo(frame, caminho)
            self.assertFalse(caminho.exists())

    def test_falha_na_geracao_interrompe_a_leitura_do_grafo(self):
        with patch("scripts.export_to_mongo.gerar_grafo", side_effect=OSError("Sem permissão")), \
                patch("scripts.export_to_mongo.ler_grafo") as ler:
            with self.assertRaises(OSError):
                preparar_carga()
            ler.assert_not_called()
