"""Ferramentas LangChain do AccountingAgent.

Cada ferramenta tem responsabilidade única, descrição orientada à seleção e
schema próprio. A implementação delega regras de negócio ao ``Ledger``.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from enum import StrEnum

from langchain_core.tools import BaseTool, StructuredTool

from accounting_agent.domain import Ledger
from accounting_agent.schemas import (
    ConsultaPlanoArgs,
    ConsultaSaldoArgs,
    EstornoArgs,
    LancamentoArgs,
)


class RiscoFerramenta(StrEnum):
    """Classificação operacional usada pela política de aprovação."""

    LEITURA = "leitura"
    ESCRITA = "escrita"
    ESCRITA_CRITICA = "escrita_critica"


RISCOS: dict[str, RiscoFerramenta] = {
    "consultar_plano_de_contas": RiscoFerramenta.LEITURA,
    "consultar_saldo": RiscoFerramenta.LEITURA,
    "registrar_lancamento": RiscoFerramenta.ESCRITA,
    "estornar_lancamento": RiscoFerramenta.ESCRITA_CRITICA,
}


def criar_ferramentas(ledger: Ledger) -> dict[str, BaseTool]:
    """Cria as ferramentas ligadas a um razão específico.

    Usar uma fábrica evita estado global: cada execução, teste ou usuário pode
    ter seu próprio ``Ledger`` sem interferir nos demais.
    """

    def consultar_plano_de_contas(termo: str) -> str:
        """Busca contas contábeis pelo nome e devolve código e nome.

        Use para descobrir o código de uma conta antes de registrar ou
        consultar saldo. Não use para obter valores monetários.
        """

        achados = ledger.buscar_contas(termo)
        return "; ".join(f"{codigo} - {nome}" for codigo, nome in achados)

    def consultar_saldo(conta: str) -> str:
        """Consulta o saldo atual de uma conta pelo código.

        Use somente quando o código já for conhecido. Se souber apenas o nome
        da conta, consulte antes o plano de contas.
        """

        return f"saldo da conta {conta}: R$ {ledger.saldo(conta):,.2f}"

    def registrar_lancamento(
        debito: str,
        credito: str,
        valor: Decimal,
        historico: str,
        data: date | None = None,
        documento: str | None = None,
        evidencia: str | None = None,
        chave_idempotencia: str | None = None,
    ) -> str:
        """Cria um NOVO lançamento em partidas dobradas.

        Use somente depois de confirmar os códigos no plano de contas e os
        dados da operação. Não use para corrigir ou cancelar lançamento já
        existente; para isso, use estornar_lancamento.
        """

        lancamento = ledger.registrar(
            debito=debito,
            credito=credito,
            valor=valor,
            historico=historico,
            data_lancamento=data,
            documento=documento,
            evidencia=evidencia,
            chave_idempotencia=chave_idempotencia,
        )
        return lancamento.resumo()

    def estornar_lancamento(numero: int, motivo: str) -> str:
        """Desfaz um lançamento já registrado, identificado pelo número.

        Use somente quando o usuário pedir para corrigir ou cancelar um
        lançamento existente, informando o motivo. Não use para criar um
        lançamento novo; para isso, use registrar_lancamento. O estorno cria
        um lançamento reverso e preserva o original para auditoria.
        """

        reverso = ledger.estornar(numero=numero, motivo=motivo)
        return reverso.resumo()

    ferramentas = [
        StructuredTool.from_function(
            func=consultar_plano_de_contas,
            name="consultar_plano_de_contas",
            args_schema=ConsultaPlanoArgs,
        ),
        StructuredTool.from_function(
            func=consultar_saldo,
            name="consultar_saldo",
            args_schema=ConsultaSaldoArgs,
        ),
        StructuredTool.from_function(
            func=registrar_lancamento,
            name="registrar_lancamento",
            args_schema=LancamentoArgs,
        ),
        StructuredTool.from_function(
            func=estornar_lancamento,
            name="estornar_lancamento",
            args_schema=EstornoArgs,
        ),
    ]
    return {ferramenta.name: ferramenta for ferramenta in ferramentas}
