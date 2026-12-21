"""Domínio contábil determinístico.

Este módulo não conhece LLM, LangChain ou prompts. Ele concentra as regras
que devem continuar verdadeiras mesmo se o modelo, o provedor ou a interface
mudarem: contas existentes, débito diferente de crédito, imutabilidade,
estorno por lançamento reverso e idempotência.
"""

from __future__ import annotations

import hashlib
import json
import unicodedata
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from difflib import SequenceMatcher
from typing import Mapping


class ErroFerramenta(Exception):
    """Erro previsível de regra de negócio; o modelo pode corrigir."""


class ErroTransitorio(Exception):
    """Falha temporária, como timeout; repetir a mesma chamada pode funcionar."""


def normalizar_texto(texto: str) -> str:
    """Remove acentos, baixa a caixa e compacta espaços."""

    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore")
    return " ".join(sem_acento.decode("ascii").lower().strip().split())


def quantizar_moeda(valor: Decimal) -> Decimal:
    """Arredonda um valor monetário para centavos."""

    return valor.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


PLANO_DE_CONTAS_PADRAO: dict[str, str] = {
    "1.1.01": "Bancos",
    "1.1.02": "Caixa",
    "4.1.01": "Material de escritório",
    "4.1.05": "Energia elétrica",
    "4.1.07": "Telefone e internet",
    "4.1.09": "Aluguel",
}

ALIASES_PADRAO: dict[str, str] = {
    "banco": "1.1.01",
    "conta bancaria": "1.1.01",
    "luz": "4.1.05",
    "conta de luz": "4.1.05",
    "energia": "4.1.05",
    "internet": "4.1.07",
    "telefone": "4.1.07",
}


@dataclass(frozen=True, slots=True)
class Lancamento:
    """Lançamento contábil imutável registrado no razão em memória."""

    numero: int
    debito: str
    credito: str
    valor: Decimal
    historico: str
    data: date
    documento: str | None = None
    evidencia: str | None = None
    chave_idempotencia: str | None = None
    estorno_de: int | None = None
    motivo_estorno: str | None = None

    def resumo(self) -> str:
        """Devolve uma descrição curta e auditável do lançamento."""

        texto = (
            f"lançamento {self.numero} registrado: D {self.debito} / "
            f"C {self.credito} / R$ {self.valor:,.2f} em {self.data.isoformat()}"
        )
        if self.estorno_de is not None:
            texto += f" (estorno do lançamento {self.estorno_de})"
        return texto


