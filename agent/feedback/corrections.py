"""Audited, scoped human correction examples and bounded matching."""

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import threading
import time
import unicodedata
import uuid

from agent.guardrails.pii import redact_pii

DEFAULT_DB_PATH = "./data/agent_memory.db"
TEXT_LIMITS = {
    "question": 2000,
    "match_question": 2000,
    "original_answer": 6000,
    "corrected_answer": 6000,
    "reason": 1000,
    "reference": 1000,
    "version": 100,
    "session_id": 200,
    "message_id": 200,
}


class CorrectionConflict(Exception):
    """A concurrent editor has already changed the requested revision."""


def normalize_question(text: str) -> str:
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", text).casefold()).rstrip("?。")


def _version_matches(version: str, query: str) -> bool:
    if not version:
        return True
    parts = re.split(r"\s+", unicodedata.normalize("NFKC", version).casefold().strip())
    pattern = r"\s+".join(re.escape(part) for part in parts)
    return bool(
        re.search(
            r"(?<![a-z0-9_.-])" + pattern + r"(?![a-z0-9_.-])",
            unicodedata.normalize("NFKC", query).casefold(),
        )
    )


def scope_key(filter_expr: str | None = None) -> str:
    from core.retrieval.filter_scope import FilterKind, FilterScope

    scope = FilterScope.parse(filter_expr)
    if scope.kind is FilterKind.NONE:
        return "none"
    if scope.kind is FilterKind.SOURCE_SET:
        return "sources:" + json.dumps(sorted(scope.sources), ensure_ascii=False)
    raise ValueError("Corrections require an unfiltered or source-set scope")


def _clean(data: dict) -> dict:
    result = {key: redact_pii(str(data.get(key) or "").strip()) for key in TEXT_LIMITS}
    result["match_question"] = result["match_question"] or result["question"]
    if not result["question"] or not result["corrected_answer"]:
        raise ValueError("Question and corrected answer are required")
    if any(len(result[key]) > limit for key, limit in TEXT_LIMITS.items()):
        raise ValueError("Correction text exceeds the allowed length")
    return result


