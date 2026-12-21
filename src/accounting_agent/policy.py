"""Política determinística de aprovação e paralelismo."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any, Mapping

from accounting_agent.config import Settings
from accounting_agent.tools.factory import RISCOS, RiscoFerramenta


@dataclass(frozen=True, slots=True)
class DecisaoPolitica:
    """Resultado da avaliação de uma chamada proposta pelo modelo."""

    permitida: bool
    exige_aprovacao: bool = False
    motivo: str = ""


@dataclass(frozen=True, slots=True)
class PoliticaExecucao:
    """Regras que o prompt não pode afrouxar."""

    limite_aprovacao: Decimal = Decimal("10000")
    aprovar_estornos: bool = True
    aprovar_escritas_sem_idempotencia_acima_do_limite: bool = True

    @classmethod
    def from_settings(cls, settings: Settings) -> "PoliticaExecucao":
        """Cria a política a partir das configurações do ambiente."""

        return cls(limite_aprovacao=settings.limite_aprovacao)

    def avaliar(self, chamada: Mapping[str, Any]) -> DecisaoPolitica:
        """Decide se uma chamada pode executar ou precisa de humano."""

        nome = str(chamada.get("name", ""))
        args = chamada.get("args") or {}
        risco = RISCOS.get(nome)
        if risco is None:
            return DecisaoPolitica(False, motivo=f"ferramenta desconhecida: {nome}")
        if risco is RiscoFerramenta.LEITURA:
            return DecisaoPolitica(True)
        if risco is RiscoFerramenta.ESCRITA_CRITICA and self.aprovar_estornos:
            return DecisaoPolitica(
                True,
                exige_aprovacao=True,
                motivo="estorno altera o razão e exige aprovação humana",
            )
        if nome == "registrar_lancamento":
            try:
                valor = Decimal(str(args.get("valor", "0")))
            except InvalidOperation:
                return DecisaoPolitica(False, motivo="valor inválido")
            if valor > self.limite_aprovacao:
                return DecisaoPolitica(
                    True,
                    exige_aprovacao=True,
                    motivo=(
                        f"valor R$ {valor:,.2f} acima do limite de aprovação "
                        f"R$ {self.limite_aprovacao:,.2f}"
                    ),
                )
        return DecisaoPolitica(True)

    def pode_repetir(self, chamada: Mapping[str, Any]) -> bool:
        """Retry automático só para leitura ou escrita idempotente."""

        nome = str(chamada.get("name", ""))
        if RISCOS.get(nome) is RiscoFerramenta.LEITURA:
            return True
        args = chamada.get("args") or {}
        return bool(args.get("chave_idempotencia"))
