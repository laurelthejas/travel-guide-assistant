"""
llm.py - a tiny wrapper around the LLM server.

Both the chat model and the embedding model are called through the standard
OpenAI-compatible API, so the same code works with llama.cpp or Ollama.
"""
import json
from functools import lru_cache

from openai import OpenAI

import config


@lru_cache
def _client():
    return OpenAI(base_url=config.LLM_BASE_URL, api_key=config.API_KEY, timeout=300)


def chat(prompt, system="You are a helpful travel assistant.", max_tokens=200, temperature=0.1):
    """Send one prompt to the chat model and return its text reply."""
    response = _client().chat.completions.create(
        model=config.CHAT_MODEL,
        messages=[{"role": "system", "content": system},
                  {"role": "user", "content": prompt}],
        max_tokens=max_tokens,
        temperature=temperature,
    )
    return (response.choices[0].message.content or "").strip()     # the server can return no text


def chat_json(messages, schema, max_tokens=120, temperature=0.1, seed=None):
    """Send a conversation to the chat model and return a dictionary that fits the JSON schema (the server enforces it)."""
    response = _client().chat.completions.create(
        model=config.CHAT_MODEL,
        messages=messages,
        max_tokens=max_tokens,
        temperature=temperature,
        seed=seed,
        response_format={"type": "json_schema", "json_schema": {"name": "reply", "strict": True, "schema": schema}},
    )
    text = response.choices[0].message.content or ""
    try:
        return json.loads(text, strict=False)                         # a reply may contain a line break
    except ValueError:
        cut = " (it was cut off at the length limit)" if response.choices[0].finish_reason == "length" else ""
        raise RuntimeError(f"The model's reply was not valid JSON{cut}.") from None


def embed(texts):
    """Turn a list of texts into a list of embedding vectors."""
    response = _client().embeddings.create(model=config.EMBED_MODEL, input=texts)
    return [item.embedding for item in response.data]


def server_is_up():
    try:
        _client().models.list()
        return True
    except Exception:
        return False
