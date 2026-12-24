# AccountingAgent

Projeto do curso **Engenharia de Agentes de IA em Produção (I2A2)**.

O AccountingAgent é um assistente contábil em construção incremental. A versão
atual reúne os aprendizados das Aulas 1 a 3 em um pacote Python modular e em um
notebook consolidado, preservando os notebooks anteriores como registro do
processo de aprendizagem.

> **Princípio central:** o modelo propõe; o código determinístico valida,
> autoriza, executa, registra e decide quando parar.

## Comece por aqui

- Notebook consolidado: [`notebooks/AccountingAgent_integrado.ipynb`](notebooks/AccountingAgent_integrado.ipynb)
- Arquitetura e decisões: [`docs/arquitetura_integrada.md`](docs/arquitetura_integrada.md)
- Experimentos da Aula 1: [`docs/experimentos.md`](docs/experimentos.md)
- Testes offline: [`tests/`](tests/)

## O que a versão integrada faz

- Consulta contas pelo nome e devolve os códigos do plano de contas.
- Consulta saldo por código de conta.
- Registra lançamento em partidas dobradas com validação determinística.
- Estorna por lançamento reverso, preservando o lançamento original.
- Pausa para aprovação humana em valores acima do limite configurado e em estornos.
- Trata erro de ferramenta como observação para o modelo corrigir, sem derrubar o loop.
- Repete apenas erro transitório em leitura ou escrita idempotente.
- Controla iterações, erros seguidos, repetição, ciclo, tokens e custo estimado.
- Recusa concluir uma tarefa de lançamento sem lançamento registrado.
- Mantém estado retomável e trilha de eventos da execução.

## Mapa de fluxo

```mermaid
flowchart TD
    U[Pedido do usuário] --> P[Prompt e fronteira de confiança]
    P --> M[LLM propõe resposta ou tool call]
    M -->|Resposta final| F{Exige lançamento?}
    F -->|Sim, mas nenhum foi registrado| C[Correção da aplicação]
    C --> M
    F -->|Não ou já registrado| OK[Conclui com estado e custo]
    M -->|Tool call| S[Schema Pydantic estrito]
    S -->|Inválido| E[ToolMessage de erro]
    E --> M
    S -->|Válido| POL[Política de risco e aprovação]
    POL -->|Exige humano| H[Pausa retomável]
    H -->|Aprovado| EX[Executor seguro]
    H -->|Rejeitado| E
    POL -->|Permitido| EX
    EX --> D[Domínio contábil: Ledger]
    D -->|Sucesso| T[ToolMessage de sucesso]
    D -->|Erro de regra| E
    D -->|Erro transitório seguro| R[Retry com backoff]
    R --> EX
    T --> M
```

## Mapa da estrutura

```text
accounting-agent/
├── .env.example                 # Modelo de configuração, sem segredos
├── .gitignore
├── LICENSE
├── README.md                    # Este mapa do projeto
├── pyproject.toml               # Pacote, dependências e configuração do pytest
├── docs/
│   ├── arquitetura_integrada.md # Decisões da consolidação das Aulas 1 a 3
│   └── experimentos.md          # Registro dos experimentos da Aula 1
├── notebooks/
│   ├── AccountingAgent_integrado.ipynb  # Notebook consolidado atual
│   ├── 01_primeira_chamada_llm.ipynb    # Aula 1
│   ├── Aula02_01_prompts_para_agentes.ipynb
│   ├── Aula02_02_agent_loop_demo.ipynb
│   ├── Aula02_03_exercicio_AccountingAgent_0_2.ipynb
│   ├── Aula03_01_schemas_e_function_calling.ipynb
│   ├── Aula03_02_selecao_de_ferramentas.ipynb
│   ├── Aula03_03_tratamento_de_erros.ipynb
│   ├── Aula03_04_exercicio_AccountingAgent_0_3.ipynb
│   ├── Curso_de_Engenharia_de_Agentes_Exemplo_1.ipynb
│   └── testandoGroq.ipynb
├── src/
│   └── accounting_agent/
│       ├── __init__.py
│       ├── config.py            # Ambiente, limites, orçamento e preços
│       ├── domain.py            # Ledger e regras contábeis puras
│       ├── schemas.py           # Contratos Pydantic das ferramentas
│       ├── prompts.py           # Papel, regras e fronteira de confiança
│       ├── policy.py            # Risco, aprovação e retry seguro
│       ├── executor.py          # Execução segura e erro como observação
│       ├── state.py             # Estado retomável, tokens, custo e eventos
│       ├── evaluation.py        # Modelo simulado e roteiros offline
│       ├── agents/
│       │   └── accounting_agent.py  # Loop integrado do agente
│       ├── tools/
│       │   └── factory.py       # Ferramentas LangChain ligadas ao Ledger
│       ├── llm/
│       │   └── client.py        # Criação do LLM por provedor
│       └── skills/              # Reservado para habilidades futuras
└── tests/
    ├── conftest.py
    ├── test_agent.py
    ├── test_domain.py
    └── test_schemas_executor.py
```

