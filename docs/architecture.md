# Architecture

Regras técnicas inegociáveis e estrutura de pastas do backend.

> **Audiência:** dev que vai escrever código no repo, agente de IA que vai
> propor mudanças estruturais. Leia antes de qualquer mudança que cruze
> fronteira de camada.

## Stack (versões mínimas)

| Camada | Tecnologia | Versão |
|---|---|---|
| Linguagem | Python | **3.12** (a imagem usa `python:3.12-slim`) |
| Framework HTTP | FastAPI | 0.111 |
| ASGI server (dev) | Uvicorn | 0.30 |
| ASGI server (prod) | Uvicorn (um processo por pod; escala por réplica) | 0.30+ |
| ORM | SQLAlchemy async | 2.0 |
| Migrations | Alembic | 1.13 |
| Driver PG | asyncpg | 0.29 |
| Validação HTTP | Pydantic v2 | 2.7+ |
| Validação DataFrame | Pandera | 0.20 |
| DataFrame engine | Pandas | 2.2 |
| Auth | PyJWT[crypto] (Supabase JWKS) | 2.8 |
| Logs | structlog | 24.1 |
| Jobs em segundo plano | FastAPI `BackgroundTasks` (worker com fila proposto em [`PLANO_WORKERS.md`](planos/PLANO_WORKERS.md)) | — |
| Database | PostgreSQL | **16** (local em contêiner com podman; dev e produção no cluster) |
| Test runner | pytest + pytest-asyncio | 8 / 0.23 |

> O `pyproject.toml` exige `python_requires = ">=3.12"`. Setup local em
> [`dev-setup.md`](dev-setup.md).

## Clean Architecture — regra de dependência

**Sentido único:**

```
api/  +  infrastructure/   →   use_cases/   →   domain/
```

- [`domain/`](../app/domain/) é **puro**: zero imports de FastAPI, SQLAlchemy
  ou Pydantic (exceto Value Objects internos). Define entidades, VOs (`Money`,
  `CloudProvider`) e interfaces (`I*Repository`).
  - **Entidades de análise:** `BuildingEnriched`, `UnmappedBillingLine`,
    `WorkloadPool` (`PoolKey`, `PoolCapacity`, `PoolCosts`, `AuxiliaryCosts`),
    `AnalysisJob`.
  - **Entidades de catálogo:** `CloudSku`, `ServiceOntology`.
  - **Interface LLM:** `ILLMClient` — abstrato para `ClaudeLLMClient` (produção),
    `NvidiaLLMClient` (reserva do develop), `MockLLMClient` (testes) e os legados
    de teste `GeminiLLMClient` e `OpenRouterLLMClient`
    (ver [`configuracao-de-ambiente.md`](configuracao-de-ambiente.md)).
- [`use_cases/`](../app/use_cases/) orquestra regras de negócio. Recebe deps
  via DI no `__init__`, **nunca instancia ORM/SDK direto**. Input em dataclass
  frozen (`UploadBillingFileInput`).
- [`infrastructure/repositories/`](../app/infrastructure/repositories/)
  implementa as interfaces `I*Repository`. Pattern `Pg<Entity>Repository(session)`.
- [`infrastructure/file_ingestion/parsers/`](../app/infrastructure/file_ingestion/parsers/)
  implementa um parser por provedor herdando de `BaseParser`. Detecção é
  **por conteúdo**, não extensão. Adicionar nova cloud = novo parser + entrada
  em `detector.PARSERS`. Ver [`parsers.md`](parsers.md).
- [`infrastructure/cloud_clients/`](../app/infrastructure/) (DIFERIDO no MVP)
  implementará `IBillingClient` por provedor — reativar pós-MVP junto com
  a fila de jobs ([`PLANO_WORKERS.md`](planos/PLANO_WORKERS.md)) e as credenciais cifradas com Fernet.
- [`schemas/`](../app/schemas/) (Pydantic) é a **borda HTTP** — **nunca** cruza
  para `domain/`; conversão acontece no use case ou na rota.
- [`api/deps.py`](../app/api/deps.py) monta os use cases via
  `Annotated[..., Depends(...)]` e expõe `DbSession`, `UploadBillingFileUC`,
  etc. Rotas declaram `use_case: UploadBillingFileUC` direto.

## Estrutura de pastas (canônica)

