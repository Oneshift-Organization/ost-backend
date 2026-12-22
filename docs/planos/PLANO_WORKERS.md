# PLANO_WORKERS — tirar os jobs do processo da API

> **Estado (21/12/2026):** proposta, nada construído. A decisão de 18/05 (mensageria
> diferida, `BackgroundTasks` no MVP) segue valendo até este plano ser aprovado.
> Cobre duas frentes: as rotinas agendadas (`scripts/`) e os jobs que a API dispara
> (ingestão, inventário, análise, Terraform).

## 1. A ideia, em uma frase

A API só **aceita** o trabalho e responde 202; quem **executa** é um processo
separado (o worker), que pode reiniciar, escalar e falhar sem derrubar nem travar a
API, e as rotinas de preço e câmbio rodam sozinhas no horário, sem alguém lembrar.

## 2. Como funciona hoje

### 2.1 Jobs disparados pela API

Cinco rotas criam a linha do job, respondem 202 e agendam a execução em
`BackgroundTasks`, no mesmo processo do uvicorn que atende as requisições:

| rota | função executada | tabela de status | sinal de vida | varredura de travados |
|---|---|---|---|---|
| `POST /v1/billing-files` | `_run_ingest_isolated` (`routes/billing.py`) | `billing_reports` (`queued → processing → done/failed`) | não | **não** |
| `POST /v1/inventories` | `_processar_isolado` (`routes/inventory.py`) | `inventories` (mesmo ciclo) | não | **não** |
| `POST /v1/analyses/start/{report_id}` | `_run_analysis_pipeline` (`routes/analysis.py`) | `analysis_jobs` (`PENDING → PROCESSING → ...`) | sim | sim |
| `POST /v1/analyses/legacy/start/{report_id}` | `_run_legacy_analysis_pipeline` | `analysis_jobs` | sim | sim |
| `POST /v1/terraform-generations` | `_executar_geracao` (`routes/terraform.py`) | `terraform_generation_jobs` | sim | sim |

O que já existe e o worker aproveita:

- **Status no banco.** Todo job já é uma linha com estado; o front acompanha por
  polling. A fila não precisa de um canal de resposta.
- **Sinal de vida** (`infrastructure/database/sinal_de_vida.py`): a análise e o
  Terraform gravam `updated_at` periodicamente; sem sinal por
  `JOB_SEM_SINAL_MINUTES` (3), a varredura encerra o job.
- **Varredura** (`main.py`, no `lifespan`): no startup e a cada 60 s encerra análise
  e Terraform travados e expurga snapshots do agente vencidos.
- **Idempotência da análise**: índice único parcial impede dois jobs ativos para o
  mesmo report.

### 2.2 Rotinas agendadas

`sync_prices.py`, `sync_fx.py`, `recalcular_ciclo_de_vida.py` e
`expurgar_analises.py` são scripts de linha de comando (ver
[`scripts/README.md`](../../scripts/README.md)). Hoje rodam à mão; o agendamento no
cluster é o item 23 (M2) da [fila](PROXIMAS_EXECUCOES.md) e não foi feito. O câmbio
do develop ficou parado em 14/10 por isso (item 31).

## 3. Problemas que isso causa

1. **Restart mata o job.** Deploy, OOM ou escala para baixo encerram o processo no
   meio da execução. Análise e Terraform têm o sinal de vida e a varredura, então o
   usuário vê FAILED em até 3 minutos e reanalisa (item 26). Ingestão e inventário
   ficavam em `processing` para sempre; a W1 (no hotfix) os encerra pela varredura
   depois de 30 minutos, sem sinal de vida.
2. **O job disputa a CPU da API.** Parsing de CSV, Pandas, empacotamento e
   `terraform fmt` rodam no mesmo processo que responde às requisições. O Terraform
   e a normalização do inventário já precisaram de `asyncio.to_thread` para não
   segurar o event loop; o parsing do billing (`detect_and_parse`, Pandas) ainda é
   chamado direto e segura o loop enquanto roda.
3. **Não escala separado.** Para ter mais análises em paralelo é preciso mais réplicas
   da API inteira, e a memória de um job grande conta no limite do pod da API.
