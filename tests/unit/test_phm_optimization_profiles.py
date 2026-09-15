from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from scripts.model_capacity import focused_eval


def test_profiles_separate_thinking_from_sampling_and_preserve_legacy():
    legacy = focused_eval.profile_options("legacy")
    p0 = focused_eval.profile_options("p0")
    p1 = focused_eval.profile_options("p1")
    p2 = focused_eval.profile_options("p2")
    assert legacy == {"options": focused_eval.OPTIONS, "thinking": False}
    assert p0["options"] == p2["options"]
    assert p0["thinking"] is False and p2["thinking"] is True
    assert p1["thinking"] is False
    assert p1["options"]["temperature"] == 0.7 and p1["options"]["top_p"] == 0.8
    for profile in (p0, p1, p2):
        assert profile["options"]["num_ctx"] == 65536
        assert profile["options"]["num_predict"] == 4096
    p0["options"]["num_ctx"] = 1
    assert focused_eval.profile_options("p0")["options"]["num_ctx"] == 65536


@pytest.mark.parametrize("profile", ["unknown", "P2", "../p2"])
def test_unknown_profile_is_rejected(profile):
    with pytest.raises(ValueError):
        focused_eval.profile_options(profile)


def test_precise_thinking_profile_changes_sampling_without_increasing_output_budget():
    selected = focused_eval.profile_options("p3")
    assert selected["thinking"] is True
    assert selected["options"] == {
        **focused_eval.profile_options("p2")["options"],
        "temperature": 0.6,
        "presence_penalty": 0.0,
    }


def test_larger_thinking_budget_changes_only_output_allowance():
    selected = focused_eval.profile_options("p4")
    assert selected["thinking"] is True
    assert selected["options"] == {
        **focused_eval.profile_options("p2")["options"],
        "num_predict": 8192,
    }


def test_gemma_profiles_follow_official_sampling_and_preserve_public_policy():
    off = focused_eval.profile_options("g0")
    on = focused_eval.profile_options("g1")
    assert (
        off["options"]
        == on["options"]
        == {
            "num_ctx": 65536,
            "num_predict": 4096,
            "temperature": 1.0,
            "top_p": 0.95,
            "top_k": 64,
            "presence_penalty": 0.0,
        }
    )
    assert off["thinking"] is False and on["thinking"] is True
    assert focused_eval.profile_policy("g0") == focused_eval.POLICY
    assert focused_eval.profile_policy("g1") == focused_eval.POLICY


def test_evidence_guidance_is_frozen_without_changing_sampling_or_old_policy():
    for base, guided in (("p1", "p5"), ("p2", "p6")):
        assert focused_eval.profile_options(guided) == focused_eval.profile_options(base)
        assert focused_eval.profile_policy(base) == focused_eval.POLICY
        assert focused_eval.profile_policy(guided).startswith(focused_eval.POLICY)
    assert focused_eval.profile_policy("p5") == focused_eval.profile_policy("p6")
    assert "DOC-" in focused_eval.profile_policy("p5")


def test_p7_changes_only_thinking_from_p5():
    off = focused_eval.profile_options("p5")
    on = focused_eval.profile_options("p7")
    assert off["thinking"] is False and on["thinking"] is True
    assert off["options"] == on["options"]
    assert focused_eval.profile_policy("p5") == focused_eval.profile_policy("p7")


@pytest.mark.parametrize("base,guided", [("p5", "p8"), ("p7", "p9")])
def test_qwen_clear_citation_guidance_changes_only_policy(base, guided):
    assert focused_eval.profile_options(base) == focused_eval.profile_options(guided)
    assert focused_eval.profile_policy(guided) == focused_eval.profile_policy("g2")


@pytest.mark.parametrize("base,guided", [("p8", "p10"), ("p9", "p11")])
def test_tool_stage_guidance_changes_only_policy(base, guided):
    golden = json.loads(
        (Path(__file__).parents[1] / "fixtures/phm_citation_guidance.json").read_text()
    )
    assert focused_eval.profile_options(base) == focused_eval.profile_options(guided)
    assert focused_eval.profile_policy(guided) == (
        focused_eval.profile_policy(base) + golden["p10_p11_suffix"]
    )


def test_p12_changes_only_per_generation_budget():
    base = focused_eval.profile_options("p11")
    larger = focused_eval.profile_options("p12")
    assert base["thinking"] is larger["thinking"] is True
    assert larger["options"] == {**base["options"], "num_predict": 8192}
    assert focused_eval.profile_policy("p12") == focused_eval.profile_policy("p11")


