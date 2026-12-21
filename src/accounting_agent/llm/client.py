"""Criação do modelo de linguagem.

O restante do pacote depende apenas da interface de chat com ferramentas.
Trocar Groq por Gemini ou OpenAI deve ficar restrito a este módulo e à
configuração, sem espalhar detalhes de provedor pelo agente.
"""

from __future__ import annotations

from accounting_agent.config import Settings


def get_llm(
    *,
    settings: Settings | None = None,
    max_tokens: int = 1000,
    temperature: float = 0,
):
    """Cria o LLM configurado, sem retries automáticos escondidos."""

    settings = settings or Settings.from_env()
    provider = settings.llm_provider

    if provider == "groq":
        if not settings.groq_api_key:
            raise RuntimeError("defina GROQ_API_KEY no ambiente ou no .env")
        from langchain_groq import ChatGroq

        return ChatGroq(
            model=settings.llm_model,
            api_key=settings.groq_api_key,
            temperature=temperature,
            max_tokens=max_tokens,
            reasoning_effort="none",
            timeout=60,
            max_retries=0,
        )

    if provider in {"gemini", "google"}:
        if not settings.google_api_key:
            raise RuntimeError("defina GOOGLE_API_KEY no ambiente ou no .env")
        try:
            from langchain_google_genai import ChatGoogleGenerativeAI
        except ImportError as exc:
            raise RuntimeError(
                "instale langchain-google-genai para usar o provedor Gemini"
            ) from exc
        return ChatGoogleGenerativeAI(
            model=settings.llm_model,
            api_key=settings.google_api_key,
            temperature=temperature,
            max_output_tokens=max_tokens,
            timeout=60,
            max_retries=0,
        )

    if provider == "openai":
        if not settings.openai_api_key:
            raise RuntimeError("defina OPENAI_API_KEY no ambiente ou no .env")
        try:
            from langchain_openai import ChatOpenAI
        except ImportError as exc:
            raise RuntimeError(
                "instale langchain-openai para usar o provedor OpenAI"
            ) from exc
        return ChatOpenAI(
            model=settings.llm_model,
            api_key=settings.openai_api_key,
            temperature=temperature,
            max_tokens=max_tokens,
            timeout=60,
            max_retries=0,
        )

    raise ValueError(
        f"LLM_PROVIDER não suportado: {provider!r}. Use groq, gemini ou openai."
    )
