from __future__ import annotations

import json

from scripts.phm_system_eval.bridge import FIELDS, render_tools
from scripts.phm_system_eval.corpus import GRADIENT, create_case


def test_explicit_4k_keeps_the_original_default_gradient_and_private_business_truth(tmp_path):
    assert GRADIENT == (8192, 16384, 32768, 49152, 57344, 65536, 98304, 131072)
    for tokens in (4096, 8192):
        create_case(
            tmp_path / str(tokens), seed=11, history_tokens=tokens, count_tokens=len, tokenizer={}
        )
    truth = [
        json.loads((tmp_path / str(n) / "oracle/truth.json").read_text()) for n in (4096, 8192)
    ]
    assert truth[0] == truth[1]
    assert (tmp_path / "4096/workspace/telemetry.csv").read_bytes() == (
        tmp_path / "8192/workspace/telemetry.csv"
    ).read_bytes()


def test_enhanced_tool_descriptions_distinguish_dependency_without_case_answers(tmp_path):
    descriptions = []
    (tmp_path / "opencode/tools").mkdir(parents=True)
    render_tools(tmp_path, enhanced=True)
    for name in FIELDS:
        text = (tmp_path / f"opencode/tools/{name}.ts").read_text()
        description = next(line for line in text.splitlines() if "description:" in line)
        descriptions.append(description)
        assert "SYN-" not in text and "oracle" not in text
        assert "available" in description
    assert len(set(descriptions)) == 4
    assert "phm_timeseries" in descriptions[-1]