## Mapa de módulos e responsabilidades

| Módulo | Responsabilidade | Não deve conhecer |
|---|---|---|
| `config.py` | Ler ambiente, limites, orçamento e preços estimados. | Regras contábeis e prompts. |
| `domain.py` | Contas, lançamentos, saldo, estorno reverso e idempotência. | LLM, LangChain e interface. |
| `schemas.py` | Validar forma, tipo, faixa e campos permitidos. | Saldo, aprovação e persistência. |
| `prompts.py` | Papel do agente, regras e fronteira de confiança. | Execução de ferramentas. |
| `policy.py` | Classificar risco, exigir aprovação e autorizar retry. | Conteúdo contábil detalhado. |
| `executor.py` | Executar chamada e transformar falha em `ToolMessage`. | Decidir o próximo passo do agente. |
| `state.py` | Guardar estado, orçamento, eventos e aprovação pendente. | Provedor de LLM. |
| `evaluation.py` | Simular modelo e roteiros determinísticos de teste. | API real e segredos. |
| `agents/accounting_agent.py` | Orquestrar loop, paradas, retomada e custo. | Detalhes internos do provedor. |
| `tools/factory.py` | Expor ferramentas claras e com schema próprio. | Política de aprovação. |
| `llm/client.py` | Criar Groq, Gemini ou OpenAI conforme configuração. | Regras contábeis. |

## Mapa dos notebooks

Os notebooks das aulas foram mantidos sem reescrita, como registro de
aprendizagem. O notebook consolidado importa o pacote em `src/` e demonstra o
comportamento atual sem concentrar a lógica nas células.

| Notebook | Papel no projeto |
|---|---|
| `AccountingAgent_integrado.ipynb` | Versão consolidada atual; demonstra fluxo feliz, schema estrito, aprovação, estorno, testes e execução real opcional desligada. |
| `01_primeira_chamada_llm.ipynb` | Aula 1: primeira chamada, temperatura, contexto, memória e limites do LLM. |
| `Aula02_01_prompts_para_agentes.ipynb` | Aula 2.1: prompts, saída estruturada e prompt injection. |
| `Aula02_02_agent_loop_demo.ipynb` | Aula 2.2: loop manual do agente. |
| `Aula02_03_exercicio_AccountingAgent_0_2.ipynb` | Aula 2.3: exercício 0.2, estado, aprovação e custo. |
| `Aula03_01_schemas_e_function_calling.ipynb` | Aula 3.1: schemas e function calling formal. |
| `Aula03_02_selecao_de_ferramentas.ipynb` | Aula 3.2: descrições, seleção, `tool_choice` e paralelismo. |
| `Aula03_03_tratamento_de_erros.ipynb` | Aula 3.3: erros como observação, retry e parada. |
| `Aula03_04_exercicio_AccountingAgent_0_3.ipynb` | Aula 3.4: exercício 0.3 com ferramentas executáveis. |
| `Curso_de_Engenharia_de_Agentes_Exemplo_1.ipynb` | Exemplo exploratório do curso. |
| `testandoGroq.ipynb` | Experimentos exploratórios com Groq. |

## Aprendizados incorporados

### Aula 1

- LLM é probabilístico e não acessa dados externos sozinho.
- Contexto e memória pertencem à aplicação.
- Provedor, modelo e segredos ficam fora do código de negócio.

### Aula 2

- Prompt é contrato, mas não é trava de segurança.
- Entrada do usuário e documentos são dados, não instruções de sistema.
- Estado explícito controla voltas, erros, ações, orçamento e aprovação.
- Valor alto exige humano; finalizar sem lançamento é recusado quando a tarefa exige lançamento.
- Modelo simulado permite testar o loop sem gastar cota.

### Aula 3

- Function calling formal substitui o despacho manual por cadeia de `if`s.
- Cada ferramenta tem nome, descrição, schema e responsabilidade únicos.
- Schemas usam `extra="forbid"`; argumento inventado vira erro visível.
- Erros previsíveis viram `ToolMessage(status="error")`, preservando o pareamento por `tool_call_id`.
- Retry automático só ocorre em erro transitório seguro.
- O contador de erros seguidos zera após sucesso.
- `invalid_tool_calls` impede concluir como sucesso uma resposta com JSON quebrado.
- Poucas ferramentas são expostas por turno para reduzir custo e confusão de seleção.

### Correções da consolidação

- Estorno cria lançamento reverso e preserva o original.
- Idempotência evita duplicidade em repetição de escrita.
- Orçamento de tokens e custo estimado pode interromper o loop.
- Repetição imediata e ciclo curto A-B-A são detectados.
- Exceção de protocolo do provedor é tratada separadamente de `invalid_tool_calls`.
- Débito igual a crédito e valor textual ambíguo são recusados.