```
app/
├── api/
│   ├── deps.py             # DI: DbSession, CurrentUser, *UC types
│   └── v1/
│       ├── router.py       # prefixo /v1; inclui todos os routers
│       └── routes/         # um arquivo por recurso (billing, analyses, inventories,
│                           #   terraform, agent, institutions, curadoria, reports, health...)
├── core/
│   ├── config.py           # pydantic-settings (lê .env.dev)
│   ├── security.py         # verify_jwt (Supabase JWKS, RS256)
│   ├── exceptions.py       # DomainError + subclasses
│   └── logging.py          # structlog JSON
├── domain/                 # PURO — zero framework imports
│   ├── entities/           # BillingReport, BillingItem, CloudSku,
│   │                       #   WorkloadPool/FamilyPool, CloudPricePoint
│   ├── value_objects/      # Money, CloudProvider, BillingRecord
│   ├── services/           # ── Precision Engine v3 (todos puros, sem I/O) ──
│   │   ├── currency.py            # FxRate, convert — FX antes de qualquer delta
│   │   ├── sku_normalization.py   # match_key, squash_key (AmazonRDS == Amazon RDS)
│   │   ├── sku_matcher.py         # Matching Ladder L0–L5 + extract_family
│   │   ├── instance_shape.py      # AWS: instance-hours → vCPU/RAM (por shape)
│   │   ├── azure_shape.py         # Azure: armSkuName → vCPU/RAM
│   │   ├── pool_aggregation.py    # agrega por família ANTES do matching
│   │   ├── equivalence_matcher.py # packing por custo total + preço real
│   │   ├── category_calculator.py # não-compute por razão de taxa
│   │   ├── migration_expectation.py # classe 6R (rehost/replatform/refactor)
│   │   ├── provider_consolidation.py # roll-up + recomendação determinística
│   │   └── reconciliation.py      # a análise auditando a si mesma
│   └── repositories/       # I*Repository (billing, sku, exchange_rate, price_point)
├── use_cases/
│   ├── billing/            # upload, ingest, status, list_reports, list_items
│   ├── analysis/           # build_billing_enriched, build_migration_context,
│   │                       #   run_analysis_pipeline, backend_authority
│   └── catalog/            # sync_cloud_prices, sync_gcp_catalog
├── infrastructure/
│   ├── database/
│   │   ├── base.py         # DeclarativeBase
│   │   ├── session.py      # get_db_session, get_sessionmaker
│   │   ├── models/         # ORM (billing_reports, billing_items)
│   │   └── migrations/     # Alembic
│   ├── repositories/       # Pg* implementations
│   ├── pricing/            # clients de preço oficial (offline, nunca no
│   │                       #   caminho crítico): azure_price_client,
│   │                       #   oci_price_client, category_rate_client
│   ├── llm/                # orchestrator + clients (claude, nvidia, mock; gemini e openrouter legados)
│   └── file_ingestion/
│       ├── base_parser.py
│       ├── detector.py     # detect_parser por conteúdo
│       ├── normalizer.py   # df → items, deduplicate
│       ├── validator.py    # Pandera BillingNormalizedSchema
│       ├── loaders.py      # read_tabular, is_xlsx
│       └── parsers/        # aws_parser, aws_cost_explorer_parser, azure, gcp, oci
├── schemas/                # Pydantic — borda HTTP
│   ├── auth.py             # UserClaims
│   └── billing.py          # *Request / *Response
├── main.py                 # create_app() + CORS + lifespan
└── tests/
    ├── unit/               # rápidos, sem I/O
    ├── integration/        # pipeline inteira sobre CSVs reais versionados (gates).
    │                       #   Pulam sem Postgres; no CI um skip é FALHA
    └── fixtures/
```

**Regra de dependência dos serviços novos:** todos os `domain/services/` acima são
funções/dataclasses puras — recebem dados e devolvem dados. Quem faz I/O é o use
case, que os injeta. É o que permite testá-los sem banco e sem LLM.

Pós-MVP, ressuscitar `infrastructure/cloud_clients/<provider>/`. Para os jobs em
segundo plano, o caminho proposto é o worker com fila no Postgres
([`PLANO_WORKERS.md`](planos/PLANO_WORKERS.md)).

## Banco de dados

- `get_db_session()` em [`infrastructure/database/session.py`](../app/infrastructure/database/session.py)
  é a **única forma autorizada** de obter `AsyncSession`. Commit no sucesso,
  rollback na exceção, close no finally. `pool_size=10`, `expire_on_commit=False`.
- Background tasks usam `get_sessionmaker()` (a session do request já fechou
  quando a task roda).
- **Tipos obrigatórios:** `UUID` PK, `JSONB` para payloads brutos,
  **`NUMERIC(18,6)`** para todo valor monetário. **Nunca `FLOAT`** em
  monetários.
- **`vcpus` e `ram_gb`** no `cloud_sku_catalog` usam `NUMERIC(6,2)` e
  `NUMERIC(8,2)`, com índice composto `(provider, service_type, vcpus, ram_gb)`
  para queries de matching ge >=.
