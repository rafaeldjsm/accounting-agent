"""Loop integrado do AccountingAgent.

O modelo propõe; o código decide. Este módulo reúne as travas das Aulas 2 e
3 sobre function calling formal: estado explícito, aprovação humana, orçamento,
detecção de repetição/ciclo, erros seguidos, chamadas inválidas e recusa de
concluir uma tarefa de lançamento sem lançamento registrado.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Mapping
from typing import Any, Protocol

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import BaseTool

from accounting_agent.config import Settings
from accounting_agent.domain import Ledger
from accounting_agent.executor import ExecutorFerramentas, erro_como_observacao
from accounting_agent.policy import PoliticaExecucao
from accounting_agent.prompts import PROMPT_SISTEMA
from accounting_agent.state import EstadoAgente, StatusAgente
from accounting_agent.tools.factory import RISCOS, RiscoFerramenta, criar_ferramentas


class ModeloComFerramentas(Protocol):
    """Interface mínima esperada do modelo já ligado às ferramentas."""

    def invoke(self, mensagens: list[Any]) -> AIMessage:
        """Invoca o modelo com o histórico atual."""


class AccountingAgent:
    """Agente contábil com loop próprio e estado retomável."""

    def __init__(
        self,
        modelo: Any,
        *,
        ledger: Ledger | None = None,
        settings: Settings | None = None,
        ferramentas: Mapping[str, BaseTool] | None = None,
        nomes_ferramentas: Iterable[str] | None = None,
        exigir_lancamento: bool = True,
    ) -> None:
        self.settings = settings or Settings.from_env()
        self.ledger = ledger or Ledger()
        todas = dict(ferramentas or criar_ferramentas(self.ledger))
        if nomes_ferramentas is not None:
            nomes = list(nomes_ferramentas)
            desconhecidas = sorted(set(nomes) - set(todas))
            if desconhecidas:
                raise ValueError(f"ferramentas desconhecidas: {desconhecidas}")
            todas = {nome: todas[nome] for nome in nomes}
        if len(todas) >= 20:
            raise ValueError("exponha menos de 20 ferramentas por turno ao modelo")

        self.ferramentas = todas
        self.politica = PoliticaExecucao.from_settings(self.settings)
        self.executor = ExecutorFerramentas(
            self.ferramentas,
            politica=self.politica,
            max_tentativas=self.settings.max_tentativas_transitorias,
        )
        self.exigir_lancamento = exigir_lancamento
        self.modelo = self._ligar_ferramentas(modelo)
        self.estado: EstadoAgente | None = None

    def executar(self, objetivo: str) -> EstadoAgente:
        """Inicia uma tarefa nova e executa até concluir, pausar ou parar."""

        self.estado = EstadoAgente(
            objetivo=objetivo,
            mensagens=[SystemMessage(PROMPT_SISTEMA), HumanMessage(objetivo)],
        )
        return self._continuar()

    def aprovar_pendente(self) -> EstadoAgente:
        """Aprova a chamada pausada e retoma o loop."""

        estado = self._estado_obrigatorio()
        if estado.status is not StatusAgente.AGUARDANDO_APROVACAO:
            raise RuntimeError("não há chamada aguardando aprovação")
        chamada = estado.chamada_pendente
        if chamada is None:
            raise RuntimeError("estado de aprovação sem chamada pendente")
        estado.chamada_pendente = None
        estado.motivo_aprovacao = None
        estado.status = StatusAgente.EM_EXECUCAO
        estado.registrar_evento(f"aprovada chamada {chamada.get('name')}")
        mensagem = self.executor.executar(chamada)
        self._registrar_resultado(chamada, mensagem)
        if mensagem.status == "error":
            estado.erros_seguidos += 1
        else:
            estado.erros_seguidos = 0
        return self._continuar()

    def rejeitar_pendente(self, motivo: str = "rejeitada pelo usuário") -> EstadoAgente:
        """Rejeita a chamada pausada, devolve observação e retoma o loop."""

        estado = self._estado_obrigatorio()
        if estado.status is not StatusAgente.AGUARDANDO_APROVACAO:
            raise RuntimeError("não há chamada aguardando aprovação")
        chamada = estado.chamada_pendente or {}
        estado.chamada_pendente = None
        estado.motivo_aprovacao = None
        estado.status = StatusAgente.EM_EXECUCAO
        estado.mensagens.append(
            erro_como_observacao(chamada, f"operação não executada: {motivo}.")
        )
        estado.erros_seguidos += 1
        estado.registrar_evento(f"rejeitada chamada {chamada.get('name')}")
        return self._continuar()

    def _continuar(self) -> EstadoAgente:
        estado = self._estado_obrigatorio()
        while estado.voltas < self.settings.max_iteracoes:
            if self._orcamento_estourado():
                return self._interromper("orcamento_excedido")

            estado.voltas += 1
            try:
                ai = self.modelo.invoke(estado.mensagens)
            except Exception as erro:
                # Alguns provedores transformam tool call inválida em exceção
                # antes de existir AIMessage. Não fabricamos uma AIMessage:
                # registramos o erro de protocolo e paramos após repetições.
                estado.erros_seguidos += 1
                estado.registrar_evento(
                    f"erro de protocolo do provedor: {type(erro).__name__}"
                )
                if estado.erros_seguidos >= self.settings.max_erros_seguidos:
                    return self._interromper("erro_protocolo_repetido")
                estado.mensagens.append(
                    HumanMessage(
                        "[mensagem da aplicação] A resposta anterior não pôde "
                        "ser interpretada como chamada válida. Responda com uma "
                        "chamada de ferramenta válida ou com texto final."
                    )
                )
                continue

            if not isinstance(ai, AIMessage):
                ai = AIMessage(content=str(getattr(ai, "content", ai)))
            estado.mensagens.append(ai)
            self._registrar_uso(ai)

            if not ai.tool_calls and not ai.invalid_tool_calls:
                if self.exigir_lancamento and estado.lancamentos_registrados == 0:
                    estado.erros_seguidos += 1
                    estado.registrar_evento("finalização recusada sem lançamento")
                    if estado.erros_seguidos >= self.settings.max_erros_seguidos:
                        return self._interromper("finalizacao_sem_lancamento")
                    estado.mensagens.append(
                        HumanMessage(
                            "[mensagem da aplicação] A tarefa exige um lançamento "
                            "registrado. Consulte as ferramentas e registre, ou "
                            "explique qual dado essencial está faltando."
                        )
                    )
                    continue
                estado.status = StatusAgente.CONCLUIDO
                estado.motivo_parada = "resposta_final"
                estado.resposta_final = self._texto(ai.content)
                return estado

            houve_erro = False
            for invalida in ai.invalid_tool_calls:
                chamada_invalida = {
                    "id": invalida.get("id", "sem-id"),
                    "name": invalida.get("name", "ferramenta_desconhecida"),
                    "args": {},
                }
                estado.mensagens.append(
                    erro_como_observacao(
                        chamada_invalida,
                        "os argumentos não são um JSON válido. Reenvie a chamada "
                        "com argumentos estruturados válidos.",
                    )
                )
                houve_erro = True

            # Leituras independentes podem vir em paralelo do modelo; a
            # execução local é sequencial e determinística. Escritas também
            # são processadas uma a uma, com política e aprovação por chamada.
            for chamada in ai.tool_calls:
                assinatura = self._assinatura(chamada)
                if self._acao_repetida_ou_ciclo(assinatura):
                    estado.mensagens.append(
                        erro_como_observacao(
                            chamada,
                            "ação repetida ou ciclo detectado. Mude a estratégia "
                            "ou peça ajuda ao usuário.",
                        )
                    )
                    houve_erro = True
                    continue
                estado.assinaturas_acoes.append(assinatura)

                decisao = self.politica.avaliar(chamada)
                if not decisao.permitida:
                    estado.mensagens.append(
                        erro_como_observacao(chamada, decisao.motivo)
                    )
                    houve_erro = True
                    continue
                if decisao.exige_aprovacao:
                    estado.status = StatusAgente.AGUARDANDO_APROVACAO
                    estado.motivo_parada = "aprovacao_humana"
                    estado.chamada_pendente = dict(chamada)
                    estado.motivo_aprovacao = decisao.motivo
                    estado.registrar_evento(
                        f"pausa para aprovação: {chamada.get('name')}"
                    )
                    return estado

                mensagem = self.executor.executar(chamada)
                self._registrar_resultado(chamada, mensagem)
                houve_erro = houve_erro or mensagem.status == "error"

            estado.erros_seguidos = estado.erros_seguidos + 1 if houve_erro else 0
            if estado.erros_seguidos >= self.settings.max_erros_seguidos:
                return self._interromper("erros_repetidos")

        return self._interromper("limite_de_iteracoes")

    def _ligar_ferramentas(self, modelo: Any) -> ModeloComFerramentas:
        """Liga ferramentas quando o modelo suporta; aceita modelo simulado."""

        if hasattr(modelo, "bind_tools"):
            # parallel_tool_calls fica no padrão do provedor para leituras;
            # a segurança de escritas é garantida pela execução sequencial e
            # pela política, não pela confiança no paralelismo do modelo.
            return modelo.bind_tools(list(self.ferramentas.values()))
        return modelo

    def _registrar_resultado(
        self, chamada: Mapping[str, Any], mensagem: ToolMessage
    ) -> None:
        estado = self._estado_obrigatorio()
        estado.mensagens.append(mensagem)
        nome = str(chamada.get("name", ""))
        estado.registrar_evento(f"{nome} -> {mensagem.status}")
        if mensagem.status == "success" and RISCOS.get(nome) in {
            RiscoFerramenta.ESCRITA,
            RiscoFerramenta.ESCRITA_CRITICA,
        }:
            estado.lancamentos_registrados += 1

    def _registrar_uso(self, ai: AIMessage) -> None:
        estado = self._estado_obrigatorio()
        uso = getattr(ai, "usage_metadata", None) or {}
        estado.uso.registrar(
            entrada=uso.get("input_tokens"),
            saida=uso.get("output_tokens"),
            preco_entrada_milhao=self.settings.preco_entrada_usd_milhao,
            preco_saida_milhao=self.settings.preco_saida_usd_milhao,
        )

    def _orcamento_estourado(self) -> bool:
        estado = self._estado_obrigatorio()
        if (
            self.settings.orcamento_tokens is not None
            and estado.uso.tokens_total > self.settings.orcamento_tokens
        ):
            return True
        return bool(
            self.settings.orcamento_usd is not None
            and estado.uso.custo_estimado_usd > self.settings.orcamento_usd
        )

    def _acao_repetida_ou_ciclo(self, assinatura: str) -> bool:
        """Bloqueia repetição imediata e ciclo curto A-B-A."""

        historico = self._estado_obrigatorio().assinaturas_acoes
        return assinatura in historico[-2:]

    @staticmethod
    def _assinatura(chamada: Mapping[str, Any]) -> str:
        dados = {"name": chamada.get("name"), "args": chamada.get("args") or {}}
        bruto = json.dumps(dados, sort_keys=True, ensure_ascii=False, default=str)
        return hashlib.sha256(bruto.encode("utf-8")).hexdigest()

    @staticmethod
    def _texto(conteudo: Any) -> str:
        if isinstance(conteudo, str):
            return conteudo
        if isinstance(conteudo, list):
            partes: list[str] = []
            for bloco in conteudo:
                if isinstance(bloco, dict) and bloco.get("type") == "text":
                    partes.append(str(bloco.get("text", "")))
                elif isinstance(bloco, str):
                    partes.append(bloco)
            return "\n".join(parte for parte in partes if parte)
        return str(conteudo)

    def _interromper(self, motivo: str) -> EstadoAgente:
        estado = self._estado_obrigatorio()
        estado.status = StatusAgente.INTERROMPIDO
        estado.motivo_parada = motivo
        estado.registrar_evento(f"interrompido: {motivo}")
        return estado

    def _estado_obrigatorio(self) -> EstadoAgente:
        if self.estado is None:
            raise RuntimeError("execute uma tarefa antes de retomar o agente")
        return self.estado
