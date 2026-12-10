"""One budgeted support judgment over the first three unscored passages."""

from __future__ import annotations

import json
from dataclasses import dataclass

from langchain_core.documents import Document

from core import request_budget as work
from core.retrieval.coverage import evidence_relevance
from core.retrieval.evidence import render_untrusted_text
from documents.publication import select_visible


@dataclass
class SupportGrade:
    question: str
    passages: list[str]

    @classmethod
    def prepare(cls, question, documents):
        from utils.env_utils import resolve_embedding_settings

        if len(question) > 2000 or resolve_embedding_settings().provider != "api":
            return None
        candidates = select_visible(documents[:3])
        if candidates.reason or not candidates.documents:
            return None
        return cls(question, [doc.page_content[:1600] for doc in candidates.documents])

    def request(self, asynchronous):
        from core.prompts.domain_profile import get_active_profile
        from models.inference_engine import local_inference_engine
        from models.llm_models import get_llm

        model = get_llm()
        root = model.root_async_client if asynchronous else model.root_client
        timeout = min(15.0, work.current_budget().remaining())
        client = root.with_options(max_retries=0, timeout=timeout)
        numbered = [{"id": i, "text": value} for i, value in enumerate(self.passages, 1)]
        content = (
            self.question + "\n\n" + render_untrusted_text(json.dumps(numbered, ensure_ascii=False))
        )
        options = {}
        if local_inference_engine(model.openai_api_base) == "ollama":
            options["reasoning_effort"] = "none"
        return client.chat.completions.create(
            model=model.model_name,
            temperature=0,
            max_tokens=512,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": get_active_profile().prompts["support_grade_system"]},
                {"role": "user", "content": content},
            ],
            **options,
        )

    def apply(self, response, documents):
        values = json.loads(response.choices[0].message.content).get("verdicts")
        if not isinstance(values, list):
            return documents
        by_id = {}
        for row in values:
            if not isinstance(row, dict) or type(row.get("id")) is not int:
                continue
            identity = row["id"]
            if 1 <= identity <= len(self.passages):
                by_id[identity] = None if identity in by_id else row
        graded = list(documents)
        for identity, row in by_id.items():
            if row is None or type(row.get("supported")) is not bool:
                continue
            doc = documents[identity - 1]
            metadata = dict(doc.metadata)
            if row["supported"]:
                quote = row.get("quote")
                if (
                    not isinstance(quote, str)
                    or not quote.strip()
                    or quote not in self.passages[identity - 1]
                ):
                    continue
                metadata["support_quote"] = quote
            metadata["grade_score"] = float(row["supported"])
            graded[identity - 1] = Document(page_content=doc.page_content, metadata=metadata)
        return graded


def reuse_support_grades(measured, documents):
    keys = ("source", "document_id", "file_hash", "ingestion_generation", "chunk_id", "parent_id")
    result = []
    for doc in documents:
        if evidence_relevance(doc) is None:
            for previous in measured:
                if doc.page_content == previous.page_content and all(
                    doc.metadata.get(key) == previous.metadata.get(key) for key in keys
                ):
                    annotation = {
                        k: previous.metadata[k]
                        for k in ("grade_score", "support_quote")
                        if k in previous.metadata
                    }
                    doc = Document(
                        page_content=doc.page_content, metadata={**doc.metadata, **annotation}
                    )
                    break
        result.append(doc)
    return result
