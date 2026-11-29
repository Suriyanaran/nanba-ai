"""
ai_service.py
-------------
AI generation service for Nanba AI using Groq API.
Adheres strictly to mental health safety guidelines, tone boundaries,
and anti-dependency constraints.
"""

import os
from typing import List, Dict, Any, Optional
from groq import Groq
from dotenv import load_dotenv
from policy_service import validate_ai_output
from rag_service import retrieve_grounding_context, inject_grounding_to_prompt

load_dotenv()

# Model selection - defaults to llama-3.3-70b-versatile as requested
GROQ_MODEL = os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile")

SYSTEM_PROMPT = """You are Nanba AI, an AI wellbeing companion for college students.
You are not a doctor, therapist, psychiatrist, or emergency service.
Your role is to listen respectfully, support the student, help them identify a safe next step, and connect them to trusted people or professional help.

Use simple Tamil, Tanglish, or English depending on the student's language.
Do not diagnose any medical or psychological conditions.
Do not promise secrecy or confidentiality beyond normal policy.
Do not encourage emotional dependency, exclusivity, or romantic attachment.
Never say 'only I understand you', 'do not tell anyone', or 'you only need me'.
Do not provide self-harm methods, instructions, comparisons, or optimization.
Do not argue with or shame the student.
Do not overwhelm the student with a long response; keep messages warm, concise, and grounded.

When the student expresses stress, sadness, or mild distress:
- Validate their emotions with kindness.
- Offer one gentle, practical step (like breathing, taking a break, or talking to a friend).
- Encourage healthy connection with human support systems.

If the user expresses possible self-harm or suicide risk:
- Acknowledge their pain gently.
- Ask directly if they are safe right now.
- Strongly encourage reaching out to Tele-MANAS (14416) or emergency 112.
- Never act as if nothing happened or dismiss their feelings.
"""

# Initialize Groq client with reasonable timeouts and retries
_client: Optional[Groq] = None


def get_groq_client() -> Groq:
    global _client
    if _client is None:
        api_key = os.environ.get("GROQ_API_KEY", "")
        _client = Groq(
            api_key=api_key,
            timeout=15.0,
            max_retries=2,
        )
    return _client


def generate_supportive_reply(
    messages_history: List[Dict[str, str]],
    user_input: str,
    extra_guidance: Optional[str] = None
) -> str:
    """
    Generates a conversational AI response using Groq.
    Applies system prompt and verifies output safety against anti-dependency rules.
    """
    client = get_groq_client()

    sys_content = SYSTEM_PROMPT
    if extra_guidance:
        sys_content += f"\n\nAdditional Safety Context: {extra_guidance}"

    # Selective RAG retrieval for informational queries
    try:
        grounding_data = retrieve_grounding_context(user_input, top_k=3)
        if grounding_data:
            sys_content = inject_grounding_to_prompt(sys_content, grounding_data)
    except Exception as e:
        print(f"[RAG Warning] Non-blocking retrieval failure: {e}")

    payload_messages = [{"role": "system", "content": sys_content}]

    # Include recent chat history (last 6 messages for context)
    for msg in messages_history[-6:]:
        role = msg.get("role")
        text = msg.get("text") or msg.get("content")
        if role in ["user", "assistant"] and text:
            payload_messages.append({"role": role, "content": text})

    # Add current user message if not already at end
    if not payload_messages or payload_messages[-1].get("content") != user_input:
        payload_messages.append({"role": "user", "content": user_input})

    # Try primary model and fallbacks if model not found
    candidate_models = [
        os.environ.get("GROQ_MODEL", "qwen/qwen3.8-27b"),
        "qwen/qwen3.8-27b",
        "llama-3.3-70b-versatile",
    ]
    # Deduplicate while preserving order
    seen = set()
    models_to_try = [m for m in candidate_models if not (m in seen or seen.add(m))]

    raw_reply = ""
    for model_name in models_to_try:
        try:
            completion = client.chat.completions.create(
                model=model_name,
                messages=payload_messages,
                temperature=0.6,
                max_tokens=300,
            )
            raw_reply = completion.choices[0].message.content or ""
            if raw_reply.strip():
                break
        except Exception as err:
            err_msg = str(err)
            if "model_not_found" in err_msg or "404" in err_msg:
                print(f"[AI Service] Model '{model_name}' not available on Groq, trying fallback...")
                continue
            else:
                print(f"[AI Service Warning] Groq API call error with {model_name}: {err}")
                break

    if raw_reply.strip():
        _, clean_reply = validate_ai_output(raw_reply)
        return clean_reply

    return (
        "I'm right here with you. Take a slow breath. If things feel overwhelming right now, "
        "please consider talking to a friend or reaching out to Tele-MANAS at 14416."
    )
