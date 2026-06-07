"""
Thin wrapper around the Gemini API.

Uses GOOGLE_API_KEY (or GEMINI_API_KEY) from .env. Simpler than Vertex AI
for POCs — same Gemini model, no service account or project ID needed.
"""
import os
from pathlib import Path
from dotenv import dotenv_values
from google import genai
from google.genai import types

_ENV_FILE = Path(__file__).parent.parent / ".env"
_CONFIG = dotenv_values(_ENV_FILE)


def get_client() -> genai.Client:
    api_key = (
        _CONFIG.get("GOOGLE_API_KEY", "")
        or _CONFIG.get("GEMINI_API_KEY", "")
        or os.getenv("GOOGLE_API_KEY", "")
        or os.getenv("GEMINI_API_KEY", "")
    )
    if not api_key:
        raise RuntimeError(
            f"GOOGLE_API_KEY not found. Add it to {_ENV_FILE} or get one at "
            f"https://aistudio.google.com/apikey"
        )
    print(f"[llm_client] Using Gemini API (key ends in ...{api_key[-4:]})")
    return genai.Client(api_key=api_key)


def call_gemini(
    client: genai.Client,
    model: str,
    system_prompt: str,
    conversation: list,
    function_declarations: list[dict],
):
    """Single call to Gemini with function calling enabled."""
    tools = [types.Tool(function_declarations=function_declarations)]
    config = types.GenerateContentConfig(
        system_instruction=system_prompt,
        tools=tools,
        temperature=0.2,
    )
    return client.models.generate_content(
        model=model,
        contents=conversation,
        config=config,
    )