4. **Sem nova tentativa.** Falha transitória (LLM com 429, banco reiniciando) vira
   FAILED na hora; o usuário refaz à mão.
5. **O arquivo enviado fica no disco do pod.** Billing vai para um
   `NamedTemporaryFile`, inventário para um `mkdtemp`. Funciona porque quem lê é o
   mesmo processo. Qualquer worker separado precisa achar o arquivo em outro lugar:
   este é o ponto que mais muda o desenho (§5.3).
6. **Rotinas sem agendamento.** Preço e câmbio envelhecem até alguém rodar o script.
   A imagem não levava a pasta `scripts/`, então um CronJob não teria o que rodar;
   o hotfix passa a copiá-la.
7. **Restos do desenho antigo.** `celery` e `kombu` estavam no `requirements.txt` sem
   nenhum uso no código (removidos no hotfix), e o `CLAUDE.md` citava um módulo
   `app.infrastructure.messaging` que não existe. As funções executadas moram nos
   arquivos de rota (`api/`), então um worker teria que importar a camada HTTP.

## 4. Opções para a fila

| | **A. Fila no Postgres** (recomendada) | **B. Celery + RabbitMQ** (a da arquitetura) | C. Só CronJob, sem fila |
|---|---|---|---|
| Infra nova | nenhuma | RabbitMQ no cluster, com volume, usuário, monitoração | nenhuma |
| Como o worker pega o job | `SELECT ... FOR UPDATE SKIP LOCKED` numa tabela de fila | mensagem na fila; `acks_late`, DLQ por fila | — |
| Estado do job | o mesmo banco, na mesma transação da criação | duplicado: mensagem na fila e status no banco, podem divergir | — |
| Job criado e mensagem perdida | impossível: job e fila são a mesma escrita | possível (commit ok, publish falha) sem outbox | — |
| Nova tentativa | coluna `tentativas` + `disponivel_em` com backoff | nativa | — |
| Volume que aguenta | milhares de jobs por minuto; o nosso é dezenas por dia | muito maior | — |
| Async | o worker é `asyncio`, reaproveita sessão e repositórios assíncronos | Celery é síncrono: cada task precisa de `asyncio.run` e de um engine próprio por processo | — |
| Resolve os itens do §3 | todos | todos | só o 6 |

**Recomendação: A.** O volume é pequeno, o estado já mora no Postgres, a equipe que
vai manter não precisa operar um broker, e a garantia "job criado = job na fila" sai
de graça. Celery passa a fazer sentido com fan-out, muitos consumidores de tipos
diferentes ou volume muito maior; nesse caso a troca fica toda em
`infrastructure/fila/` (§5.2), sem mexer nos use cases. A arquitetura já previa
isso para o Kafka; a mesma fronteira serve aqui.

Bibliotecas que fazem A prontas para asyncio (Procrastinate, por exemplo) são uma
alternativa à implementação própria. A própria cabe em ~200 linhas e não traz
dependência; a decisão fica para o W3, depois de testar as duas no ambiente local.

## 5. Desenho

### 5.1 Processos

Mesma imagem Docker, comandos diferentes:

| processo | comando | réplicas |
|---|---|---|
| API | `uvicorn app.main:app` (como hoje) | conforme o tráfego |
| worker | `python -m app.worker` | 1 para começar; escala pelo tamanho da fila |
| rotinas | CronJob: `python scripts/sync_prices.py`, etc. | — |

O worker não sobe HTTP. Tem um laço que pega o próximo job, executa com sinal de
vida, grava o resultado e repete; `SIGTERM` faz parar de pegar job novo e esperar o
atual até o `terminationGracePeriodSeconds`.

### 5.2 Fila

Tabela nova `fila_de_jobs`:

| coluna | para quê |
|---|---|
| `id`, `tipo` (`ingestao`, `inventario`, `analise`, `analise_legada`, `terraform`) | qual executor chamar |
| `ref_id` | id na tabela de status do tipo (report, inventário, job, geração) |
| `argumentos` (JSONB) | o que hoje vai em `add_task(...)`: `decision_context`, `nova_narrativa`, entrada do Terraform |
| `estado` (`pendente`, `executando`, `feito`, `falhou`) | controle da fila; o status que o front lê continua na tabela do tipo |
| `tentativas`, `max_tentativas`, `disponivel_em` | nova tentativa com backoff |
| `pego_em`, `sinal_em`, `pego_por` | sinal de vida e diagnóstico |
| `erro` | último erro, curto |

