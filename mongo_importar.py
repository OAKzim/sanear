"""Importa os CSVs gerados por preparar_dados_rmc.py com chaves estáveis."""
from pathlib import Path
import pandas as pd
from pymongo import UpdateOne, ASCENDING
from pymongo.errors import PyMongoError
from mongo_config import BancoIndisponivel, obter_banco

try:
    db = obter_banco()
    print(f'Banco de destino: {db.name}')
    for colecao in db.list_collection_names():
        print(f'  {colecao}: {db[colecao].count_documents({})} documentos')
except (BancoIndisponivel, PyMongoError):
    raise SystemExit('Falha ao conectar ou consultar o MongoDB Atlas. Verifique a configuração e as permissões.') from None
nomes = ['municipios', 'populacao', 'indicadores_saneamento', 'infraestrutura', 'volumes_operacionais', 'financeiro_investimentos', 'outros_atributos']
pasta = Path(__file__).resolve().parent / 'dados_rmc'
if not (pasta / 'municipios.csv').exists():
    raise SystemExit('Execute primeiro preparar_dados_rmc.py para gerar os CSVs em dados_rmc.')
for nome in nomes:
    caminho = pasta / (nome + '.csv')
    if not caminho.exists():
        continue
    # Os arquivos gerados usam UTF-8 com BOM; especificar o encoding evita
    # que a primeira coluna receba um caractere invisível.
    df = pd.read_csv(caminho, encoding='utf-8-sig', dtype={'geocodigo': str})
    chaves = ['geocodigo'] if nome == 'municipios' else ['geocodigo', 'ano']
    if df[chaves].isna().any().any() or df.duplicated(chaves).any():
        raise ValueError(f'Chaves inválidas ou duplicadas em {caminho}')
    df = df.astype(object).where(pd.notna(df), None)
    registros = df.to_dict('records')
    col = db[nome]
    try:
        col.create_index([(c, ASCENDING) for c in chaves], unique=True)
        if 'ano' in chaves:
            col.create_index([('ano', ASCENDING)])
        ops = [UpdateOne({k: r[k] for k in chaves}, {'$set': r}, upsert=True) for r in registros]
        result = col.bulk_write(ops, ordered=False) if ops else None
    except PyMongoError:
        raise SystemExit(f'Falha ao importar {nome}; confira permissões, índices e duplicidades existentes.') from None
    print(f'{nome}: {len(registros)} registros; inseridos={result.upserted_count if result else 0}, alterados={result.modified_count if result else 0}; total={col.count_documents({})}')
print('Municípios:', db.municipios.count_documents({}))
print('Anos:', sorted(db.indicadores_saneamento.distinct('ano')))
