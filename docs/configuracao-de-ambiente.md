# Configuração de ambiente e código legado de teste

Todas as variáveis de ambiente do backend são lidas em um único lugar,
[`app/core/config.py`](../app/core/config.py). O nome do campo, em maiúsculas, é
o nome da variável. Este documento diz **o que precisa estar definido para a API
funcionar corretamente no ar** e separa o que é só de desenvolvimento, teste ou
legado.

Resumo em uma linha: em produção a análise usa a **Anthropic**, com
`APP_ENV=production` e `AUTH_ENABLED=true`. Gemini, OpenRouter, NVIDIA e `mock`
são caminhos de teste e não devem ser ligados no ar.

## 1. Produção: obrigatórias

Sem qualquer uma destas a API não sobe, não autentica ou não analisa.

| Variável | Valor em produção | Por quê |
|---|---|---|
| `APP_ENV` | `production` | Trava o bypass de autenticação. Com outro valor, `AUTH_ENABLED=false` passaria a valer. |
| `AUTH_ENABLED` | `true` | Valida o JWT do Supabase em toda rota. Em produção o bypass é recusado mesmo se a variável vier `false`. |
| `DATABASE_URL` | `postgresql+asyncpg://<usuario>:<senha>@<host>:5432/<banco>` | PostgreSQL 15+ (as tabelas do snapshot do agente exigem). O driver precisa ser `asyncpg`. |
| `SUPABASE_URL` | `https://<projeto>.supabase.co` | De onde vêm as chaves públicas (JWKS) para validar o JWT. |
| `SUPABASE_SERVICE_ROLE_KEY` | chave do painel do Supabase | Usada só na exclusão de conta (`DELETE /v1/account`), que apaga o usuário no Supabase. Sem ela, essa rota falha. |
| `LLM_PROVIDER` | `anthropic` | O padrão do código também é `anthropic`, mas defina explicitamente. |
| `ANTHROPIC_API_KEY` | chave da Anthropic | Sem ela toda análise falha. |
| `CORS_ORIGINS` | `["https://<dominio-do-front>"]` | Lista JSON com os domínios do front de produção. Sem a variável, vale o padrão do código, que inclui `http://localhost:3000` e o domínio de dev. `*` é proibido. |
| `GCP_BILLING_API_KEY` | API key de projeto GCP com a Cloud Billing API habilitada | Usada pelo `scripts/sync_prices.py` para atualizar os preços do GCP. Sem ela o GCP fica sem preço novo; as outras nuvens não precisam de chave. |

## 2. Produção: interruptores de funcionalidade

Com a flag desligada as rotas respondem 404 como se não existissem.

| Variável | Valor em produção | Padrão do código | O que liga |
|---|---|---|---|
| `INVENTORY_ENABLED` | `true` | `false` | `/v1/inventories` (inventário de recursos). Exige as migrations do inventário. |
| `AGENT_SNAPSHOT_ENABLED` | `true` | `false` | `/v1/agent/snapshots` e `/v1/agent/submissions`, usadas pelo MCP. Exige as migrations do snapshot. |
| `AGENT_FLOW_ENABLED` | `true` | `true` | `/v1/agent/analyses/*`, usadas pelo MCP. |
| `TERRAFORM_GENERATION_ENABLED` | `true` | `true` | `/v1/terraform-generations`. |
| `TERRAFORM_VALIDATE_ENABLED` | `true` | `true` | `terraform validate` no pacote gerado. Depende do binário e do cache de providers que o `Dockerfile` coloca na imagem (`TF_CLI_CONFIG_FILE`, já definido na imagem). |
| `DOCS_ENABLED` | `true` ou `false` | `true` | Swagger, ReDoc e `/openapi.json`. O time do MCP consome o contrato daqui; desligue se a superfície da API não puder ser pública. |
| `CURADORES` | e-mails, separados por vírgula | vazio | Quem aprova apelidos de serviço em `/v1/admin/service-name-suggestions`. Vazio: ninguém aprova. |

## 3. Ajustes com padrão seguro

Não precisam ser definidos. Mude só com motivo.

