
import os
import re
from datetime import datetime, date

from dotenv import load_dotenv

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

VAGUE = [
    "modern", "simple", "beautiful", "attractive",
    "user-friendly", "quickly", "asap", "fast",
    "professional", "easy", "good", "nice", "best",
    "latest", "cheap", "high quality", "eye catching",
    "user friendly", "etc"
]


# --------------------------------------------------
# TRANSLATION
# --------------------------------------------------

def translate_to_english(text):
    raw = (text or "").strip()

    if not raw:
        return "", "No description provided"

    # Common Roman Marathi phrases as offline fallback
    phrase_translations = {
        "mala ek website de bhai jast mahag nako aani disayla chan pahije":
            "I want a website. It should not be too expensive, and it should look attractive.",

        "mala ek website de bhai jast mahag nako":
            "I want a website. It should not be too expensive.",

        "mala website pahije":
            "I want a website.",

        "mala app pahije":
            "I want an application.",

        "jast mahag nako":
            "It should not be too expensive.",

        "disayla chan pahije":
            "It should look attractive.",

        "lavkar banvun dya":
            "Please build it quickly.",

        "mala simple website pahije":
            "I want a simple website."
    }

    normalized = re.sub(r"[^a-z0-9\s]", "", raw.lower())
    normalized = re.sub(r"\s+", " ", normalized).strip()

    # Try Gemini first
    if GEMINI_API_KEY:
        try:
            from google import genai

            client = genai.Client(api_key=GEMINI_API_KEY)

            prompt = f"""
Translate the following user request into clear, natural English.

The input may contain:
- Marathi
- Hindi
- Hinglish
- Romanized Marathi
- Incorrect spelling or informal language

Instructions:
1. Understand the actual meaning.
2. Preserve all original requirements.
3. Do not add new requirements.
4. Do not summarize or shorten the request.
5. Return ONLY the English translation.
6. Do not explain your answer.

User request:
{raw}
"""

            models_to_try = [
                "gemini-3.5-flash-lite",
                "gemini-4-hydrogen"
            ]

            for model_name in models_to_try:
                try:
                    print(f"Trying translation model: {model_name}")

                    response = client.models.generate_content(
                        model=model_name,
                        contents=prompt
                    )

                    translated = (response.text or "").strip()

                    if translated:
                        print(
                            f"Translation successful using {model_name}"
                        )
                        return translated, "Translated successfully"

                    print(f"{model_name} returned an empty response")

                except Exception as exc:
                    print(f"{model_name} error: {repr(exc)}")

        except Exception as exc:
            print("Gemini initialization error:", repr(exc))

    else:
        print("GEMINI_API_KEY is missing.")

    # Try Google Translator if Gemini fails
    try:
        from deep_translator import GoogleTranslator

        translated = GoogleTranslator(
            source="auto",
            target="en"
        ).translate(raw)

        if translated and translated.strip():
            print("Google Translator fallback successful")
            return translated.strip(), "Translated successfully"

    except Exception as exc:
        print("Google Translator error:", repr(exc))

    # Try exact offline phrase translation
    if normalized in phrase_translations:
        return (
            phrase_translations[normalized],
            "Translated using offline phrase fallback"
        )

    # Preserve original request if all translation methods fail
    print("All translation methods failed.")

    return raw, "Translation unavailable. Original request preserved."


# --------------------------------------------------
# ANSWER VALIDATION
# --------------------------------------------------

