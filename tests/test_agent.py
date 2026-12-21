"""Testes do loop integrado com modelo simulado."""

from decimal import Decimal

from langchain_core.messages import AIMessage

from accounting_agent import AccountingAgent, Settings
from accounting_agent.evaluation import ModeloSimulado, chamada, roteiro_lancamento_energia
from accounting_agent.state import StatusAgente


def agente(roteiro, **kwargs) -> AccountingAgent:
    return AccountingAgent(
        ModeloSimulado(roteiro), settings=Settings(), **kwargs
    )


def test_fluxo_feliz_com_custo_e_estado() -> None:
    agente_obj = agente(roteiro_lancamento_energia())
    estado = agente_obj.executar("Paguei a luz de oitocentos e noventa pelo banco.")
    assert estado.status is StatusAgente.CONCLUIDO
    assert estado.lancamentos_registrados == 1
    assert estado.uso.tokens_total == 2030
    assert estado.uso.custo_estimado_usd == Decimal("0.00220")


def test_valor_alto_pausa_e_retoma_apos_aprovacao() -> None:
    roteiro = [
        AIMessage(
            content="",
            tool_calls=[
                chamada(
                    "registrar_lancamento",
                    {
                        "debito": "4.1.09",
                        "credito": "1.1.01",
                        "valor": 15000,
                        "historico": "Aluguel",
                        "chave_idempotencia": "aluguel-15000",
                    },
                    "1",
                )
            ],
        ),
        AIMessage(content="Lançamento aprovado e registrado."),
    ]
    agente_obj = agente(roteiro)
    estado = agente_obj.executar("Registre aluguel de R$ 15.000.")
    assert estado.status is StatusAgente.AGUARDANDO_APROVACAO
    assert len(agente_obj.ledger.lancamentos) == 0
    estado = agente_obj.aprovar_pendente()
    assert estado.status is StatusAgente.CONCLUIDO
    assert len(agente_obj.ledger.lancamentos) == 1


def test_finalizacao_sem_lancamento_e_recusada() -> None:
    roteiro = [
        AIMessage(content="Pronto."),
        AIMessage(content="Pronto de novo."),
    ]
    estado = agente(roteiro).executar("Registre a operação.")
    assert estado.status is StatusAgente.INTERROMPIDO
    assert estado.motivo_parada == "finalizacao_sem_lancamento"


def test_invalid_tool_calls_nao_conclui_como_sucesso() -> None:
    roteiro = [
        AIMessage(
            content="",
            invalid_tool_calls=[
                {
                    "name": "registrar_lancamento",
                    "args": "{quebrado",
                    "id": "inv1",
                    "error": "JSON inválido",
                    "type": "invalid_tool_call",
                }
            ],
        ),
        AIMessage(content="Não consegui registrar."),
    ]
    estado = agente(roteiro).executar("Registre.")
    assert estado.motivo_parada == "finalizacao_sem_lancamento"
    assert any("JSON válido" in str(m.content) for m in estado.mensagens)


def test_contador_erros_seguidos_zera_apos_sucesso() -> None:
    roteiro = [
        AIMessage(
            content="",
            tool_calls=[chamada("pagar", {}, "1")],
        ),
        AIMessage(
            content="",
            tool_calls=[
                chamada("consultar_plano_de_contas", {"termo": "energia"}, "2")
            ],
        ),
        AIMessage(
            content="",
            tool_calls=[chamada("pagar", {}, "3")],
        ),
        AIMessage(content="Preciso de ajuda."),
    ]
    estado = agente(roteiro).executar("Registre.")
    # Erro, sucesso, erro: o contador final é 1, não 2; por isso o loop não
    # para por erros repetidos antes da resposta final recusada.
    assert estado.erros_seguidos == 2  # +1 pela finalização sem lançamento
    assert estado.motivo_parada == "finalizacao_sem_lancamento"
