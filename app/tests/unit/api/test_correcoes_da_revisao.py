"""Correções da revisão do código nas rotas de análise, instituições e autenticação.

Cada teste trava um defeito encontrado na revisão: paginação da lista de análises,
`disp_status` na listagem, 404 antes de criar job para billing alheio, motivo real da
falha da pipeline, tradução de subclasse de erro de domínio e `sub` que não é UUID.
"""

from __future__ import annotations

import asyncio
import time
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import UUID, uuid4

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import FastAPI
from fastapi.testclient import TestClient

import app.api.v1.routes.analysis as rotas
from app.api.deps import get_current_user
from app.api.v1.routes.institutions import institution_repository
from app.api.v1.routes.institutions import router as rotas_instituicoes
from app.core import security
from app.core.config import get_settings
from app.core.exceptions import NotFoundError, UnauthorizedError
from app.domain.entities.analysis_job import AnalysisJob, AnalysisStatus, DispStatus
from app.infrastructure.database.session import get_db_session
from app.schemas.auth import UserClaims
from app.use_cases.analysis.run_analysis_pipeline import motivo_da_falha

USUARIO = uuid4()


class _Resultado:
    def __init__(self, linhas: list) -> None:
        self._linhas = linhas

    def all(self) -> list:
        return self._linhas

    def first(self):
        return self._linhas[0] if self._linhas else None


class _SessaoFalsa:
    """Responde cada `execute` com o próximo resultado da fila."""

    def __init__(self, resultados: list) -> None:
        self._resultados = list(resultados)
        self.commits = 0
        self.rollbacks = 0

    async def execute(self, _stmt):
        proximo = self._resultados.pop(0)
        return proximo() if callable(proximo) else proximo

    async def commit(self) -> None:
        self.commits += 1

    async def rollback(self) -> None:
        self.rollbacks += 1

    def add(self, _obj) -> None:
        pass


def _cliente(sessao: _SessaoFalsa) -> TestClient:
    app = FastAPI()
    app.include_router(rotas.router, prefix="/v1")
    app.dependency_overrides[get_current_user] = lambda: UserClaims(sub=str(USUARIO))

    async def _sessao():
        yield sessao

    app.dependency_overrides[get_db_session] = _sessao
    return TestClient(app)


# ── lista de análises: offset e disp_status ─────────────────────────────


def _billings(n: int, *, depreciado: int | None = None):
    """N billings com uma análise concluída cada, do mais novo para o mais antigo."""
    agora = datetime.now(UTC)
    pares = []
    for i in range(n):
        job = SimpleNamespace(
            job_id=uuid4(),
            report_id=uuid4(),
            external_id=None,
            status="COMPLETED",
            ai_structured_output={},
            error=None,
            created_at=agora - timedelta(hours=i),
            llm_input_payload=None,
            disp_status=DispStatus.DEPRECIADA if i == depreciado else DispStatus.ATIVA,
        )
        report = SimpleNamespace(
            provider="aws", source_filename=f"f{i}.csv", alias=None, row_count=1,
            schema_version=None,
        )
        pares.append((job, report))
    return pares


def _sessao_da_lista(pares, monkeypatch, *, offset: int, limit: int) -> _SessaoFalsa:
    revisoes = [
        SimpleNamespace(
            job_id=j.job_id, report_id=j.report_id, status=j.status,
            created_at=j.created_at, disp_status=j.disp_status,
        )
        for j, _ in pares
    ]
    escolhidos: list = []
    original = rotas.analises_por_billing

    def _registra(*args, **kwargs):
        saida = original(*args, **kwargs)
        escolhidos.extend(a.vigente.job_id for a in saida[offset : offset + limit])
        return saida

    monkeypatch.setattr(rotas, "analises_por_billing", _registra)
    monkeypatch.setattr(rotas, "_diagnostico_de_entrada", lambda *_: None)
    return _SessaoFalsa(
        [
            _Resultado(revisoes),
            _Resultado([]),
            lambda: _Resultado([p for p in pares if p[0].job_id in escolhidos]),
        ]
    )


def test_offset_pula_as_primeiras_linhas_da_lista(monkeypatch) -> None:
    pares = _billings(3)
    sessao = _sessao_da_lista(pares, monkeypatch, offset=1, limit=1)
    resposta = _cliente(sessao).get("/v1/analyses?limit=1&offset=1")
    assert resposta.status_code == 200
    assert [UUID(a["job_id"]) for a in resposta.json()] == [pares[1][0].job_id]


def test_sem_offset_a_lista_continua_igual(monkeypatch) -> None:
    pares = _billings(3)
    sessao = _sessao_da_lista(pares, monkeypatch, offset=0, limit=50)
    resposta = _cliente(sessao).get("/v1/analyses")
    assert [UUID(a["job_id"]) for a in resposta.json()] == [p[0].job_id for p in pares]


def test_offset_negativo_e_recusado() -> None:
    assert _cliente(_SessaoFalsa([])).get("/v1/analyses?offset=-1").status_code == 422


