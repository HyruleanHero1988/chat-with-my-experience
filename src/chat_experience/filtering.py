from __future__ import annotations

import json
import re
from dataclasses import dataclass

from langchain_core.documents import Document
from langchain_openai import ChatOpenAI


# Narrow ingest-time blocklist: only obvious PII/sensitive markers.
# Tone, people, and workplace topics are handled at answer-time via the chat prompt.
DEFAULT_BLOCKED_KEYWORDS = {
    "pip",
    "performance improvement plan",
    "fired",
    "terminated",
    "ssn",
    "social security",
    "confidential",
    "trade secret",
    "proprietary",
}


@dataclass
class FilterResult:
    allowed: bool
    reason: str


class ContentFilter:
    def __init__(self, blocked_keywords: set[str], use_llm_filter: bool, filter_model: str):
        self.blocked_keywords = {word.lower() for word in blocked_keywords}
        self.use_llm_filter = use_llm_filter
        self.llm = ChatOpenAI(model=filter_model, temperature=0) if use_llm_filter else None

    def keyword_filter(self, text: str) -> FilterResult:
        text_lower = text.lower()
        for keyword in self.blocked_keywords:
            if re.search(rf"\b{re.escape(keyword)}\b", text_lower):
                return FilterResult(allowed=False, reason=f"keyword:{keyword}")
        return FilterResult(allowed=True, reason="passed-keyword-filter")

    def llm_filter(self, text: str) -> FilterResult:
        if not self.llm:
            return FilterResult(allowed=True, reason="llm-filter-disabled")

        prompt = (
            "You are a strict compliance classifier. Return JSON only with keys "
            '{"allowed": boolean, "reason": string}. '
            "Set allowed=false if the text includes: negative opinions about employers/managers/coworkers, "
            "personal venting, confidential/project-sensitive details, PII, trade secrets, non-public business info, "
            "or emotionally charged complaints. If unsure, return allowed=false.\n\n"
            f"Text:\n{text[:3500]}"
        )
        response = self.llm.invoke(prompt).content
        try:
            data = json.loads(response)
            return FilterResult(allowed=bool(data.get("allowed", False)), reason=str(data.get("reason", "llm")))
        except json.JSONDecodeError:
            return FilterResult(allowed=False, reason="llm-json-parse-failed")

    def filter_document(self, doc: Document) -> FilterResult:
        keyword_result = self.keyword_filter(doc.page_content)
        if not keyword_result.allowed:
            return keyword_result
        return self.llm_filter(doc.page_content)

