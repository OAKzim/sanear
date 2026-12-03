import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

from scripts.config import (CORRECAO_ENERGIA, ENERGIA_ORIGINAL, ENERGIA_TRATAMENTO,
                            INDICE_ENERGIA, POSSE, RMC)
from scripts.preparar_dados import normalizar_energia_posse, preparar_indicadores


class TestPreparo(unittest.TestCase):
    def base(self):
        return pd.DataFrame({
            "id_municipio": list(RMC.values()) + [3304557],
            "ano": [2022] * 21,
            "indice_perda_distribuicao_agua": [None, 120.5] + [10.0] * 19,
            INDICE_ENERGIA: [0.5] * 21,
        })

    def test_filtra_normaliza_e_preserva_indicadores(self):
        with TemporaryDirectory() as pasta:
            entrada, saida = Path(pasta) / "origem.csv", Path(pasta) / "gerados" / "rmc.csv"
            base = self.base()
            base["id_municipio"] = base["id_municipio"].astype(float)
            base.to_csv(entrada, index=False, sep=";")
            original = entrada.read_bytes()
            frame = preparar_indicadores(entrada, saida)
            self.assertEqual(len(frame), 20)
            self.assertEqual(set(frame.id_municipio), set(RMC.values()))
            self.assertTrue(pd.isna(frame.iloc[0].indice_perda_distribuicao_agua))
            self.assertEqual(frame.iloc[1].indice_perda_distribuicao_agua, 120.5)
            self.assertEqual(frame.loc[frame.id_municipio == 3536505, "nome_municipio"].item(), "Paulínia")
            self.assertEqual(entrada.read_bytes(), original)
            self.assertNotIn("Unnamed: 0", pd.read_csv(saida).columns)

    def test_rejeita_chaves_duplicadas_e_municipios_ausentes(self):
        for frame in (pd.concat([self.base(), self.base().iloc[:1]]), self.base().iloc[1:]):
            with self.subTest(linhas=len(frame)), TemporaryDirectory() as pasta:
                entrada, saida = Path(pasta) / "origem.csv", Path(pasta) / "saida.csv"
                frame.to_csv(entrada, index=False)
                with self.assertRaises(ValueError):
                    preparar_indicadores(entrada, saida)
                self.assertFalse(saida.exists())

    def test_protege_base_original(self):
        with TemporaryDirectory() as pasta:
            entrada = Path(pasta) / "origem.csv"
            self.base().to_csv(entrada, index=False)
            original = entrada.read_bytes()
            with self.assertRaisesRegex(ValueError, "sobrescrever"):
                preparar_indicadores(entrada, entrada)
            self.assertEqual(entrada.read_bytes(), original)


class TestNormalizacaoEnergia(unittest.TestCase):
    def base(self):
        anos = [2003, 2004, 2005, 2006, 2007, 2008, 2009, 2010, 2012, 2013,
                2014, 2015, 2016, 2017, 2018, 2019, 2020, 2021, 2022]
        valores = [.70, 1.01, .78, .91, .88, .89, .94, .97, None, None,
                   None, None, 2.42, 6.48, 7.0, 1.78, 1.78, .94, 1.19]
        posse = pd.DataFrame({"id_municipio": POSSE, "ano": anos, INDICE_ENERGIA: valores})
        pares = pd.DataFrame([
            {"id_municipio": codigo, "ano": ano, INDICE_ENERGIA: valor}
            for ano, valores in [(2017, [.70, .77, 2.47]), (2018, [.70, .80, 2.53])]
            for codigo, valor in zip([3501608, 3509502, 3536505], valores, strict=True)
        ])
        frame = pd.concat([posse, pares], ignore_index=True)
        frame["outro_indicador"] = range(len(frame))
        return frame

    def test_corrige_apenas_os_dois_picos_e_registra_origem(self):
        original = self.base()
        copia = original.copy(deep=True)
        tratado = normalizar_energia_posse(original)
        pd.testing.assert_frame_equal(original, copia)
        alterados = tratado[ENERGIA_TRATAMENTO].eq(CORRECAO_ENERGIA)
        self.assertEqual(tratado.loc[alterados, "ano"].tolist(), [2017, 2018])
        self.assertEqual(tratado.loc[alterados, INDICE_ENERGIA].tolist(), [.94, .94])
        self.assertEqual(tratado.loc[alterados, ENERGIA_ORIGINAL].tolist(), [6.48, 7.0])
        pd.testing.assert_frame_equal(tratado.loc[~alterados, original.columns], original.loc[~alterados])
        pd.testing.assert_series_equal(tratado["outro_indicador"], original["outro_indicador"])
        self.assertEqual(tratado[ENERGIA_TRATAMENTO].eq("ausente").sum(), 4)
        pd.testing.assert_frame_equal(tratado, normalizar_energia_posse(tratado))

    def test_exige_confirmacao_regional_e_nao_corrige_sem_referencia(self):
        for excluir_pares in (True, False):
            frame = self.base()
            if excluir_pares:
                frame = frame.loc[frame.id_municipio.eq(POSSE)]
            else:
                frame.loc[~frame.id_municipio.eq(POSSE), INDICE_ENERGIA] = 3.0
            with self.subTest(excluir_pares=excluir_pares):
                tratado = normalizar_energia_posse(frame)
                pd.testing.assert_series_equal(tratado[INDICE_ENERGIA], frame[INDICE_ENERGIA])
                self.assertFalse(tratado[ENERGIA_TRATAMENTO].eq(CORRECAO_ENERGIA).any())
