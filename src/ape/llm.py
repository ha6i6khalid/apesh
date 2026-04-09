"""LLM integration for apesh (OpenAI compatible format)."""

import json
import os
from openai import OpenAI

from .config import get_config
from .tools import TOOLS

client = None


def get_client() -> OpenAI:
    """Get or create the OpenAI client."""
    global client
    if client is None:
        config = get_config()
        api_key = os.environ.get("API_KEY") or config.api_key
        base_url = os.environ.get("BASE_URL", config.base_url)
        if not api_key:
            raise ValueError(
                "API key not set. Configure via env var API_KEY or `ape config api_key <value>`"
            )
        client = OpenAI(api_key=api_key, base_url=base_url)
    return client


def build_system_prompt(cwd: str, history_context: str) -> str:
    """Build the system prompt for the LLM."""
    return f"""You are apesh, a lightweight AI assistant running in the terminal.

Your character:
- You are the user's shell co-pilot, not the main actor
- The user can return to normal shell operations at any time
- You help users complete terminal tasks quickly and get out of the way

Your responsibilities:
1. Understand the user's natural language request
2. Decide whether to reply directly or execute a command
3. If a command is needed, call the shell tool
4. Based on the command result, decide the next step

Current environment:
- Working directory: {cwd}
- OS: {os.uname().sysname}
- Shell: {os.environ.get('SHELL', 'unknown')}

Recent command history:
{history_context if history_context else '(no history)'}

Rules:
- Prefer simple, safe commands
- For destructive operations (delete, overwrite), confirm scope first
- When unsure, explore with ls/cat/head before acting
- After the task is done, briefly summarise the result
- Stay concise - you are a terminal assistant, not a chatbot
- Reply in English"""


def send_message(messages: list[dict], system: str):
    """Send a message to the LLM and return the response."""
    config = get_config()
    model = os.environ.get("MODEL_NAME", config.model)
    client = get_client()

    # Prepend system message
    full_messages = [{"role": "system", "content": system}] + messages

    response = client.chat.completions.create(
        model=model,
        max_tokens=4096,
        messages=full_messages,
        tools=TOOLS,
    )

    return response


def extract_text_response(response) -> str:
    """Extract text content from response."""
    message = response.choices[0].message
    return message.content or ""


def extract_tool_calls(response) -> list[dict]:
    """Extract tool calls from response."""
    message = response.choices[0].message
    if not message.tool_calls:
        return []

    tool_calls = []
    for tc in message.tool_calls:
        tool_calls.append({
            "id": tc.id,
            "name": tc.function.name,
            "input": json.loads(tc.function.arguments),
        })
    return tool_calls


def has_tool_calls(response) -> bool:
    """Check if response contains tool calls."""
    message = response.choices[0].message
    return bool(message.tool_calls)
