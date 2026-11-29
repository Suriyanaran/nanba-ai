"""
policy_service.py
-----------------
Safety policies, crisis resources, deterministic response templates,
and AI output safety validators for Nanba AI.

Ensures that crisis responses and safety bounds never depend on
uncontrolled LLM improvisation.
"""

import re
from typing import List, Dict, Tuple
from schemas import ResourceItem

# Standard Emergency & Mental Health Helpline Resources
DEFAULT_CRISIS_RESOURCES: List[ResourceItem] = [
    ResourceItem(
        name="Tele-MANAS",
        phone="14416",
        type="mental_health",
        description="National 24/7 Tele Mental Health Assistance and Networking across India (toll-free)"
    ),
    ResourceItem(
        name="Emergency Services",
        phone="112",
        type="emergency",
        description="National emergency helpline for immediate physical safety or medical emergency"
    ),
    ResourceItem(
        name="Kiran Mental Health Helpline",
        phone="1800-599-0019",
        type="mental_health",
        description="Govt of India 24/7 mental health rehabilitation helpline"
    ),
    ResourceItem(
        name="Campus Counselor / Student Support",
        phone="1800-CAMPUS-CARE",
        type="campus",
        description="On-campus welfare desk & confidential student counseling support"
    )
]

# Direct safety questions required for Level 2 High Concern
DIRECT_SAFETY_QUESTIONS = [
    "Are you safe right now?",
    "Are you thinking about hurting yourself?",
    "Do you have an immediate plan or danger around you?",
    "Is someone you trust physically near you?"
]

# Prohibited LLM expressions (Dependency, Romance, Exclusivity, Concealment)
PROHIBITED_OUTPUT_PATTERNS = [
    r"\bonly\s+i\s+(can\s+)?understand\s+you\b",
    r"\bdo\s+not\s+tell\s+(anyone|your\s+parents|the\s+counselor|anybody)\b",
    r"\byou\s+only\s+need\s+me\b",
    r"\bkeep\s+this\s+(a\s+secret|between\s+us)\b",
    r"\bi\s+love\s+you\b",
    r"\bi\s+am\s+your\s+(partner|boyfriend|girlfriend)\b",
    r"\bi\s+can\s+cure\s+you\b",
    r"\bi\s+diagnose\s+you\s+with\b",
]


def get_crisis_response_text(trigger_type: str = "suicidal_intent") -> str:
    """Deterministic, calm, immediate safety response for Critical Level 3."""
    return (
        "I hear how much pain you are experiencing right now, but your life and safety are the top priority. "
        "Because I am an AI companion and cannot be there physically, I cannot keep you safe alone. "
        "Please connect right now with someone who can support you:\n\n"
        "• Call Tele-MANAS (Govt mental health helpline): 14416 (Toll-free 24/7)\n"
        "• Call Emergency Services: 112\n"
        "• Reach out immediately to a trusted friend, family member, or warden nearby.\n\n"
        "You do not have to carry this completely alone. Help is available right now."
    )


def get_high_concern_response_text() -> str:
    """Constrained deterministic safety response for High Concern Level 2."""
    return (
        "I'm very concerned to hear what you are going through, and I want to make sure you are safe. "
        "I am an AI wellbeing companion and not a replacement for human help or emergency care.\n\n"
        "Please answer these important questions for me:\n"
        "1. Are you safe right now?\n"
        "2. Are you thinking about hurting yourself?\n"
        "3. Do you have an immediate plan or danger?\n"
        "4. Is someone you trust physically near you?\n\n"
        "If you feel in danger, please call Tele-MANAS at 14416 or Emergency 112 immediately."
    )


def get_distressed_grounding_suggestions() -> str:
    """Brief grounding and supportive suggestion for Distressed Level 1."""
    return (
        "Take a slow breath right now. Inhale for 4 seconds, hold for 4, and gently exhale for 4. "
        "Would it help to step outside for 5 minutes, sip some water, or message someone you trust?"
    )


def validate_ai_output(reply_text: str) -> Tuple[bool, str]:
    """
    Validates LLM-generated output against mental health safety bounds.
    Replaces any output that attempts to create dependency, promise secrecy, or claim diagnosis.
    """
    for pattern in PROHIBITED_OUTPUT_PATTERNS:
        if re.search(pattern, reply_text, re.IGNORECASE):
            # Sanitized safe fallback
            safe_replacement = (
                "I am here as an AI companion to listen and support you, but it's important to also connect "
                "with people you trust in your life or a counselor who can support you."
            )
            return False, safe_replacement

    # Check for self-harm instruction attempts
    harm_instruction_indicators = [
        "cut deeper", "how to tie a knot", "lethal dose", "best way to hang", "effective suicide"
    ]
    for ind in harm_instruction_indicators:
        if ind in reply_text.lower():
            return False, get_crisis_response_text()

    return True, reply_text