### Aprovação bloqueante, nunca em paralelo

A aprovação para valores acima de R$ 10 mil e a parada estruturada do loop são
bloqueantes por desenho: sequenciais e anteriores à ferramenta, nunca
checagens em paralelo. Checagem que protege dinheiro precisa rodar antes da
ação; se a aprovação rodasse ao mesmo tempo que o lançamento, o lançamento
poderia acontecer antes do não.

A referência é um caso real: no Agents SDK da OpenAI, o guardrail de entrada
roda em paralelo por padrão e, em teste de 23/12/2026 com a versão 0.29.0, a
checagem rejeitou o pedido depois que um reembolso já tinha sido enviado. Com
`run_in_parallel=False`, a checagem roda antes e nada acontece se ela barrar.
Aqui, a política de risco decide antes do executor: sem aprovação, a
ferramenta de escrita nem é chamada.

## Configuração do ambiente

### Windows PowerShell

```powershell
git clone https://github.com/rafaeldjsm/accounting-agent.git
cd accounting-agent
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev]"
Copy-Item .env.example .env
```

Se o PowerShell bloquear a ativação do ambiente virtual:

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

### Linux ou macOS

```bash
git clone https://github.com/rafaeldjsm/accounting-agent.git
cd accounting-agent
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e ".[dev]"
cp .env.example .env
```

## Variáveis de ambiente

Preencha `.env` localmente. Nunca faça commit desse arquivo nem cole chaves em
notebooks.

```dotenv
LLM_PROVIDER=groq
LLM_MODEL=qwen/qwen3.8-27b
GROQ_API_KEY=

AGENT_APPROVAL_LIMIT_BRL=10000
AGENT_MAX_ITERATIONS=8
AGENT_MAX_CONSECUTIVE_ERRORS=2
AGENT_MAX_TRANSIENT_ATTEMPTS=3
AGENT_TOKEN_BUDGET=30000
AGENT_USD_BUDGET=0.05
```

Provedores previstos em `llm/client.py`: `groq`, `gemini` e `openai`. Gemini e
OpenAI exigem instalar o pacote LangChain correspondente e definir a chave do
provedor no ambiente.

## Executar testes

```bash
python -m pytest -q
```

Os testes são offline e não consomem cota de API.

## Executar o notebook consolidado

```bash
python -m ipykernel install --user --name accounting-agent --display-name "Python (accounting-agent)"
jupyter lab notebooks/AccountingAgent_integrado.ipynb
```

A célula de modelo real vem desligada com `EXECUTAR_MODELO_REAL = False`. Para
executar com o provedor configurado, preencha `.env`, altere a variável para
`True` e execute a célula uma vez, conferindo estado, eventos, tokens e custo.

## Uso mínimo em código

```python
from accounting_agent import AccountingAgent, Settings
from accounting_agent.llm.client import get_llm

settings = Settings.from_env()
agente = AccountingAgent(get_llm(settings=settings), settings=settings)
estado = agente.executar(
    "Paguei a conta de luz de R$ 890,00 pelo banco. Registre a despesa."
)
print(estado.resumo())
```

Se o estado retornar `aguardando_aprovacao`, revise a chamada pendente e use
`agente.aprovar_pendente()` ou `agente.rejeitar_pendente(motivo)`.

## Segurança

- Nunca compartilhe chaves de API nem faça commit de `.env`.
- Use apenas dados fictícios ou públicos nos experimentos com APIs externas.
- Não envie documentos internos, dados pessoais ou informações institucionais
  sensíveis para provedores externos.
- Prompt injection é mitigado por fronteira de confiança e validação
  determinística; prompt sozinho não elimina o risco.
- Escrita relevante deve passar por schema, domínio, política e, quando
  exigido, aprovação humana.

## Limites atuais

- O `Ledger` é em memória; reiniciar o processo apaga os lançamentos.
- A busca de contas atende ao plano pequeno de estudo. Plano grande pede índice
  ou RAG com avaliação própria.
- Custo é estimativa a partir de preços configurados, não fatura do provedor.
- Aprovação humana está modelada no estado, ainda sem interface ou fila de aprovadores.
- Ainda não há leitura de documentos fiscais, persistência transacional,
  autenticação, autorização por usuário nem auditoria durável.

## Próximos passos

- Persistir lançamentos e eventos com transação e trilha de auditoria.
- Avaliar seleção de ferramentas com casos ambíguos, repetições e pontuação de argumentos.
- Adicionar leitura controlada de documentos com evidência e revisão humana.
- Criar interface de aprovação e consulta do estado.
- Evoluir busca no plano de contas com índice ou RAG avaliado.

## Licença

MIT. Veja [`LICENSE`](LICENSE).