@dataclass(slots=True)
class Ledger:
    """Razão em memória usado nos estudos e testes.

    Em produção, esta classe seria substituída por um repositório persistente
    com transação, controle de acesso e trilha de auditoria. A interface das
    ferramentas e do agente não precisaria mudar.
    """

    plano_de_contas: dict[str, str] = field(
        default_factory=lambda: dict(PLANO_DE_CONTAS_PADRAO)
    )
    aliases: dict[str, str] = field(default_factory=lambda: dict(ALIASES_PADRAO))
    saldos_iniciais: dict[str, Decimal] = field(
        default_factory=lambda: {
            "1.1.01": Decimal("52300.00"),
            "1.1.02": Decimal("1150.00"),
        }
    )
    lancamentos: dict[int, Lancamento] = field(default_factory=dict)
    _proximo_numero: int = 1
    _por_idempotencia: dict[str, int] = field(default_factory=dict)
    _estornados: set[int] = field(default_factory=set)

    def buscar_contas(self, termo: str, *, limite: int = 5) -> list[tuple[str, str]]:
        """Busca contas por alias, substring e similaridade conservadora.

        Conta errada é pior do que nenhuma conta. Por isso a busca fuzzy só
        aceita similaridade alta e devolve erro quando há ambiguidade forte.
        """

        termo_norm = normalizar_texto(termo)
        if not termo_norm:
            raise ErroFerramenta("informe um termo de busca não vazio.")

        if termo_norm in self.aliases:
            codigo = self.aliases[termo_norm]
            return [(codigo, self.plano_de_contas[codigo])]

        exatas = [
            (codigo, nome)
            for codigo, nome in self.plano_de_contas.items()
            if termo_norm in normalizar_texto(nome)
            or all(parte in normalizar_texto(nome) for parte in termo_norm.split())
        ]
        if exatas:
            return exatas[:limite]

        pontuadas = sorted(
            (
                (
                    SequenceMatcher(
                        None, termo_norm, normalizar_texto(nome)
                    ).ratio(),
                    codigo,
                    nome,
                )
                for codigo, nome in self.plano_de_contas.items()
            ),
            reverse=True,
        )
        if not pontuadas or pontuadas[0][0] < 0.85:
            raise ErroFerramenta(
                f"nenhuma conta encontrada para '{termo}'. Tente outro termo."
            )
        if len(pontuadas) > 1 and pontuadas[0][0] - pontuadas[1][0] < 0.05:
            raise ErroFerramenta(
                f"busca ambígua para '{termo}'. Refine o termo antes de lançar."
            )
        return [(pontuadas[0][1], pontuadas[0][2])]

    def saldo(self, conta: str) -> Decimal:
        """Calcula o saldo a partir do saldo inicial e dos lançamentos."""

        self._exigir_conta(conta)
        saldo = self.saldos_iniciais.get(conta, Decimal("0"))
        for lancamento in self.lancamentos.values():
            if lancamento.debito == conta:
                saldo += lancamento.valor
            if lancamento.credito == conta:
                saldo -= lancamento.valor
        return quantizar_moeda(saldo)

    def registrar(
        self,
        *,
        debito: str,
        credito: str,
        valor: Decimal,
        historico: str,
        data_lancamento: date | None = None,
        documento: str | None = None,
        evidencia: str | None = None,
        chave_idempotencia: str | None = None,
    ) -> Lancamento:
        """Registra um lançamento novo, sem sobrescrever lançamentos antigos."""

        valor = quantizar_moeda(valor)
        self._validar_lancamento(debito, credito, valor, historico)

        if chave_idempotencia:
            numero_existente = self._por_idempotencia.get(chave_idempotencia)
            if numero_existente is not None:
                existente = self.lancamentos[numero_existente]
                if (
                    existente.debito,
                    existente.credito,
                    existente.valor,
                    existente.historico,
                ) != (debito, credito, valor, historico.strip()):
                    raise ErroFerramenta(
                        "chave de idempotência já usada com dados diferentes."
                    )
                return existente

        lancamento = Lancamento(
            numero=self._proximo_numero,
            debito=debito,
            credito=credito,
            valor=valor,
            historico=historico.strip(),
            data=data_lancamento or date.today(),
            documento=documento,
            evidencia=evidencia,
            chave_idempotencia=chave_idempotencia,
        )
        self.lancamentos[lancamento.numero] = lancamento
        self._proximo_numero += 1
        if chave_idempotencia:
            self._por_idempotencia[chave_idempotencia] = lancamento.numero
        return lancamento

    def estornar(self, *, numero: int, motivo: str) -> Lancamento:
        """Estorna por lançamento reverso, preservando o histórico."""

        original = self.lancamentos.get(numero)
        if original is None:
            raise ErroFerramenta(f"lançamento {numero} não existe.")
        if numero in self._estornados:
            raise ErroFerramenta(f"lançamento {numero} já foi estornado.")
        if original.estorno_de is not None:
            raise ErroFerramenta("não estorne um lançamento de estorno.")

        reverso = self.registrar(
            debito=original.credito,
            credito=original.debito,
            valor=original.valor,
            historico=f"Estorno do lançamento {numero}: {motivo.strip()}",
            documento=original.documento,
            evidencia=original.evidencia,
            chave_idempotencia=f"estorno:{numero}",
        )
        # Recria o objeto com os metadados de estorno, mantendo imutabilidade
        # externa: o dicionário só passa a apontar para a versão completa.
        reverso = Lancamento(
            numero=reverso.numero,
            debito=reverso.debito,
            credito=reverso.credito,
            valor=reverso.valor,
            historico=reverso.historico,
            data=reverso.data,
            documento=reverso.documento,
            evidencia=reverso.evidencia,
            chave_idempotencia=reverso.chave_idempotencia,
            estorno_de=numero,
            motivo_estorno=motivo.strip(),
        )
        self.lancamentos[reverso.numero] = reverso
        self._estornados.add(numero)
        return reverso

    def assinatura(self, dados: Mapping[str, object]) -> str:
        """Gera assinatura estável para detectar repetição de ação."""

        bruto = json.dumps(dados, sort_keys=True, ensure_ascii=False, default=str)
        return hashlib.sha256(bruto.encode("utf-8")).hexdigest()

    def _exigir_conta(self, conta: str) -> None:
        if conta not in self.plano_de_contas:
            raise ErroFerramenta(
                f"conta inexistente: {conta}. Consulte o plano de contas."
            )

    def _validar_lancamento(
        self, debito: str, credito: str, valor: Decimal, historico: str
    ) -> None:
        self._exigir_conta(debito)
        self._exigir_conta(credito)
        if debito == credito:
            raise ErroFerramenta("débito e crédito devem ser contas diferentes.")
        if not valor.is_finite() or valor <= 0:
            raise ErroFerramenta("valor deve ser finito e maior que zero.")
        if len(historico.strip()) < 3:
            raise ErroFerramenta("histórico deve ter ao menos 3 caracteres.")
