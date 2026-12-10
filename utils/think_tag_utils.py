"""Suppress model reasoning while keeping each chunk's public text immediately available."""

from __future__ import annotations

import re

NO_THINK_SUFFIX = " /no_think"
_OPEN = "<think"
_CLOSE = "</think"

# 保留原协议中 K 的 Unicode 小写等价字符，大小写折叠只用于标签本身。
_PUBLIC_TAG = re.compile(r"(?ai:<thin)(?i:k)(?=[\s>]|$)")
_HIDDEN_TAG = re.compile(r"(?ai:</?thin)(?i:k)(?=[\s>]|$)")
_NONSPACE = re.compile(r"\S")


class IncrementalThinkFilter:
    """Read nested Qwen reasoning tags and retain only a bounded unfinished tag."""

    def __init__(self, *, max_tag_chars: int = 256):
        if max_tag_chars < len(_CLOSE) + 1:
            raise ValueError("max_tag_chars is too small")
        self._max_tag_chars = max_tag_chars
        self._buffer = ""
        self._tag = None
        self._depth = 0
        self._finished = False

    @property
    def buffered_chars(self) -> int:
        return len(self._buffer)

    def push(self, chunk: str) -> str:
        """Consume one chunk and return its newly public prefix."""
        if self._finished:
            raise RuntimeError("cannot push after finish")
        if not chunk or self._tag == "discard":
            return ""
        self._buffer += str(chunk)
        output = []
        while self._buffer:
            if self._tag:
                if not self._finish_tag():
                    break
                continue
            match = (_HIDDEN_TAG if self._depth else _PUBLIC_TAG).search(self._buffer)
            if match is None:
                # 只暂留可能横跨两个输入块的标签前缀。
                end = self._buffer.rfind("<", max(0, len(self._buffer) - len(_CLOSE)))
                tail = self._buffer[end:].lower() if end >= 0 else ""
                if not tail or not (
                    _OPEN.startswith(tail) or (self._depth and _CLOSE.startswith(tail))
                ):
                    end = len(self._buffer)
                if not self._depth:
                    output.append(self._buffer[:end])
                self._buffer = self._buffer[end:]
                break
            if not self._depth:
                output.append(self._buffer[: match.start()])
            self._buffer = self._buffer[match.start() :]
            length = match.end() - match.start()
            if len(self._buffer) == length:
                break
            closing = self._buffer.startswith("</")
            if not closing:
                self._depth += 1
            if self._buffer[length] == ">":
                if closing:
                    self._depth -= 1
                self._buffer = self._buffer[length + 1 :]
            else:
                self._tag = "closing" if closing else "opening"
        return "".join(output)

    def _finish_tag(self) -> bool:
        if self._tag == "opening":
            end = self._buffer.find(">", len(_OPEN) + 1)
        else:
            first = _NONSPACE.search(self._buffer, len(_CLOSE))
            end = first.start() if first else -1
            if first and first.group() != ">":
                self._tag = None
                self._buffer = self._buffer[1:]
                return True
        if end < 0:
            if len(self._buffer) > self._max_tag_chars:
                self._buffer = ""
                self._tag = "discard" if self._tag == "opening" else None
            return False
        if self._tag == "closing":
            self._depth -= 1
        self._tag = None
        self._buffer = self._buffer[end + 1 :]
        return True

    def finish(self) -> str:
        """Release a partial public prefix once and drop unfinished reasoning."""
        self._finished = True
        trailing = "" if self._depth else self._buffer
        self._buffer = ""
        return trailing


def sanitize_model_text(text: str) -> str:
    """Apply the streaming-safe parser to a complete model response."""
    if not text:
        return text
    parser = IncrementalThinkFilter()
    return (parser.push(str(text)) + parser.finish()).strip()


def strip_think_tags(text: str) -> str:
    """Backward-compatible alias for the fail-closed sanitizer."""
    return sanitize_model_text(text)


def build_fast_mode_prompt(question: str) -> str:
    """Append /no_think to suppress Qwen3 reasoning in fast mode."""
    return question.rstrip() + NO_THINK_SUFFIX
