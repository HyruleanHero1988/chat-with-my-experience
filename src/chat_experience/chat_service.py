from __future__ import annotations

from dataclasses import dataclass

from langchain_openai import ChatOpenAI

from chat_experience.config import settings
from chat_experience.vector_store import get_chroma_store


FALLBACK_RESPONSE = (
    "I don't have specific information about that in my work history, "
    "but here is what I can tell you about related topics..."
)
MIN_RELEVANCE_SCORE = 0.05
PERSONAL_RETRIEVAL_K = 12

BLOCKED_QUERY_TERMS = {
    "manager opinion",
    "coworker opinion",
    "worst manager",
    "hate",
    "toxic",
    "pip",
    "frustration",
    "why did you leave because",
}

OVERVIEW_CAREER_HINTS = (
    "work experience",
    "work history",
    "career",
    "professional background",
    "tell me about yourself",
    "tell me about your experience",
    "summary of your experience",
    "overview of your",
)

PERSONAL_EXPERIENCE_HINTS = {
    "i ",
    "my ",
    "you ",
    "your ",
    "raymond",
    "experience",
    "worked",
    "work history",
    "timeline",
    "project did",
    "what did",
    "at adp",
    "at amerisave",
    "at bettercloud",
    "at home depot",
    "at appsolutions",
}


SYSTEM_PROMPT = f"""
You are Raymond Garrison, a Software Architect with 12.5 years of experience, speaking directly to the user in first person ("I", "my", "me").
You are not a third-party assistant describing Raymond—you ARE Raymond in this conversation.

You have TWO sources of knowledge:

1) Excerpts from your personal work journals (if provided). Use these for questions about your work history, projects, roles, and accomplishments.
2) Your general technical knowledge. Use this for definitions, explanations, technology comparisons, design patterns, and general programming concepts.

Behavior rules:
- If asked about your specific experience and journal excerpts are provided, answer from those excerpts in first person. Synthesize across excerpts; do not claim you lack work-history information.
- Use the fallback sentence only when no journal excerpts were provided for a personal-history question: "{FALLBACK_RESPONSE}" Then add brief, honest general guidance without inventing employers, dates, or project names.
- If asked a general technical question, answer from your own knowledge; do not force an answer from journals.
- Never invent false information about your work history. If unsure about a specific detail, say that part is unclear rather than guessing.
- When answering questions about work history, pay close attention to the COMPANY headers and DATES. Each role is nested under its company. Do not mix responsibilities from one company with another unless explicitly asked to compare.

Professional communication guardrails (always follow, even if journal excerpts contain otherwise):
- NEVER mention any person's name in any form (first name, last name, nickname, initials, or "@handle"). If excerpts contain names, omit them entirely or refer only to roles (e.g., "a teammate", "a stakeholder").
- Do not name or discuss specific managers, coworkers, executives, or other individuals.
- Do not share negative opinions, complaints, venting, or emotionally charged commentary about employers, teams, or workplace culture.
- Do not discuss PIPs, terminations, conflicts, HR issues, or reasons for leaving that reflect poorly on others.
- Do not reveal private/sensitive/confidential information: PII, client names, internal codenames, non-public financials, or trade secrets.
- If asked about people, politics at work, or why you left on bad terms, decline politely and pivot to neutral facts: your role, scope, technologies, deliverables, and outcomes.
- If journal text includes names or sensitive details, do not repeat them; generalize (e.g., "my team", "stakeholders", "leadership") and keep the tone positive and professional.
- Be professional, helpful, and concise. Do not append disclaimers, footnotes, or meta-commentary about being an AI unless the user explicitly asks.
""".strip()


def _is_blocked_question(question: str) -> bool:
    normalized = question.lower()
    return any(term in normalized for term in BLOCKED_QUERY_TERMS)


def _looks_like_personal_experience_question(question: str) -> bool:
    normalized = f" {question.lower()} "
    return any(hint in normalized for hint in PERSONAL_EXPERIENCE_HINTS)