- Interface `IFilaDeJobs` em `domain/repositories/` (`enfileirar`, `pegar_proximo`,
  `concluir`, `falhar`), implementação `PgFilaDeJobs` em `infrastructure/fila/`.
- `enfileirar` roda **na mesma transação** que cria a linha de status. Ou os dois
  existem, ou nenhum.
- `pegar_proximo`: `UPDATE ... WHERE id = (SELECT id ... WHERE estado='pendente' AND
  disponivel_em <= now() ORDER BY id FOR UPDATE SKIP LOCKED LIMIT 1) RETURNING *`.
- `LISTEN/NOTIFY` acorda o worker na hora; sem ele, o laço consulta a cada 2 s.

### 5.3 Arquivos enviados

O worker não enxerga o disco do pod da API. Três caminhos:

| | prós | contras |
|---|---|---|
| **Banco** (`arquivos_de_entrada`, `BYTEA`, apagado ao fim do job) — recomendado para começar | nenhuma infra nova; a transação cobre arquivo e job | limite de 50 MB por arquivo (`MAX_UPLOAD_SIZE_MB`) e até 20 por inventário enchem o WAL; exige expurgo |
| Object Storage (OCI) | feito para isso; guarda o original para reprocessar | bucket, credencial e ciclo de vida novos; mais um ponto de falha |
| Volume compartilhado (RWX) | código quase igual ao de hoje | RWX no OKE depende de File Storage; acopla pods ao volume |

Recomendação: banco agora, com o acesso atrás de uma interface
(`IArmazenamentoDeArquivos`), e Object Storage quando o volume ou a vontade de
guardar o original justificar. A troca fica numa classe.

### 5.4 Executores fora da camada HTTP

As cinco funções saem de `api/v1/routes/*.py` para
`app/infrastructure/jobs/<tipo>.py`, cada uma com assinatura
`async def executar(ref_id, argumentos, sessionmaker) -> None`. O corpo não muda:
sessão própria, sinal de vida, FAILED em transação nova. A rota passa a chamar
`fila.enfileirar(...)` no lugar de `background.add_task(...)`.

### 5.5 Varredura

Sai do `lifespan` da API e vai para o worker (ou para um CronJob a cada minuto), e
passa a cobrir ingestão e inventário. Job com `sinal_em` vencido volta para
`pendente` se ainda tem tentativa, ou vira `falhou` e grava FAILED na tabela de
status, com a mesma mensagem de hoje ("interrompida por reinício; refaça").

### 5.6 Nova tentativa: o que pode e o que não pode

| tipo | repetir é seguro? | por quê |
|---|---|---|
| ingestão | sim | `delete_by_report` + INSERT já é idempotente |
| inventário | sim | normalização reescreve o que é do inventário |
| análise | sim, com cuidado | o resultado é gravado por `job_id`; o LLM pode ser cobrado duas vezes. Repetir só em erro transitório (timeout, 429, conexão), nunca em erro de regra |
| Terraform | sim | gera de novo o mesmo pacote |
| snapshot do agente / envio | fora deste plano | já é idempotente pelo conteúdo e não roda em segundo plano |

`max_tentativas` padrão 3, backoff 30 s, 2 min, 10 min.

### 5.7 Rotinas agendadas

CronJobs no repositório de infraestrutura, mesma imagem, sem fila:

| script | horário sugerido (UTC) | observação |
|---|---|---|
| `sync_fx.py` | 06:00 | BCE publica por volta das 15:00 CET do dia anterior |
| `sync_prices.py --providers aws,gcp,azure,oci,categories-live` | 06:30 | já protege contra coleta parcial e recalcula o ciclo de vida ao fim |
| `recalcular_ciclo_de_vida.py` | 07:30 | redundante com o fim do `sync_prices`; fica para o dia em que o sync falhar |
| `expurgar_analises.py --confirmar` | 08:00 | só depois de uma semana rodando sem `--confirmar` e conferindo o log |

