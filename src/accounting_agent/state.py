"""Estado explícito, orçamento e trilha de execução do agente."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from enum import StrEnum
from typing import Any

from langchain_core.messages import BaseMessage


class StatusAgente(StrEnum):
    """Estados terminais e intermediários possíveis."""

    EM_EXECUCAO = "em_execucao"
    CONCLUIDO = "concluido"
    AGUARDANDO_APROVACAO = "aguardando_aprovacao"
    INTERROMPIDO = "interrompido"


@dataclass(slots=True)
class UsoModelo:
    """Tokens e custo estimado acumulados."""

    tokens_entrada: int = 0
    tokens_saida: int = 0
    custo_estimado_usd: Decimal = Decimal("0")
    chamadas_sem_medicao: int = 0

    @property
    def tokens_total(self) -> int:
        """Total de tokens medidos."""

        return self.tokens_entrada + self.tokens_saida

    def registrar(
        self,
        *,
        entrada: int | None,
        saida: int | None,
        preco_entrada_milhao: Decimal,
        preco_saida_milhao: Decimal,
    ) -> None:
        """Acumula uso; ausência de medição não é tratada como custo zero."""

        if entrada is None and saida is None:
            self.chamadas_sem_medicao += 1
            return
        entrada = entrada or 0
        saida = saida or 0
        self.tokens_entrada += entrada
        self.tokens_saida += saida
        self.custo_estimado_usd += (
            Decimal(entrada) * preco_entrada_milhao
            + Decimal(saida) * preco_saida_milhao
        ) / Decimal(1_000_000)


@dataclass(slots=True)
class EstadoAgente:
    """Estado retomável de uma tarefa.

    Diferente do histórico de mensagens, este objeto guarda decisões da
    aplicação: erros seguidos, ações já tentadas, orçamento, aprovação
    pendente e se algum lançamento foi efetivamente registrado.
    """

    objetivo: str
    mensagens: list[BaseMessage] = field(default_factory=list)
    status: StatusAgente = StatusAgente.EM_EXECUCAO
    motivo_parada: str | None = None
    resposta_final: str | None = None
    voltas: int = 0
    erros_seguidos: int = 0
    lancamentos_registrados: int = 0
    assinaturas_acoes: list[str] = field(default_factory=list)
    chamada_pendente: dict[str, Any] | None = None
    motivo_aprovacao: str | None = None
    uso: UsoModelo = field(default_factory=UsoModelo)
    eventos: list[str] = field(default_factory=list)

    def registrar_evento(self, evento: str) -> None:
        """Acrescenta um evento curto à trilha de auditoria em memória."""

        self.eventos.append(evento)

    def resumo(self) -> dict[str, Any]:
        """Resumo serializável, sem segredos e sem despejar o histórico inteiro."""

        return {
            "status": self.status.value,
            "motivo_parada": self.motivo_parada,
            "resposta_final": self.resposta_final,
            "voltas": self.voltas,
            "erros_seguidos": self.erros_seguidos,
            "lancamentos_registrados": self.lancamentos_registrados,
            "tokens_entrada": self.uso.tokens_entrada,
            "tokens_saida": self.uso.tokens_saida,
            "tokens_total": self.uso.tokens_total,
            "custo_estimado_usd": str(self.uso.custo_estimado_usd),
            "chamadas_sem_medicao": self.uso.chamadas_sem_medicao,
            "eventos": list(self.eventos),
        }
