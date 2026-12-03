"""Reproduz o recorte do notebook, preservando os indicadores e os valores ausentes."""

import argparse
import sys
from pathlib import Path

import pandas as pd

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.config import ORIGINAL, RMC, SNIS


def carregar_csv(caminho):
    """Aceita os encodings e delimitadores do preparo anterior."""
    erros = []
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            frame = pd.read_csv(caminho, sep=None, engine="python", encoding=encoding,
                                dtype={"id_municipio": "string"})
            frame.columns = frame.columns.str.replace("\ufeff", "", regex=False).str.strip()
            if {"id_municipio", "ano"}.issubset(frame.columns):
                return frame
            erros.append(f"{encoding}: faltam id_municipio e/ou ano")
        except (UnicodeError, pd.errors.ParserError, ValueError) as erro:
            erros.append(f"{encoding}: {erro}")
    raise ValueError("Não foi possível interpretar a base original: " + " | ".join(erros))


def preparar_indicadores(entrada=ORIGINAL, saida=SNIS):
    """Filtra os 20 geocódigos e acrescenta nomes, sem recalcular indicadores."""
    frame = carregar_csv(entrada)
    if frame.columns.duplicated().any():
        raise ValueError("A base contém nomes de colunas duplicados.")
    codigos = pd.to_numeric(frame["id_municipio"].str.strip().str.replace(",", ".", regex=False),
                            errors="coerce")
    if codigos.isna().any() or codigos.mod(1).ne(0).any():
        raise ValueError("Geocódigos inválidos na base original.")
    frame["id_municipio"] = codigos.astype("int64")
    recorte = frame.loc[frame["id_municipio"].isin(RMC.values())].copy()
    if recorte.empty:
        raise ValueError("Nenhum dos 20 municípios da RMC foi encontrado.")
    anos = pd.to_numeric(recorte["ano"], errors="coerce")
    if anos.isna().any() or anos.mod(1).ne(0).any():
        raise ValueError("Anos inválidos no recorte da RMC.")
    recorte["ano"] = anos.astype("int64")
    if recorte.duplicated(["id_municipio", "ano"]).any():
        raise ValueError("Chaves (id_municipio, ano) duplicadas no recorte da RMC.")
    encontrados = set(recorte["id_municipio"])
    if encontrados != set(RMC.values()):
        faltam = [nome for nome, codigo in RMC.items() if codigo not in encontrados]
        raise ValueError("Municípios ausentes na base original: " + ", ".join(faltam))
    recorte["nome_municipio"] = recorte["id_municipio"].map({v: k for k, v in RMC.items()})
    saida = Path(saida)
    if saida.resolve() == Path(entrada).resolve():
        raise ValueError("A saída não pode sobrescrever a base original.")
    saida.parent.mkdir(parents=True, exist_ok=True)
    recorte.to_csv(saida, index=False, encoding="utf-8")
    return recorte


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--entrada", type=Path, default=ORIGINAL, help="CSV nacional do SNIS.")
    parser.add_argument("--saida", type=Path, default=SNIS, help="CSV derivado com nomes municipais.")
    args = parser.parse_args()
    try:
        frame = preparar_indicadores(args.entrada, args.saida)
    except (OSError, ValueError, KeyError) as erro:
        print(f"Falha ao preparar os dados: {erro}", file=sys.stderr)
        return 1
    print(f"Indicadores: {len(frame)} registros; {frame.id_municipio.nunique()} municípios; "
          f"{frame.ano.min()} a {frame.ano.max()}.")
    print(f"Arquivo gerado: {args.saida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
