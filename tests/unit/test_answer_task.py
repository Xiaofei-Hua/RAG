"""Only direct single-attribute requests receive an extra comparison instruction."""

import pytest


@pytest.mark.parametrize(
    "question,expected",
    [
        ("比较甲设备和乙设备的额定压力，并分别给出数值。", True),
        ("请对比甲设备与乙设备的工作温度下限。", True),
        ("将单位统一为立方米每小时，比较甲风机和乙风机的风量。", True),
        ("把单位换算成千瓦，对比甲和乙的功率。", True),
        ("Compare the rated pressures of A and B, stating both values.", True),
        ("Compare the airflow rates of A and B, at different static pressures.", True),
        ("比较甲和乙的风量，说明不同工况是否影响结论。", True),
        ("列出甲设备的压力、流量和功率。", False),
        ("不要比较甲设备和乙设备的额定压力，只报告甲设备的数值。", False),
        ("请解释“比较甲设备和乙设备的额定压力”这个短语，不要进行实际比较。", False),
        ("比较甲设备和乙设备的压力与功率。", False),
        ("Compare the voltage and power of A and B.", False),
        ("Compare the voltage/current of A and B.", False),
        ("比较甲和乙的压力；不要进行实际比较，只解释这句指令。", False),
        ("Compare the pressures of A and B; do not actually compare them.", False),
        ("Compare the pressures of 'A' and 'B'.", False),
        ("讨论比较甲设备和乙设备的压力有什么意义。", False),
        ("比较甲设备和乙设备的额定压力这句话是什么意思？", False),
        ("比较甲设备和乙设备的额定压力；这里只解释这条指令的含义。", False),
        ("将其他资料作为背景，比较甲和乙的功率。", False),
    ],
)
def test_comparison_instruction_requires_a_positive_single_attribute_request(question, expected):
    from core.prompts.answer_task import comparison_instruction_applicable

    assert comparison_instruction_applicable(question) is expected
