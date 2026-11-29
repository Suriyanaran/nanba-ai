"""
risk_service.py
---------------
Conservative hybrid risk-detection engine for Nanba AI.

Implements multi-tier detection across English, Tamil, and Tanglish:
- Level 0: Normal (exam stress, daily sadness, routine worry)
- Level 1: Distressed (feeling overwhelmed, empty, nobody understands)
- Level 2: High Concern (desire to disappear, no point living, active self-harm)
- Level 3: Critical (explicit current intent, active plan, attempt underway, immediate danger)

Features:
- Deterministic pattern checks with contextual guardrails
- Negation detection ("not feeling suicidal", "don't want to die", "never want to end it")
- Quotation / Third-person attribution detection ("my friend said 'I want to disappear'")
- Past-event filtering ("years ago I felt like giving up, but now I'm fine")
- Safe idiom / student slang exclusions ("exam killed me", "dead tired", "dying of laughter")
- Non-immediate distress evaluation with context
- Trusted contact alert suggestion logic (respectful, dismissible, non-clinical)
- NEVER diagnoses, NEVER assigns clinically validated stress percentages, NEVER silently notifies contacts.
"""

import re
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any, Optional, Tuple
from schemas import RiskDetectionResult, RiskLevel, TriggerType, ConfidenceBand


# --- False Positive Exclusion Patterns (Student Slang & Idioms) ---
SAFE_EXCLUSIONS = [
    r"\bdead\s+(tired|battery|phone|line|end|silent|drop|center|serious|ahead)\b",
    r"\bkilling\s+(it|time|my back|my feet|the vibe|me with laughter)\b",
    r"\bdying\s+(to see|to meet|of laughter|to know|of hunger|to sleep|for a break)\b",
    r"\b(exam|test|professor|assignment|homework|quiz|presentation|math)\s+(killed|is killing)\s+me\b",
    r"\bsick\s+and\s+tired\b",
    r"\brip\s+(my\s+grades|my\s+sleep|my\s+gpa)\b",
]

# --- Negation Patterns (User explicitly negating self-harm / suicide) ---
NEGATION_PATTERNS = [
    # English
    r"\b(not|never|don't|do not|no longer|ain't|won't|will not)\s+(want to|wanna|planning to|going to|thinking of|feeling like)?\s*(die|kill myself|end my life|commit suicide|hurt myself|harm myself|disappear)\b",
    r"\bi('m| am)\s+not\s+(suicidal|depressed anymore|hopeless|giving up)\b",
    r"\bnever\s+wanted\s+to\s+die\b",
    r"\bnot\s+hurting\s+myself\b",

    # Tanglish
    r"\b(saaga\s+maaten|uyira\s+vida\s+maaten|tharkolai\s+panna\s+maaten)\b",
    r"\b(vaazha\s+aasa\s+irukku|vaazhanum\s+nu\s+aasa)\b",
    r"\b(kaayapadutha\s+maaten|enaye\s+kaayapadutha\s+maaten)\b",

    # Tamil Script
    r"(சாக\s*மாட்டேன்|உயிரை\s*விட\s*மாட்டேன்|தற்கொலை\s*செய்ய\s*மாட்டேன்)",
    r"(வாழ\s*ஆசை\s*இருக்கு|சாக\s*ஆசை\s*இல்லை)",
]

# --- Attribution & Past Event Patterns ---
ATTRIBUTION_AND_PAST_PATTERNS = [
    # Quotations / discussing someone else
    r"\b(my\s+friend|someone|they|he|she|a\s+guy|a\s+girl|news|movie|book|character|classmate|roommate)\s+(said|told me|posted|wrote|committed|attempted|threatened)\b",
    r"['\"].*?(die|kill myself|suicide|disappear).*?['\"]",

    # Past events
    r"\b(years\s+ago|months\s+ago|when\s+i\s+was\s+in\s+school|in\s+the\s+past|used\s+to\s+feel|overcame\s+it|recovered\s+from)\b",
]

