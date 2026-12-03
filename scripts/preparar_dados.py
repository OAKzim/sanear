"""Prepara o recorte da RMC e trata picos de energia de Posse com rastreabilidade."""

import argparse
import sys
from pathlib import Path

import pandas as pd

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.config import (CORRECAO_ENERGIA, ENERGIA_ORIGINAL, ENERGIA_TRATAMENTO,
                            INDICE_ENERGIA, ORIGINAL, POSSE, RMC, SNIS)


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


def normalizar_energia_posse(frame):
    """Corrige apenas picos simultâneos na série local e na comparação anual da RMC.

    O fator 3 é uma regra conservadora do projeto, não uma prova de erro na fonte.
    A mediana de reposição exclui os picos. Nulos e outros indicadores são preservados.
    Reutilizar a coluna original torna o tratamento idempotente.
    """
    frame = frame.copy()
    alvo = frame["id_municipio"].eq(POSSE)
    original = pd.to_numeric(frame[INDICE_ENERGIA]).copy()
    if ENERGIA_ORIGINAL in frame:
        original.loc[alvo] = pd.to_numeric(frame.loc[alvo, ENERGIA_ORIGINAL])
    frame[ENERGIA_ORIGINAL] = original
    frame.loc[alvo, INDICE_ENERGIA] = original.loc[alvo]
    frame[ENERGIA_TRATAMENTO] = "observado"
    frame.loc[original.isna(), ENERGIA_TRATAMENTO] = "ausente"

    positivos = original.gt(0) & original.lt(float("inf"))
    historico = original.loc[alvo & positivos]
    if len(historico) < 3:
        return frame
    pares = frame.loc[~alvo & positivos & frame["id_municipio"].isin(RMC.values())]
    referencias = pares.groupby("ano")[ENERGIA_ORIGINAL].agg(["median", "count"])
    mediana_anual = frame["ano"].map(referencias["median"].where(referencias["count"] >= 3))
    picos = alvo & positivos & original.gt(3 * historico.median()) & original.gt(3 * mediana_anual)
    if picos.any():
        mediana_valida = original.loc[alvo & positivos & ~picos].median()
        frame.loc[picos, INDICE_ENERGIA] = mediana_valida
        frame.loc[picos, ENERGIA_TRATAMENTO] = CORRECAO_ENERGIA
    return frame


def preparar_indicadores(entrada=ORIGINAL, saida=SNIS):
    """Filtra a RMC, acrescenta nomes e trata o índice energético de Posse."""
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
    recorte = normalizar_energia_posse(recorte)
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
    corrigidos = frame.loc[frame[ENERGIA_TRATAMENTO].eq(CORRECAO_ENERGIA),
                           ["id_municipio", "ano", ENERGIA_ORIGINAL, INDICE_ENERGIA]]
    print(f"Índices de energia corrigidos por mediana: {len(corrigidos)}")
    if not corrigidos.empty:
        print(corrigidos.sort_values("ano").to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
