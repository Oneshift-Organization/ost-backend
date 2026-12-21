# Como contribuir

Este guia reúne o que é preciso para mudar o código sem quebrar as regras do projeto. As
regras de arquitetura, com o porquê de cada uma, estão em
[`docs/architecture.md`](docs/architecture.md).

## Ambiente

Siga [`docs/dev-setup.md`](docs/dev-setup.md). Em resumo:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
pre-commit install            # instala os hooks de commit
cp .env.example .env.dev      # config.py lê .env.dev por padrão
alembic upgrade head          # precisa de um Postgres 16 acessível
```

## Fluxo de branches

| Branch | Para quê | Como recebe mudanças |
|---|---|---|
| `main` | Produção | Só por pull request vindo da `develop`, com a esteira verde e aprovação no environment `production`. |
| `develop` | Integração | Só por pull request das branches de trabalho. |
| `feat/<assunto>`, `fix/<assunto>`, `docs/<assunto>`, `chore/<assunto>`, `hotfix/<assunto>` | Trabalho do dia a dia | Saem da `develop` (o `hotfix` sai da `main`). |

Commits diretos em `main` e `develop` são bloqueados pelo hook
[`no-commit-to-protected-branches`](.github/hooks/no-commit-to-protected-branches.sh).

## Commits e pull requests

- Mensagens no formato [Conventional Commits](https://www.conventionalcommits.org/):
  `tipo: descrição curta`, com tipo `feat`, `fix`, `docs`, `refactor`, `test`, `ci` ou `chore`.
  O corpo explica o porquê da mudança.
- Um pull request trata de um assunto. Se ele muda contrato de rota, regra de negócio ou
  schema, atualiza a documentação em [`docs/`](docs/README.md) no mesmo pull request.
- **Nunca use `--no-verify`.** Os hooks verificam espaços, finais de arquivo, YAML, JSON,
  TOML, marcadores de conflito, arquivos grandes, branch protegida e segredos (Gitleaks).

## Antes de abrir o pull request

```bash
ruff check app scripts          # bloqueante na esteira
pytest -m "not integration"     # unitários, sem banco
pytest -m integration           # gates da pipeline: Postgres e seeds
```

A esteira ([`docs/pipeline.md`](docs/pipeline.md)) roda tudo isso e mais SAST (Semgrep),
SCA (Trivy), scan e assinatura da imagem e DAST (OWASP ZAP). Na esteira, um teste de
integração pulado conta como falha.

## Regras que a revisão cobra

- **Dinheiro é `Decimal`**, criado com `Decimal(str(valor))`, e `NUMERIC(18,6)` no banco.
  Nunca `float`.
- **O backend calcula e o LLM narra.** Nenhum número da análise sai do modelo; a autoridade
  do backend sobrescreve o que ele devolver.
- **Camadas:** `api/` e `infrastructure/` dependem de `use_cases/`, que depende de
  `domain/`. O `domain/` não importa framework nenhum.
- **Isolamento por usuário:** toda consulta filtra por `user_id`, e um recurso de outro
  usuário responde 404, para não revelar que ele existe.
- **Sessão do banco** só por `get_db_session()`; um use case nunca cria a própria.
- **Rotas** em `kebab-case`, no plural e sem verbo na URL
  ([`docs/api-conventions.md`](docs/api-conventions.md)).
- **Nova nuvem** entra como um parser que herda de `BaseParser`, registrado em
  `detector.PARSERS` ([`docs/parsers.md`](docs/parsers.md#como-adicionar-um-parser-novo)).
- **Cobertura de pelo menos 80%** em `domain/` e `use_cases/`.
- **Nenhum segredo no repositório.** Configuração vem do ambiente; `.env.example` lista as
  variáveis, sem valores reais.

## Documentação no código

- Todo módulo começa com uma docstring que diz para que ele serve e qual regra de negócio
  implementa.
- Classes públicas e funções cujo nome não diz tudo têm docstring com o contrato: unidades,
  moeda, o que levanta e por que a regra existe.
- Comentários explicam o porquê, não o quê.
- Docstrings e comentários em português, no mesmo tom dos que já existem.

## Estrutura do código

```
app/
├── api/              rotas FastAPI (v1) e injeção de dependências
├── core/             configuração, segurança (JWT), logging e exceções
├── domain/           regras de negócio puras
│   ├── entities/         entidades e objetos do domínio
│   ├── value_objects/    tipos de valor (dinheiro, provedor)
│   ├── services/         cálculos: classificação, agregação, cotação, score, Terraform
│   ├── repositories/     interfaces de persistência (I*)
│   └── interfaces/       interfaces de serviços externos (LLM, administração de auth)
├── use_cases/        orquestração de cada caso de uso
├── infrastructure/   adaptadores: banco, parsers, clientes de preço e câmbio, LLM, exports
├── schemas/          modelos Pydantic da borda HTTP
├── cli/              comandos de linha de comando do pacote
└── tests/            unit/ e integration/
```
