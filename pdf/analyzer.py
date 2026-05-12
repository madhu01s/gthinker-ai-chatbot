# pdf/analyzer.py
import json
import re
from typing import List, Dict

from .extractor import extract_text_from_file
from .pdf_utils import summarize_text, extract_keywords


def _safe_parse_json(maybe_json_str: str):
    """
    Try to find JSON inside a larger string. Return Python object or raise.
    """
    try:
        return json.loads(maybe_json_str)
    except Exception:
        # extract JSON substring using regex
        m = re.search(r"(\{[\s\S]*\})", maybe_json_str)
        if m:
            try:
                return json.loads(m.group(1))
            except Exception:
                pass
    raise ValueError("Could not parse JSON from LLM output.")


def analyze_file(filepath: str, extension: str, client, truncate_chars: int = 6000) -> Dict:
    """
    High-level file analysis: extract text, summarize, keywords, suggested use-cases.
    Returns a dict with summary, keywords, use_cases, raw_text (optionally).
    """
    text = extract_text_from_file(filepath, extension)
    if not text or not text.strip():
        raise Exception("No text could be extracted from the file (it may be image-only or encrypted).")

    # Use the helper utils (may be cheaper than one big prompt)
    summary = summarize_text(client, text[:truncate_chars])
    keywords = extract_keywords(client, text[:truncate_chars], top_k=5)

    # Ask for use-cases / next steps in short form
    prompt = (
        "Based on the content below, list three practical use-cases or next steps (one sentence each):\n\n"
        + text[:truncate_chars]
    )
    response = client.chat.completions.create(
        model="gpt-3.5-turbo",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.4,
        max_tokens=250,
    )
    use_cases = response.choices[0].message.content

    return {"summary": summary, "keywords": keywords, "use_cases": use_cases, "raw_text": text[:truncate_chars]}


def generate_human_reply(client, message: str, history: List[Dict], model: str = "gpt-3.5-turbo") -> str:
    """
    Generate a human-like reply using the LLM and a small conversation history.
    history is a list like [{"role":"user","content":...}, {"role":"assistant","content":...}, ...]
    We craft a system persona to encourage natural, empathetic replies.
    """
    system_prompt = (
        "You are a friendly, empathetic AI assistant that speaks like a helpful human. "
        "Be concise but conversational, use natural phrasing, ask clarifying questions when appropriate, "
        "and avoid repeating the user's message verbatim. If the user asks for code or formal output, "
        "provide clear structured output. Keep responses short-ish (1-3 paragraphs) unless asked for more detail."
    )

    messages = [{"role": "system", "content": system_prompt}]
    # include last ~8 messages from history to keep token usage reasonable
    if history:
        # take last 8 items
        for item in history[-16:]:
            role = item.get("role", "user")
            text = item.get("content", "")
            messages.append({"role": role, "content": text})

    # append the current user message
    messages.append({"role": "user", "content": message})

    response = client.chat.completions.create(
        model=model, messages=messages, temperature=0.8, max_tokens=700
    )
    reply = response.choices[0].message.content
    return reply


def advanced_sentiment(client, text: str, model: str = "gpt-3.5-turbo") -> Dict:
    """
    Return structured sentiment + emotions + a suggested human reply. Output parsed JSON.
    """
    prompt = (
        "Analyze the sentiment of the following text and return a JSON object with the following keys:\n"
        " - sentiment: one of positive / negative / neutral\n"
        " - score: float between 0.0 (weak) and 1.0 (strong)\n"
        " - emotions: a list of 0-4 short labels (e.g., sadness, joy, anger, fear, surprise)\n"
        " - tone: one-word descriptor (e.g., empathetic, professional, casual)\n"
        " - suggested_reply: a short (1-3 sentence) human-like reply that the assistant could say.\n\n"
        "Return only valid JSON. Text:\n\n" + text
    )

    response = client.chat.completions.create(
        model=model, messages=[{"role": "user", "content": prompt}], temperature=0.0, max_tokens=400
    )
    out = response.choices[0].message.content
    try:
        parsed = _safe_parse_json(out)
        return parsed
    except Exception:
        # If parsing fails, return the raw text as fallback
        return {"raw": out}
