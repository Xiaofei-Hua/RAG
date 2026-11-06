"""Typed comparison plans must retain both entities and actual attribute evidence."""

import asyncio
import json
from pathlib import Path

import pytest
from langchain_core.documents import Document

from core.retrieval.planner import QueryType, RetrievalPlanner
from core.retrieval.workflow import RetrievalWorkflow


def test_typed_comparison_golden_and_budget(monkeypatch):
    monkeypatch.setenv("RETRIEVAL_TYPED_COMPARISON_ENABLED", "true")
    cases = json.loads((Path(__file__).parents[1] / "fixtures/typed_comparisons.json").read_text())
    for case in cases:
        plan = RetrievalPlanner().plan(case["query"], final_k=3)
        assert plan.query_type is QueryType.COMPARISON
        assert plan.facets == tuple(f"{entity} {case['attribute']}" for entity in case["entities"])
        assert plan.facet_anchors == tuple(case["entities"])
        assert plan.facet_attribute == case["attribute"]
        assert (plan.final_k, plan.candidate_k, plan.rerank_k, plan.retry_budget) == (3, 12, 8, 1)
        public = json.dumps(plan.to_metadata(), ensure_ascii=False)
        assert all(entity not in public for entity in case["entities"])


@pytest.mark.parametrize(
    "query",
    [
        "比较图1和图2的峰值。",
        "Compare the peak values of chart A and chart B.",
        "总结并比较甲设备和乙设备的压力。",
        "比较甲、乙和丙的额定压力。",
        "比较甲和甲的额定压力。",
        "Compare the pressure of Arts and Crafts and Vela.",
        "Compare the pressure of A and B or C.",
        "Tell me about A and B",
        "按 A4 黑白、300 dpi 的记录，比较栖澜扫描仪与牧星扫描仪的单面扫描速度；"
        "另外，牧星的保修是否覆盖意外进水损坏？",
        "Compare the rated pressure of Alder pump and Birch pump; "
        "does the Birch warranty cover water damage?",
        "比较甲设备和乙设备的额定压力，并分别给出数值误差。",
        "Compare the rated pressure of Alder pump and Birch pump, and give the warranty period.",
    ],
)
def test_ambiguous_or_higher_priority_routes_unchanged(monkeypatch, query):
    monkeypatch.setenv("RETRIEVAL_TYPED_COMPARISON_ENABLED", "false")
    baseline = RetrievalPlanner().plan(query)
    monkeypatch.setenv("RETRIEVAL_TYPED_COMPARISON_ENABLED", "true")
    assert RetrievalPlanner().plan(query) == baseline


@pytest.mark.parametrize(
    "content,anchor,attribute,expected",
    [
        ("甲设备额定压力12 MPa。乙设备质量8 kg。", "乙设备", "额定压力", False),
        ("甲设备额定压力12 MPa。乙设备额定压力9 MPa。", "乙设备", "额定压力", True),
        ("甲设备额定压力12 MPa。乙设备未提供额定压力。", "乙设备", "额定压力", True),
        ("甲设备额定压力12 MPa，仅兼容乙设备。", "乙设备", "额定压力", False),
        ("甲设备规格。丙设备额定压力12 MPa。", "甲设备", "额定压力", False),
        ("甲设备规格。测试乙设备的额定压力为9 MPa。", "甲设备", "额定压力", False),
        ("甲设备规格。在乙设备的额定压力为9 MPa时。", "甲设备", "额定压力", False),
        ("甲设备规格。测试丙设备的额定压力为9 MPa。", "甲设备", "额定压力", False),
        ("甲设备参考乙设备的额定压力为9 MPa。", "甲设备", "额定压力", False),
        (
            "远山电源效率记录。输入电压230 V时，轻载效率为93%。本记录没有提供满载效率。",
            "远山电源",
            "满载效率",
            True,
        ),
        ("甲设备规格。满载功率为2 kW。轻载效率为93%。", "甲设备", "满载效率", False),
        ("甲设备的额定压力为12 MPa。", "甲设备", "额定压力", True),
        ("甲设备的额定压力12 MPa。乙设备的额定压力9 MPa。", "乙设备", "额定压力", True),
        ("甲设备参考丙设备的额定压力为9 MPa。", "甲设备", "额定压力", False),
        ("甲设备规格。额定压力为12 MPa。", "甲设备", "额定压力", True),
        ("甲设备技术参数。连续采样模式下的采样频率为50 Hz。", "甲设备", "连续采样频率", True),
        ("甲设备环境规格。允许工作温度范围为零下25至60摄氏度。", "甲设备", "工作温度下限", True),
        ("甲设备记录。输入电压230 V时，满载效率为91%。", "甲设备", "满载效率", True),
        (
            "甲设备风量记录。测试静压为0 Pa时，标称风量为0.75立方米每秒。",
            "甲设备",
            "标称风量",
            True,
        ),
        (
            "Beacon logger storage specification. The rated storage capacity is 64 GB.",
            "Beacon logger",
            "rated storage capacities",
            True,
        ),
        (
            "Beacon loggerPlus storage specification. The rated storage capacity is 64 GB.",
            "Beacon logger",
            "rated storage capacities",
            False,
        ),
        ("甲设备额定压力12 MPa。", "乙设备", "额定压力", False),
    ],
)
def test_attributed_attribute_witness(content, anchor, attribute, expected):
    from core.retrieval.comparison import comparison_witness

    assert comparison_witness(content, anchor, attribute, ("甲设备", "乙设备")) is expected


