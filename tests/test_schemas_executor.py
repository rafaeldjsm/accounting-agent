"""Testes de schema estrito, erros como observação e retry seguro."""

from langchain_core.tools import StructuredTool
from pydantic import BaseModel, ConfigDict

from accounting_agent.domain import ErroTransitorio, Ledger
from accounting_agent.evaluation import chamada
from accounting_agent.executor import ExecutorFerramentas
from accounting_agent.tools.factory import criar_ferramentas


def test_argumento_inventado_e_apontado() -> None:
    executor = ExecutorFerramentas(criar_ferramentas(Ledger()))
    mensagem = executor.executar(
        chamada("registrar_lancamento", {"conta": "9.9.99"}, "t7")
    )
    assert mensagem.status == "error"
    assert "conta" in mensagem.content
    assert "Extra inputs are not permitted" in mensagem.content


def test_valor_textual_e_debito_igual_credito() -> None:
    executor = ExecutorFerramentas(criar_ferramentas(Ledger()))
    textual = executor.executar(
        chamada(
            "registrar_lancamento",
            {
                "debito": "4.1.05",
                "credito": "1.1.01",
                "valor": "oitocentos e noventa",
                "historico": "luz",
            },
            "a",
        )
    )
    igual = executor.executar(
        chamada(
            "registrar_lancamento",
            {
                "debito": "1.1.01",
                "credito": "1.1.01",
                "valor": 10,
                "historico": "teste",
            },
            "b",
        )
    )
    assert textual.status == igual.status == "error"
    assert "número JSON" in textual.content
    assert "diferentes" in igual.content


class ArgsInstavel(BaseModel):
    model_config = ConfigDict(extra="forbid")
    x: str


def test_retry_transitorio_apenas_quando_seguro() -> None:
    tentativas = {"n": 0}

    def instavel(x: str) -> str:
        """Falha duas vezes e depois funciona."""

        tentativas["n"] += 1
        if tentativas["n"] <= 2:
            raise ErroTransitorio("timeout")
        return "ok"

    ferramenta = StructuredTool.from_function(
        func=instavel, name="consultar_saldo", args_schema=ArgsInstavel
    )
    executor = ExecutorFerramentas(
        {"consultar_saldo": ferramenta}, espera_inicial=0, dormir=lambda _: None
    )
    mensagem = executor.executar(chamada("consultar_saldo", {"x": "a"}, "c"))
    assert mensagem.status == "success"
    assert tentativas["n"] == 3
