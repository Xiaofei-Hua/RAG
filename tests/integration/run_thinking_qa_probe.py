"""Temporary controller and runtime wrapper for frozen real Thinking QA."""

import argparse
import asyncio
import copy
import json
import os
import subprocess
import sys
import tarfile
from functools import partial
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from qa_transport_probe import install_response_capture


def normalize_unmeasured(report):
    for record in report["passes"]:
        if record["cache"] != "unmeasured":
            continue
        record["legacy_raw"] = copy.deepcopy(record)
        for sample in record["samples"]:
            for key in ("status_code", "latency_ms", "ttft_ms", "token_events", "answer"):
                sample[key] = None
            sample["status"] = "unexecuted_preparation_failure"
    return report


async def measure_observed(measure, args, root, mode, concurrency, cases=None, corpus=None):
    report = normalize_unmeasured(await measure(args, root, mode, concurrency, cases, corpus))
    (root / f"{mode}-c{concurrency}" / "result.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2)
    )
    return report


def options_for_entry(args, protocol, entry):
    from scripts.control_call_options import FLAGS

    config = protocol["configuration"]
    policy = {**config["common_flags"], **config["arms"][entry["arm"]]}
    return SimpleNamespace(
        output=args.output / f"r{entry['round']}-{entry['arm']}-c{entry['configured_concurrency']}",
        model=config["model"],
        embedding=str(ROOT / "models/local_models/bge-m3"),
        reranker=str(ROOT / "models/local_models/reranker/bge-reranker-v2-m3"),
        modes=[config["mode"]],
        concurrencies=[entry["configured_concurrency"]],
        passes=1,
        timeout=config["client_timeout_seconds"],
        skip_memory=True,
        control_call_experiment=True,
        corpus=args.protocol.resolve(),
        **{name: bool(policy.get(env, False)) for name, env in FLAGS.items()},
    )


def configure_frozen_arm(arm):
    if arm in {"I1", "P1"}:
        from core.prompts.domain_profile import get_active_profile

        get_active_profile().prompts["entail_single"] = (
            (ROOT / "docs/specs/grounding-entail-contract/validation/entail-single-p1.txt")
            .read_text()
            .rstrip("\n")
        )
    if arm in {"E6", "E7"}:
        from core.prompts.domain_profile import get_active_profile

        profile = get_active_profile()
        if arm == "E6":
            profile.prompts["fast_evidence_led_rules"] = (
                (ROOT / "docs/specs/rag-evidence-led-answer/validation/evidence-rules-v3.txt")
                .read_text()
                .rstrip("\n")
            )
        profile.prompts["fast_numeric_comparison_rules"] = (
            (ROOT / "docs/specs/fast-conversion-attribution/validation/e6-numeric-rule.txt")
            .read_text()
            .rstrip("\n")
        )
    if arm != "E5":
        return
    import core.prompts.answer_language as language
    import core.retrieval.comparison as comparison
    import core.retrieval.numeric_comparison as numeric
    from core.prompts.domain_profile import get_active_profile

    with tarfile.open(
        ROOT / "docs/specs/fast-record-answer/validation/frozen-e5-baseline.tar.gz"
    ) as archive:
        old = {}
        exec(
            compile(
                archive.extractfile("comparison-e5.txt").read(), "frozen-e5-comparison", "exec"
            ),
            old,
        )
        comparison._owned_attribute_clauses = old["_owned_attribute_clauses"]
        numeric._owned_attribute_clauses = old["_owned_attribute_clauses"]
        previous_language = {}
        exec(
            compile(
                archive.extractfile("answer_language-e5.txt").read(), "frozen-e5-language", "exec"
            ),
            previous_language,
        )
        language._ENGLISH_MAIN = previous_language["_ENGLISH_MAIN"]
        rules = json.load(archive.extractfile("e5-prompt-rules.json"))
        get_active_profile().prompts.update(rules)


def runtime():
    import scripts.model_profile as profile

    original = profile.install_public_input_capture

    def install(path):
        original(path)
        install_response_capture(path.parent / "model-http-responses.jsonl")

    profile.install_public_input_capture = install
    from scripts import acceptance_runtime

    configure = acceptance_runtime.configure

    def configured(*args, **kwargs):
        result = configure(*args, **kwargs)
        configure_frozen_arm(os.environ.get("RAG_QA_PROBE_ARM"))
        return result

    acceptance_runtime.configure = configured
    main = acceptance_runtime.main

    sys.argv = [str(Path(__file__).resolve()), *sys.argv[2:]]
    main()


async def controller(args):
    from scripts import run_acceptance

    protocol = json.loads(args.protocol.read_text())
    real_popen = subprocess.Popen
    script = str(Path(__file__).resolve())

    def launch(command, *pargs, **kwargs):
        if isinstance(command, list) and command[:3] == [
            sys.executable,
            "-m",
            "scripts.acceptance_runtime",
        ]:
            command = [sys.executable, script, "--runtime", *command[3:]]
            kwargs["env"] = dict(kwargs["env"], RAG_QA_PROBE_ARM=active_arm)
        return real_popen(command, *pargs, **kwargs)

    run_acceptance.subprocess.Popen = launch
    run_acceptance.measure_scenario = partial(measure_observed, run_acceptance.measure_scenario)
    args.output.mkdir(parents=True, exist_ok=False)
    install_response_capture(args.output / "native-warmups.jsonl", native_warmup=True)
    results = []
    for entry in protocol["schedule"]["sequence"]:
        active_arm = entry["arm"]
        options = options_for_entry(args, protocol, entry)
        result = await run_acceptance.run(options)
        results.append({**entry, "runner_exit": result, "output": str(options.output)})
        (args.output / "execution.json").write_text(
            json.dumps(results, ensure_ascii=False, indent=2)
        )
        print(
            f"QA scenario {entry['index']}/{len(protocol['schedule']['sequence'])} {entry['arm']} "
            f"c{entry['configured_concurrency']} exit={result}",
            flush=True,
        )


if __name__ == "__main__":
    if sys.argv[1:2] == ["--runtime"]:
        runtime()
    else:
        parser = argparse.ArgumentParser()
        parser.add_argument("--protocol", type=Path, required=True)
        parser.add_argument("--output", type=Path, required=True)
        asyncio.run(controller(parser.parse_args()))
