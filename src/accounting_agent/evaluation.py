"""Modelos simulados e cenários offline de avaliação."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from langchain_core.messages import AIMessage


def chamada(nome: str, args: dict[str, Any], id_: str) -> dict[str, Any]:
    """Cria uma chamada de ferramenta no formato do LangChain."""

    return {"name": nome, "args": args, "id": id_, "type": "tool_call"}


class ModeloSimulado:
    """Modelo determinístico com roteiro de respostas, sem custo de API."""

    def __init__(self, roteiro: Sequence[AIMessage]) -> None:
        self.roteiro = list(roteiro)
        self.historicos: list[list[Any]] = []

    def invoke(self, mensagens: list[Any]) -> AIMessage:
        """Devolve a próxima resposta roteirizada."""

        self.historicos.append(list(mensagens))
        if not self.roteiro:
            raise RuntimeError("roteiro do ModeloSimulado terminou")
        return self.roteiro.pop(0)


def roteiro_lancamento_energia() -> list[AIMessage]:
    """Fluxo feliz: consultar contas, registrar e confirmar."""

    return [
        AIMessage(
            content="",
            tool_calls=[
                chamada("consultar_plano_de_contas", {"termo": "energia"}, "1"),
                chamada("consultar_plano_de_contas", {"termo": "banco"}, "2"),
            ],
            usage_metadata={"input_tokens": 500, "output_tokens": 60, "total_tokens": 560},
        ),
        AIMessage(
            content="",
            tool_calls=[
                chamada(
                    "registrar_lancamento",
                    {
                        "debito": "4.1.05",
                        "credito": "1.1.01",
                        "valor": 890,
                        "historico": "Pagamento da conta de energia elétrica",
                        "chave_idempotencia": "energia-2026-12-890",
                    },
                    "3",
                )
            ],
            usage_metadata={"input_tokens": 650, "output_tokens": 80, "total_tokens": 730},
        ),
        AIMessage(
            content=(
                "Lançamento 1 registrado: débito 4.1.05, crédito 1.1.01, "
                "valor R$ 890,00."
            ),
            usage_metadata={"input_tokens": 700, "output_tokens": 40, "total_tokens": 740},
        ),
    ]