`concurrencyPolicy: Forbid` em todos (dois syncs de preço ao mesmo tempo disputam as
mesmas linhas) e `failedJobsHistoryLimit` para ver a falha.

## 6. Etapas

Cada etapa vai num PR separado e deixa o sistema funcionando. A flag
`JOBS_NO_WORKER` (padrão `false`) escolhe entre `BackgroundTasks` e fila até o fim do
W5; com ela desligada, nada muda.

| etapa | o que entra | depende de |
|---|---|---|
| **W0** | CronJobs das rotinas (§5.7), no repositório de infraestrutura. Fecha o item 23 da fila | nada; pode ir antes de tudo |
| **W1** | Varredura para ingestão e inventário, ainda com `BackgroundTasks`. Fecha o buraco do §3.1 sem esperar o worker. **Feito no hotfix, aguardando merge**: `_expirar_envios_travados` em `app/main.py`, limite `INGESTION_JOB_TIMEOUT_MINUTES` (30) | nada |
| **W2** | Executores movidos para `infrastructure/jobs/` (§5.4), sem mudar comportamento (a remoção de `celery`/`kombu` já foi no hotfix) | nada |
| **W3** | Tabela `fila_de_jobs`, `IFilaDeJobs`, `PgFilaDeJobs`, `app/worker.py`; decisão entre implementação própria e biblioteca | W2 |
| **W4** | Arquivos no banco (§5.3) e rotas de billing e inventário enfileirando atrás da flag | W3 |
| **W5** | Análise e Terraform enfileirando atrás da flag; varredura migra para o worker | W3 |
| **W6** | Deployment do worker no infra; flag ligada no develop, uma semana de observação, depois produção | W4, W5 |
| **W7** | Remover `BackgroundTasks` e a flag; atualizar `architecture.md`, `billing-ingestion-pipeline.md`, `deploy/README.md` | W6 |

## 7. Impacto

| onde | muda? | detalhe |
|---|---|---|
| contrato da API | não | mesmas rotas, mesmo 202, mesmos status e campos |
| front | não | continua no polling. Um job pode ficar `queued`/`PENDING` por alguns segundos a mais enquanto espera o worker, o que a tela já trata |
| números da análise | não | os use cases são os mesmos; o worker só muda quem chama |
| agente (MCP) | não | snapshot e envio não passam pela fila |
| banco | sim | duas tabelas novas (`fila_de_jobs`, `arquivos_de_entrada`) e uma migration; nenhuma coluna existente muda |
| infra | sim | um Deployment novo (worker) e quatro CronJobs, no repositório de infraestrutura |
| custo | pequeno | um pod a mais; a API pode ter limite de memória menor porque não processa mais |
| testes | sim | testes de rota que hoje fazem `monkeypatch` da função de background passam a conferir a fila; testes de integração ganham um passo que roda o worker uma vez (`--uma-vez`) |
| desenvolvimento local | sim | dois comandos (`uvicorn` e `python -m app.worker`), ou a flag desligada para o fluxo de hoje |

## 8. Riscos

- **Worker parado e fila crescendo sem ninguém ver.** Expor a idade do job pendente
  mais antigo (log estruturado a cada minuto; métrica quando houver Prometheus) e
  alertar acima de 5 minutos.
- **Arquivos grandes no banco.** Medir o WAL com o maior billing real antes de ligar
  em produção; se pesar, antecipar o Object Storage.
- **LLM cobrado duas vezes** numa nova tentativa da análise. Repetir só erro
  transitório (§5.6) e registrar a tentativa no log com o `job_id`.
- **Deploy com versões misturadas.** API nova enfileira um tipo que o worker antigo
  não conhece: o worker deixa o job `pendente` em vez de falhar, e o deploy sobe o
  worker antes da API.

## 9. Fora deste plano

- Kafka e fan-out para outros consumidores.
- Coleta automática de billing e inventário pelas APIs das nuvens (`cloud_clients`,
  item 25 / M6). Quando vier, cada coleta vira um tipo novo na mesma fila.
- Prioridade entre usuários e limite de jobs por usuário.