def test_p13_changes_only_p7_output_budget():
    base = focused_eval.profile_options("p7")
    larger = focused_eval.profile_options("p13")
    assert larger == {**base, "options": {**base["options"], "num_predict": 8192}}
    assert larger["thinking"] is True
    assert focused_eval.profile_policy("p13") == focused_eval.profile_policy("p7")


@pytest.mark.parametrize("base,guided", [("g0", "g2"), ("g1", "g3")])
def test_gemma_guidance_preserves_sampling_and_old_policy_bytes(base, guided):
    golden = json.loads(
        (Path(__file__).parents[1] / "fixtures/phm_citation_guidance.json").read_text()
    )
    assert focused_eval.profile_options(guided) == focused_eval.profile_options(base)
    assert focused_eval.profile_policy(guided) == focused_eval.POLICY + golden["g2_g3_suffix"]
    for old in ("p5", "p6"):
        assert focused_eval.profile_policy(old) == focused_eval.POLICY + golden["p5_p6_suffix"]


@pytest.mark.parametrize("profile", ["g2", "g3", "p7", "p8", "p9", "p10", "p11", "p12", "p13"])
def test_guided_corpus_freezes_policy_and_rejects_tampering(tmp_path, monkeypatch, profile):
    import tokenizers

    from tests.unit.test_qwen35_focused import CharacterTokenizer

    monkeypatch.setattr(
        tokenizers, "Tokenizer", SimpleNamespace(from_file=lambda _: CharacterTokenizer())
    )
    tokenizer_path = tmp_path / "tokenizer.json"
    tokenizer_path.write_text("controlled tokenizer")
    corpus = tmp_path / "corpus"
    focused_eval.prepare(tokenizer_path, corpus, profile=profile, lengths=[4096], seeds=[101])
    manifest_path = corpus / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    policy = focused_eval.profile_policy(profile)
    assert manifest["effective_policy"] == policy
    assert manifest["policy_sha256"] == hashlib.sha256(policy.encode()).hexdigest()
    assert len(manifest["schedule"]) == 5
    manifest["effective_policy"] += "changed"
    manifest_path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="frozen_protocol_mismatch"):
        focused_eval.run(corpus, tmp_path / "out", tokenizer_path, "http://127.0.0.1:9", "fixture")
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("profile", ["g2", "g3", "p7", "p8", "p9", "p10", "p11", "p12", "p13"])
def test_guided_profiles_are_rejected_by_deployment_cli(tmp_path, monkeypatch, capsys, profile):
    from scripts import configure_phm_component

    monkeypatch.setattr(
        sys,
        "argv",
        ["configure_phm_component", "render", "--output", str(tmp_path), "--profile", profile],
    )
    with pytest.raises(SystemExit) as exc:
        configure_phm_component.main()
    assert exc.value.code == 2
    assert f"argument --profile: invalid choice: '{profile}'" in capsys.readouterr().err


def test_holdout_cannot_reuse_exposed_seed_or_change_selected_profile(tmp_path):
    selected = tmp_path / "selection.json"
    selected.write_text(json.dumps({"phase": "selection", "profile": "p2", "exposed_seeds": [101]}))
    for profile, seeds in (("p1", [1101]), ("p2", [101])):
        with pytest.raises(ValueError):
            focused_eval.selection_evidence("holdout", profile, seeds, selected)
    proof = focused_eval.selection_evidence("holdout", "p2", [1101, 2202], selected)
    assert len(proof["sha256"]) == 64 and proof["manifest"]["exposed_seeds"] == [101]


def test_holdout_requires_explicit_selection_record():
    with pytest.raises(ValueError):
        focused_eval.selection_evidence("holdout", "p2", [1101], None)


def test_run_rejects_profile_override_instead_of_silently_ignoring_it(
    tmp_path, monkeypatch, capsys
):
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "focused_eval",
            "run",
            "--output",
            str(tmp_path / "out"),
            "--tokenizer",
            str(tmp_path / "tok"),
            "--corpus",
            str(tmp_path / "corpus"),
            "--profile",
            "p2",
        ],
    )
    with pytest.raises(SystemExit):
        focused_eval.main()
    assert "prepare-only" in capsys.readouterr().err
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("kind", focused_eval.KINDS)
def test_shorter_input_preserves_question_and_oracle(kind):
    from tests.unit.test_qwen35_focused_defender import CharacterTokenizer

    small = focused_eval.create_case(CharacterTokenizer(), 4096, 1101, kind)
    large = focused_eval.create_case(CharacterTokenizer(), 32768, 1101, kind)
    assert small["base_scenario_sha256"] == large["base_scenario_sha256"]
    assert small["expected"] == large["expected"]
    assert small["tool_plan"] == large["tool_plan"]
    assert small["content_tokens"] < large["content_tokens"]