def make_workflow(monkeypatch, *, score=0.8, missing=False, unavailable=False):
    monkeypatch.setenv("RETRIEVAL_TYPED_COMPARISON_ENABLED", "true")
    calls = []
    scope = 'source != "forbidden.txt"'

    class Retriever:
        def retrieve(self, query, top_k, filter_expr=None, **kwargs):
            calls.append((query, top_k, filter_expr, kwargs["plan"]))
            assert filter_expr == scope
            wrong = [
                Document(
                    page_content=f"甲设备额定压力12 MPa。说明{i}。",
                    metadata={"source": f"wrong{i}.txt", "rerank_probability": 0.99},
                )
                for i in range(3)
            ]
            if query.startswith("乙设备") and not missing:
                wrong.append(
                    Document(
                        page_content="乙设备技术说明。额定压力为9 MPa。",
                        metadata={"source": "right.txt", "rerank_probability": score},
                    )
                )
            return wrong[:top_k]

        async def aretrieve(self, *args, **kwargs):
            return self.retrieve(*args, **kwargs)

    if unavailable:

        def fail(*args, **kwargs):
            raise ValueError("tokenization unavailable")

        monkeypatch.setattr("core.retrieval.comparison.comparison_witness", fail)
    return RetrievalWorkflow(retriever=Retriever()), calls, scope


@pytest.mark.parametrize("asynchronous", [False, True])
@pytest.mark.parametrize(
    "score,missing,accepted",
    [(0.8, False, True), (0.1, False, False), (None, False, False), (0.8, True, False)],
)
def test_reservoir_entity_and_score_survive_selection(
    monkeypatch, asynchronous, score, missing, accepted
):
    workflow, calls, scope = make_workflow(monkeypatch, score=score, missing=missing)
    query = "比较甲设备和乙设备的额定压力，并分别给出数值。"
    kwargs = {"final_k": 3, "filter_expr": scope, "include_corrections": False}
    result = (
        asyncio.run(workflow.aretrieve(query, **kwargs))
        if asynchronous
        else workflow.retrieve(query, **kwargs)
    )
    assert result.should_generate is accepted
    assert len(result.documents) <= 3
    assert len(calls) == (2 if accepted else 4)
    assert all(call[1] == call[3].rerank_k and call[2] == scope for call in calls)
    assert all(call[3].candidate_k <= 24 for call in calls)
    if accepted:
        assert "right.txt" in [d.metadata["source"] for d in result.documents]
        assert not result.diagnostics["facet_coverage"]["missing"]
    else:
        assert result.diagnostics["facet_coverage"]["missing"]
        if missing or score is None:
            assert result.degraded
            assert result.diagnostics["facet_coverage"]["unknown"]


def test_witness_failure_and_trim_keep_unknown(monkeypatch):
    from core.retrieval.coverage import recheck_coverage

    workflow, _, scope = make_workflow(monkeypatch)
    result = workflow.retrieve(
        "比较甲设备和乙设备的额定压力。", final_k=3, filter_expr=scope, include_corrections=False
    )
    assert result.should_generate
    right = next(d for d in result.documents if d.metadata["source"] == "right.txt")
    right.page_content = "额定压力为9 MPa。"
    assert not recheck_coverage(result.documents, result.diagnostics)["should_generate"]
    workflow, _, scope = make_workflow(monkeypatch, unavailable=True)
    result = workflow.retrieve(
        "比较甲设备和乙设备的额定压力。", final_k=3, filter_expr=scope, include_corrections=False
    )
    assert not result.should_generate and result.degraded
    assert all(
        record["score"] is None
        for doc in result.documents
        for record in doc.metadata["facet_support"]
    )


