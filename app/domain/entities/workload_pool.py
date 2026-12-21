"""Capacity Pool Model: o billing de compute convertido em capacidade.

A fatura cobra horas; para cotar o mesmo hardware em outra nuvem é preciso
saber quantas vCPUs e quanta RAM estão em uso ao mesmo tempo. O agregador de
billing (`domain/services/billing_aggregator.py`) agrupa as linhas de compute
em pools e calcula a capacidade como `horas de core / horas da janela`. O que
não é capacidade de compute vai para `AuxiliaryCosts`, separado por categoria.

Invariante: custo só entra no pool se a capacidade correspondente entrou; o
resto (compromissos, órfãos) fica nos baldes auxiliares. Valores em `Decimal`,
na moeda do billing. Ver `docs/capacity-pool-model.md`.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from decimal import Decimal

from app.domain.entities.inventario_medido import InventarioDoPool


@dataclass(frozen=True, slots=True)
class PoolKey:
    """Identidade de um pool por projeto: projeto/conta, família de máquina e região."""

    project_id: str
    machine_family: str
    region: str


@dataclass(frozen=True, slots=True)
class PoolCapacity:
    """Capacidade concorrente média do pool: vCPUs e RAM em GiB."""

    vcpus: Decimal
    ram_gib: Decimal


@dataclass(frozen=True, slots=True)
class PoolCosts:
    """Custo do pool no período: base de compute e licença de sistema operacional.

    Descontos (SUD/CUD) entram só no custo, nunca na quantidade de uso.
    """

    compute_base: Decimal
    os_licensing: Decimal = Decimal("0")


@dataclass(frozen=True, slots=True)
class WorkloadPool:
    """Capacidade de compute de uma família de máquina num projeto e região.

    `hours_window` é o número de horas do período usado para converter horas
    de uso em capacidade concorrente.
    """

    pool_key: PoolKey
    capacity: PoolCapacity
    costs: PoolCosts
    hours_window: Decimal
    os_license_type: str | None = None
    gke_control_plane_cost: Decimal | None = None
    # Só com export detalhado; None no caminho agregado.
    inventario: InventarioDoPool | None = None

    @property
    def monthly_cost(self) -> Decimal:
        """Custo total do pool no período: compute mais licença de SO."""
        return self.costs.compute_base + self.costs.os_licensing


@dataclass(frozen=True, slots=True)
class FamilyPoolKey:
    """Chave de um pool agregado por família de máquina + região."""

    machine_family: str
    region: str

    def as_str(self) -> str:
        """Chave `familia/regiao`, usada para indexar equivalentes no contexto."""
        return f"{self.machine_family}/{self.region}"


@dataclass(frozen=True, slots=True)
class FamilyPool:
    """Pool agregado por (família, região) — unidade de comparação cross-cloud.

    Substitui o pool por projeto como entrada do matching: o dimensionamento
    precisa ser feito sobre a capacidade TOTAL da família, não projeto a
    projeto (senão hardware e custo ficam em escalas diferentes).
    ``source_projects`` mantém a rastreabilidade para drill-down.
    """

    pool_key: FamilyPoolKey
    capacity: PoolCapacity
    costs: PoolCosts
    hours_window: Decimal
    source_projects: tuple[str, ...] = ()
    inventario: InventarioDoPool | None = None

    @property
    def monthly_cost(self) -> Decimal:
        """Custo total do pool no período: compute mais licença de SO."""
        return self.costs.compute_base + self.costs.os_licensing


@dataclass(frozen=True, slots=True)
class AuxiliaryCosts:
    """Custos fora dos pools de compute, um campo por categoria.

    Cada categoria é cotada no destino pela sua própria taxa (razão de taxa ou
    quantidade medida), por isso não podem ser somadas antes. `orphan` é o custo
    das linhas sem classificação, mantido à parte para transparência; os mapas
    `*_por_regiao`, `por_servico` e `banco_*` detalham as mesmas categorias.
    """

    gke_control_plane: Decimal = Decimal("0")
    storage_ssd: Decimal = Decimal("0")
    storage_hdd: Decimal = Decimal("0")
    # Armazenamento de objetos (S3, Cloud Storage, Blob). Separado do bloco
    # porque a taxa é ~metade ($0,023/GB contra $0,045) e o recurso é outro:
    # um bucket não é um disco anexado a instância. Antes disto, `TimedStorage`
    # da AWS e `Cloud Storage` do GCP caíam em `storage_hdd` e eram
    # reprecificados com taxa de disco — errando o GB e a comparação.
    object_storage: Decimal = Decimal("0")
    network_egress: Decimal = Decimal("0")
    # O balde de rede separado por tipo (domain/services/rede_por_uso): o egress acima
    # fica só com o tráfego; balanceador, NAT, IP, VPN e tráfego entre zonas têm taxa
    # própria e são cotados pela quantidade medida. `network_other` (endpoint, DNS,
    # resolver, log) fica ao custo atual.
    inter_zone_transfer: Decimal = Decimal("0")
    load_balancer: Decimal = Decimal("0")
    load_balancer_data: Decimal = Decimal("0")
    nat_gateway: Decimal = Decimal("0")
    nat_gateway_data: Decimal = Decimal("0")
    public_ip: Decimal = Decimal("0")
    vpn: Decimal = Decimal("0")
    # CDN (R4): tráfego entregue pela borda e requisições, cotados pela quantidade
    cdn: Decimal = Decimal("0")
    cdn_requests: Decimal = Decimal("0")
    network_other: Decimal = Decimal("0")
    database: Decimal = Decimal("0")
    # Custo de linhas com papel de compute (core/ram) que NÃO contribuíram
    # capacidade — Savings Plans, Reserved Instances, Committed Use, Universal
    # Credits. Prepago/reserva por natureza: entra como custo, não como vCPU.
    # Segregá-lo é o que impede o preço/vCPU do pool de explodir (invariante:
    # custo só entra no pool se a capacidade correspondente entrou).
    commitment: Decimal = Decimal("0")
    # A parte do compromisso que paga horas de máquina virtual (Savings Plan de
    # compute, reserva de EC2, CUD de vCPU/RAM). Está contida em `commitment`.
    # A consolidação a tira da origem junto com os pools, porque o destino é
    # cotado sem compromisso (domain/services/compromisso_de_compute.py).
    commitment_compute: Decimal = Decimal("0")
    orphan: Decimal = Decimal("0")
    orphan_skus: tuple[str, ...] = ()
    # Categoria → região da linha → custo ("" = linha sem região). A cotação das
    # categorias usa a taxa da zona de cada parte (P1); a soma é o total da categoria.
    por_regiao: Mapping[str, Mapping[str, Decimal]] = field(default_factory=dict)
    # Categoria cotada pela quantidade → região → quantidade na unidade dela, e o custo
    # das linhas que trouxeram essa quantidade (o resto usa o preço efetivo delas)
    quantidade_por_regiao: Mapping[str, Mapping[str, Decimal]] = field(default_factory=dict)
    medido_por_regiao: Mapping[str, Mapping[str, Decimal]] = field(default_factory=dict)
    # Categoria → serviço da fatura → custo. Reparte a cotação da categoria entre os
    # serviços (o detalhe do AWSELB com o preço das linhas dele, PLANO_PRECO_NAO_COMPUTE R2)
    por_servico: Mapping[str, Mapping[str, Decimal]] = field(default_factory=dict)
    # vCPU-hora de instância de banco por motor ("mysql", "postgresql"; "" sem motor),
    # para o destino cotar pela taxa do motor (PLANO_PRECISAO_OCI P1.6)
    banco_por_motor: Mapping[str, Decimal] = field(default_factory=dict)
    # Banco fora das instâncias: parte (`cache:ate_4gb`, `armazenamento:mysql:ha`,
    # `backup:`, `sem_equivalente`, `outros`) → quantidade e custo (PLANO_PRECISAO_OCI)
    banco_partes: Mapping[str, Mapping[str, Decimal]] = field(default_factory=dict)
    # Plano de controle, segredos, chaves e serverless separados pelo uso
    # (domain/services/categoria_por_uso), exceto a hora do cluster, que fica em
    # `gke_control_plane`: categoria → custo. Entra na conservação.
    por_uso: Mapping[str, Decimal] = field(default_factory=dict)

    def custo(self, categoria: str) -> Decimal:
        """Custo de uma categoria, seja campo próprio ou separada pelo uso."""
        if categoria in self.por_uso:
            return self.por_uso[categoria]
        valor = getattr(self, categoria, None)
        return valor if isinstance(valor, Decimal) else Decimal("0")

    @property
    def any_positive(self) -> bool:
        """Há algum custo auxiliar no relatório.

        `commitment_compute` não entra porque já está contido em `commitment`.
        """
        return any(
            (
                self.gke_control_plane > 0,
                self.storage_ssd > 0,
                self.storage_hdd > 0,
                self.object_storage > 0,
                self.network_egress > 0,
                self.inter_zone_transfer > 0,
                self.load_balancer > 0,
                self.load_balancer_data > 0,
                self.nat_gateway > 0,
                self.nat_gateway_data > 0,
                self.public_ip > 0,
                self.vpn > 0,
                self.cdn > 0,
                self.cdn_requests > 0,
                self.network_other > 0,
                self.database > 0,
                self.commitment > 0,
                self.orphan > 0,
                any(custo > 0 for custo in self.por_uso.values()),
            )
        )
