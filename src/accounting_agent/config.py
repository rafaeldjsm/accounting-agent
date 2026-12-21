"""Configuração central do AccountingAgent.

As configurações são lidas uma única vez a partir de variáveis de ambiente.
Segredos nunca são incluídos em ``repr`` nem registrados em logs.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

from dotenv import load_dotenv


def _decimal_env(nome: str, padrao: str) -> Decimal:
    """Lê um Decimal do ambiente, com erro claro se o valor for inválido."""

    bruto = os.getenv(nome, padrao)
    try:
        return Decimal(bruto)
    except InvalidOperation as exc:
        raise ValueError(f"{nome} deve ser um número decimal válido: {bruto!r}") from exc


def _int_env(nome: str, padrao: int) -> int:
    """Lê um inteiro positivo do ambiente."""

    bruto = os.getenv(nome, str(padrao))
    try:
        valor = int(bruto)
    except ValueError as exc:
        raise ValueError(f"{nome} deve ser um inteiro válido: {bruto!r}") from exc
    if valor <= 0:
        raise ValueError(f"{nome} deve ser maior que zero.")
    return valor


@dataclass(frozen=True, slots=True)
class Settings:
    """Parâmetros de execução do agente e do provedor de LLM."""

    llm_provider: str = "groq"
    llm_model: str = "qwen/qwen3.8-27b"
    groq_api_key: str | None = field(default=None, repr=False)
    google_api_key: str | None = field(default=None, repr=False)
    openai_api_key: str | None = field(default=None, repr=False)

    # Travas determinísticas aprendidas nas Aulas 2 e 3.
    limite_aprovacao: Decimal = Decimal("10000")
    max_iteracoes: int = 8
    max_erros_seguidos: int = 2
    max_tentativas_transitorias: int = 3
    orcamento_tokens: int | None = 30_000
    orcamento_usd: Decimal | None = Decimal("0.05")

    # Preços apenas para estimativa local; confira a tabela do provedor.
    preco_entrada_usd_milhao: Decimal = Decimal("0.80")
    preco_saida_usd_milhao: Decimal = Decimal("4.00")

    @classmethod
    def from_env(cls) -> "Settings":
        """Cria as configurações a partir do arquivo ``.env`` e do ambiente."""

        load_dotenv()
        orcamento_tokens_bruto = os.getenv("AGENT_TOKEN_BUDGET")
        orcamento_usd_bruto = os.getenv("AGENT_USD_BUDGET")
        return cls(
            llm_provider=os.getenv("LLM_PROVIDER", "groq").strip().lower(),
            llm_model=os.getenv("LLM_MODEL", "qwen/qwen3.8-27b").strip(),
            groq_api_key=os.getenv("GROQ_API_KEY") or None,
            google_api_key=os.getenv("GOOGLE_API_KEY") or None,
            openai_api_key=os.getenv("OPENAI_API_KEY") or None,
            limite_aprovacao=_decimal_env("AGENT_APPROVAL_LIMIT_BRL", "10000"),
            max_iteracoes=_int_env("AGENT_MAX_ITERATIONS", 8),
            max_erros_seguidos=_int_env("AGENT_MAX_CONSECUTIVE_ERRORS", 2),
            max_tentativas_transitorias=_int_env("AGENT_MAX_TRANSIENT_ATTEMPTS", 3),
            orcamento_tokens=(
                _int_env("AGENT_TOKEN_BUDGET", 30_000)
                if orcamento_tokens_bruto
                else 30_000
            ),
            orcamento_usd=(
                _decimal_env("AGENT_USD_BUDGET", "0.05")
                if orcamento_usd_bruto
                else Decimal("0.05")
            ),
            preco_entrada_usd_milhao=_decimal_env(
                "LLM_INPUT_PRICE_USD_PER_MILLION", "0.80"
            ),
            preco_saida_usd_milhao=_decimal_env(
                "LLM_OUTPUT_PRICE_USD_PER_MILLION", "4.00"
            ),
        )


# Compatibilidade com os notebooks da Aula 1.
_settings = Settings.from_env()
LLM_PROVIDER = _settings.llm_provider
LLM_MODEL = _settings.llm_model
GROQ_API_KEY = _settings.groq_api_key
