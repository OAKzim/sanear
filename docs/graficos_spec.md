# Especificação dos gráficos do SANEAR

Esta especificação registra os tipos, as colunas, os filtros e as agregações da aplicação atual. A [auditoria da reorganização](auditoria.md) descreve as fontes e os arquivos mantidos.

## Checklist de aceitação

| Gráfico e endpoint | Tipo e variáveis | Agregação e tratamento | Interação |
| --- | --- | --- | --- |
| Evolução da cobertura de água e esgoto · `/api/cobertura` | Linhas. X = ano. Y = habitantes, com séries de atendimento de água, atendimento de esgoto e população total do IBGE. | Soma anual de `populacao_atendida_agua`, `populacao_atentida_esgoto` e população do IBGE. Cruza IBGE e SNIS por geocódigo e ano. Cada série soma os municípios com valor observado. Mantém lacunas e informa a origem da população no hover. | Período, municípios, legenda, hover com quantidade de municípios, zoom e PNG. |
| Perdas de água por município e ano · `/api/perdas` | Mapa de calor. X = ano, Y = município, cor = `indice_perda_distribuicao_agua` (%). | Média por município e ano. Mantém ausências como lacunas. | Período, municípios, hover, zoom e PNG. |
| Investimento × avanço do tratamento de esgoto · `/api/investimentos` | Dispersão. X = `investimento_total_prestador` acumulado (R$ nominais), Y = mudança de `indice_tratamento_esgoto` (p.p.), tamanho = `populacao_urbana_residente_esgoto` no ano final. | Um ponto por município. Soma os investimentos observados após o ano inicial até o ano final. Avanço = índice final menos índice inicial. Exige índices nos dois anos e pelo menos um registro de investimento no intervalo. | Dois anos distintos, municípios, hover com número de anos informados, zoom e PNG. |
| Mudança na extensão das redes de água e de esgoto · `/api/redes` | Uma cascata de `extensao_rede_agua` e outra de `extensao_rede_esgoto`. X = início, variação, fim. Y = km. | Para cada rede, soma as extensões nos dois anos usando os municípios com dados nas duas pontas. Variação = soma final menos soma inicial. | Dois anos distintos, municípios, hover com contagem de municípios pareados, zoom e PNG. |
| Intensidade energética do abastecimento · `/api/energia` | Barras horizontais. X = kWh/m³, Y = município. | Por município, soma os consumos e divide pela soma de `volume_agua_produzido` nas observações pareadas. Usa `consumo_eletrico_sistemas_agua`, exceto nos registros de Posse marcados como corrigidos: neles usa `indice_consumo_energia_agua × volume_agua_produzido`, sem alterar o consumo observado na coleção. Os fatores de mil se cancelam. Mantém o filtro de consumo observado não negativo e volume positivo. | Período, municípios, hover com anos válidos e quantidade de anos com estimativa por mediana, zoom e PNG. |
| Quanto a arrecadação cobre das despesas de exploração · `/api/financas` | Boxplot horizontal. X = `arrecadacao_total / despesa_exploracao` (vezes), Y = município. Referência em 1×. | Uma razão anual por município com ambas as medidas e despesa positiva. Calcula quartis por interpolação linear, bigodes de Tukey e contagem de observações além dos bigodes. | Período, municípios, hover com estatísticas e contagens, zoom e PNG. |
| Municípios da RMC × faixas de desempenho · `/api/grafo` | Grafo bipartido com municípios, critérios e conexões que indicam critérios atingidos. | O [gerador](../scripts/gerar_grafo.py) recalcula o HTML em `data/generated/grafo_bipartito.html` antes de cada carga. Com as fontes atuais são 24 nós e 50 arestas em 2022. O modelo é bipartido entre municípios e critérios. | Filtro municipal, hover, seleção, arraste, centralização e zoom. O ano do grafo fica fixo em 2022. |

`/api/metadados` fornece municípios e anos da carga ativa. Os gráficos anuais aceitam `ano_inicio`, `ano_fim` e o parâmetro repetível `municipio` (geocódigo IBGE). O grafo usa `municipio`. O painel mostra estados de carregamento, ausência de observações e falha de conexão.

## Fontes da população

O [recorte populacional](../data/populacao_ibge_rmc.csv) permanece versionado como fonte externa complementar, por exceção autorizada. Tem 470 registros, um para cada chave existente no SNIS; a população total não pode ser calculada a partir das medidas urbanas e de atendimento dessa base. A coluna `fonte` distingue estimativas, contagens e censos. Os anos preservam os valores publicados e podem ter datas de referência diferentes.

| Anos | Origem oficial | Chaves |
| --- | --- | ---: |
| 1995 e 1997 a 1999 | `estimativa_arquivo` · planilhas ODS de [estimativas históricas do IBGE](https://ftp.ibge.gov.br/Estimativas_de_Populacao/) | 29 |
| 1996 | `contagem_1996` · [Contagem da População, tabela de São Paulo](https://ftp.ibge.gov.br/Contagem_da_Populacao/Contagem_da_Populacao_1996/Populacao_Residente/Sao_Paulo_CONT.zip) | 1 |
| 2000 e 2010 | `sidra_202` · [Censos Demográficos, SIDRA 202](https://sidra.ibge.gov.br/tabela/202), total dos sexos e das situações do domicílio | 35 |
| 2001–2006, 2008–2009 e 2011–2021 | `sidra_6579` · [Estimativas da População, SIDRA 6579](https://sidra.ibge.gov.br/tabela/6579), variável 9324 | 365 |
| 2007 | `populacao_2007` · [SIDRA 793](https://sidra.ibge.gov.br/tabela/793), com população contada ou estimada conforme o município | 20 |
| 2022 | `sidra_4714` · [Censo Demográfico 2022, SIDRA 4714](https://sidra.ibge.gov.br/tabela/4714), variável 93 | 20 |