def test_listagem_traz_o_disp_status_da_analise(monkeypatch) -> None:
    pares = _billings(2, depreciado=1)
    sessao = _sessao_da_lista(pares, monkeypatch, offset=0, limit=50)
    resposta = _cliente(sessao).get("/v1/analyses?incluir_depreciadas=true")
    por_job = {UUID(a["job_id"]): a["disp_status"] for a in resposta.json()}
    assert por_job[pares[0][0].job_id] == DispStatus.ATIVA
    assert por_job[pares[1][0].job_id] == DispStatus.DEPRECIADA


# ── 404 antes de criar o job ────────────────────────────────────────────


@pytest.mark.parametrize("rota", ["/v1/analyses/start/{}", "/v1/analyses/legacy/start/{}"])
def test_billing_de_outro_usuario_nao_cria_job(rota: str) -> None:
    sessao = _SessaoFalsa([_Resultado([])])  # a checagem do dono não acha o billing
    resposta = _cliente(sessao).post(rota.format(uuid4()))
    assert resposta.status_code == 404
    assert resposta.json()["detail"]["codigo"] == "REPORT_NAO_ENCONTRADO"
    assert sessao.commits == 0


# ── falha da pipeline guarda o motivo real ──────────────────────────────


def _roda_pipeline_que_falha(monkeypatch, falha) -> AnalysisJob:
    job = AnalysisJob(job_id=uuid4(), user_id=USUARIO, report_id=uuid4())
    gravados: list[AnalysisJob] = []

    class _Repo:
        def __init__(self, _sessao) -> None:
            pass

        async def get_by_id(self, *_):
            return job

        async def update(self, j) -> None:
            gravados.append(SimpleNamespace(status=j.status, error=j.error))

    class _UC:
        def __init__(self, **_) -> None:
            pass

        async def execute(self, j, **_) -> None:
            falha(j)

    @asynccontextmanager
    async def _sem_sinal(*_):
        yield

    sessao = _SessaoFalsa([])

    @asynccontextmanager
    async def _abre():
        yield sessao

    monkeypatch.setattr(rotas, "PgAnalysisJobRepository", _Repo)
    monkeypatch.setattr(rotas, "RunAnalysisPipelineUseCase", _UC)
    monkeypatch.setattr(rotas, "_sinal_da_analise", _sem_sinal)
    monkeypatch.setattr(rotas, "_make_orchestrator", lambda: None)

    asyncio.run(rotas._run_analysis_pipeline(USUARIO, job.report_id, job.job_id, _abre))
    assert sessao.rollbacks == 1
    assert gravados[-1].status == AnalysisStatus.FAILED
    return gravados[-1]


def test_motivo_gravado_pelo_caso_de_uso_sobrevive_a_sessao_abortada(monkeypatch) -> None:
    def falha(j: AnalysisJob) -> None:
        # O caso de uso marca o motivo; a gravação na sessão abortada levanta depois
        j.mark_failed("nenhum preço para a região sa-saopaulo-1")
        raise RuntimeError("Can't reconnect until invalid transaction is rolled back")

    assert _roda_pipeline_que_falha(monkeypatch, falha).error == (
        "nenhum preço para a região sa-saopaulo-1"
    )


def test_falha_sem_motivo_grava_a_mensagem_da_excecao(monkeypatch) -> None:
    def falha(_j: AnalysisJob) -> None:
        raise ValueError("billing sem linhas")

    assert _roda_pipeline_que_falha(monkeypatch, falha).error == "billing sem linhas"


def test_motivo_da_falha_e_curto_e_nunca_vazio() -> None:
    assert motivo_da_falha(RuntimeError()) == "RuntimeError"
    assert len(motivo_da_falha(RuntimeError("x" * 2000))) == 500


# ── instituições: subclasse do erro de domínio ──────────────────────────


def test_subclasse_de_erro_de_dominio_vira_o_codigo_certo() -> None:
    class InstituicaoSumiuError(NotFoundError):
        pass

    app = FastAPI()
    app.include_router(rotas_instituicoes, prefix="/v1")
    repo = AsyncMock()
    repo.detail.side_effect = InstituicaoSumiuError("não existe")
    app.dependency_overrides[get_current_user] = lambda: UserClaims(sub=str(USUARIO))
    app.dependency_overrides[institution_repository] = lambda: repo
    assert TestClient(app).get(f"/v1/institutions/{uuid4()}").status_code == 404


# ── token com sub fora do formato ───────────────────────────────────────


@pytest.fixture
def assinar(monkeypatch):
    chave = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    monkeypatch.setattr(security, "_get_signing_key", lambda _t: chave.public_key())

    def _assinar(sub: str) -> str:
        claims = {
            "sub": sub,
            "aud": get_settings().supabase_jwt_audience,
            "exp": int(time.time()) + 300,
        }
        return jwt.encode(claims, chave, algorithm="RS256")

    return _assinar


def test_sub_que_nao_e_uuid_e_401(assinar) -> None:
    with pytest.raises(UnauthorizedError, match="sub"):
        security.verify_jwt(assinar("usuario-123"))


def test_sub_uuid_continua_valendo(assinar) -> None:
    sub = str(uuid4())
    assert security.verify_jwt(assinar(sub)).sub == sub
