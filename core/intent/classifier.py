"""
Intent Classifier for Enterprise RAG Platform

Classifies user intent to route queries to appropriate handlers.
Uses LLM-based structured output for accurate classification.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
from enum import Enum

from langchain_core.language_models import BaseChatModel
from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field, field_validator

from core import request_budget as work
from core.rag_architecture import enabled as rag_enabled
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
            identity = {
                "endpoint": getattr(self.llm, "openai_api_base", None),
                "model": getattr(self.llm, "model_name", None),
            }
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

    def _keyword_classify(self, query: str) -> IntentResult | None:
        """Classify intent via keywords. Returns None if uncertain (fall through to LLM)."""
        text = query.lower()
        if any(kw in text for kw in self._RAG_KEYWORDS):
            log.debug("Intent shortcut: rag_query (keyword match)")
            return IntentResult(
                intent=IntentType.RAG_QUERY,
                confidence=0.9,
                reasoning="Keyword-based classification",
            )
        if any(
            re.search(rf"(?<!\w){re.escape(kw)}(?!\w)", text) if kw.isascii() else kw in text
            for kw in self._CHAT_KEYWORDS
        ):
            log.debug("Intent shortcut: general_chat (keyword match)")
            return IntentResult(
                intent=IntentType.GENERAL_CHAT,
                confidence=0.9,
                reasoning="Keyword-based classification",
            )
        return None

    def classify(self, query: str) -> IntentResult:
        """
        Classify user intent synchronously.

        Args:
            query: User's input query

        Returns:
            IntentResult with classified intent and confidence
        """
        log.debug(f"Classifying intent: query_length={len(query)}")

        for attempt in range(self.config.max_retries + 1):
            try:
                start_time = time.perf_counter()

                result = work.run("intent", self.chain.invoke, {"query": query})

                elapsed = (time.perf_counter() - start_time) * 1000
                log.info(
                    f"Intent classified: {result.intent.value} "
                    f"(confidence={result.confidence}, elapsed={elapsed:.1f}ms)"
                )

                return result

            except work.BudgetExceeded:
                return IntentResult(
                    intent=IntentType.RAG_QUERY,
                    confidence=None,
                    force_rag=True,
                    reasoning="Conservative route: work budget unavailable",
                )
            except Exception as e:
                log.warning(f"Classification attempt {attempt + 1} failed: {e}")

                if attempt < self.config.max_retries:
                    time.sleep(self.config.retry_delay * (attempt + 1))
                else:
                    log.error(
                        f"Intent classification failed, using fallback: {self.config.fallback_intent}"
                    )
                    return IntentResult(
                        intent=IntentType.RAG_QUERY,
                        confidence=None,
                        force_rag=True,
                        reasoning="Conservative route: classification unavailable",
                        suggested_action="Proceed with fallback handling",
                    )

        return IntentResult(intent=IntentType.RAG_QUERY, confidence=None, force_rag=True)

    async def aclassify(self, query: str) -> IntentResult:
        """
        Classify user intent asynchronously.

        Args:
            query: User's input query

        Returns:
            IntentResult with classified intent and confidence
        """
        log.debug(f"Async classifying intent: query_length={len(query)}")

        # Fast path: keyword-based classification to skip LLM call
        result = self._keyword_classify(query)
        if result is not None:
            return result

        for attempt in range(self.config.max_retries + 1):
            try:
                start_time = time.perf_counter()

                result = await work.await_run("intent", self.chain.ainvoke, {"query": query})

                elapsed = (time.perf_counter() - start_time) * 1000
                log.info(
                    f"Intent classified: {result.intent.value} "
                    f"(confidence={result.confidence}, elapsed={elapsed:.1f}ms)"
                )

                return result

            except work.BudgetExceeded:
                return IntentResult(
                    intent=IntentType.RAG_QUERY,
                    confidence=None,
                    force_rag=True,
                    reasoning="Conservative route: work budget unavailable",
                )
            except Exception as e:
                log.warning(f"Async classification attempt {attempt + 1} failed: {e}")

                if attempt < self.config.max_retries:
                    import asyncio

                    await asyncio.sleep(self.config.retry_delay * (attempt + 1))
                else:
                    log.error(
                        f"Intent classification failed, using fallback: {self.config.fallback_intent}"
                    )
                    return IntentResult(
                        intent=IntentType.RAG_QUERY,
                        confidence=None,
                        force_rag=True,
                        reasoning="Conservative route: classification unavailable",
                        suggested_action="Proceed with fallback handling",
                    )

        return IntentResult(intent=IntentType.RAG_QUERY, confidence=None, force_rag=True)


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
