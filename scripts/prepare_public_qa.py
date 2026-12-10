"""Freeze a stratified, document-disjoint public QA evaluation bundle."""

from __future__ import annotations

import argparse
import json
import random
from pathlib import Path

DEFAULT_CACHE_DIR = Path("data/performance-cache/official")
SOURCES = {
    "cmrc2018": "https://github.com/ymcui/cmrc2018",
    "hotpotqa": "https://hotpotqa.github.io/",
    "squad2": "https://rajpurkar.github.io/SQuAD-explorer/",
}


def _cmrc_rows(raw):
    for article in raw:
        for qa in article["qas"]:
            yield {
                "id": qa["query_id"],
                "query": qa["query_text"],
                "reference_answers": list(dict.fromkeys(qa["answers"])),
                "groups": ["wiki:" + article["title"].casefold()],
                "paragraphs": [(article["title"], article["context_text"])],
            }


def _hotpot_rows(raw, kind):
    for row in raw:
        if row["type"] != kind:
            continue
        context, support = row["context"], row["supporting_facts"]
        if isinstance(context, dict):
            context = list(zip(context["title"], context["sentences"], strict=True))
            support = list(zip(support["title"], support["sent_id"], strict=True))
        yield {
            "id": row.get("_id", row.get("id")),
            "query": row["question"],
            "reference_answers": [row["answer"]],
            "groups": ["wiki:" + title.casefold() for title, _ in context],
            "paragraphs": [(title, " ".join(sentences)) for title, sentences in context],
            "supporting_facts": [list(pair) for pair in support],
        }


def _squad_rows(raw, unanswerable):
    for article in raw["data"]:
        for paragraph in article["paragraphs"]:
            for qa in paragraph["qas"]:
                if qa["is_impossible"] != unanswerable:
                    continue
                yield {
                    "id": qa["id"],
                    "query": qa["question"],
                    "reference_answers": list(dict.fromkeys(a["text"] for a in qa["answers"])),
                    "groups": ["wiki:" + article["title"].casefold()],
                    "paragraphs": [(article["title"], paragraph["context"])],
                }


def build_bundle(cmrc, hotpot, squad, *, seed=20261024):
    """Select 64 cases without inspecting model output or changing gold labels."""
    rng = random.Random(seed)
    cases, documents, used_groups = [], {}, set()
    strata = [
        ("cmrc2018", "fact", 24, _cmrc_rows(cmrc)),
        ("hotpotqa", "bridge", 12, _hotpot_rows(hotpot, "bridge")),
        ("hotpotqa", "comparison", 12, _hotpot_rows(hotpot, "comparison")),
        ("squad2", "answerable", 8, _squad_rows(squad, False)),
        ("squad2", "unanswerable", 8, _squad_rows(squad, True)),
    ]
    for dataset, kind, count, candidates in strata:
        candidates = list(candidates)
        rng.shuffle(candidates)
        selected = 0
        for row in candidates:
            groups = set(row["groups"])
            if groups & used_groups:
                continue
            used_groups.update(groups)
            paragraph_sources = []
            supporting_titles = {title for title, _ in row.get("supporting_facts", [])}
            evidence_sources = []
            for index, (title, content) in enumerate(row.pop("paragraphs")):
                source = f"{dataset}-{row['id']}-{index}.txt"
                documents[source] = {"title": title, "text": content, "dataset": dataset}
                paragraph_sources.append(source)
                if (not supporting_titles or title in supporting_titles) and kind != "unanswerable":
                    evidence_sources.append(source)
            cases.append(
                {
                    **row,
                    "id": f"{dataset}:{row['id']}",
                    "dataset": dataset,
                    "kind": kind,
                    "split": "holdout" if selected % 4 == 3 else "development",
                    "unanswerable": kind == "unanswerable",
                    "context_sources": paragraph_sources,
                    "evidence_sources": evidence_sources,
                    "allowed_sources": paragraph_sources if dataset == "squad2" else None,
                }
            )
            selected += 1
            if selected == count:
                break
        if selected != count:
            raise ValueError(f"{dataset}/{kind}: need {count} disjoint cases, found {selected}")
    return {
        "schema_version": 1,
        "seed": seed,
        "source_split": "official development",
        "license": "CC-BY-SA-4.0",
        "sources": SOURCES,
        "setting": "sampled-corpus RAG; SQuAD2 restricted to its original paragraph",
        "cases": cases,
        "documents": documents,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=DEFAULT_CACHE_DIR)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    cmrc = json.loads((args.cache / "cmrc2018_dev.json").read_text())
    squad = json.loads((args.cache / "squad_dev_v2.json").read_text())
    hotpot_path = args.cache / "hotpot_dev_distractor_v1.json"
    if hotpot_path.exists():
        hotpot = json.loads(hotpot_path.read_text())
    else:
        import pyarrow.parquet as parquet

        hotpot = parquet.read_table(args.cache / "hotpot_dev.parquet").to_pylist()
    bundle = build_bundle(cmrc, hotpot, squad)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(bundle, ensure_ascii=False, indent=2) + "\n")
    print(f"Frozen {len(bundle['cases'])} cases and {len(bundle['documents'])} documents")


if __name__ == "__main__":
    main()