def validate_answer(question, answer):
    """Conservative relevance/shape validation for common question types."""

    q = question.lower()
    a = answer.strip()
    low = a.lower()

    if len(a) < 2 or len(re.findall(r'[a-zA-Z0-9]', a)) < 2:
        return False, "Please provide a meaningful answer to this question."

    if re.fullmatch(
        r'(hi|hello|hey|hi bro|hello bro|ok|okay|yes|no|fine|good)[.! ]*',
        low
    ):
        return False, (
            "This answer does not provide the information requested. "
            "Please answer the question directly."
        )

    if any(x in q for x in [
        "deadline", "due date", "delivery date",
        "expected delivery", "what date", "by when"
    ]):

        today = date.today()

        if re.search(r"\byesterday\b", low):
            return False, (
                "That date is in the past. "
                "Please choose today or a future delivery date."
            )

        if re.search(r"\btoday\b", low):
            return True, ""

        if re.search(r"\btomorrow\b", low):
            return True, ""

        parsed_date = None

        date_patterns = [
            (r"\b\d{4}-\d{1,2}-\d{1,2}\b", ["%Y-%m-%d"]),

            (
                r"\b\d{1,2}[/-]\d{1,2}[/-]\d{4}\b",
                [
                    "%d/%m/%Y",
                    "%d-%m-%Y",
                    "%m/%d/%Y",
                    "%m-%d-%Y"
                ]
            ),

            (
                r"\b\d{1,2}\s+(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)(?:\s+\d{4})?\b",
                [
                    "%d %B %Y",
                    "%d %b %Y",
                    "%d %B",
                    "%d %b"
                ]
            )
        ]

        for pattern, formats in date_patterns:
            match = re.search(pattern, low)

            if not match:
                continue

            raw_date = match.group(0)

            for fmt in formats:
                try:
                    parsed_date = datetime.strptime(
                        raw_date.title(),
                        fmt
                    ).date()

                    if "%Y" not in fmt:
                        parsed_date = parsed_date.replace(
                            year=today.year
                        )

                    break

                except ValueError:
                    continue

            if parsed_date:
                break

            return False, (
                "Please enter a valid calendar date, "
                "such as 15/01/2027."
            )

        if parsed_date:
            if parsed_date < today:
                return False, (
                    "That delivery date is in the past. "
                    "Please choose a future date."
                )

            return True, ""

        if re.search(
            r"\b(\d+\s*(?:day|days|week|weeks|month|months)|next week|within)\b",
            low
        ):
            return True, ""

        return False, (
            "Please provide a valid future delivery date "
            "(for example, 15/01/2027)."
        )

    elif any(x in q for x in [
        "deadline", "time limit", "timeline", "how many days"
    ]):

        if not re.search(
            r'\b(\d+\s*(day|days|week|weeks|month|months)|'
            r'\d{1,2}[/-]\d{1,2}([/-]\d{2,4})?|'
            r'jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec|'
            r'tomorrow|next week|within)\b',
            low
        ):
            return False, (
                "Please include a clear duration or date "
                "(for example, 3 weeks or 15 January)."
            )

    elif any(x in q for x in ["budget", "cost", "price", "amount"]):

        if not re.search(r'(₹|rs\.?|inr|\$|\b\d+\b)', low):
            return False, "Please include a budget amount or range."

    elif any(x in q for x in [
        "who will use", "target user", "audience"
    ]):

        if len(a.split()) < 2:
            return False, (
                "Please describe the target users in a little more detail."
            )

    elif any(x in q for x in [
        "what exactly", "example", "which features",
        "what features", "describe"
    ]):

        if len(a.split()) < 3:
            return False, (
                "Please add a little more detail "
                "so the requirement is clear."
            )

    return True, ""


# --------------------------------------------------
# MAIN REQUEST ANALYSIS
# --------------------------------------------------

def analyze_request(text, project_type="Other"):
    """
    Translate the request, then analyze the English text
    with the existing rule-based analyzer.
    """

    translated, translation_status = translate_to_english(text)

    analysis_text = translated or text

    result = heuristic_analysis(
        analysis_text,
        project_type
    )

    result["translated_request"] = analysis_text
    result["original_request"] = text
    result["translation_status"] = translation_status

    result["score"] = completeness_score(result)

    result["mode"] = "Rule-based analysis + translation"

    return result


# --------------------------------------------------
# REQUIREMENT ANALYSIS
# --------------------------------------------------

