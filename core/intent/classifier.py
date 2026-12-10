"""
Intent Classifier for Enterprise RAG Platform

Classifies user intent to route queries to appropriate handlers.
Uses LLM-based structured output for accurate classification.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum

from langchain_core.language_models import BaseChatModel
from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field, field_validator

from core import request_budget as work
from core.model_steps import amodel_step, model_attempts, model_step
from core.prompts.domain_profile import personal_rag_enabled
from core.rag_architecture import enabled as rag_enabled
from core.rag_architecture import model_identity
from core.workflow_steps import adrive, drive
from models.local_model_queue import ModelBusyError
from utils.log_utils import log


class IntentType(str, Enum):
    """User intent classification types."""

    RAG_QUERY = "rag_query"  # Requires knowledge base retrieval
    GENERAL_CHAT = "general_chat"  # General conversation
    DOCUMENT_UPLOAD = "doc_upload"  # Document upload request
    SYSTEM_COMMAND = "system_cmd"  # System administration


class IntentResult(BaseModel):
    """Structured intent classification result."""

    intent: IntentType = Field(description="Classified intent type")
    confidence: float | None = Field(
        default=1.0, ge=0.0, le=1.0, description="Classification confidence (0-1)"
    )
    force_rag: bool = Field(default=False, exclude=True)
    reasoning: str | None = Field(
        default=None, description="Brief explanation of the classification"
    )
    suggested_action: str | None = Field(
        default=None, description="Suggested next action based on intent"
    )
    retrieval_only: bool | None = Field(
        default=None, description="Whether retrieval alone suffices without utility tools"
    )
    retrieval_query: str | None = Field(default=None, description="Optional first retrieval query")

    @field_validator("retrieval_query", mode="before")
    @classmethod
    def bounded_retrieval_query(cls, value):
        """Discard malformed optional plans without discarding the intent."""
        if not isinstance(value, str):
            return None
        value = value.strip()
        return value if 0 < len(value) <= 2000 else None

    @field_validator("retrieval_only", mode="before")
    @classmethod
    def literal_retrieval_decision(cls, value):
        """Keep malformed optional decisions unknown without discarding the intent."""
        return value if type(value) is bool else None

    @property
    def needs_retrieval(self) -> bool:
        """Check if this intent requires retrieval."""
        return self.intent == IntentType.RAG_QUERY


# Classification prompt
from core.prompts.profile_prompts import INTENT_CLASSIFICATION_PROMPT


@dataclass
class IntentClassifierConfig:
    """Configuration for IntentClassifier."""

    max_retries: int = 2
    retry_delay: float = 0.5
    timeout: float = 10.0
    fallback_intent: IntentType = IntentType.RAG_QUERY


class IntentClassifier:
    """
    LLM-based intent classifier for user queries.

    Features:
    - Structured output for reliable classification
    - Retry logic for robustness
    - Fallback to default intent on failure
    - Confidence scoring
    """

    def __init__(
        self,
        llm: BaseChatModel,
        config: IntentClassifierConfig | None = None,
    ):
        """
        Initialize the intent classifier.

        Args:
            llm: Language model for classification
            config: Classifier configuration
        """
        self.llm = llm
        self.config = config or IntentClassifierConfig()
        self._chain = None

        log.debug("IntentClassifier initialized")

    @property
    def chain(self):
        """Get the classification chain (lazy initialization)."""
        if self._chain is None:
            template = INTENT_CLASSIFICATION_PROMPT
            identity = model_identity(self.llm)
            planning = rag_enabled("RAG_QUERY_PLANNING_ENABLED", **identity)
            if planning or rag_enabled("RAG_DIRECT_RETRIEVAL_ENABLED", **identity):
                from core.prompts.domain_profile import get_active_profile

                key = "intent_query_plan" if planning else "intent_retrieval_decision"
                template += get_active_profile().prompts[key]
            prompt = ChatPromptTemplate.from_template(template)
            structured_llm = self.llm.with_structured_output(IntentResult, method="json_mode")
            from models.llm_models import bind_task_policy

            purpose = "planning" if planning else "intent"
            structured_llm = bind_task_policy(structured_llm, purpose, source=self.llm)
            self._chain = prompt | structured_llm
        return self._chain

    # Keyword patterns for fast intent routing (skip LLM). Sourced from the
    # active domain profile so the fast-path matches the configured domain
    # (aviation_phm by default; empty for the general profile, which routes
    # everything to the LLM classifier instead of a domain keyword match).
    @property
    def _RAG_KEYWORDS(self) -> frozenset[str]:
        from core.prompts.domain_profile import get_active_profile

        return frozenset(get_active_profile().rag_keywords)

    @property
    def _CHAT_KEYWORDS(self) -> frozenset[str]:
        from core.prompts.domain_profile import get_active_profile

        return frozenset(get_active_profile().chat_keywords)

    def _document_intent(self, query):
        from core.intent.document_request import explicit_document_query, simple_document_question

        if explicit_document_query(query) and personal_rag_enabled(
            "PERSONAL_RAG_CONTROL_ENABLED", **model_identity(self.llm)
        ):
            return IntentResult(
                intent=IntentType.RAG_QUERY,
                confidence=1.0,
                retrieval_only=simple_document_question(query),
                retrieval_query=query,
                reasoning="Explicit request to consult a named document",
            )
        return None

    def _keyword_classify(self, query: str) -> IntentResult | None:
        """Classify intent via keywords. Returns None if uncertain (fall through to LLM)."""
        text = query.lower()
        if any(kw in text for kw in self._RAG_KEYWORDS):
            intent = IntentType.RAG_QUERY
        elif any(
            re.search(rf"(?<!\w){re.escape(kw)}(?!\w)", text) if kw.isascii() else kw in text
            for kw in self._CHAT_KEYWORDS
        ):
            intent = IntentType.GENERAL_CHAT
        else:
            return None
        log.debug(f"Intent shortcut: {intent.value} (keyword match)")
        return IntentResult(intent=intent, confidence=0.9, reasoning="Keyword-based classification")

    def _classify_steps(self, query, *, keywords):
        direct = self._document_intent(query)
        if direct is None and keywords:
            direct = self._keyword_classify(query)
        if direct is not None:
            return direct
        try:
            result = yield from model_attempts(
                "intent", lambda: self.chain, {"query": query}, self.config
            )
            if result is None:
                return IntentResult(intent=IntentType.RAG_QUERY, confidence=None, force_rag=True)
            return result
        except work.BudgetExceeded:
            return IntentResult(
                intent=IntentType.RAG_QUERY,
                confidence=None,
                force_rag=True,
                reasoning="Conservative route: work budget unavailable",
            )
        except ModelBusyError:
            raise
        except Exception:
            return IntentResult(
                intent=IntentType.RAG_QUERY,
                confidence=None,
                force_rag=True,
                reasoning="Conservative route: classification unavailable",
                suggested_action="Proceed with fallback handling",
            )

    def classify(self, query: str) -> IntentResult:
        return drive(self._classify_steps(query, keywords=False), model_step)

    async def aclassify(self, query: str) -> IntentResult:
        return await adrive(self._classify_steps(query, keywords=True), amodel_step)


# Module-level classifier instance (lazy loaded)
_classifier_instance: IntentClassifier | None = None


def get_intent_classifier() -> IntentClassifier:
    """Get or create the intent classifier instance."""
    global _classifier_instance

    if _classifier_instance is None:
        from models.llm_models import get_llm

        _classifier_instance = IntentClassifier(llm=get_llm())
        log.debug("Created new IntentClassifier instance")

    return _classifier_instance


def classify_intent(query: str) -> IntentResult:
    """Convenience function for intent classification."""
    return get_intent_classifier().classify(query)
