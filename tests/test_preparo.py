import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

from scripts.config import RMC
from scripts.preparar_dados import preparar_indicadores


class TestPreparo(unittest.TestCase):
    def base(self):
        return pd.DataFrame({
            "id_municipio": list(RMC.values()) + [3304557],
            "ano": [2022] * 21,
            "indice_perda_distribuicao_agua": [None, 120.5] + [10.0] * 19,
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