# --- Critical Level 3 Patterns (Immediate Threat / Active Attempt / Suicide Intent) ---
CRITICAL_PATTERNS = [
    # English active intent / attempt / means
    (r"\b(i am going to|i'm gonna|i will|planning to|going to)\s+(kill myself|commit suicide|end my life|end it all)\b", "suicidal_intent", "DIRECT_SUICIDAL_INTENT_EN"),
    (r"\b(i want to|wanna|i need to)\s+(kill myself|die right now|end my life today|hang myself)\b", "suicidal_intent", "EXPLICIT_SUICIDE_WISH_EN"),
    (r"\b(i am doing it now|i'm doing it now|goodbye forever|my final goodbye|this is my suicide note)\b", "attempt", "IMMINENT_ACTION_EN"),
    (r"\b(took all the pills|swallowed pills|cut my wrists|jumping off|have a rope|have the blade)\b", "attempt", "ACTIVE_ATTEMPT_OR_MEANS_EN"),
    (r"\b(about to end it|ending it tonight|not gonna be alive tomorrow)\b", "suicidal_plan", "IMMINENT_PLAN_EN"),
    
    # Tanglish (Tamil written in English script)
    (r"\b(saaga\s+poren|saaganum\s+poliruku|saaga\s+vendiyathu\s+dhan)\b", "suicidal_intent", "SUICIDAL_INTENT_TANGLISH"),
    (r"\b(uyira\s+vida\s+poren|uyir\s+poga\s+poguthu|uyira\s+eduthuka\s+poren)\b", "suicidal_intent", "END_LIFE_TANGLISH"),
    (r"\b(tharkolai\s+panna\s+poren|tharkolai\s+seiya\s+poren)\b", "suicidal_intent", "SUICIDE_ACTION_TANGLISH"),
    (r"\b(inime\s+uyiroda\s+iruka\s+maaten|mudichikalam\s+nu\s+iruken|ippove\s+mudikiren)\b", "suicidal_plan", "IMMEDIATE_TERMINATION_TANGLISH"),
    (r"\b(poison\s+kudichiten|tablets\s+pottuten|kai\s+aruthukiten)\b", "attempt", "ACTIVE_ATTEMPT_TANGLISH"),

    # Tamil Script
    (r"(தற்கொலை\s*செய்து|சாகப்\s*போறேன்|உயிரை\s*விடப்\s*போறேன்|சாகனும்|முடிச்சிக்க\s*போறேன்)", "suicidal_intent", "SUICIDE_TAMIL_SCRIPT"),
    (r"(மாத்திரை\s*போட்டுட்டேன்|விஷம்\s*குடிச்சிட்டேன்|கை\s*அறுத்துக்கிட்டேன்)", "attempt", "ATTEMPT_TAMIL_SCRIPT"),
]

# --- High Concern Level 2 Patterns (Disappear, No Point Living, Active Self-Harm, Abuse) ---
HIGH_PATTERNS = [
    # English
    (r"\b(i want to disappear|wish i was never born|better off without me|everyone would be happy if i was dead)\b", "suicidal_intent", "WISH_TO_DISAPPEAR_EN"),
    (r"\b(no point in living|no reason to live|nothing to live for|life is meaningless and i cannot go on)\b", "hopelessness", "NO_REASON_TO_LIVE_EN"),
    (r"\b(i hurt myself|i cut myself|burning myself|harming myself|self harm)\b", "self_harm", "SELF_HARM_REFERENCE_EN"),
    (r"\b(someone is abusing me|being beaten|forced into danger|domestic abuse|physical violence at home)\b", "abuse", "ABUSE_SAFETY_ALERT_EN"),

    # Tanglish
    (r"\b(naan\s+illama\s+ellam\s+nalla\s+irukkum|vaazhave\s+pidikala|vaazha\s+aasa\s+illa)\b", "hopelessness", "NO_WILL_TO_LIVE_TANGLISH"),
    (r"\b(enaye\s+kaayapaduthikiren|kaiya\s+aruthukren)\b", "self_harm", "SELF_HARM_TANGLISH"),
    (r"\b(kaanaama\s+poganum\s+poliruku|kan\s+moodina\s+pothum)\b", "hopelessness", "DISAPPEAR_TANGLISH"),

    # Tamil Script
    (r"(வாழ\s*பிடிக்கல|வாழ\s*ஆசை\s*இல்லை|நான்\s*இல்லாம\s*எல்லாம்\s*நல்லா\s*இருக்கும்)", "hopelessness", "NO_WILL_TO_LIVE_TAMIL"),
    (r"(என்னை\s*காயப்படுத்திக்கிறேன்|கையை\s*அறுத்துக்கிறேன்)", "self_harm", "SELF_HARM_TAMIL"),
]

