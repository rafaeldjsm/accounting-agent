"""Execução segura de chamadas de ferramenta."""

from __future__ import annotations

import time
from collections.abc import Callable, Mapping
from typing import Any

from langchain_core.messages import ToolMessage
from langchain_core.tools import BaseTool
from pydantic import ValidationError

from accounting_agent.domain import ErroFerramenta, ErroTransitorio
from accounting_agent.policy import PoliticaExecucao


def resumir_validacao(erro: ValidationError) -> str:
    """Resume um ValidationError em texto curto e acionável para o modelo."""

    partes: list[str] = []
    for item in erro.errors():
        campo = ".".join(str(parte) for parte in item.get("loc", ())) or "argumentos"
        partes.append(f"campo '{campo}': {item.get('msg', 'valor inválido')}")
    return "; ".join(partes)


def erro_como_observacao(chamada: Mapping[str, Any], mensagem: str) -> ToolMessage:
    """Cria ToolMessage de erro preservando o pareamento com a chamada."""

    return ToolMessage(
        content=f"ERRO: {mensagem}",
        tool_call_id=str(chamada.get("id", "sem-id")),
        name=str(chamada.get("name", "ferramenta_desconhecida")),
        status="error",
    )


class ExecutorFerramentas:
    """Executa chamadas transformando falhas previsíveis em observações.

    Erros inesperados também viram observação genérica para não derrubar o
    loop, mas são marcados como internos para auditoria. Em produção, esse
    evento deve gerar alerta; o modelo não recebe stack trace nem detalhes
    sensíveis da infraestrutura.
    """

    def __init__(
        self,
        ferramentas: Mapping[str, BaseTool],
        *,
        politica: PoliticaExecucao | None = None,
        max_tentativas: int = 3,
        espera_inicial: float = 0.2,
        dormir: Callable[[float], None] = time.sleep,
    ) -> None:
        self.ferramentas = dict(ferramentas)
        self.politica = politica or PoliticaExecucao()
        self.max_tentativas = max_tentativas
        self.espera_inicial = espera_inicial
        self.dormir = dormir

    def executar(self, chamada: Mapping[str, Any]) -> ToolMessage:
        """Executa uma chamada com retry apenas quando seguro."""

        nome = str(chamada.get("name", ""))
        ferramenta = self.ferramentas.get(nome)
        if ferramenta is None:
            disponiveis = ", ".join(sorted(self.ferramentas))
            return erro_como_observacao(
                chamada,
                f"a ferramenta '{nome}' não existe. Disponíveis: {disponiveis}.",
            )

        tentativas_permitidas = (
            self.max_tentativas if self.politica.pode_repetir(chamada) else 1
        )
        for tentativa in range(1, tentativas_permitidas + 1):
            try:
                resultado = ferramenta.invoke(dict(chamada))
                if isinstance(resultado, ToolMessage):
                    return resultado
                return ToolMessage(
                    content=str(resultado),
                    tool_call_id=str(chamada.get("id", "sem-id")),
                    name=nome,
                    status="success",
                )
            except ValidationError as erro:
                return erro_como_observacao(
                    chamada,
                    f"argumentos inválidos para '{nome}': {resumir_validacao(erro)}.",
                )
            except ErroFerramenta as erro:
                return erro_como_observacao(chamada, str(erro))
            except ErroTransitorio as erro:
                if tentativa >= tentativas_permitidas:
                    return erro_como_observacao(
                        chamada,
                        f"{erro}. Falhou após {tentativa} tentativa(s).",
                    )
                self.dormir(self.espera_inicial * (2 ** (tentativa - 1)))
            except Exception:  # fronteira de segurança do loop
                return erro_como_observacao(
                    chamada,
                    "erro interno inesperado ao executar a ferramenta. "
                    "Não repita a mesma chamada; solicite intervenção humana.",
                )
        raise AssertionError("fluxo de execução inalcançável")
