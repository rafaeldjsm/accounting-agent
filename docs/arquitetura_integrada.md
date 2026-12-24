# Arquitetura integrada do AccountingAgent

## Objetivo

Reunir os critérios mais eficientes e seguros das Aulas 1 a 3 em um pacote
Python modular, mantendo o notebook como camada de estudo e demonstração.

O princípio central é: **o modelo propõe; o código determinístico valida,
autoriza, executa, registra e decide quando parar**.

## Decisões incorporadas

### Aula 1

- O LLM é probabilístico e não acessa dados externos sozinho.
- Contexto e memória pertencem à aplicação.
- Provedor e modelo ficam em configuração; segredos ficam fora do código.
- A troca de provedor fica restrita a `llm/client.py`.

### Aula 2

- Prompt é contrato, mas não é trava de segurança.
- Entrada do usuário e documentos são dados, não instruções de sistema.
- Estado explícito guarda voltas, erros, ações, orçamento e aprovação.
- Valor acima de R$ 10.000 pausa para aprovação humana.
- Finalizar sem lançamento é recusado quando a tarefa exige lançamento.
- Modelo simulado permite testar o loop sem gastar cota.

### Aula 3

- Function calling formal substitui o despacho manual por `if`s.
- Cada ferramenta tem nome, descrição, schema e responsabilidade únicos.
- Schemas Pydantic usam `extra="forbid"`; argumento inventado vira erro visível.
- Erros previsíveis viram `ToolMessage(status="error")`, preservando o
  pareamento chamada-resposta por `tool_call_id`.
- Retry automático só para erro transitório em leitura ou escrita idempotente.
- Contador de erros seguidos zera após sucesso.
- `invalid_tool_calls` impede concluir como sucesso uma resposta com JSON quebrado.
- Poucas ferramentas são expostas por turno.

### Correções posteriores à revisão

- Estorno cria lançamento reverso e preserva o original.
- Idempotência evita duplicidade em repetição de escrita.
- Orçamento de tokens e custo estimado pode interromper o loop.
- Repetição imediata e ciclo curto A-B-A são detectados.
- Exceção de protocolo do provedor é tratada separadamente de
  `invalid_tool_calls`.
- Débito igual a crédito e valor textual ambíguo são recusados no schema e
  também no domínio.

- Aprovação acima de R$ 10 mil e parada estruturada do loop são bloqueantes
  por desenho: sequenciais e anteriores à ferramenta, nunca checagens em
  paralelo. No Agents SDK da OpenAI, o guardrail de entrada em paralelo
  permitiu que um reembolso fosse enviado antes do bloqueio (teste de
  23/12/2026, versão 0.29.0); `run_in_parallel=False` evita. Checagem que
  protege dinheiro precisa rodar antes da ação: aqui, a política de risco
  decide antes do executor e, sem aprovação, a escrita nem é chamada.

## Módulos

| Módulo | Responsabilidade |
|---|---|
| `config.py` | Ambiente, limites, orçamento e preços estimados. |
| `domain.py` | `Ledger`, contas, lançamentos, estorno e regras contábeis puras. |
| `schemas.py` | Contratos Pydantic estritos das ferramentas. |
| `prompts.py` | Papel, regras e fronteira de confiança. |
| `policy.py` | Risco, aprovação humana e retry seguro. |
| `executor.py` | Execução segura, observação de erro e backoff. |
| `state.py` | Estado retomável, uso de tokens, custo e eventos. |
| `evaluation.py` | Modelo simulado e roteiros offline. |
| `agents/accounting_agent.py` | Loop integrado e retomada após aprovação. |
| `tools/factory.py` | Ferramentas LangChain ligadas a um `Ledger`. |
| `llm/client.py` | Criação do LLM por provedor. |

## Como executar

Instale em modo editável:

```powershell
pip install -e ".[dev]"
```

Rode os testes offline:

```powershell
python -m pytest -q
```

Abra o notebook integrado:

```text
notebooks/AccountingAgent_integrado.ipynb
```

A execução real com Groq vem desligada no notebook. Para ligar, configure
`.env` a partir de `.env.example` e altere `EXECUTAR_MODELO_REAL` para `True`.

## Limites

- O razão atual é em memória. Produção exige persistência transacional,
  autenticação, autorização e auditoria durável.
- A busca de contas é adequada ao plano pequeno de estudo. Plano grande pede
  índice ou RAG com avaliação própria.
- Custo é estimativa configurável, não fatura do provedor.
- Aprovação humana está modelada no estado, ainda sem interface ou fila de
  aprovadores.