- Modelos SQLAlchemy herdam de `Base` ([`infrastructure/database/base.py`](../app/infrastructure/database/base.py)).
  Para Alembic detectar mudanças, todo modelo novo precisa ser importado em
  [`infrastructure/database/models/__init__.py`](../app/infrastructure/database/models/__init__.py).
- DDL detalhado: [`data-model.md`](data-model.md).

## Autenticação

- Supabase emite JWT; backend só **valida** via [`app/core/security.py`](../app/core/security.py)
  (`PyJWKClient` com cache JWKS).
- Algoritmo `RS256`, audience `authenticated`.
- Claims usadas: `sub` (= `user_id` UUID), `email`, `role`.
- Backend **nunca emite token**, **nunca armazena senha**, **nunca toca refresh
  token**.
- **Dev bypass:** `AUTH_ENABLED=false` no `.env.dev` aceita qualquer request
  como usuário sintético `00000000-0000-0000-0000-000000000001`. Hard-blocked
  em produção (`get_current_user` retorna 500 se `is_production` e
  `auth_enabled=False`).

## CORS

- `allow_origins=["*"]` **proibido em qualquer ambiente**. `create_app()`
  levanta `RuntimeError` se detectar `*`.
- `allow_credentials=True` obrigatório (cookies SSR do Supabase).
- Headers permitidos: `Authorization`, `Content-Type`, `X-Request-ID`.
- Headers expostos: `X-Request-ID`.

## API REST

- Versionamento por path: `/v1/...`. Próxima quebra → `/v2`.
- Coleções em **kebab-case plural**: `/v1/billing-files`, `/v1/cloud-credentials`.
- Verbo HTTP expressa ação — **nunca verbo na URL** (`/createBillingFile`
  proibido).
- Resposta sempre tipada via `response_model=<Schema>Response`.
- Contratos detalhados: [`api-conventions.md`](api-conventions.md) e
  [`endpoints/billing.md`](endpoints/billing.md).

## Mensageria

- **MVP:** FastAPI `BackgroundTasks`. A task cria sua própria `AsyncSession`
  via `get_sessionmaker()`.
- **Proposta atual:** worker separado com fila no próprio Postgres, sem broker novo.
  Desenho, comparação com Celery e etapas em
  [`PLANO_WORKERS.md`](planos/PLANO_WORKERS.md).
- **Alternativa registrada:** Celery + RabbitMQ AMQP. DLX nativa por queue
  (`billing.ingest` → `billing.ingest.dlq`). Tasks idempotentes,
  `acks_late=True`, retry com backoff exponencial.
