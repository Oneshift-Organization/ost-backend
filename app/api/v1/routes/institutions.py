"""Rotas `/v1/institutions`: colaboração entre usuários por publicação explícita.

Uma instituição reúne membros (convite por código) e as análises que cada um
decide publicar nela. Não há acesso à fatura, ao inventário nem às ações do
autor: quem abre uma publicação lê a análise já calculada, recortada pelas
visões (`financial`, `technical`, `strategic`) que o membro tem.

Regras de acesso ficam no `PgInstitutionRepository`: quem não é membro recebe
404 (não revela que a instituição existe); renomear, apagar, gerir membros e
convites exige administrador; publicar exige administrador ou `can_publish`.
O último administrador não sai nem é rebaixado (409). Decisões e limites em
`docs/endpoints/institutions.md`.
"""

from collections.abc import Callable, Coroutine
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.routing import APIRoute

from app.api.deps import (
    CurrentUser,
    DbSession,
    consultar_acoplamento_uc,
    escopo_de_migracao_uc,
)
from app.api.v1.envelope import erro
from app.api.v1.routes.analysis import diagnostico_da_analise
from app.api.v1.routes.migration_scope import ERROS_DO_ESCOPO, traduzir_erro_do_escopo
from app.core.config import get_settings
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.domain.entities.institution import InstitutionView, SharedAnalysisAccess
from app.domain.entities.institution_views import (
    parse_views,
    shared_couplings,
    shared_detail,
    shared_payload,
    shared_result,
)
from app.infrastructure.repositories.pg_analysis_job_repo import PgAnalysisJobRepository
from app.infrastructure.repositories.pg_billing_report_repo import PgBillingReportRepository
from app.infrastructure.repositories.pg_institution_repo import PgInstitutionRepository
from app.schemas.analysis_v2 import AnalysisV2Response
from app.schemas.institutions import (
    CreateInstitutionRequest,
    CreateInviteResponse,
    InstitutionRequest,
    InstitutionResponse,
    InviteResponse,
    JoinInstitutionRequest,
    MemberResponse,
    PublicationResponse,
    PublishAnalysisRequest,
    SharedAnalysisResponse,
    UpdateMemberRequest,
)
from app.schemas.migration_scope import ApplicationsResponse
from app.schemas.service_couplings import ServiceCouplingsResponse
from app.use_cases.analysis.consultar_acoplamento import AnaliseSemServicosError
from app.use_cases.institutions import (
    CreateInstitutionInput,
    CreateInstitutionUseCase,
    JoinInstitutionInput,
    JoinInstitutionUseCase,
    PublishAnalysisInput,
    PublishAnalysisUseCase,
)

_CODIGOS_DE_ERRO: tuple[tuple[type[Exception], int], ...] = (
    (NotFoundError, 404),
    (ForbiddenError, 403),
    (ConflictError, 409),
)


class InstitutionRoute(APIRoute):
    """Rota que traduz os erros de domínio para HTTP e proíbe cache da resposta.

    As rotas deste módulo deixam `NotFoundError`, `ForbiddenError` e
    `ConflictError` subir do repositório; aqui viram 404, 403 e 409.
    `Cache-Control: no-store` porque a resposta depende de quem é membro agora:
    um membro removido não pode continuar vendo uma cópia guardada.
    """

    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        """Embrulha o handler original com a tradução de erros e o `no-store`."""
        original = super().get_route_handler()

        async def handler(request: Request) -> Response:
            """Executa a rota; erro de domínio conhecido vira `HTTPException`."""
            try:
                response = await original(request)
            except (NotFoundError, ForbiddenError, ConflictError) as exc:
                # isinstance, não o tipo exato: uma subclasse do erro de domínio
                # também é traduzida, em vez de virar KeyError e 500
                codigo = next(c for tipo, c in _CODIGOS_DE_ERRO if isinstance(exc, tipo))
                raise HTTPException(status_code=codigo, detail=str(exc)) from exc
            response.headers["Cache-Control"] = "no-store"
            return response

        return handler


router = APIRouter(prefix="/institutions", tags=["institutions"], route_class=InstitutionRoute)


def institution_repository(session: DbSession) -> PgInstitutionRepository:
    """Repositório de instituições sobre a sessão da requisição."""
    return PgInstitutionRepository(session)


Repository = Annotated[PgInstitutionRepository, Depends(institution_repository)]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]
Views = Annotated[
    str | None,
    Query(description="ver com menos visões que as próprias: financial,technical,strategic"),
]


@router.get("", response_model=list[InstitutionResponse])
async def list_institutions(
    user: CurrentUser, repo: Repository, limit: Limit = 50, offset: Offset = 0
) -> list[dict[str, Any]]:
    """Instituições de que o usuário é membro."""
    return await repo.list_for_user(UUID(user.sub), limit, offset)


