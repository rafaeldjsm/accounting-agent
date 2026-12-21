"""Testes das regras contábeis determinísticas."""

from decimal import Decimal

import pytest

from accounting_agent.domain import ErroFerramenta, Ledger


def test_busca_por_alias_e_nome() -> None:
    ledger = Ledger()
    assert ledger.buscar_contas("conta de luz") == [("4.1.05", "Energia elétrica")]
    assert ledger.buscar_contas("banco") == [("1.1.01", "Bancos")]


def test_registro_idempotente_nao_duplica() -> None:
    ledger = Ledger()
    dados = dict(
        debito="4.1.05",
        credito="1.1.01",
        valor=Decimal("890"),
        historico="Energia elétrica",
        chave_idempotencia="energia-890",
    )
    primeiro = ledger.registrar(**dados)
    segundo = ledger.registrar(**dados)
    assert primeiro.numero == segundo.numero == 1
    assert len(ledger.lancamentos) == 1


def test_debito_igual_credito_e_conta_inexistente() -> None:
    ledger = Ledger()
    with pytest.raises(ErroFerramenta, match="diferentes"):
        ledger.registrar(
            debito="1.1.01",
            credito="1.1.01",
            valor=Decimal("10"),
            historico="Teste",
        )
    with pytest.raises(ErroFerramenta, match="inexistente"):
        ledger.registrar(
            debito="9.9.99",
            credito="1.1.01",
            valor=Decimal("10"),
            historico="Teste",
        )


def test_estorno_cria_reverso_e_preserva_original() -> None:
    ledger = Ledger()
    original = ledger.registrar(
        debito="4.1.05",
        credito="1.1.01",
        valor=Decimal("890"),
        historico="Energia elétrica",
    )
    reverso = ledger.estornar(numero=original.numero, motivo="valor incorreto")
    assert len(ledger.lancamentos) == 2
    assert reverso.debito == original.credito
    assert reverso.credito == original.debito
    assert reverso.estorno_de == original.numero
    with pytest.raises(ErroFerramenta, match="já foi estornado"):
        ledger.estornar(numero=original.numero, motivo="tentativa repetida")
