from functools import lru_cache
import os
from dotenv import load_dotenv

from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

load_dotenv()

def get_env_var(*names: str) -> str | None:
    """Find an environment variable matching any given name, case-insensitively."""
    env_lower = {k.lower(): v for k, v in os.environ.items() if v}
    for name in names:
        val = os.getenv(name)
        if val:
            return val
        val_lower = env_lower.get(name.lower())
        if val_lower:
            return val_lower
    return None

@lru_cache(maxsize=1)
def get_llm():
    google_key = get_env_var("GEMINI_API_KEY", "GOOGLE_API_KEY", "GEMINI_KEY", "GOOGLE_KEY")
    if google_key:
        from langchain_google_genai import ChatGoogleGenerativeAI

        primary_model = get_env_var("GEMINI_MODEL") or "gemini-flash-lite-latest"
        llm = ChatGoogleGenerativeAI(
            model=primary_model,
            google_api_key=google_key,
            temperature=0,
        )
        try:
            fallback_model = "gemini-3.1-flash-lite"
            if primary_model != fallback_model:
                fallback_llm = ChatGoogleGenerativeAI(
                    model=fallback_model,
                    google_api_key=google_key,
                    temperature=0,
                )
                return llm.with_fallbacks([fallback_llm])
        except Exception:
            pass
        return llm

    groq_key = get_env_var("GROQ_API_KEY", "GROQ_KEY")
    if groq_key:
        from langchain_groq import ChatGroq

        return ChatGroq(
            model=get_env_var("GROQ_MODEL") or "llama-3.1-8b-instant",
            api_key=groq_key,
            temperature=0,
            max_tokens=int(get_env_var("GROQ_MAX_TOKENS") or "900"),
        )

    raise ValueError(
        "No LLM API key configured. Please set GEMINI_API_KEY in your environment variables."
    )

# Agents : searching agent
def build_search_agent():
    from langchain.agents import create_agent
    from tools import web_search

    return create_agent(
        model=get_llm(),
        tools=[web_search]
    )

# Agents : scraping agent
def build_reader_agent():
    from langchain.agents import create_agent
    from tools import scrape_url

    return create_agent(
        model=get_llm(),
        tools=[scrape_url]
    )

writer_prompt = ChatPromptTemplate.from_messages([
    ("system", "You are an expert research writer. Write clear, structured and insightful reports."),
    ("human", """Write a concise research report on the topic below.

Topic: {topic}

Research Gathered:
{research}

Structure the report as:
- Introduction
- Key Findings (3 well-explained points)
- Conclusion
- Sources (list all URLs found in the research)

Be factual, professional, and keep the answer compact."""),
])

@lru_cache(maxsize=1)
def get_writer_chain():
    return writer_prompt | get_llm() | StrOutputParser()

#critic_chain 

critic_prompt = ChatPromptTemplate.from_messages([
     ("system", "You are a sharp and constructive research critic. Be honest and specific."),
    ("human", """Review the research report below and evaluate it strictly.

Report:
{report}

Respond in this exact format:

Score: X/10

Strengths:
- ...
- ...

Areas to Improve:
- ...
- ...

One line verdict:
..."""),
])

@lru_cache(maxsize=1)
def get_critic_chain():
    return critic_prompt | get_llm() | StrOutputParser()


def invoke_structured(schema_cls, messages: list[tuple[str, str]], llm=None):
    """Invoke the LLM and validate output against a Pydantic schema.

    Uses native `with_structured_output` when supported and falls back to
    JSON parsing if a provider or fallback wrapper returns raw text.
    """
    import json
    import re

    model = llm or get_llm()
    prompt = ChatPromptTemplate.from_messages(messages)

    try:
        structured_llm = model.with_structured_output(schema_cls)
        result = (prompt | structured_llm).invoke({})
        if isinstance(result, schema_cls):
            return result
        if isinstance(result, dict):
            return schema_cls.model_validate(result)
    except Exception:
        pass

    # Fallback: request strict JSON and validate via Pydantic
    json_hint = (
        f"\n\nReturn ONLY valid JSON matching this schema: "
        f"{json.dumps(schema_cls.model_json_schema())}"
    )
    fallback_messages = list(messages)
    role, content = fallback_messages[-1]
    fallback_messages[-1] = (role, content + json_hint)
    raw = (ChatPromptTemplate.from_messages(fallback_messages) | model | StrOutputParser()).invoke({})
    text = str(raw).strip()
    match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if not match:
        raise ValueError(f"LLM did not return valid JSON for {schema_cls.__name__}")
    return schema_cls.model_validate_json(match.group(0))