@router.post("", response_model=InstitutionResponse, status_code=201)
async def create_institution(
    body: CreateInstitutionRequest, user: CurrentUser, repo: Repository
) -> dict[str, Any]:
    """Cria a instituição; quem cria entra como administrador."""
    return await CreateInstitutionUseCase(repo).execute(
        CreateInstitutionInput(UUID(user.sub), body.name, body.display_name)
    )


@router.post("/memberships", response_model=InstitutionResponse, status_code=201)
async def join_institution(
    body: JoinInstitutionRequest, user: CurrentUser, repo: Repository
) -> dict[str, Any]:
    """Entra numa instituição pelo código do convite; 404 se inválido, 409 se já é membro."""
    return await JoinInstitutionUseCase(repo).execute(
        JoinInstitutionInput(UUID(user.sub), body.code, body.display_name)
    )


@router.get("/{institution_id}", response_model=InstitutionResponse)
async def get_institution(
    institution_id: UUID, user: CurrentUser, repo: Repository
) -> dict[str, Any]:
    """Detalhe da instituição; 404 para quem não é membro."""
    return await repo.detail(UUID(user.sub), institution_id)


@router.patch("/{institution_id}", status_code=204)
async def rename_institution(
    institution_id: UUID, body: InstitutionRequest, user: CurrentUser, repo: Repository
) -> None:
    """Renomeia; só administrador (403)."""
    await repo.rename(UUID(user.sub), institution_id, body.name)


@router.delete("/{institution_id}", status_code=204)
async def delete_institution(institution_id: UUID, user: CurrentUser, repo: Repository) -> None:
    """Apaga a instituição; só administrador (403)."""
    await repo.remove(UUID(user.sub), institution_id)


@router.get("/{institution_id}/members", response_model=list[MemberResponse])
async def list_members(
    institution_id: UUID, user: CurrentUser, repo: Repository, limit: Limit = 50, offset: Offset = 0
) -> list[dict[str, Any]]:
    """Membros da instituição; qualquer membro lista."""
    return await repo.members(UUID(user.sub), institution_id, limit, offset)


@router.patch("/{institution_id}/members/{member_id}", status_code=204)
async def update_member(
    institution_id: UUID,
    member_id: UUID,
    body: UpdateMemberRequest,
    user: CurrentUser,
    repo: Repository,
) -> None:
    """Muda papel, visões e permissão de publicar; só administrador."""
    await repo.update_member(
        UUID(user.sub),
        institution_id,
        member_id,
        role=body.role,
        views=body.chosen_views(),
        can_publish=body.can_publish,
    )


@router.delete("/{institution_id}/members/{member_id}", status_code=204)
async def remove_member(
    institution_id: UUID, member_id: UUID, user: CurrentUser, repo: Repository
) -> None:
    """Remove um membro (administrador) ou sai da instituição (o próprio membro).

    Os convites ainda válidos criados pelo removido são revogados junto.
    """
    await repo.remove_member(UUID(user.sub), institution_id, member_id)


@router.post("/{institution_id}/invites", response_model=CreateInviteResponse, status_code=201)
async def create_invite(
    institution_id: UUID, user: CurrentUser, repo: Repository
) -> dict[str, Any]:
    """Gera um código de convite; só administrador."""
    return await repo.create_invite(UUID(user.sub), institution_id)


@router.get("/{institution_id}/invites", response_model=list[InviteResponse])
async def list_invites(
    institution_id: UUID, user: CurrentUser, repo: Repository, limit: Limit = 50, offset: Offset = 0
) -> list[dict[str, Any]]:
    """Convites da instituição; só administrador."""
    return await repo.invites(UUID(user.sub), institution_id, limit, offset)


@router.delete("/{institution_id}/invites/{invite_id}", status_code=204)
async def revoke_invite(
    institution_id: UUID, invite_id: UUID, user: CurrentUser, repo: Repository
) -> None:
    """Revoga um convite; só administrador."""
    await repo.revoke_invite(UUID(user.sub), institution_id, invite_id)


@router.post("/{institution_id}/publications", response_model=PublicationResponse, status_code=201)
async def publish_analysis(
    institution_id: UUID, body: PublishAnalysisRequest, user: CurrentUser, repo: Repository
) -> dict[str, Any]:
    """Publica uma análise concluída do próprio usuário; repetir devolve a mesma cópia."""
    return await PublishAnalysisUseCase(repo).execute(
        PublishAnalysisInput(UUID(user.sub), institution_id, body.job_id)
    )


@router.get("/{institution_id}/publications", response_model=list[PublicationResponse])
async def list_publications(
    institution_id: UUID, user: CurrentUser, repo: Repository, limit: Limit = 50, offset: Offset = 0
) -> list[dict[str, Any]]:
    """Publicações da instituição; qualquer membro lista."""
    return await repo.publications(UUID(user.sub), institution_id, limit, offset)


