import os
import dspy
import streamlit as st
from dotenv import load_dotenv

load_dotenv()


def get_lm(api_key, api_base, model="openrouter/qwen/qwen3.5-9b"):
    """Create and return a dspy.LM instance based on provided credentials."""
    # litellm requires a provider prefix (e.g., 'openai/', 'openrouter/').
    # If no prefix is provided, we default to 'openai/' as it's the standard for compatible APIs.
    if "/" not in model:
        model = f"openai/{model}"
        
    return dspy.LM(
        model=model,
        api_key=api_key,
        api_base=api_base,
        temperature=0.3,
        cache=False,
    )

class Summarize(dspy.Signature):
    """Summarize Statements linked to a specific Normalized Entity."""

    normalized_entity: str = dspy.InputField(
        desc="The selected Normalized Entity."
    )

    statements: list[str] = dspy.InputField(
        desc="The statements list linked to the Normalized Entity."
    )

    summary: str = dspy.OutputField(
        desc="The summary containing all the information from the statements."
    )


SUMMARIZER = dspy.ChainOfThought(Summarize)


def generate_summary(normalized_entity, statements, api_key=None, api_base=None, model=None):
    # Use provided values, or fall back to session state, or finally to secrets
    api_key = api_key or st.session_state.get("api_key") or st.secrets.get("OPENROUTER_API_KEY")
    api_base = api_base or st.session_state.get("api_base") or "https://openrouter.ai/api/v1"
    model = model or st.session_state.get("api_model") or "openrouter/qwen/qwen3.5-9b"

    if not api_key:
        return "Please provide an API key in the sidebar to generate summaries."

    lm = get_lm(api_key, api_base, model)

    with dspy.context(lm=lm):
        result = SUMMARIZER(
            normalized_entity=normalized_entity,
            statements=statements,
        )
    
    return result.summary