- **POO + interface**: cada provedor herda `IBillingClient` e implementa o SDK
  específico (ver [`product.md`](product.md#módulo-1--extração-de-billing-fase-1-mvp)).
- **Evolução futura:** Kafka **quando** auditoria com replay/fan-out for
  requisito real — afeta só `infrastructure/messaging/`.

## Convenções de nomenclatura

| Item | Convenção |
|---|---|
| Arquivos / módulos / funções / vars | `snake_case` |
| Classes | `PascalCase` |
| Interfaces (Protocol/ABC) | `PascalCase` com prefixo `I` (`IBillingRepository`) |
| Constantes, env vars | `SCREAMING_SNAKE_CASE` |
| Use Cases | `<Verbo>UseCase` (`UploadBillingFileUseCase`) |
| Schemas | `<Acao>Request` / `<Recurso>Response` |
| Value Objects | `PascalCase` sem sufixo (`Money`, `CloudProvider`) |
| Migrations | verbo descritivo em `snake_case` (`add_billing_reports_table`) |
| Testes | `test_<comportamento_esperado_em_linguagem_clara>` |

## Qualidade

- **Ruff** (lint + format) — config em [`pyproject.toml`](../pyproject.toml).
- **mypy strict** configurado no `pyproject.toml` (rodar local; a esteira não roda).
- **Cobertura ≥ 80%** em `domain/` e `use_cases/` é a meta; a esteira roda os testes
  com `--no-cov` e não mede.
- **EquivalenceMatcher** (domain service) com 100% de cobertura — testes unitários
  em `app/tests/unit/domain/services/`.
- **TDD obrigatório** para: cálculo de billing, equivalências cross-cloud,
  regras de recomendação, normalização de payloads.
- **Test-after** aceitável para: CRUD, configs, wrappers de SDK (mockados).

## Segurança / Secrets

- **Gitleaks** no pre-commit e na esteira bloqueia credencial no código — **nunca**
  bypassar com `--no-verify`.
- `.env*` no `.gitignore` raiz; nunca commitar.
- Produção: as variáveis vêm de Secrets do Kubernetes, cifrados com SOPS no
  repositório de infraestrutura.
- `SUPABASE_SERVICE_ROLE_KEY` apenas backend; `SUPABASE_ANON_KEY` pode ser
  pública.
- `DOCS_ENABLED` liga ou desliga `/docs`, `/redoc` e `/openapi.json` (ligado por
  padrão em todos os ambientes; o time do agente consome o contrato daqui).
- Logs JSON via structlog com `X-Request-ID` para correlação.

## Docker

- Multi-stage ([`Dockerfile`](../Dockerfile)): `builder` (dependências) → `terraform`
  (binário e mirror offline dos providers) → `runtime`.
- Base: `python:3.12-slim`. **Nunca `alpine`** — `musl libc` quebra `asyncpg`.
- Layer cache: `COPY requirements.txt` antes do código.
- A imagem leva `app/`, `alembic.ini` e `scripts/` (as rotinas agendadas rodam com
  a mesma imagem).
- Usuário sem privilégio, UID **10001**.
- Comando: `uvicorn app.main:app --host 0.0.0.0 --port 8000`, um processo por pod.
- PostgreSQL local roda em contêiner (podman); dev e produção usam o do cluster.

## CI/CD

Esteira em [`.github/workflows/devsecops.yml`](../.github/workflows/devsecops.yml),
em push e PR para `develop` e `main`:

1. Segredos (Gitleaks)
2. SAST (Semgrep)
3. Build, `pip-audit` informativo, Ruff bloqueante (`ruff check app scripts`) e
   testes unitários; 3b. testes de integração contra Postgres 16 com migrations e seeds
4. SCA (Trivy no filesystem, gate HIGH/CRITICAL)
5. Build da imagem, push no GHCR e assinatura Cosign keyless
6. Scan da imagem (Trivy)
7. Homologação com DAST (ZAP), ambiente `staging`
8. Aprovação manual e produção (só em push na `main`): cria a tag `main-<timestamp>-<sha>`
   que o Flux do cluster acompanha

Dev (`api-dev.oneshift.com.br`) acompanha as imagens da `develop`; produção
(`api.oneshift.com.br`), as tags da `main`. A troca de versão é feita pelo Flux,
sem Blue/Green.

## Proibições absolutas

Estas levantam exceção no review automaticamente. Sem discussão.

- ❌ Acessar ORM/SDK em `domain/`.
- ❌ Importar Pydantic schema em `domain/`.
- ❌ Instanciar `AsyncSession` fora de `get_db_session()`.
- ❌ `allow_origins=["*"]` no CORS.
- ❌ Verbo na URL REST.
- ❌ Commit em `main` / `develop` direto (pre-commit `no-commit-to-branch`
  bloqueia).
- ❌ Hardcoded secret no código.
- ❌ Container rodando como root.
- ❌ Imagem base `alpine` para Python.
- ❌ Bypass de pre-commit (`--no-verify`).
- ❌ `float` em qualquer cálculo monetário.
- ❌ LLM calculando — só narrando.

## Por que estas regras existem (não-óbvio)

Pensado para o leitor que quer ignorar uma regra "porque a vida é curta":

| Regra | Consequência de violar |
|---|---|
| Sem `float` em monetário | 1369.5165 vira `1369.5164999999999` após N somas → relatório de CFO com US$ a menos. |
| Sem `AsyncSession` fora do DI | Vazamento de conexão no pool + race conditions no event loop → API trava em produção sob carga. |
| Sem Pydantic em `domain/` | Acopla regra de negócio ao DTO HTTP → trocar response model quebra cálculo de score. |
| Sem `allow_origins=["*"]` | Permite qualquer site fazer request com cookies do usuário → CSRF + exfiltração de billing. |
| Sem `alpine` Python | `musl libc` quebra `asyncpg` em runtime no container, com erro críptico que custa 4h pra debugar. |
| LLM não calcula | LLM mente com confiança em aritmética; CFO toma decisão de US$ 100k baseada em soma errada. |

## Documentação relacionada

- [`product.md`](product.md) — visão de produto, 5 módulos, glossário.
- [`data-model.md`](data-model.md) — DDL, schema canônico, raw_payload conventions.
- [`parsers.md`](parsers.md) — guia por provider + como adicionar nova cloud.
- [`api-conventions.md`](api-conventions.md) — contratos transversais.
- [`endpoints/billing.md`](endpoints/billing.md) — catálogo F1.
- [`dev-setup.md`](dev-setup.md) — rodar local.