@pytest.mark.parametrize(
    "anchor,peer,content,expected",
    [
        ("Atlas", "Atlas Pro", "Atlas Pro rated pressure is 9 MPa.", False),
        ("Atlas Pro", "Atlas", "Atlas Pro rated pressure is 9 MPa.", True),
        (
            "Atlas",
            "Atlas Pro",
            "Atlas rated pressure is 12 MPa. Atlas Pro rated pressure is 9 MPa.",
            True,
        ),
        ("甲设备", "甲设备二型", "甲设备二型额定压力为9 MPa。", False),
    ],
)
def test_longest_known_subject_owns_its_field(anchor, peer, content, expected):
    from core.retrieval.comparison import comparison_witness

    attribute = "额定压力" if "设备" in anchor else "rated pressure"
    assert comparison_witness(content, anchor, attribute, (anchor, peer)) is expected


def test_legacy_reservoir_return_limit_remains_bounded(monkeypatch):
    monkeypatch.setenv("RETRIEVAL_TYPED_COMPARISON_ENABLED", "true")
    calls = []

    class LegacyRetriever:
        def retrieve(self, query, top_k, filter_expr=None):
            calls.append(top_k)
            return [
                Document(
                    page_content="甲设备额定压力12 MPa。乙设备额定压力9 MPa。",
                    metadata={"source": "both.txt", "rerank_probability": 0.9},
                )
            ]

    RetrievalWorkflow(retriever=LegacyRetriever()).retrieve(
        "比较甲设备和乙设备的额定压力。",
        final_k=200,
        include_corrections=False,
    )
    assert calls and max(calls) <= 200


@pytest.mark.parametrize(
    "middle,expected",
    [
        ("启动输入功率为1100 W", True),
        ("启动输入功率：1100 W", True),
        ("启动输入功率1100 W", True),
        ("启动测试乙设备的输入功率为100 W", False),
        ("启动测试丙设备的输入功率为100 W", False),
        ("启动输入功率参考丙设备", False),
    ],
)
def test_direct_startup_field_does_not_inherit_third_party_absence(middle, expected):
    from core.retrieval.comparison import comparison_witness

    content = f"甲设备规格。{middle}。额定加热功率未提供。"
    assert comparison_witness(content, "甲设备", "额定加热功率", ("甲设备", "乙设备")) is expected


def test_actual_explicit_absence_after_startup_input_power():
    from core.retrieval.comparison import comparison_witness

    content = (
        "芦原加热器测试记录。启动输入功率为1100 W。本记录未提供额定加热功率。测试时供电为220 V。"
    )
    assert comparison_witness(content, "芦原加热器", "额定加热功率", ("海岑加热器", "芦原加热器"))


@pytest.mark.parametrize(
    "anchor,field,attribute,tail,expected",
    [
        (
            "沙汀接口盒V5.2",
            "硬件型号为ST-9。固件版本为V5.2",
            "同时输出通道数",
            "在连续输出模式下，同时输出通道数为6路",
            True,
        ),
        ("峦港电源", "待机输入功率为4.5 W", "额定输出功率", "本记录未提供额定输出功率", True),
        (
            "某盒V5.2",
            "固件版本为V5.7",
            "同时输出通道数",
            "在连续输出模式下，同时输出通道数为10路",
            False,
        ),
        ("某盒V5.2", "固件版本为V5.20", "同时输出通道数", "同时输出通道数为10路", False),
        ("某盒V5.2", "固件版本为v5.2", "同时输出通道数", "同时输出通道数为6路", True),
        ("某盒V5.2", "固件版本为V5.2或V5.7", "同时输出通道数", "同时输出通道数为10路", False),
        ("某盒V5.2", "固件版本为未知", "同时输出通道数", "同时输出通道数为10路", False),
        ("某盒", "固件版本为V5.7", "同时输出通道数", "同时输出通道数为10路", True),
        ("峦港电源", "待机输入功率参考第三方", "额定输出功率", "本记录未提供额定输出功率", False),
    ],
)
def test_record_field_ownership_and_version_identity(anchor, field, attribute, tail, expected):
    from core.retrieval.comparison import comparison_witness
    from core.retrieval.coverage import mark_facet

    text = f"{anchor}配置记录。{field}。{tail}。"
    peers = (anchor, "某盒V5.7")
    assert comparison_witness(text, anchor, attribute, peers) is expected
    marked = mark_facet(
        Document(page_content=text, metadata={"rerank_probability": 0.9}),
        "facet",
        attribute,
        anchor=anchor,
        attribute=attribute,
        peers=peers,
    )
    assert marked.metadata["facet_support"][0]["score"] == (0.9 if expected else None)
