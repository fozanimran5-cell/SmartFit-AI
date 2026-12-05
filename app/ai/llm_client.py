"""
Configurable LLM Client for SmartFit AI.
Supports Google Gemini API and OpenAI-compatible APIs via environment variables.
Never hardcodes secrets; fails gracefully when keys are absent or unreachable.
"""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional, Tuple

import requests
from flask import current_app


def get_ai_status() -> Dict[str, Any]:
    """Return current configured AI provider status without exposing keys."""
    cfg = current_app.config
    provider = (cfg.get("AI_PROVIDER") or "gemini").lower()
    has_gateway_key = bool(cfg.get("AI_GATEWAY_API_KEY") or cfg.get("VERCEL_OIDC_TOKEN"))
    has_gemini = bool(cfg.get("GEMINI_API_KEY"))
    has_openai = bool(cfg.get("OPENAI_API_KEY"))

    if provider == "ai-gateway" and has_gateway_key:
        return {"configured": True, "provider": "ai-gateway", "model": cfg.get("AI_GATEWAY_MODEL", "openai/gpt-4o-mini")}
    if has_gateway_key:
        return {"configured": True, "provider": "ai-gateway", "model": cfg.get("AI_GATEWAY_MODEL", "openai/gpt-4o-mini")}
    if provider == "openai" and has_openai:
        return {"configured": True, "provider": "openai", "model": cfg.get("OPENAI_MODEL", "gpt-4o-mini")}
    if has_gemini:
        return {"configured": True, "provider": "gemini", "model": cfg.get("GEMINI_MODEL", "gemini-2.5-flash")}
    if has_openai:
        return {"configured": True, "provider": "openai", "model": cfg.get("OPENAI_MODEL", "gpt-4o-mini")}

    return {
        "configured": False,
        "provider": "offline-fallback",
        "model": "none (set AI_GATEWAY_API_KEY, GEMINI_API_KEY, or OPENAI_API_KEY)",
    }


def generate_chat_completion(
    system_prompt: str,
    messages: List[Dict[str, str]],
    temperature: float = 0.5,
    expect_json: bool = False,
) -> Tuple[Optional[str], str, Optional[str]]:
    """
    Call configured external LLM API.
    Returns (response_text_or_None, provider_label, error_message_or_None).
    """
    status = get_ai_status()
    if not status["configured"]:
        return None, "offline-fallback", "No AI API key configured (GEMINI_API_KEY / OPENAI_API_KEY)."

    if status["provider"] == "ai-gateway":
        return _call_ai_gateway(system_prompt, messages, temperature=temperature, expect_json=expect_json)
    if status["provider"] == "gemini":
        return _call_gemini(system_prompt, messages, temperature=temperature, expect_json=expect_json)
    return _call_openai(system_prompt, messages, temperature=temperature, expect_json=expect_json)


def _call_ai_gateway(
    system_prompt: str,
    messages: List[Dict[str, str]],
    temperature: float = 0.5,
    expect_json: bool = False,
) -> Tuple[Optional[str], str, Optional[str]]:
    api_key = current_app.config.get("AI_GATEWAY_API_KEY", "") or current_app.config.get("VERCEL_OIDC_TOKEN", "")
    model = current_app.config.get("AI_GATEWAY_MODEL", "openai/gpt-4o-mini")
    url = "https://ai-gateway.vercel.sh/v1/chat/completions"

    formatted = [{"role": "system", "content": system_prompt}]
    for message in messages:
        formatted.append({
            "role": "assistant" if message.get("role") == "assistant" else "user",
            "content": message.get("content", ""),
        })

    payload: Dict[str, Any] = {
        "model": model,
        "messages": formatted,
        "temperature": temperature,
    }
    if expect_json:
        payload["response_format"] = {"type": "json_object"}

    try:
        response = requests.post(
            url,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json=payload,
            timeout=30,
        )
        if not response.ok:
            return None, "ai-gateway-error", f"AI Gateway HTTP {response.status_code}: {response.text[:240]}"
        data = response.json()
        text = data["choices"][0]["message"]["content"].strip()
        return text, f"ai-gateway:{model}", None
    except Exception as exc:
        return None, "ai-gateway-error", f"AI Gateway request failed: {exc}"


def _call_gemini(
    system_prompt: str,
    messages: List[Dict[str, str]],
    temperature: float = 0.5,
    expect_json: bool = False,
) -> Tuple[Optional[str], str, Optional[str]]:
    api_key = current_app.config.get("GEMINI_API_KEY", "")
    model = current_app.config.get("GEMINI_MODEL", "gemini-2.5-flash")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

    contents = []
    for m in messages:
        role = "model" if m.get("role") == "assistant" else "user"
        contents.append({"role": role, "parts": [{"text": m.get("content", "")}]})

    payload: Dict[str, Any] = {
        "systemInstruction": {"parts": [{"text": system_prompt}]},
        "contents": contents,
        "generationConfig": {
            "temperature": temperature,
            "maxOutputTokens": 2048,
        },
    }
    if expect_json:
        payload["generationConfig"]["responseMimeType"] = "application/json"

    try:
        resp = requests.post(url, params={"key": api_key}, json=payload, timeout=25)
        if not resp.ok:
            return None, "gemini-error", f"Gemini API HTTP {resp.status_code}: {resp.text[:240]}"
        data = resp.json()
        candidates = data.get("candidates") or []
        if not candidates:
            return None, "gemini-error", "Gemini API returned no candidates."
        parts = candidates[0].get("content", {}).get("parts", [])
        text = "".join(p.get("text", "") for p in parts).strip()
        if not text:
            return None, "gemini-error", "Gemini API returned empty content."
        return text, f"gemini:{model}", None
    except Exception as exc:
        return None, "gemini-error", f"Gemini API request failed: {exc}"


def _call_openai(
    system_prompt: str,
    messages: List[Dict[str, str]],
    temperature: float = 0.5,
    expect_json: bool = False,
) -> Tuple[Optional[str], str, Optional[str]]:
    api_key = current_app.config.get("OPENAI_API_KEY", "")
    model = current_app.config.get("OPENAI_MODEL", "gpt-4o-mini")
    url = "https://api.openai.com/v1/chat/completions"

    formatted = [{"role": "system", "content": system_prompt}]
    for m in messages:
        role = "assistant" if m.get("role") == "assistant" else "user"
        formatted.append({"role": role, "content": m.get("content", "")})

    payload: Dict[str, Any] = {
        "model": model,
        "messages": formatted,
        "temperature": temperature,
    }
    if expect_json:
        payload["response_format"] = {"type": "json_object"}

    try:
        resp = requests.post(
            url,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json=payload,
            timeout=25,
        )
        if not resp.ok:
            return None, "openai-error", f"OpenAI API HTTP {resp.status_code}: {resp.text[:240]}"
        data = resp.json()
        text = data["choices"][0]["message"]["content"].strip()
        return text, f"openai:{model}", None
    except Exception as exc:
        return None, "openai-error", f"OpenAI API request failed: {exc}"


def extract_json_object(raw_text: str) -> Optional[Dict[str, Any]]:
    """Safely parse JSON from LLM output, stripping markdown code fences if present."""
    if not raw_text:
        return None
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned)
    if fence_match:
        cleaned = fence_match.group(1).strip()
    try:
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, dict) else None
    except Exception:
        return None
