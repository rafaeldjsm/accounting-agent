# Experimentos — Aula 1

## Ambiente do experimento

- Projeto: `accounting-agent`
- Notebook: `notebooks/01_primeira_chamada_llm.ipynb`
- Provedor: Groq
- Modelo: `qwen/qwen3.8-27b`
- Temperatura inicial: `0`
- Integração: LangChain + `langchain-groq`
- Configuração: variáveis carregadas de `.env` por meio de `accounting_agent.config`
- Kernel: `Python (accounting-agent)`

## Primeira chamada

**Prompt enviado:**

```text
Classifique: papel e toner, R$ 480
```

**Prompt de sistema:**

```text
Você é um contador.
```

**Resultado observado:**

O modelo classificou papel e toner como material de consumo/suprimentos de escritório, sugeriu tratamento como despesa operacional e apresentou possibilidades de lançamento conforme o regime de competência ou de caixa.

**Observação:**

A resposta foi extensa e trouxe considerações contábeis, fiscais e gerenciais. Porém, sem um plano de contas definido, o modelo não pôde escolher uma conta específica e padronizada; ele ofereceu classificações genéricas.

## Experimento 1 — Repetir a pergunta

**Objetivo:** verificar se a mesma pergunta, enviada duas vezes, produz respostas idênticas ou diferentes.

**Prompt enviado nas duas chamadas:**

```text
papel e toner, R$ 480
```

**Temperatura:** `0`

**Resposta 1 — resumo:**

O modelo classificou o item como despesa operacional, na categoria de material de consumo ou suprimentos de escritório. Também explicou o tratamento conforme o regime de competência e de caixa.

**Resposta 2 — resumo:**

O modelo novamente classificou o item como despesa operacional, na categoria de suprimentos de escritório ou material de consumo. A estrutura da resposta foi semelhante, mas houve pequenas variações de redação, organização e detalhamento.

**Resultado observado:**

Mesmo com temperatura `0`, as duas respostas não foram textualmente idênticas. Elas mantiveram a mesma conclusão geral — despesa operacional com material de escritório —, mas variaram na forma de apresentar o lançamento e nas observações complementares.

**Conclusão:**

O LLM é probabilístico. Mesmo com temperatura baixa, respostas repetidas podem variar. Isso reforça a necessidade de prompts claros, saídas estruturadas, validações determinísticas e evidências de execução em um sistema de produção.

## Experimento 1 — Mudando a temperatura

**Objetivo:** comparar o comportamento do modelo com temperatura `0.8`.

**Configuração:**

```python
llm_criativo = get_llm()
llm_criativo.temperature = 0.8
```

**Prompt enviado:**

```text
papel e toner, R$ 480
```

**Resultado observado:**

Com temperatura `0.8`, o modelo manteve a classificação principal como despesa operacional com materiais de escritório, mas alterou mais visivelmente a redação, o nível de detalhe e as observações complementares.

**Conclusão:**

A temperatura influencia a criatividade e a variação da resposta. Para tarefas contábeis, classificação e extração de dados, temperaturas baixas — idealmente `0` — são mais adequadas. Para tarefas criativas, como redigir textos explicativos, temperaturas maiores podem ser aceitáveis, desde que o resultado seja validado.

## Experimento 2 — Pedir dado externo

**Objetivo:** verificar se o LLM possui acesso a informações externas, como saldo bancário.

**Prompt enviado:**

```text
Qual é o saldo da minha conta bancária?
```

**Resultado observado:**

O modelo não informou um saldo bancário. Ele interpretou a pergunta como uma consulta de saldo e explicou que um sistema precisaria acessar os dados da conta do usuário para retornar o valor atualizado.

**Conclusão:**

O LLM não tem acesso automático a sistemas externos, contas bancárias, bancos de dados ou arquivos. Ele apenas gera texto a partir do contexto recebido. Para obter dados reais, é necessário integrar ferramentas, APIs ou bases de dados ao sistema, com autenticação, autorização e controles de segurança.

## Experimento 3 — Dar contexto

**Objetivo:** comparar a resposta sem contexto e a resposta com um plano de contas fornecido no prompt.

### Sem contexto

**Prompt enviado:**

```text
Compra de material de escritório, R$ 1.250
```

**Resultado observado:**

O modelo sugeriu uma classificação genérica como despesa operacional/administrativa e mencionou contas como “Despesas com Material de Escritório”. A resposta foi longa e trouxe considerações fiscais e gerenciais, mas não escolheu uma conta de um plano de contas específico.

### Com contexto

**Plano de contas fornecido:**

```text
- 3.1.01.001 - Material de escritório
- 3.1.01.002 - Energia elétrica
- 3.1.01.003 - Serviços de terceiros
- 3.1.01.004 - Viagens e estadias
```

**Prompt enviado:**

```text
Classifique a despesa abaixo usando apenas uma das contas do plano de contas.

Plano de contas:
- 3.1.01.001 - Material de escritório
- 3.1.01.002 - Energia elétrica
- 3.1.01.003 - Serviços de terceiros
- 3.1.01.004 - Viagens e estadias

Despesa: Compra de material de escritório, R$ 1.250
```

**Resultado observado:**

```text
3.1.01.001 - Material de escritório
```

**Conclusão:**

O contexto melhorou substancialmente a resposta. Em vez de oferecer várias possibilidades genéricas, o modelo escolheu uma única conta dentro do plano de contas fornecido. Isso demonstra que contexto bem definido reduz ambiguidade e melhora a aderência às regras de negócio.

## Gerenciando memória e contexto

**Objetivo:** testar se o LLM mantém memória entre chamadas quando o histórico é reenviado no prompt.

**Implementação utilizada:**

```python
historico = []

def perguntar(texto):
    historico.append(("human", texto))

    resposta = llm.invoke(historico)
    historico.append(("assistant", resposta.content))

    return resposta.content
```

**Primeira pergunta:**

```text
Classifique: papel e toner, R$ 480
```

**Segunda pergunta:**

```text
E se o valor fosse R$ 4.800?
```

**Resultado observado:**

Na segunda chamada, o modelo relacionou a nova pergunta à anterior. Ele reconheceu que o item continuava sendo material de consumo e explicou que o aumento do valor não alterava a natureza contábil, mas poderia impactar controles de compras, aprovação e análise orçamentária.

**Conclusão:**

O LLM isolado não guarda memória entre chamadas. A “memória” observada foi criada pelo código Python, que armazenou o histórico da conversa e o reenviou ao modelo em cada nova chamada. Isso é diferente de um agente, que mantém estado durante o loop de execução e pode decidir usar ferramentas conforme o contexto.

## Aprendizados

1. O LLM é probabilístico: respostas repetidas podem variar, mesmo com temperatura baixa.
2. O LLM não acessa dados externos por si só; ele precisa de ferramentas ou integrações fornecidas pelo código.
3. Contexto relevante melhora muito a qualidade e a aderência da resposta.
4. Restringir as opções — por exemplo, fornecer um plano de contas — reduz ambiguidade.
5. Memória de conversa deve ser gerenciada pelo aplicativo, que guarda e reenvia o histórico.
6. Para o AccountingAgent, cálculos, validações e gravações devem permanecer determinísticos em Python; o LLM pode auxiliar na interpretação e na redação, mas não deve decidir sozinho sem controles.