# Documentação do backend

Documentação versionada da OneShift API. Ela acompanha o código: uma mudança de contrato,
de regra de negócio ou de schema atualiza o documento correspondente no mesmo pull request.

Para rodar o projeto, comece por [`dev-setup.md`](dev-setup.md). Para contribuir, leia
[`CONTRIBUTING.md`](../CONTRIBUTING.md).

## Por onde começar

Quem chega ao projeto, nesta ordem:

1. [`product.md`](product.md): o problema, os módulos do produto e o glossário.
2. [`architecture.md`](architecture.md): camadas, regras inegociáveis e o porquê de cada uma.
3. [`dev-setup.md`](dev-setup.md): ambiente local, banco, seeds e testes.
4. [`billing-ingestion-pipeline.md`](billing-ingestion-pipeline.md): o caminho de uma fatura
   desde o upload até as tabelas.
5. [`precision-engine.md`](precision-engine.md): como cada número da análise é calculado.

## Visão geral

| Documento | Conteúdo |
|---|---|
| [`product.md`](product.md) | Visão de produto, módulos, glossário, decisões consolidadas e restrições. |
| [`architecture.md`](architecture.md) | Clean Architecture, stack, convenções de nomenclatura, proibições e a justificativa de cada regra. |
| [`data-model.md`](data-model.md) | Tabelas do banco, schema canônico do parser, convenções de `raw_payload` e consultas comuns. |

## Como a análise funciona

O fluxo vai da fatura até a recomendação. Cada documento cobre uma etapa:

| Etapa | Documento | Conteúdo |
|---|---|---|
| 1. Ingestão | [`billing-ingestion-pipeline.md`](billing-ingestion-pipeline.md) | Detecção do formato, parsers, schema canônico, deduplicação e casos de borda. |
| 1. Ingestão | [`parsers.md`](parsers.md) | Um guia por provedor (AWS, Azure, GCP, OCI), a política `global_zero` do Cost Explorer e como adicionar um parser. |
| 2. Classificação | [`sku-matching.md`](sku-matching.md) | Matching Ladder (L0 a L5), `component_type`, regras de classificação e o gate de cobertura de 95%. |
| 3. Agregação | [`capacity-pool-model.md`](capacity-pool-model.md) | Taxonomia FOCUS, buckets de capacidade e agregação por projeto, família e região. |
| 4. Equivalência | [`cross-cloud-equivalence.md`](cross-cloud-equivalence.md) | DE-PARA entre nuvens por capacidade; o LLM escolhe entre equivalentes, nunca inventa. |
| 5. Cotação | [`precision-engine.md`](precision-engine.md) | Câmbio, preços oficiais por região, forma da instância, empacotamento, categorias não-compute, consolidação por provedor e reconciliação. |
| 5. Cotação | [`equivalence-pricing-7rs-v2.md`](equivalence-pricing-7rs-v2.md) | Contrato de preço por equivalente: método, evidência e inclusão na estimativa. |
| 6. Decisão | [`decision-support.md`](decision-support.md) | Score determinístico `score-7rs-v5` (pesos 35/50/15), lock-in efetivo e as regras dos 7 Rs. |

## API

