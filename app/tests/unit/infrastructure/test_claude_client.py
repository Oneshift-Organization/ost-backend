import json
from types import SimpleNamespace
from typing import Any, cast

import pytest
from pydantic import BaseModel

from app.infrastructure.llm.claude_client import ClaudeLLMClient


class ClaudeResponse(BaseModel):
    status: str


class FakeMessages:
    def __init__(self) -> None:
        self.last_parameters: dict[str, Any] = {}

    async def create(
        self,
        **parameters: Any,
    ) -> Any:
        self.last_parameters = parameters

        return SimpleNamespace(
            content=[
                SimpleNamespace(
                    type="text",
                    text='{"status":"CLAUDE_OK"}',
                )
            ],
            usage=SimpleNamespace(
                input_tokens=100,
                output_tokens=20,
                cache_read_input_tokens=0,
                cache_creation_input_tokens=100,
            ),
            stop_reason="end_turn",
        )


async def test_generate_does_not_send_temperature() -> None:
    fake_messages = FakeMessages()

    client = ClaudeLLMClient(
        api_key="sk-ant-test",
        model="claude-sonnet-4-6",
    )

    cast(Any, client)._client = SimpleNamespace(
        messages=fake_messages,
    )

    prompt = """
Instruções da análise.

Dados do Cliente (JSON):
{"source_provider":"aws"}

Retorne apenas JSON.
""".strip()

    result = await client.generate(
        prompt,
        ClaudeResponse,
    )

    assert result.status == "CLAUDE_OK"

    parameters = fake_messages.last_parameters

    assert parameters["model"] == "claude-sonnet-4-6"
    assert parameters["max_tokens"] == 16384
    assert "temperature" not in parameters

    assert parameters["messages"] == [
        {
            "role": "user",
            "content": (
                'Dados do Cliente (JSON):\n{"source_provider":"aws"}\n\nRetorne apenas JSON.'
            ),
        }
    ]

    assert parameters["system"] == [
        {
            "type": "text",
            "text": "Instruções da análise.",
            "cache_control": {
                "type": "ephemeral",
            },
        }
    ]


async def test_resposta_cortada_pelo_limite_diz_que_foi_cortada() -> None:
    class Cortada(FakeMessages):
        async def create(self, **parameters: Any) -> Any:
            resposta = await super().create(**parameters)
            resposta.stop_reason = "max_tokens"
            resposta.content[0].text = '{"status": "CLAUDE'
            return resposta

    client = ClaudeLLMClient(api_key="sk-ant-test", model="claude-sonnet-4-6")
    cast(Any, client)._client = SimpleNamespace(messages=Cortada())
    with pytest.raises(ValueError, match="truncated by the token limit"):
        await client.generate("Dados do Cliente (JSON):\n{}", ClaudeResponse)


async def test_prompt_json_do_orchestrator_separa_estatico_em_system_com_cache() -> None:
    fake_messages = FakeMessages()
    client = ClaudeLLMClient(api_key="sk-ant-test", model="claude-sonnet-4-6")
    cast(Any, client)._client = SimpleNamespace(messages=fake_messages)

    prompt = json.dumps(
        {
            "instructions": ["Analise somente os valores existentes em billing_data."],
            "mcp_prompts": [{"agent": "00", "content": "política"}],
            "billing_data": {"source_provider": "aws", "total_spend": 10},
            "output_schema": {"type": "object"},
        },
        ensure_ascii=False,
    )

    await client.generate(prompt, ClaudeResponse)

    parameters = fake_messages.last_parameters
    system = parameters["system"][0]
    assert system["cache_control"] == {"type": "ephemeral"}
    assert "output_schema" in system["text"]
    assert "mcp_prompts" in system["text"]
    assert "total_spend" not in system["text"]

    user = parameters["messages"][0]["content"]
    assert user.startswith("Dados do Cliente (JSON):")
    corpo = json.loads(user.split("\n", 1)[1])
    assert corpo == {"billing_data": {"source_provider": "aws", "total_spend": 10}}


async def test_prompt_sem_marcador_nem_json_vai_inteiro_no_user() -> None:
    fake_messages = FakeMessages()
    client = ClaudeLLMClient(api_key="sk-ant-test", model="claude-sonnet-4-6")
    cast(Any, client)._client = SimpleNamespace(messages=fake_messages)

    await client.generate("texto livre", ClaudeResponse)

    parameters = fake_messages.last_parameters
    assert "system" not in parameters
    assert parameters["messages"][0]["content"] == "texto livre"