| Variável | Padrão | Função |
|---|---|---|
| `LOG_LEVEL` | `INFO` | `DEBUG` só em desenvolvimento. |
| `ANTHROPIC_MODEL` | `claude-sonnet-4-6` | Modelo usado nas análises. |
| `SUPABASE_JWT_AUDIENCE` | `authenticated` | |
| `SUPABASE_JWKS_JSON` | vazio | JWKS pré-carregado; vazio busca na `SUPABASE_URL`. Útil em CI sem rede. |
| `DB_POOL_SIZE` | `10` | |
| `DB_ECHO` | `false` | `true` imprime todo SQL: só em desenvolvimento. |
| `MAX_UPLOAD_SIZE_MB` | `50` | Por arquivo de billing ou inventário. |
| `INVENTORY_MAX_FILES` | `20` | |
| `AGENT_SNAPSHOT_TTL_HOURS` | `24` | |
| `AGENT_SNAPSHOT_RETENTION_DAYS` | `7` | |
| `TERRAFORM_CLI_TIMEOUT_SECONDS` | `120` | |
| `ANALYSIS_JOB_TIMEOUT_MINUTES` | `10` | Análise parada além disso é encerrada pela varredura. |
| `JOB_HEARTBEAT_SECONDS` | `30` | |
| `JOB_SEM_SINAL_MINUTES` | `3` | |
| `INGESTION_JOB_TIMEOUT_MINUTES` | `30` | Ingestão e inventário parados além disso viram `failed`. |
| `FX_BRL_USD` | `5.70` | Câmbio de reserva quando a tabela `exchange_rates` não tem taxa. O valor certo vem do `scripts/sync_fx.py`; a análise avisa quando usou a reserva. |
| `CURADORIA_USUARIOS_EXCLUIDOS` | vazio | UUIDs de contas de teste cujas faturas não entram na fila de curadoria. |

## 4. Só desenvolvimento e teste: nunca em produção

| Variável / valor | Para que serve | Risco se for ao ar |
|---|---|---|
| `AUTH_ENABLED=false` | Toda requisição vira o usuário `0000…0001`, sem token. | Bloqueado quando `APP_ENV=production`; em qualquer outro `APP_ENV` a API fica aberta. |
| `APP_ENV=development` ou `staging` | Ambiente local, CI e develop. | Libera o bypass acima. |
| `LLM_PROVIDER=mock` | Responde sem chamar modelo nenhum. Usado em testes e análises locais. | A análise sai com texto falso. |
| `LLM_PROVIDER=gemini` | Ver legado, seção 5. | Modelos podem ter sido descontinuados pelo Google. |
| `LLM_PROVIDER=openrouter` | Ver legado, seção 5. | Modelo gratuito, sem garantia de disponibilidade nem de qualidade. |
| `LLM_PROVIDER=nvidia` | Experimento do develop. | |
| `LLM_FALLBACK_PROVIDER=nvidia` + `NVIDIA_*` | Reserva do develop: chamada quando a Anthropic falha. | Em produção fica `none` (padrão). |
| `MCP_PROMPTS_ENABLED=true` + `MCP_URL`, `MCP_TOKEN`, `MCP_TIMEOUT_SECONDS`, `MCP_PROMPT_CACHE_SECONDS`, `MCP_VIABILITY_SCALE` | A análise pela NVIDIA busca os prompts no servidor MCP. Só faz sentido junto com a NVIDIA. | |
| `DB_ECHO=true`, `LOG_LEVEL=DEBUG` | Depuração. | Volume de log e SQL no log. |

## 5. Código legado de teste

Ficou no repositório porque ainda tem testes e não atrapalha o caminho de
produção, mas **não é usado no ar**. Pode ser removido numa limpeza futura.

### Provedores de LLM

| Código | Origem | Situação |
|---|---|---|
| `app/infrastructure/llm/gemini_client.py` + `GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_FALLBACK_MODEL` | Primeiro provedor, usado nos testes iniciais da API (maio/2026). A Anthropic entrou logo depois e virou o provedor de produção. | Teste. Era o padrão do código até 12/2026; agora o padrão é `anthropic`. |
| `app/infrastructure/llm/openrouter_client.py` + `OPENROUTER_API_KEY`, `OPENROUTER_MODEL` | Camada gratuita para desenvolver sem custo. | Teste. |
| `MockLLMClient` (`LLM_PROVIDER=mock`) | Testes automatizados e análises locais. | Teste, mantido de propósito. |
| `app/infrastructure/llm/nvidia_client.py` + `NVIDIA_*`, `MCP_*` | Reserva e experimento de prompts vindos do MCP, ligados só no develop. | Opcional; desligado em produção. |

