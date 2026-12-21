"""Schemas estritos dos argumentos das ferramentas.

Schema valida forma, tipo, faixa e campos permitidos. Existência da conta,
saldo, duplicidade e aprovação dependem de estado e ficam no domínio ou na
política de execução.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

CODIGO_CONTA = r"^\d+(?:\.\d+)+$"
CodigoConta = Annotated[
    str,
    Field(
        pattern=CODIGO_CONTA,
        description="Código existente no plano de contas, como '4.1.05'.",
    ),
]


class SchemaEstrito(BaseModel):
    """Base comum: campo inventado pelo modelo é erro, nunca silêncio."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ConsultaPlanoArgs(SchemaEstrito):
    """Argumentos para buscar uma conta pelo nome."""

    termo: str = Field(
        min_length=2,
        max_length=80,
        description="Parte do nome da conta, por exemplo 'energia' ou 'banco'.",
    )


class ConsultaSaldoArgs(SchemaEstrito):
    """Argumentos para consultar o saldo de uma conta."""

    conta: CodigoConta


class LancamentoArgs(SchemaEstrito):
    """Argumentos para criar um lançamento em partidas dobradas."""

    debito: CodigoConta
    credito: CodigoConta
    valor: Decimal = Field(
        gt=0,
        le=Decimal("1000000000"),
        description="Valor em reais, maior que zero. Envie número, não texto por extenso.",
    )
    historico: str = Field(
        min_length=3,
        max_length=240,
        description="Texto curto e factual explicando a operação.",
    )
    data: date | None = Field(
        default=None,
        description="Data do lançamento no formato AAAA-MM-DD; omita para usar hoje.",
    )
    documento: str | None = Field(
        default=None,
        max_length=120,
        description="Identificador do documento de origem, quando houver.",
    )
    evidencia: str | None = Field(
        default=None,
        max_length=500,
        description="Referência curta à evidência que sustenta o lançamento.",
    )
    chave_idempotencia: str | None = Field(
        default=None,
        min_length=8,
        max_length=120,
        description=(
            "Chave estável da operação para evitar duplicidade em repetições. "
            "Reutilize a mesma chave somente para a mesma operação."
        ),
    )

    @field_validator("valor", mode="before")
    @classmethod
    def _rejeitar_valor_textual_ambiguo(cls, valor: object) -> object:
        """Evita interpretar '890,00' ou 'oitocentos' como número válido."""

        if isinstance(valor, str):
            raise ValueError("valor deve ser enviado como número JSON, não texto")
        return valor

    @model_validator(mode="after")
    def _debito_diferente_do_credito(self) -> "LancamentoArgs":
        if self.debito == self.credito:
            raise ValueError("débito e crédito devem ser contas diferentes")
        return self


class EstornoArgs(SchemaEstrito):
    """Argumentos para estornar um lançamento existente."""

    numero: int = Field(
        gt=0,
        description="Número identificador do lançamento já registrado.",
    )
    motivo: str = Field(
        min_length=5,
        max_length=240,
        description="Motivo factual do estorno, com ao menos 5 caracteres.",
    )