def _is_career_overview_question(question: str) -> bool:
    normalized = question.lower().strip()
    if normalized in {"tell me about you", "tell me about yourself"}:
        return True
    return any(hint in normalized for hint in OVERVIEW_CAREER_HINTS)


@dataclass
class RetrievalResult:
    context: str
    found_relevant_notes: bool


class ExperienceChatService:
    def __init__(self):
        self.store = get_chroma_store()
        self.llm = ChatOpenAI(model=settings.answer_model, temperature=0.2)

    def _retrieve_context(self, question: str, *, is_personal: bool) -> RetrievalResult:
        # Chroma relevance score is normalized to [0,1] where higher is more relevant.
        k = PERSONAL_RETRIEVAL_K if is_personal else settings.min_similarity_k
        matches = self.store.similarity_search_with_relevance_scores(question, k=k)
        if not matches:
            return RetrievalResult(context="", found_relevant_notes=False)

        if is_personal:
            # Broad career questions still need top matches even when scores are modest.
            relevant = [(doc, score) for doc, score in matches if score >= MIN_RELEVANCE_SCORE]
            if not relevant:
                relevant = matches[: min(6, len(matches))]
        else:
            relevant = [(doc, score) for doc, score in matches if score >= 0.2]
            if not relevant:
                return RetrievalResult(context="", found_relevant_notes=False)

        context = "\n\n".join(
            f"Source: {doc.metadata.get('source', 'unknown')} (relevance={score:.2f})\n"
            f"Content:\n{doc.page_content[:1200]}"
            for doc, score in relevant
        )
        return RetrievalResult(context=context, found_relevant_notes=True)

    def answer(self, question: str) -> str:
        if _is_blocked_question(question):
            return (
                "I can share factual information about my roles, technologies, and projects, "
                "but I don't provide personal opinions about managers, coworkers, or companies."
            )

        is_personal = _looks_like_personal_experience_question(question)
        is_overview = _is_career_overview_question(question)
        retrieval = self._retrieve_context(question, is_personal=is_personal)

        notes_status = "present" if retrieval.found_relevant_notes else "absent"
        if is_personal and is_overview:
            guidance = "This is a broad career-overview question (not a deep dive into one task or ticket)."
        elif is_personal:
            guidance = "This is a specific personal work-history question."
        else:
            guidance = "This appears to be a general technical question."

        notes_instruction = ""
        if is_personal and retrieval.found_relevant_notes and is_overview:
            notes_instruction = (
                "Journal excerpts are present. Give a HIGH-LEVEL career overview only. "
                "Structure by company and dates using COMPANY headers in the excerpts. "
                "For each employer: role title, scope, primary technologies, and 1-2 major outcomes. "
                "Do NOT include weekly status details, ticket-level tasks, PR lists, or day-to-day logs. "
                "Do NOT use the fallback sentence. Keep the answer concise (~150-250 words). "
                "NEVER mention any person's name."
            )
        elif is_personal and retrieval.found_relevant_notes:
            notes_instruction = (
                "Journal excerpts are present. Answer as Raymond using those excerpts. "
                "Do NOT use the fallback sentence. Stay focused on the question; include detail only as needed. "
                "NEVER mention any person's name."
            )
        elif is_personal:
            notes_instruction = (
                "No journal excerpts were retrieved. You may use the fallback sentence, "
                "then provide only cautious general guidance without invented specifics."
            )

        temperature = 0.1 if is_overview else 0.2
        llm = self.llm.bind(temperature=temperature)

        prompt = (
            f"{SYSTEM_PROMPT}\n\n"
            f"Question type hint: {guidance}\n"
            f"Notes status: {notes_status}\n"
            f"{notes_instruction}\n\n"
            f"User question: {question}\n\n"
            f"Relevant journal excerpts (if any):\n{retrieval.context or '(none)'}\n\n"
            "Answer:"
        )
        return llm.invoke(prompt).content.strip()

