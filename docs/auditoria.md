# Auditoria e reorganização do SANEAR

## Referência e escopo

Análise inicial em 3 de dezembro de 2026, com a árvore de trabalho limpa na branch `projeto3` (`8363fb0`). A nova branch `projeto-limpo` foi criada diretamente de `refs/heads/projeto`, no commit `85f3b56`. O histórico da branch de origem não foi reescrito. A geração do grafo e seus testes foram incorporados da versão atual, sem trazer seus artefatos gerados.

Foram inventariados todos os arquivos próprios do projeto, as células do notebook, os imports Python, os recursos e endpoints da interface e os arquivos rastreados pelo Git. As pastas de ambiente virtual, metadados Git e caches foram classificadas como infraestrutura local, sem tratar bibliotecas instaladas como código do SANEAR. Credenciais do `.env` não foram expostas. Não foram encontrados arquivos próprios idênticos byte a byte; havia fluxos redundantes e visualizações do mesmo conjunto de dados.

## Dependências e fluxo ativo

| Entrada ou componente | Dependência e função |
| --- | --- |
| `br_mdr_snis_municipio_agua_esgoto.csv` | Fonte nacional: 119.256 registros e 133 colunas. Preservada sem alterações. |
| `scripts/config.py` | Caminhos derivados da localização do projeto e os mesmos 20 geocódigos da RMC. Paulínia: `3536505`. |
| `scripts/preparar_dados.py` | Concentra a leitura e normalização do preparo anterior e o filtro/nomeação do notebook. Gera 470 × 134 em `data/generated/indicadores_rmc.csv`. |
| `data/populacao_ibge_rmc.csv` | Fonte externa complementar: população total oficial, com 470 chaves e origem da medida. Exceção autorizada ao versionamento. |
| `scripts/gerar_grafo.py` | Consome o recorte e grava o grafo bipartido de 2022, com perdas, coleta, tratamento e finanças. |
| `scripts/export_to_mongo.py` | Valida SNIS e IBGE, regenera o grafo, extrai suas séries e prepara quatro coleções. Só grava no Atlas quando executado sem `--dry-run`. |
| `app/db.py` | Carrega a configuração local e abre o cliente do MongoDB. |
| `app/graficos.py` | Pipelines MongoDB dos seis gráficos, preservados. |
| `app/main.py` | API FastAPI, filtros e leitura da versão ativa, preservados. |
| `app/static/index.html` | Fonte da interface; referencia CSS, JavaScript, Plotly.js e vis-network pelas CDNs. |
| `app/static/dashboard.js` | Consulta `/api/*`, desenha os gráficos e o grafo, implementa filtros e interações. |
| `app/static/dashboard.css` | Estilos necessários à interface. |
| `tests/` | Tratamento, grafo, carga e HTTP/ASGI; acesso real ao Atlas somente mediante opção explícita. |

O HTML em `app/static/` é fonte. O HTML do grafo e os CSVs em `data/generated/` são saídas descartáveis, recriadas pelos scripts. A aplicação não depende dos notebooks, mapas e HTMLs de protótipos.

## Arquivos mantidos e adicionados

A árvore completa no README enumera todos os 22 arquivos versionados finais. Permanecem as duas fontes de dados, os seis arquivos de aplicação, as dependências, a configuração sem segredos e a documentação. Permanecem o exportador atual e o gerador do grafo. Foram adicionados a configuração central, o preparo reproduzível e testes de preparo e da aplicação.

