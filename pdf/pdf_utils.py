# pdf/pdf_utils.py
import math
from typing import List

# NOTE: these functions require you to pass your OpenAI client (the same `client` in app.py)


def chunk_text(text: str, max_chars: int = 3000):
    """Yield successive chunks of roughly max_chars characters (split on whitespace)."""
    if not text:
        return
    start = 0
    n = len(text)
    while start < n:
        end = min(start + max_chars, n)
        # expand to next whitespace backward to avoid mid-word break
        if end < n:
            while end > start and not text[end].isspace():
                end -= 1
            if end == start:
                end = min(start + max_chars, n)
        yield text[start:end].strip()
        start = end


def summarize_text(client, text: str, model: str = "gpt-3.5-turbo") -> str:
    """
    Ask the LLM to provide a compact summary (bullets) of the given text.
    """
    prompt = (
        "You are an expert summarizer. Produce a short summary in 3-6 concise bullet points. "
        "Keep each bullet 1-2 sentences. Do not add commentary.\n\nContent:\n" + text
    )

    response = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.2,
        max_tokens=400,
    )
    return response.choices[0].message.content


def extract_keywords(client, text: str, top_k: int = 5, model: str = "gpt-3.5-turbo") -> List[str]:
    """
    Ask the LLM to extract top keywords as CSV.
    """
    prompt = (
        f"Extract the top {top_k} keywords or short phrases from the following content. "
        "Return only a comma-separated list of keywords/phrases with no extra words.\n\nContent:\n" + text
    )

    response = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.0,
        max_tokens=120,
    )

    raw = response.choices[0].message.content.strip()
    # split by commas, strip
    parts = [p.strip() for p in raw.replace("\n", ",").split(",") if p.strip()]
    return parts[:top_k]