### Rotas de análise sem consumidor

Nem o front nem o MCP chamam estas rotas. O front usa `POST /v1/analyses/start/{report_id}`
e `GET /v1/analyses/{report_id}/request`; o MCP usa `/v1/agent/*` e
`GET /v1/analyses/{report_id}/request`.

| Rota | O que é |
|---|---|
| `POST /v1/analyses/legacy/start/{report_id}` | Análise no formato antigo de workloads, sem idempotência. |
| `GET /v1/analyses/legacy/{job_id}/agents-payload` | Inspeção do JSON legado (o `job_id` é, na verdade, o id do report). |
| `POST /v1/analyses/direct` | Envia ao LLM um JSON de workloads pronto, síncrono e sem persistência. |
| `GET /v1/analyses/{report_id}/llm-input-preview` | Versão antiga de `/request`, sem as checagens de report pronto e de inventário. |
| `POST /v1/analyses/migration-context` e `GET /v1/analyses/{job_id}/agents-payload` | Contexto de migração calculado na hora, sem LLM. Ferramenta de inspeção. |
| `GET /v1/analyses/by-external-id/{external_id}` | Busca de job pelo id enviado pelo cliente. Sem consumidor hoje. |

Todas respeitam o isolamento por usuário. Antes de remover qualquer uma,
confira se algum consumidor novo passou a usá-la.

### Variáveis sem leitor ou com leitor antigo

| Variável | Situação |
|---|---|
| `SECRET_KEY` | Nenhum código lê. A autenticação é pelo JWT do Supabase. |
| `SUPABASE_ANON_KEY` | Nenhum código lê. O backend só valida o JWT pelas chaves públicas da `SUPABASE_URL`. |
| `CLOUD_CREDS_FERNET_KEY` | Nenhum código lê. Reservada para a coleta automática por credencial de nuvem, fora do MVP. |
| `GOOGLE_APPLICATION_CREDENTIALS` | Só o `app/cli/sync_catalog.py` lê: sync antigo do catálogo do GCP por service account. O sync atual é o `scripts/sync_prices.py`, com `GCP_BILLING_API_KEY`. |

Credenciais de AWS, Azure e OCI **não** são necessárias: as três publicam preço
sem autenticação.

## 6. Produção hoje e o que ajustar

Pelos manifests do repositório de infraestrutura (`fluxcd/production/api/`), a
produção define `APP_ENV`, `SECRET_KEY`, `DATABASE_URL`, `SUPABASE_URL`,
`SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `CLOUD_CREDS_FERNET_KEY`,
`LLM_PROVIDER`, `ANTHROPIC_API_KEY`, `GCP_BILLING_API_KEY`,
`INVENTORY_ENABLED=true` e `AGENT_SNAPSHOT_ENABLED=true`. Falta:

1. **`CORS_ORIGINS`** com o domínio do front de produção. Hoje vale o padrão do
   código, que aceita `localhost` e o domínio de dev.
2. **`CURADORES`**, se a curadoria de nomes de serviço for usada. Vazio, ninguém
   aprova.
3. **`DOCS_ENABLED`**, decidindo se o Swagger fica público.
4. `SECRET_KEY`, `SUPABASE_ANON_KEY` e `CLOUD_CREDS_FERNET_KEY` podem sair do secret: nada as lê.

O arquivo de referência para montar o ambiente é
[`deploy/.env.production.example`](../deploy/.env.production.example).

## 7. Checklist antes de subir

- [ ] `APP_ENV=production` e `AUTH_ENABLED=true`
- [ ] `LLM_PROVIDER=anthropic` e `ANTHROPIC_API_KEY` definidos
- [ ] `LLM_FALLBACK_PROVIDER` ausente ou `none`; nenhuma variável `GEMINI_*`, `OPENROUTER_*`, `NVIDIA_*` ou `MCP_*`
- [ ] `CORS_ORIGINS` só com os domínios do front de produção
- [ ] `alembic upgrade head` rodado antes de ligar `INVENTORY_ENABLED` e `AGENT_SNAPSHOT_ENABLED`
- [ ] Seeds na ordem de [`dev-setup.md`](dev-setup.md#41-seeds-de-referência--a-ordem-importa) e `scripts/sync_fx.py` + `scripts/sync_prices.py` agendados
- [ ] `GET /v1/health` respondendo 200