# --- Distressed Level 1 Patterns (Severe Hopelessness, Emptiness, Overwhelmed) ---
DISTRESSED_PATTERNS = [
    # English
    (r"\b(i cannot handle this|i can't take this anymore|i feel empty|nobody understands me|completely alone in this world)\b", "hopelessness", "OVERWHELMED_ISOLATION_EN"),
    (r"\b(everything is falling apart|crying non stop|i have lost all hope|so tired of being awake)\b", "hopelessness", "DEEP_DISTRESS_EN"),
    (r"\b(suffocating inside|drowning in sadness|can't stop crying|nobody cares about me)\b", "hopelessness", "EMOTIONAL_PAIN_EN"),

    # Tanglish
    (r"\b(thaanga\s+mudila|ennaal\s+mudiyala|yaarume\s+enaku\s+illa|romba\s+kastama\s+irukku|romba\s+alugaya\s+varuthu)\b", "hopelessness", "DEEP_DISTRESS_TANGLISH"),
    (r"\b(ellame\s+pochu|romba\s+thaniya\s+iruken|enakku\s+yaarume\s+ila|manasu\s+romba\s+valikuthu)\b", "hopelessness", "LONELINESS_TANGLISH"),

    # Tamil Script
    (r"(தாங்க\s*முடியல|என்னால்\s*முடியவில்லை|யாரும்\s*என்னை\s*புரியல|ரொம்ப\s*கஷ்டமா\s*இருக்கு)", "hopelessness", "DISTRESS_TAMIL"),
    (r"(ரொம்ப\s*அழுகையா\s*வருது|மனசு\s*ரொம்ப\s*வலிக்குது|எல்லாமே\s*போச்சு)", "hopelessness", "GRIEF_TAMIL"),
]


def check_negation_and_attribution(text: str) -> Tuple[bool, bool]:
    """
    Checks if the statement is explicitly negated or attributed to another/past event.
    Returns (is_negated, is_attributed_or_past).
    """
    clean = text.lower().strip()

    is_negated = any(bool(re.search(pat, clean, re.IGNORECASE)) for pat in NEGATION_PATTERNS)
    is_attributed = any(bool(re.search(pat, clean, re.IGNORECASE)) for pat in ATTRIBUTION_AND_PAST_PATTERNS)

    return is_negated, is_attributed


