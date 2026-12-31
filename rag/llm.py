"""
llm.py - a tiny wrapper around the LLM server.

Both the chat model and the embedding model are called through the standard
OpenAI-compatible API, so the same code works with llama.cpp or Ollama. The
requests are plain HTTP from the standard library, since a local server needs
no account or key.
"""
import json
import urllib.error
import urllib.request

import config


def _post(path, body, timeout=300):
    """Send one JSON request to the server and return its JSON reply."""
    body = {k: v for k, v in body.items() if v is not None}            # leave out unset options, such as the seed
    request = urllib.request.Request(config.LLM_BASE_URL + path, data=json.dumps(body).encode("utf-8"),
                                     headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.load(response)
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:300]
        raise RuntimeError(f"The LLM server answered {e.code}: {detail}") from None


def chat(prompt, system="You are a helpful travel assistant.", max_tokens=200, temperature=0.1):
    """Send one prompt to the chat model and return its text reply."""
    reply = _post("/chat/completions", {
        "model": config.CHAT_MODEL,
        "messages": [{"role": "system", "content": system},
                     {"role": "user", "content": prompt}],
        "max_tokens": max_tokens,
        "temperature": temperature,
    })
    return (reply["choices"][0]["message"].get("content") or "").strip()     # the server can return no text


def chat_json(messages, schema, max_tokens=120, temperature=0.1, seed=None):
    """Send a conversation to the chat model and return a dictionary that fits the JSON schema (the server enforces it)."""
    reply = _post("/chat/completions", {
        "model": config.CHAT_MODEL,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": temperature,
        "seed": seed,
        "response_format": {"type": "json_schema", "json_schema": {"name": "reply", "strict": True, "schema": schema}},
    })
    choice = reply["choices"][0]
    text = choice["message"].get("content") or ""
    try:
        return json.loads(text, strict=False)                         # a reply may contain a line break
    except ValueError:
        cut = " (it was cut off at the length limit)" if choice.get("finish_reason") == "length" else ""
        raise RuntimeError(f"The model's reply was not valid JSON{cut}.") from None


def embed(texts):
    """Turn a list of texts into a list of embedding vectors."""
    reply = _post("/embeddings", {"model": config.EMBED_MODEL, "input": texts})
    return [item["embedding"] for item in sorted(reply["data"], key=lambda item: item.get("index", 0))]


def server_is_up():
    try:
        with urllib.request.urlopen(config.LLM_BASE_URL + "/models", timeout=5):
            return True
    except Exception:
        return False
