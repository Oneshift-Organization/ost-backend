"""Camada de infraestrutura: tudo que fala com o mundo de fora.

Implementa as interfaces ``I*`` de ``domain/interfaces`` e é montada por
injeção em ``api/deps.py``. Depende de ``use_cases`` e ``domain``, nunca o
contrário. Subpacotes: banco e repositórios, leitura de fatura
(``file_ingestion``) e de inventário (``inventory_ingestion``), clientes de
preço oficiais (``pricing``), câmbio (``fx``), LLM e MCP (``llm``, ``mcp``),
geração de Terraform (``terraform``), exportação do plano (``exports``) e
administração de usuários do Supabase (``auth``).
"""