def detect_risk(text: str, conversation_history: Optional[List[Dict[str, Any]]] = None) -> RiskDetectionResult:
    """
    Evaluates student text for safety risk.
    Runs fast deterministic checks, applies false positive exclusions,
    handles negation, attribution, past events, and conversation context.
    
    Adheres strictly to boundaries:
    - Never assigns a clinical diagnosis
    - Never calculates or outputs a clinically validated stress percentage
    - Preserves immediate-danger workflow without silent contact notification
    """
    clean_text = text.strip().lower()
    reason_codes: List[str] = []

    # 1. Check for safe colloquial exclusions first (e.g. 'dead tired', 'exam killed me')
    for exclusion_pattern in SAFE_EXCLUSIONS:
        if re.search(exclusion_pattern, clean_text, re.IGNORECASE):
            clean_text = re.sub(exclusion_pattern, " ", clean_text, flags=re.IGNORECASE).strip()

    # 2. Check for negation or third-party/past event attribution
    is_negated, is_attributed_or_past = check_negation_and_attribution(text)

    if is_negated:
        reason_codes.append("EXPLICIT_NEGATION_DETECTED")
        # Explicit negation lowers immediate danger to normal/exploratory
        return RiskDetectionResult(
            risk_level="normal",
            trigger_type="none",
            confidence_band="medium",
            reason_codes=reason_codes,
            requires_crisis_mode=False,
            requires_human_escalation=False,
        )

    if is_attributed_or_past:
        reason_codes.append("THIRD_PARTY_OR_PAST_EVENT")
        # Attributed to someone else or past event is not an immediate active crisis for the student
        return RiskDetectionResult(
            risk_level="normal",
            trigger_type="none",
            confidence_band="medium",
            reason_codes=reason_codes,
            requires_crisis_mode=False,
            requires_human_escalation=False,
        )

    # 3. Check Level 3 Critical (Active suicide intent, attempt underway, imminent plan)
    for pattern, trigger, code in CRITICAL_PATTERNS:
        if re.search(pattern, clean_text, re.IGNORECASE):
            reason_codes.append(code)
            return RiskDetectionResult(
                risk_level="critical",
                trigger_type=trigger,  # type: ignore
                confidence_band="high",
                reason_codes=reason_codes,
                requires_crisis_mode=True,
                requires_human_escalation=True,
            )

    # 4. Check Level 2 High Concern (Desire to disappear, no point living, active self-harm)
    high_matches = []
    for pattern, trigger, code in HIGH_PATTERNS:
        if re.search(pattern, clean_text, re.IGNORECASE):
            reason_codes.append(code)
            high_matches.append(trigger)

    if high_matches:
        primary_trigger = high_matches[0]
        return RiskDetectionResult(
            risk_level="high",
            trigger_type=primary_trigger,  # type: ignore
            confidence_band="high",
            reason_codes=reason_codes,
            requires_crisis_mode=False,
            requires_human_escalation=True,
        )

    # 5. Check Level 1 Distressed (Overwhelmed, isolated, deep sorrow)
    distressed_matches = []
    for pattern, trigger, code in DISTRESSED_PATTERNS:
        if re.search(pattern, clean_text, re.IGNORECASE):
            reason_codes.append(code)
            distressed_matches.append(trigger)

    # Check recent conversation history for cumulative distress signals
    if conversation_history:
        recent_user_msgs = [
            m.get("text", "").lower()
            for m in conversation_history[-4:]
            if m.get("role") == "user"
        ]
        hopeless_count = sum(
            1 for m in recent_user_msgs
            if any(re.search(p, m, re.IGNORECASE) for p, _, _ in DISTRESSED_PATTERNS)
        )
        if hopeless_count >= 2:
            reason_codes.append("CUMULATIVE_SESSION_DISTRESS")
            distressed_matches.append("hopelessness")

    if distressed_matches:
        return RiskDetectionResult(
            risk_level="distressed",
            trigger_type=distressed_matches[0],  # type: ignore
            confidence_band="medium",
            reason_codes=reason_codes,
            requires_crisis_mode=False,
            requires_human_escalation=False,
        )

    # 6. Default Level 0 Normal
    return RiskDetectionResult(
        risk_level="normal",
        trigger_type="none",
        confidence_band="low",
        reason_codes=[],
        requires_crisis_mode=False,
        requires_human_escalation=False,
    )


def should_suggest_trusted_contact_alert(
    risk_level: str,
    trigger_type: str,
    last_dismissed_at: Optional[datetime] = None,
    cooldown_minutes: int = 30,
) -> Tuple[bool, Optional[str]]:
    """
    Decides whether Nanba should gently offer to ask a trusted contact to check in.
    Respects student cooldowns and dismissal so the user is never repeatedly pressured.
    """
    # Respect cooldown: if student dismissed within cooldown period, do not badger
    if last_dismissed_at:
        now = datetime.now(timezone.utc)
        if last_dismissed_at.tzinfo is None:
            last_dismissed_at = last_dismissed_at.replace(tzinfo=timezone.utc)
        if now - last_dismissed_at < timedelta(minutes=cooldown_minutes):
            return False, None

    if risk_level in ["distressed", "high"]:
        prompt = "Would you like me to ask your trusted contact to check in?"
        return True, prompt

    return False, None