| Documento | Conteúdo |
|---|---|
| [`api-conventions.md`](api-conventions.md) | Convenções transversais: rotas, paginação, envelopes, serialização de `Decimal` e datas, códigos de status. Leia antes de criar uma rota. |
| [`ciclo-de-vida-front.md`](ciclo-de-vida-front.md) | As chamadas que o front faz, em ordem, do upload ao Terraform. |
| [`endpoints/billing.md`](endpoints/billing.md) | `/v1/billing-files`: upload, status e itens da fatura. |
| [`endpoints/reports.md`](endpoints/reports.md) | `/v1/reports`: dashboard agregado por provedor, serviço e período. |
| [`endpoints/inventories.md`](endpoints/inventories.md) | `/v1/inventories`: export de cada nuvem, topologia, correlação com a fatura e efeito na análise e no Terraform. |
| [`endpoints/service-couplings.md`](endpoints/service-couplings.md) | Acoplamento (lock-in) por serviço da fatura. |
| [`endpoints/migration-plans.md`](endpoints/migration-plans.md) | Aplicações da conta e plano de migração por escopo, com exportação em `.xlsx`. |
| [`endpoints/agent-snapshots.md`](endpoints/agent-snapshots.md) | Caminho do agente (MCP): snapshot de leitura, envio idempotente e versões. |
| [`endpoints/disp-status.md`](endpoints/disp-status.md) | Depreciação de análises e expurgo depois da carência. |
| [`endpoints/institutions.md`](endpoints/institutions.md) | Instituições: compartilhamento opt-in de análises e as visões financeira, técnica e estratégica. |
| [`endpoints/curadoria.md`](endpoints/curadoria.md) | Fila de curadoria dos nomes de serviço que o DE-PARA não reconhece. |
| [`endpoints/account.md`](endpoints/account.md) | `DELETE /v1/account`: exclusão definitiva da conta e dos dados do usuário. |

A especificação OpenAPI completa é servida pela própria API em `/docs` (fora de produção).

## Operação e segurança

| Documento | Conteúdo |
|---|---|
| [`dev-setup.md`](dev-setup.md) | Ambiente local: venv, Postgres no contêiner, migrations, ordem dos seeds, preços oficiais, testes e troubleshooting. |
| [`configuracao-de-ambiente.md`](configuracao-de-ambiente.md) | Variáveis de ambiente: o que precisa estar ativo em produção, o que é só de desenvolvimento e o código legado de teste (Gemini, OpenRouter, rotas sem consumidor). |
| [`pipeline.md`](pipeline.md) | Esteira DevSecOps de 8 etapas: segredos, SAST, build e testes, SCA, imagem assinada, scan da imagem, DAST e aprovação para produção. |
| [`observacoes.md`](observacoes.md) | O que cada ferramenta da esteira encontrou e como cada achado foi tratado. |
| [`evidencias/`](evidencias/) | Capturas das execuções da esteira e da aprovação de produção. |
| [`../deploy/README.md`](../deploy/README.md) | Deploy manual fora da esteira: variáveis de ambiente, migrations, seeds e verificação. |
| [`../scripts/README.md`](../scripts/README.md) | Rotinas agendadas (preços, câmbio, ciclo de vida, expurgo), utilitários e testes ponta a ponta. |

## Planos, histórico e exemplos

| Pasta | Conteúdo |
|---|---|
| [`planos/`](planos/README.md) | Um plano por assunto, com diagnóstico, decisões e desenho. O índice separa o que está em aberto do que já foi entregue; a fila de prioridades está em [`PROXIMAS_EXECUCOES.md`](planos/PROXIMAS_EXECUCOES.md). |
| [`historico/`](historico/) | Auditorias ponta a ponta e registros de entregas. Valem como evidência da época, não como referência do estado atual. |
| [`exemplos/`](exemplos/) | Payloads de exemplo e os JSON Schemas da entrada e da saída do LLM. |

## Regras de manutenção

- **Atualize junto com o código.** Se o pull request muda o contrato de uma rota, ele
  atualiza o arquivo em [`endpoints/`](endpoints/) na mesma branch.
- **[`architecture.md`](architecture.md) e [`api-conventions.md`](api-conventions.md) são
  estáveis.** Não abra exceção pontual: ou a convenção muda para todos, ou o caso vira um
  documento próprio com a justificativa.
- **Prefira exemplos reais**, anonimizados, a descrições em prosa.
- **Não duplique.** Uma regra vive em um lugar e os outros documentos apontam para ela.
- **Decisões em tabela**, com o que foi decidido, por quê e a alternativa rejeitada.

## Convenções de escrita

- Documentos em português; termos técnicos consagrados (`endpoint`, `payload`, `commit`)
  ficam em inglês.
- Títulos semânticos (`##` para seções, `###` para subseções).
- Referências ao código sempre por caminho relativo: `[símbolo](../app/caminho/arquivo.py)`.
- Proibições em lista, cada uma com o motivo.