class CorrectionStore:
    def __init__(self, db_path: str | None = None):
        path = db_path or DEFAULT_DB_PATH
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(path, timeout=2, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.create_function("version_matches", 2, _version_matches, deterministic=True)
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.executescript("""
            CREATE TABLE IF NOT EXISTS corrections (
                id TEXT PRIMARY KEY, request_key TEXT UNIQUE, profile TEXT, scope TEXT,
                normalized TEXT, version TEXT, status TEXT, updated REAL, payload TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_corrections_scope
                ON corrections(profile, scope, status, normalized);
            CREATE UNIQUE INDEX IF NOT EXISTS idx_corrections_active
                ON corrections(profile, scope, normalized, version) WHERE status='active';
            CREATE TABLE IF NOT EXISTS correction_history (
                id TEXT, revision INTEGER, action TEXT, payload TEXT,
                PRIMARY KEY(id, revision)
            );
        """)

    def _persist(self, record: dict, action: str) -> None:
        raw = json.dumps(record, ensure_ascii=False, sort_keys=True)
        self._conn.execute(
            "INSERT INTO corrections VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET "
            "normalized=excluded.normalized, version=excluded.version, status=excluded.status, "
            "updated=excluded.updated, payload=excluded.payload",
            (
                record["id"],
                record["request_key"],
                record["profile"],
                record["scope"],
                normalize_question(record["match_question"]),
                record["version"],
                record["status"],
                record["updated_at"],
                raw,
            ),
        )
        self._conn.execute(
            "INSERT INTO correction_history VALUES (?,?,?,?)",
            (record["id"], record["revision"], action, raw),
        )

    def _supersede(self, record: dict) -> None:
        if record["status"] != "active":
            return
        rows = self._conn.execute(
            "SELECT payload FROM corrections WHERE profile=? AND scope=? AND normalized=? "
            "AND version=? AND status='active' AND id!=?",
            (
                record["profile"],
                record["scope"],
                normalize_question(record["match_question"]),
                record["version"],
                record["id"],
            ),
        ).fetchall()
        for row in rows:
            previous = json.loads(row["payload"])
            previous.update(
                status="disabled", revision=previous["revision"] + 1, updated_at=time.time()
            )
            self._persist(previous, "superseded")

    def create(self, data: dict, *, profile: str, scope: str = "none", active=False) -> dict:
        return self.create_once(data, profile=profile, scope=scope, active=active)[0]

    def create_once(
        self, data: dict, *, profile: str, scope: str = "none", active=False
    ) -> tuple[dict, bool]:
        clean = _clean(data)
        identity = json.dumps(
            [profile, scope, bool(active), clean], sort_keys=True, ensure_ascii=False
        )
        request_key = hashlib.sha256(identity.encode()).hexdigest()
        with self._lock, self._conn:
            self._conn.execute("BEGIN IMMEDIATE")
            row = self._conn.execute(
                "SELECT payload FROM corrections WHERE request_key=?", (request_key,)
            ).fetchone()
            if row:
                return json.loads(row["payload"]), False
            now = time.time()
            record = {
                **clean,
                "id": uuid.uuid4().hex,
                "request_key": request_key,
                "profile": profile,
                "scope": scope,
                "status": "active" if active else "pending",
                "revision": 1,
                "created_at": now,
                "updated_at": now,
            }
            self._supersede(record)
            self._persist(record, "published" if active else "submitted")
            return record, True

    def update(
        self, record_id: str, expected_revision: int, changes: dict, *, profile: str
    ) -> dict:
        with self._lock, self._conn:
            self._conn.execute("BEGIN IMMEDIATE")
            record = self._get(record_id, profile)
            if record["revision"] != expected_revision:
                raise CorrectionConflict()
            if set(changes) - (set(TEXT_LIMITS) - {"session_id", "message_id"} | {"status"}):
                raise ValueError("Unsupported correction field")
            if changes.get("status", record["status"]) not in {"pending", "active", "disabled"}:
                raise ValueError("Invalid correction status")
            record.update(_clean({**record, **changes}))
            record.update(
                status=changes.get("status", record["status"]),
                revision=expected_revision + 1,
                updated_at=time.time(),
            )
            self._supersede(record)
            self._persist(record, "edited" if "status" not in changes else record["status"])
            return record

    def _get(self, record_id: str, profile: str) -> dict:
        row = self._conn.execute(
            "SELECT payload FROM corrections WHERE id=? AND profile=?", (record_id, profile)
        ).fetchone()
        if row is None:
            raise KeyError(record_id)
        return json.loads(row["payload"])

    def history(self, record_id: str, *, profile: str) -> list[dict]:
        with self._lock:
            self._get(record_id, profile)
            return [
                {**json.loads(r["payload"]), "action": r["action"]}
                for r in self._conn.execute(
                    "SELECT payload,action FROM correction_history WHERE id=? ORDER BY revision",
                    (record_id,),
                )
            ]

    def list(self, *, profile: str, search="", status="", limit=50, offset=0) -> dict:
        where, args = "profile=?", [profile]
        if status:
            where += " AND status=?"
            args.append(status)
        if search:
            where += " AND instr(payload,?)>0"
            args.append(search)
        with self._lock:
            total = self._conn.execute(
                f"SELECT count(*) FROM corrections WHERE {where}", args
            ).fetchone()[0]
            rows = self._conn.execute(
                f"SELECT payload FROM corrections WHERE {where} ORDER BY updated DESC LIMIT ? OFFSET ?",
                [*args, limit, offset],
            ).fetchall()
        return {"items": [json.loads(r["payload"]) for r in rows], "total": total}

    def candidates(
        self, profile: str, scope: str, normalized: str, raw_query: str | None = None
    ) -> list[dict]:
        return self._read_candidates(profile, scope, normalized, raw_query, prefer_exact=False)

    def _read_candidates(self, profile, scope, normalized, raw_query, *, prefer_exact):
        prefix = "SELECT payload FROM corrections WHERE profile=? AND scope=? AND status='active' "
        base = (profile, scope, normalized)
        query = raw_query if raw_query is not None else normalized
        with self._lock:
            rows = self._conn.execute(
                prefix
                + "AND normalized=? AND version_matches(version,?) ORDER BY length(version) DESC, updated DESC LIMIT 3",
                (*base, query),
            ).fetchall()
            if not rows or not prefer_exact:
                rows.extend(
                    self._conn.execute(
                        prefix + "AND normalized!=? ORDER BY updated DESC LIMIT 500", base
                    ).fetchall()
                )
        return [json.loads(row["payload"]) for row in rows]

    def close(self) -> None:
        with self._lock:
            if self._conn is not None:
                self._conn.close()
                self._conn = None


def _anchors(text: str) -> set[str]:
    return set(re.findall(r"[a-z][a-z0-9_.:/+-]*|\d+(?:\.\d+)*|<=|>=|!=|[<>=+!]", text))


def select_corrections(
    store: CorrectionStore, query: str, profile: str, scope: str = "none"
) -> list[dict]:
    if redact_pii(query) != query or "[已脱敏:" in query:
        return []
    normalized = normalize_question(query)
    if not normalized:
        return []

    def pairs(text):
        return {text[i : i + 2] for i in range(len(text) - 1)}

    tokens = pairs(normalized)
    anchors = _anchors(normalized)
    guards = ("不", "无", "非", "禁止", "开启", "关闭", "高", "低", "大于", "小于")
    question_guards = {word for word in guards if word in normalized}
    # 精确候选经 scope 和版本筛选后必定优先。调用方自定义的候选源仍可提供混合或乱序结果。
    args = (profile, scope, normalized, query)
    if getattr(store.candidates, "__func__", None) is CorrectionStore.candidates:
        rows = store._read_candidates(*args, prefer_exact="[已脱敏:" not in normalized)
    else:
        rows = store.candidates(*args)
    selected = []
    for row in rows:
        target = normalize_question(row["match_question"])
        if (
            "[已脱敏:" in target
            or _anchors(target) != anchors
            or not _version_matches(row["version"], query)
        ):
            continue
        exact = target == normalized
        if not exact and {word for word in guards if word in target} != question_guards:
            continue
        other = pairs(target)
        similarity = 2 * len(tokens & other) / max(1, len(tokens) + len(other))
        if exact or similarity >= 0.8:
            selected.append(
                {**row, "match_type": "exact" if exact else "similar", "similarity": similarity}
            )
    selected.sort(
        key=lambda row: (
            row["match_type"] == "exact",
            row["similarity"],
            bool(row["version"]),
            len(row["version"]),
            row["updated_at"],
        ),
        reverse=True,
    )
    return selected[:1] if selected and selected[0]["match_type"] == "exact" else selected[:3]


_store: CorrectionStore | None = None
_store_lock = threading.Lock()


def get_correction_store() -> CorrectionStore:
    global _store
    with _store_lock:
        if _store is None:
            _store = CorrectionStore()
        return _store


def reset_correction_store() -> None:
    global _store
    with _store_lock:
        if _store is not None:
            _store.close()
        _store = None