def heuristic_analysis(text, project_type):

    raw = text.strip()

    sentences = [
        s.strip()
        for s in re.split(r'(?<=[.!?])\s+|\n+', raw)
        if s.strip()
    ]

    vague = []
    low = raw.lower()

    # Detect vague words
    for term in VAGUE:

        for m in re.finditer(r'\b' + re.escape(term) + r'\b', low):

            phrase = raw[
                max(0, m.start() - 45):
                min(len(raw), m.end() + 45)
            ].strip()

            vague.append({
                "term": term,
                "evidence": phrase,
                "explanation": (
                    "This word can mean different things; "
                    "ask the client for a measurable definition."
                )
            })

    confirmed = []

    patterns = [
        (
            r'\b(home|about|contact|services|portfolio|product|pricing)\s+page(s)?\b',
            "Page or section explicitly mentioned"
        ),

        (
            r'\b(login|sign up|registration|booking|appointment|payment|checkout|search|dashboard|gallery|contact form)\b',
            "Feature explicitly mentioned"
        ),

        (
            r'\b(android|ios|website|web application|mobile app|e-commerce|api)\b',
            "Platform or project type explicitly mentioned"
        )
    ]

    for sent in sentences:

        if any(re.search(p, sent, re.I) for p, _ in patterns):
            confirmed.append({
                "item": sent,
                "evidence": sent
            })

    if project_type and project_type != "Other":

        confirmed.insert(0, {
            "item": f"Project type: {project_type}",
            "evidence": f"Selected project type: {project_type}"
        })

    # Identify unclear requirements
    unclear = []

    for item in vague[:8]:

        unclear.append({
            "item": f"Meaning of '{item['term']}'",
            "evidence": item["evidence"],
            "reason": item["explanation"],
            "question": (
                f"What exactly do you mean by '{item['term']}'? "
                "Can you share an example or measurable expectation?"
            )
        })

    # Identify missing requirements
    missing = []

    checks = [
        (
            "Deadline",
            r'\b(by|before|deadline|due|within|days?|weeks?|months?|date)\b',
            "What is the expected delivery date?"
        ),

        (
            "Budget",
            r'\b(budget|₹|rs\.?|inr|cost|price)\b',
            "What is your approximate budget or budget range?"
        ),

        (
            "Target users",
            r'\b(customer|users?|audience|visitors?|students?|employees?)\b',
            "Who will use this product?"
        ),

        (
            "Content responsibility",
            r'\b(content|copy|text|images?|photos?|logo)\b',
            "Who will provide the text, images and brand assets?"
        ),

        (
            "Design references",
            r'\b(colou?r|design|theme|style|figma|reference)\b',
            "Do you have a design reference or preferred style?"
        ),

        (
            "Acceptance criteria",
            r'\b(complete|finished|done|deliver|launch|deploy)\b',
            "How will you decide that the project is complete and acceptable?"
        )
    ]

    for label, pattern, question in checks:

        if not re.search(pattern, low, re.I):

            missing.append({
                "item": label,
                "reason": "This detail was not found in the request.",
                "question": question,
                "priority": (
                    "High"
                    if label in ("Deadline", "Acceptance criteria")
                    else "Medium"
                )
            })

    if not confirmed:

        confirmed = [{
            "item": "A project request has been provided",
            "evidence": raw[:220]
        }]

    return {
        "translated_request": raw,
        "confirmed": confirmed,
        "unclear": unclear,
        "missing": missing,
        "vague_terms": vague,
        "contradictions": [],
        "risks": [
            "The request may need further clarification "
            "before a reliable estimate can be made."
        ] if missing or unclear else [],
        "suggestions": [
            "Confirm scope, timeline and acceptance criteria with the client."
        ],
        "score": 0
    }


# --------------------------------------------------
# COMPLETENESS SCORE
# --------------------------------------------------

def completeness_score(data):

    weights = {
        "project_scope": 20,
        "features": 25,
        "deadline": 15,
        "budget": 10,
        "audience": 10,
        "content": 10,
        "acceptance": 10
    }

    unresolved = (
        len(data.get("unclear", []))
        + len(data.get("missing", []))
    )

    total = sum(weights.values())

    penalty = min(total, unresolved * 8)

    return max(
        0,
        min(100, round(total - penalty))
    )
