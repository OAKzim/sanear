"""Prepara dados anuais de saneamento da Região Metropolitana de Campinas.

Uso:
    pip install pandas
    python preparar_dados_rmc.py --entrada br_mdr_snis_municipio_agua_esgoto.csv --saida dados_rmc

O script lê o CSV original do notebook tratamento.ipynb, preserva os nomes
originais dos indicadores e gera tabelas relacionadas por geocodigo e ano.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

RMC = {
    "Americana": "3501608", "Artur Nogueira": "3503802",
    "Campinas": "3509502", "Cosmópolis": "3512803",
    "Engenheiro Coelho": "3515152", "Holambra": "3519055",
    "Hortolândia": "3519071", "Indaiatuba": "3520509",
    "Itatiba": "3523404", "Jaguariúna": "3524709",
    "Monte Mor": "3531803", "Morungaba": "3532009",
    "Nova Odessa": "3533403", "Paulínia": "3536505",
    "Pedreira": "3537107", "Santa Bárbara d'Oeste": "3545803",
    "Santo Antônio de Posse": "3548005", "Sumaré": "3552403",
    "Valinhos": "3556206", "Vinhedo": "3556701",
}

CHAVES_ORIGINAIS = ("id_municipio", "ano")
CHAVES = ["geocodigo", "ano"]

# Critérios baseados nos nomes de colunas efetivamente presentes no CSV.
GRUPOS = {
    "populacao": lambda c: c.startswith("populacao_"),
    "indicadores_saneamento": lambda c: c.startswith("indice_"),
    "infraestrutura": lambda c: c.startswith((
        "extensao_rede_", "quantidade_ligacao_", "quantidade_economia_",
        "quantidade_sede_", "quantidade_localidade_",
    )),
    "volumes_operacionais": lambda c: c.startswith(("volume_", "consumo_eletrico_")),
    "financeiro_investimentos": lambda c: c.startswith((
        "receita_", "arrecadacao_", "credito_", "despesa_",
        "despesas_", "investimento_", "quantidade_empregado",
    )),
}


def carregar_csv(caminho: Path) -> pd.DataFrame:
    """Tenta encodings comuns, com delimitador detectado automaticamente."""
    if not caminho.is_file():
        raise FileNotFoundError(f"CSV não encontrado: {caminho}")
    erros = []
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            df = pd.read_csv(
                caminho, sep=None, engine="python", encoding=encoding,
                dtype={"id_municipio": "string"},
            )
            # Remove BOM residual e espaços dos nomes, comuns em CSVs exportados.
            df.columns = df.columns.astype(str).str.replace("\ufeff", "", regex=False).str.strip()
            if all(col in df.columns for col in CHAVES_ORIGINAIS):
                return df
            erros.append(f"{encoding}: colunas-chave não encontradas")
        except (UnicodeError, pd.errors.ParserError, ValueError) as exc:
            erros.append(f"{encoding}: {exc}")
    raise ValueError("Não foi possível interpretar o CSV. " + " | ".join(erros))


def normalizar_chaves(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    codigos = df["id_municipio"].astype("string").str.strip()
    # O CSV pode trazer o código como 3509502.0 ou em notação científica.
    # Converter numericamente evita que esses formatos deixem de coincidir
    # com as chaves textuais do dicionário RMC.
    codigos = codigos.str.replace(",", ".", regex=False)
    codigos = pd.to_numeric(codigos, errors="coerce")
    if codigos.isna().any():
        invalidos = df.loc[codigos.isna(), "id_municipio"].dropna().unique()[:5]
        raise ValueError(f"Geocódigos inválidos no CSV: {list(invalidos)}")
    if (codigos % 1 != 0).any():
        raise ValueError("Há geocódigos com casas decimais; verifique id_municipio")
    codigos = codigos.astype("int64").astype("string")
    df["geocodigo"] = codigos
    df["ano"] = pd.to_numeric(df["ano"], errors="coerce").astype("Int64")
    return df.drop(columns="id_municipio")


def tabela_anual(df: pd.DataFrame, colunas: list[str]) -> pd.DataFrame:
    return df[CHAVES + colunas].copy().sort_values(CHAVES).reset_index(drop=True)


def exportar(df: pd.DataFrame, pasta: Path, nome: str) -> None:
    df.to_csv(pasta / f"{nome}.csv", index=False, encoding="utf-8-sig")
    print(f"  {nome}.csv: {len(df)} linhas, {len(df.columns)} colunas")


def executar(entrada: Path, saida: Path) -> None:
    print(f"Lendo: {entrada.resolve()}")
    origem = carregar_csv(entrada)
    if origem.columns.duplicated().any():
        raise ValueError("CSV contém nomes de colunas duplicados")
    print(f"CSV original: {len(origem)} linhas e {len(origem.columns)} colunas")

    dados = normalizar_chaves(origem)
    filtro = dados["geocodigo"].isin(set(RMC.values()))
    rmc = dados.loc[filtro].copy()
    if rmc.empty:
        raise ValueError("Nenhum dos 20 geocódigos da RMC foi encontrado no CSV")

    n_ano_invalido = int(rmc["ano"].isna().sum())
    n_duplicatas_exatas = int(rmc.duplicated().sum())
    rmc = rmc.drop_duplicates().copy()
    if n_ano_invalido:
        raise ValueError(f"Há {n_ano_invalido} registros da RMC com ano inválido")
    n_chaves_duplicadas = int(rmc.duplicated(CHAVES).sum())
    if n_chaves_duplicadas:
        exemplos = rmc.loc[rmc.duplicated(CHAVES, keep=False), CHAVES].head(10)
        raise ValueError(
            f"Há {n_chaves_duplicadas} chaves (geocodigo, ano) duplicadas; "
            f"resolva antes de exportar. Exemplos:\n{exemplos.to_string(index=False)}"
        )

    rmc["ano"] = rmc["ano"].astype("int64")
    nome_por_codigo = {codigo: nome for nome, codigo in RMC.items()}
    rmc["nome_municipio"] = rmc["geocodigo"].map(nome_por_codigo)

    municipios = pd.DataFrame({
        "geocodigo": list(RMC.values()),
        "nome_municipio": list(RMC.keys()),
        "uf": "SP",
        "regiao_metropolitana": "Campinas",
    })
    # A base não possui uma coluna 'populacao_total'; dados populacionais
    # disponíveis são mantidos na tabela anual populacao.csv.

    presentes = set(rmc["geocodigo"])
    ausentes = [nome for nome, codigo in RMC.items() if codigo not in presentes]
    tabelas = {}
    alocadas = set()
    candidatas = [c for c in rmc.columns if c not in CHAVES + ["nome_municipio", "sigla_uf"]]
    for nome, criterio in GRUPOS.items():
        colunas = [c for c in candidatas if criterio(c) and c not in alocadas]
        alocadas.update(colunas)
        tabelas[nome] = tabela_anual(rmc, colunas)

    # Evita descartar qualquer coluna que não se encaixe nas regras.
    nao_classificadas = [c for c in candidatas if c not in alocadas]
    if nao_classificadas:
        tabelas["outros_atributos"] = tabela_anual(rmc, nao_classificadas)

    # Todas as tabelas anuais têm uma linha por município/ano, e a dimensão
    # de municípios possui uma linha por geocódigo.
    assert municipios["geocodigo"].is_unique
    for nome, tabela in tabelas.items():
        assert not tabela.duplicated(CHAVES).any(), nome
        tabela.merge(municipios[["geocodigo"]], on="geocodigo", validate="many_to_one")

    saida.mkdir(parents=True, exist_ok=True)
    print("\nExportando arquivos:")
    exportar(municipios, saida, "municipios")
    for nome, tabela in tabelas.items():
        exportar(tabela, saida, nome)

    # Auditoria: arquivo com todas as colunas originais filtradas da RMC.
    completa = rmc[["geocodigo", "ano", "nome_municipio"] + [
        c for c in rmc.columns if c not in ("geocodigo", "ano", "nome_municipio")
    ]].sort_values(CHAVES).reset_index(drop=True)
    exportar(completa, saida, "base_rmc_completa")

    cobertura = (
        rmc.groupby("geocodigo", dropna=False)
        .agg(quantidade_registros=("ano", "size"),
             primeiro_ano=("ano", "min"), ultimo_ano=("ano", "max"))
        .reset_index()
    )
    cobertura = municipios[["geocodigo", "nome_municipio"]].merge(
        cobertura, on="geocodigo", how="left", validate="one_to_one"
    )
    cobertura["quantidade_registros"] = cobertura["quantidade_registros"].fillna(0).astype(int)
    exportar(cobertura, saida, "cobertura_municipios")

    completude = pd.DataFrame([
        {"coluna": c, "nao_nulos": int(rmc[c].notna().sum()),
         "nulos": int(rmc[c].isna().sum()),
         "percentual_preenchido": round(100 * rmc[c].notna().mean(), 2)}
        for c in candidatas
    ]).sort_values(["percentual_preenchido", "coluna"])
    exportar(completude, saida, "qualidade_colunas")

    relatorio = {
        "arquivo_entrada": str(entrada.resolve()),
        "linhas_originais": len(origem),
        "colunas_originais": len(origem.columns),
        "linhas_rmc": len(rmc),
        "municipios_esperados": 20,
        "municipios_encontrados": len(presentes),
        "municipios_ausentes": ausentes,
        "anos": {"min": int(rmc["ano"].min()), "max": int(rmc["ano"].max())},
        "linhas_duplicadas_exatas_removidas": n_duplicatas_exatas,
        "geocodigo_paulinia_corrigido": "3536505 (notebook usava 3536570)",
        "colunas_nao_classificadas": nao_classificadas,
        "colunas_por_tabela": {nome: [c for c in tab.columns if c not in CHAVES]
                               for nome, tab in tabelas.items()},
        "observacoes": [
            "geocodigo e ano formam a chave composta das tabelas anuais",
            "municipios.csv tem somente geocodigo como chave primaria",
            "populacao_total não é inventada: usar apenas medidas populacionais existentes",
            "valores faltantes permanecem vazios; não são substituídos por zero",
            "índices não são limitados artificialmente a 0-100",
        ],
    }
    (saida / "relatorio_validacao.json").write_text(
        json.dumps(relatorio, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"  relatorio_validacao.json")
    print(f"\nConcluído: {len(presentes)}/20 municípios encontrados; anos "
          f"{relatorio['anos']['min']}–{relatorio['anos']['max']}")
    if ausentes:
        print("ATENÇÃO: municípios ausentes: " + ", ".join(ausentes))
    print("Saída:", saida.resolve())


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--entrada", type=Path,
                        default=Path("br_mdr_snis_municipio_agua_esgoto.csv"),
                        help="Caminho do CSV original")
    parser.add_argument("--saida", type=Path, default=Path("dados_rmc"),
                        help="Pasta de destino dos CSVs")
    args = parser.parse_args()
    try:
        executar(args.entrada, args.saida)
    except (OSError, ValueError, AssertionError, pd.errors.ParserError) as exc:
        print(f"ERRO: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