A fonte SNIS veio do arquivo já presente na versão atual: a branch `projeto` anterior o ignorava e não conseguiria reproduzir o recorte sozinha. O CSV complementar do IBGE foi mantido por decisão explícita do usuário; ele não é uma derivação do SNIS. Sua procedência e a distribuição por ano estão na [especificação](graficos_spec.md#fontes-da-população).

## Arquivos removidos da árvore versionada

A relação compara a versão encontrada inicialmente (`projeto3`) com a branch limpa. Parte dos artefatos de protótipos já não existia na base `projeto`; esses arquivos não foram incorporados.

| Arquivo ou grupo | Justificativa e substituição |
| --- | --- |
| `dados_RMC.csv` | Recorte derivado sem nomes; a aplicação utiliza o recorte nomeado, agora gerado automaticamente. |
| `dados_RMC_nomes.CSV` | Derivado do SNIS; substituído por `data/generated/indicadores_rmc.csv`, sem índice serializado. |
| `grafo/grafo_bipartito.html` | Saída gerada; recriada pelo gerador em `data/generated/`. |
| `grafo/grafo_rmc_arestas.csv` | Exportação do protótipo de similaridade, não consumida pela aplicação atual. |
| `grafo/grafo_rmc_mapa.html` | Visualização pronta do protótipo de similaridade. |
| `grafo/mapa_faixas.html` | Visualização pronta de protótipo, não usada pela interface atual. |
| `grafo_similaridade_rmc_2022.html` | Exportação do notebook, substituída no sistema pelo grafo bipartido. |
| `mapa_grafo_rmc.html` | Exportação do notebook, sem uso no dashboard atual. |
| `grafo/grafo_rmc.py` | Protótipo kNN não usado pelo dashboard e com caminho absoluto de outro ambiente. O gerador bipartido é o fluxo ativo. |
| `mongo_importar.py` | Importador de outro esquema de coleções; depende de `mongo_config.py`, ausente. Substituído pelo exportador versionado que a API já utiliza. |
| `preparar_dados_rmc.py` | Produzia tabelas de outro esquema que a API não consulta. A leitura, normalização e seleção necessárias foram consolidadas em `scripts/preparar_dados.py`. |
| `tratamento_corrigido.ipynb` | Exploração com saídas embutidas, caminhos pessoais e protótipos de gráficos. O tratamento necessário à aplicação foi extraído para script; os gráficos ativos já estão nos pipelines e na interface. |
| `Gráficos - SANEAR.pdf` | Referência histórica; as regras aplicadas estão descritas em `docs/graficos_spec.md`. Sem dependência de execução. |

Os originais e os protótipos continuam acessíveis nos históricos das branches anteriores. Nenhum histórico foi apagado. `.env`, `.venv` e caches locais não foram incluídos na nova branch. O `.gitignore` impede o retorno dos derivados, exportações, logs, caches, ambientes e credenciais.

## Equivalência e integridade na reorganização inicial

A comparação com o recorte de `projeto` confirmou 470 linhas e 134 colunas na mesma ordem, com os mesmos valores ausentes e os mesmos nomes e chaves. Os valores numéricos foram comparados com tolerância de leitura e serialização de ponto flutuante (`rtol=1e-12`, `atol=1e-9`). A normalização rejeita códigos fracionários, anos inválidos, municípios ausentes e chaves duplicadas; não altera o cálculo de indicadores nem descarta registros silenciosamente.

Os seis arquivos de aplicação permaneceram idênticos aos da branch `projeto`. A função de publicação, a estrutura das quatro coleções, a ativação por `cargas`, os critérios do grafo e os pipelines foram preservados. O CSV nacional e o CSV do IBGE foram conferidos contra as fontes versionadas anteriores.

## Validação da reorganização inicial

- Preparação efetiva a partir da fonte nacional, sem usar os CSVs intermediários antigos: 470 registros, 20 municípios, 1995–2022.
- `--dry-run`: 470 indicadores, 470 populações, 24 nós e 50 arestas.
- Suíte: 14 testes descobertos, 13 aprovados e 1 consulta opcional ao Atlas ignorada.
- HTTP/ASGI: página inicial, CSS, JavaScript, OpenAPI e documentação respondem; ausência de banco retorna 503; filtros inválidos retornam 422; endpoints válidos e filtros municipais são exercitados com conexão e respostas simuladas.
- `node --check app/static/dashboard.js`: sintaxe válida.
- Cópia limpa: somente os 22 arquivos versionados, sem `.env`, ambiente ou resultados anteriores. Preparo e `--dry-run` executados a partir de outro diretório; os 13 testes locais também passaram nessa cópia. Foi reutilizado o interpretador com as dependências já instaladas, sem simular uma nova instalação de pacotes.
- `pip check`: dependências instaladas sem conflitos. Compilação dos módulos Python, links locais da documentação e regras do `.gitignore` conferidos. A árvore versionada contém apenas os dois CSVs-fonte autorizados e o HTML-fonte da interface, sem derivados.

Nenhuma publicação, exclusão ou atualização de dados no Atlas foi realizada durante a reorganização. Os testes locais usam mocks; a execução real dos pipelines em um Atlas acessível permanece como teste opcional de integração, somente de leitura.

## Reprodução e limites

Execute instalação/configuração → preparo → exportação com `--dry-run` → testes → publicação no Atlas → Uvicorn, com os comandos Windows e Linux do README. O clone contém as duas fontes necessárias, e os caminhos padrão independem do diretório de trabalho.

A população complementar foi preservada em vez de ser inferida ou baixada novamente. A visualização depende das CDNs e do Atlas configurado. O projeto continua limitado aos municípios, indicadores e anos disponíveis nas fontes; o grafo permanece em 2022. A reorganização foi executada no Windows; os caminhos e comandos Linux foram preparados, mas não executados em um sistema Linux.

## Atualização: correção localizada de energia de Santo Antônio de Posse

A versão atual mantém os mesmos 22 arquivos e acrescenta o tratamento no preparo existente. A análise de `indice_consumo_energia_agua` de Posse (`3548005`) identificou dois picos estatísticos: 2017 e 2018. O critério exige valor maior que três vezes a mediana histórica positiva e finita do próprio município (0,97) e maior que três vezes a mediana dos demais municípios da RMC no mesmo ano (0,77 e 0,80). Ambas as referências precisam de pelo menos três observações. O fator três é uma convenção conservadora do projeto; não comprova sozinho erro na medição original.

A reposição é a mediana histórica sem os picos: **0,94**. Esse estimador reduz a influência dos extremos sem tomar o patamar de outro município como substituto. Não há preenchimento de lacunas, inclusão de anos inexistentes ou alteração dos outros indicadores. Os valores relativamente altos de 2016, 2019 e 2020 não atendem simultaneamente aos critérios e permanecem observados.

| Ano | Observado | Após tratamento | Classificação |
| --- | ---: | ---: | --- |
| 2003 | 0,70 | 0,70 | Observado |
| 2004 | 1,01 | 1,01 | Observado |
| 2005 | 0,78 | 0,78 | Observado |
| 2006 | 0,91 | 0,91 | Observado |
| 2007 | 0,88 | 0,88 | Observado |
| 2008 | 0,89 | 0,89 | Observado |
| 2009 | 0,94 | 0,94 | Observado |
| 2010 | 0,97 | 0,97 | Observado |
| 2012 | Ausente | Ausente | Ausente |
| 2013 | Ausente | Ausente | Ausente |
| 2014 | Ausente | Ausente | Ausente |
| 2015 | Ausente | Ausente | Ausente |
| 2016 | 2,42 | 2,42 | Observado |
| 2017 | 6,48 | 0,94 | Corrigido por mediana histórica |
| 2018 | 7,00 | 0,94 | Corrigido por mediana histórica |
| 2019 | 1,78 | 1,78 | Observado |
| 2020 | 1,78 | 1,78 | Observado |
| 2021 | 0,94 | 0,94 | Observado |
| 2022 | 1,19 | 1,19 | Observado |

O derivado passa de 134 para 136 colunas: `indice_consumo_energia_agua_original` guarda o valor original e `indice_consumo_energia_agua_tratamento` distingue `observado`, `ausente` e `corrigido_mediana_historica`. Essas informações acompanham o documento na coleção de indicadores, sem criar coleções ou arquivos adicionais. A reaplicação parte do valor original e não muda o resultado. O exportador também chama o tratamento antes de gerar o grafo, inclusive para CSVs antigos ou personalizados.

O gráfico de energia foi adaptado com autorização do usuário: apenas nos registros corrigidos de Posse, a agregação usa índice estimado × volume como consumo estimado. As colunas de consumo e volume permanecem observadas. Mantém-se a divisão da soma de consumos pela soma de volumes no período; todos os outros registros continuam usando o consumo original. A API informa `anos_corrigidos`, apresentado no hover para distinguir o uso de estimativas. Cargas anteriores sem essa marcação continuam com o cálculo original.

A dependência do grafo é explícita: o CSV tratado alimenta o gerador, o HTML gerado alimenta a leitura de nós e arestas e só depois a carga pode ser publicada. A chamada ao gerador é interna ao exportador; não há nova etapa manual obrigatória. Uma falha na geração impede a leitura e a publicação. O grafo continua usando os mesmos quatro critérios, que não incluem o índice de energia.

Validação desta atualização:

- Comparação do derivado com a fonte: somente as duas células de Posse em 2017 e 2018 foram corrigidas. Outros 19 municípios, incluindo Paulínia, os demais indicadores e todos os valores ausentes foram preservados. As duas fontes versionadas mantêm os mesmos hashes Git.
- Preparo: 470 registros e 136 colunas. `--dry-run`: 470 indicadores, 470 populações, 24 nós e 50 arestas.
- Suíte: 20 testes, com 19 aprovados e 1 consulta opcional ao Atlas ignorada. Inclui idempotência, preservação de dados, exportação com rastreabilidade, tratamento de CSV antigo, escopo da estimativa na agregação e interrupção da leitura se a geração do HTML falhar.
- Verificação independente em Pandas da fórmula do gráfico, no período completo: Posse passa de aproximadamente 1,911979 para 1,101691 kWh/m³. Paulínia mantém aproximadamente 2,548598 kWh/m³, e todos os outros municípios também mantêm seus resultados.
- Sintaxe JavaScript e compilação dos módulos Python verificadas. Os testes do pipeline MongoDB conferem sua composição e o escopo da correção; a execução em um MongoDB real não foi realizada.
- Reprodução aprovada em cópia contendo apenas os 22 arquivos versionados, sem `.env` ou derivados anteriores: preparo e `--dry-run` executados de outro diretório e a suíte completa novamente aprovada. Foi reutilizado o interpretador com as dependências já instaladas; nenhuma dependência foi adicionada.

Nenhuma escrita, exclusão ou ativação de carga no Atlas foi realizada. O dashboard só utilizará os novos dados após uma publicação posterior executada pelo usuário.
