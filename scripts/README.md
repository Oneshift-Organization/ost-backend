# Scripts

Ferramentas de linha de comando que rodam **fora do caminho da requisição**: rotinas
agendadas, utilitários de manutenção e testes ponta a ponta. A API não depende de nenhum
deles para responder.

Todos importam `app.*`, então rode da raiz do repositório com o `PYTHONPATH` apontando para
ela:

```bash
PYTHONPATH=. python scripts/<script>.py --help
```

Cada script explica o próprio uso na docstring do topo do arquivo.

## Rotinas agendadas (cron)

Alimentam as tabelas de referência. A imagem da API leva esta pasta, e os CronJobs do
cluster vão chamar estes caminhos (`python scripts/<rotina>.py`, a partir de `/app`).
Os CronJobs ainda não foram criados: horários e política estão na etapa W0 do
[`PLANO_WORKERS.md`](../docs/planos/PLANO_WORKERS.md). Até lá, rode à mão. Depois de
criados, **não renomeie nem mova** sem atualizar o repositório de infraestrutura.

| Script | O que faz | Frequência sugerida |
|---|---|---|
| [`sync_prices.py`](sync_prices.py) | Coleta os preços oficiais de AWS, Azure, GCP e OCI, por região, e grava em `cloud_price_points`. Protege contra coleta parcial e recalcula o ciclo de vida dos preços ao final. | Diária |
| [`sync_fx.py`](sync_fx.py) | Grava as cotações de câmbio de referência do BCE em `exchange_rates`. Sem ela, a análise usa o câmbio fixo do ambiente. | Diária |
| [`recalcular_ciclo_de_vida.py`](recalcular_ciclo_de_vida.py) | Recalcula o estado e o score de cada preço conforme o tempo passa. Não muda número de análise. | Diária |
| [`expurgar_analises.py`](expurgar_analises.py) | Apaga do banco as análises marcadas como depreciadas há mais de um mês. Sem `--confirmar`, só simula. | Diária |

Como essas tabelas são alimentadas, em detalhe: [`docs/precision-engine.md`](../docs/precision-engine.md)
e [`docs/planos/PLANO_CICLO_DE_VIDA_DO_PRECO.md`](../docs/planos/PLANO_CICLO_DE_VIDA_DO_PRECO.md).

## Manutenção e suporte

| Script | O que faz |
|---|---|
| [`re_enrich_report.py`](re_enrich_report.py) | Refaz o enriquecimento (`billing_enriched`) de um billing já ingerido. Útil depois de mudar o DE-PARA ou as regras de classificação. |
| [`run_analysis.py`](run_analysis.py) | Dispara a pipeline de análise direto no banco para um `report_id`, sem passar pela API. |
| [`preparar_demo.py`](preparar_demo.py) | Sobe um billing pela API, espera a análise terminar e imprime o corpo pronto para gerar o Terraform no Swagger. |

## Testes ponta a ponta e medição

| Script | O que faz |
|---|---|
| [`e2e_accuracy_report.py`](e2e_accuracy_report.py) | Mede a cobertura da classificação de SKUs em CSVs reais, sem banco. |
| [`e2e_exports_detalhados.py`](e2e_exports_detalhados.py) | Billing, análise e Terraform pela API HTTP, conferindo a coerência dos números entre as camadas. |
| [`e2e_inventario.py`](e2e_inventario.py) | Billing com inventário, análise e Terraform pela API HTTP, conferindo topologia e ondas de migração. |
| [`e2e_snapshot_agente.py`](e2e_snapshot_agente.py) | Percorre o caminho do agente (snapshot, envio idempotente, revisão e consulta) como um cliente externo. |
| [`measure_request_quality.py`](measure_request_quality.py) | Mede a qualidade do conteúdo enviado ao LLM: cobertura do DE-PARA por custo e mapeamentos suspeitos. |
| [`gerar_mocks_billing.py`](gerar_mocks_billing.py) | Gera exports detalhados (CUR 2.0, BigQuery, Azure, OCI) a partir dos billings versionados, conservando o total. |
| [`gerar_mocks_inventario.py`](gerar_mocks_inventario.py) | Gera inventários de cada nuvem coerentes com os mocks de billing. |

## Exportação da fatura em cada nuvem

[`clouds/`](clouds/LEIA-ME.md) tem um script de shell por nuvem, para rodar no console da
própria nuvem. Ele gera o arquivo de custos que o cliente importa na plataforma e só faz
leituras na conta.

## Outros pontos de entrada

- Seeds de referência (catálogo, DE-PARA, regras): rodam em ordem. Veja
  [`docs/dev-setup.md`](../docs/dev-setup.md#41-seeds-de-referência--a-ordem-importa).
- `python -m app.cli.sync_catalog`: sincroniza o catálogo de SKUs da GCP pela Cloud Billing
  Catalog API.