@router.get("/{institution_id}/publications/{publication_id}", response_model=PublicationResponse)
async def get_publication(
    institution_id: UUID, publication_id: UUID, user: CurrentUser, repo: Repository
) -> dict[str, Any]:
    """Resumo de uma publicação; qualquer membro lê."""
    return await repo.publication(UUID(user.sub), institution_id, publication_id)


@router.delete("/{institution_id}/publications/{publication_id}", status_code=204)
async def unpublish_analysis(
    institution_id: UUID, publication_id: UUID, user: CurrentUser, repo: Repository
) -> None:
    """Retira a publicação; o autor retira a sua, o administrador qualquer uma."""
    await repo.unpublish(UUID(user.sub), institution_id, publication_id)


async def _shared(
    repo: PgInstitutionRepository,
    user: CurrentUser,
    institution_id: UUID,
    publication_id: UUID,
    views: str | None,
) -> SharedAnalysisAccess:
    return await repo.shared_analysis(
        UUID(user.sub), institution_id, publication_id, parse_views(views)
    )


@router.get(
    "/{institution_id}/publications/{publication_id}/analysis",
    response_model=SharedAnalysisResponse,
)
async def get_shared_analysis(
    institution_id: UUID,
    publication_id: UUID,
    user: CurrentUser,
    repo: Repository,
    *,
    session: DbSession,
    views: Views = None,
) -> dict[str, Any]:
    """A análise publicada, igual à que o autor vê, recortada pelas visões de quem abre.

    404 quando a análise original não existe mais: a tela mostra o resumo da publicação.
    """
    access = await _shared(repo, user, institution_id, publication_id, views)
    job = await PgAnalysisJobRepository(session).get_by_id(access.job_id, access.owner_id)
    if job is None or job.status != "COMPLETED" or not job.ai_structured_output:
        raise NotFoundError("A análise original não está mais disponível.")
    report = await PgBillingReportRepository(session).get_by_id(job.report_id, access.owner_id)
    diagnostico = (
        diagnostico_da_analise(
            report.schema_version,
            report.provider.value if report.provider else None,
            job.llm_input_payload,
        )
        if report is not None
        else None
    )
    result = AnalysisV2Response.resilient_parse(job.ai_structured_output)
    return {
        "job_id": job.job_id,
        "status": job.status,
        "result": shared_result(result.model_dump(mode="json"), access.views),
        "llm_input_payload": shared_payload(job.llm_input_payload, access.views),
        "diagnostico_de_entrada": shared_detail(diagnostico.model_dump(mode="json"), access.views)
        if diagnostico
        else None,
        "created_at": job.created_at,
        "views": sorted(access.views),
    }


@router.get("/{institution_id}/publications/{publication_id}/service-couplings")
async def get_shared_couplings(
    institution_id: UUID,
    publication_id: UUID,
    user: CurrentUser,
    repo: Repository,
    *,
    session: DbSession,
    views: Views = None,
) -> dict[str, Any]:
    """Os serviços da fatura e o acoplamento de cada um, no formato de
    `GET /analyses/{job_id}/service-couplings`. Toda visão lê: o Ambiente atual e a Portabilidade
    aparecem para todos. Sem a visão técnica, só nome, categoria e nível de cada serviço; sem a
    financeira, sem valores."""
    access = await _shared(repo, user, institution_id, publication_id, views)
    try:
        visao = await consultar_acoplamento_uc(session).da_analise(access.owner_id, access.job_id)
    except AnaliseSemServicosError as e:
        raise erro(status.HTTP_409_CONFLICT, "ANALISE_SEM_SERVICOS", str(e), retryable=False) from e
    except ERROS_DO_ESCOPO as e:
        raise traduzir_erro_do_escopo(e) from e
    data = ServiceCouplingsResponse.de(visao).model_dump(mode="json")
    return shared_couplings(data, access.views)


@router.get("/{institution_id}/publications/{publication_id}/applications")
async def get_shared_applications(
    institution_id: UUID,
    publication_id: UUID,
    user: CurrentUser,
    repo: Repository,
    *,
    session: DbSession,
    views: Views = None,
) -> dict[str, Any]:
    """As aplicações e dependências da análise publicada (visão técnica), no formato de
    `GET /analyses/{job_id}/applications`. Só leitura: o Terraform continua com o autor."""
    access = await _shared(repo, user, institution_id, publication_id, views)
    access.require(InstitutionView.TECHNICAL)
    if not get_settings().inventory_enabled:
        raise erro(
            status.HTTP_404_NOT_FOUND,
            "INVENTARIO_DESLIGADO",
            "o inventário não está habilitado neste ambiente",
            retryable=False,
        )
    try:
        ctx = await escopo_de_migracao_uc(session).aplicacoes(access.owner_id, access.job_id)
    except ERROS_DO_ESCOPO as e:
        raise traduzir_erro_do_escopo(e) from e
    data = ApplicationsResponse.de(ctx).model_dump(mode="json")
    return dict(shared_detail(data, access.views))
