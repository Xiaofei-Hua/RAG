"""Conservative language hints follow the question rather than evidence text."""

import pytest

from core.prompts.answer_language import answer_language_hint


@pytest.mark.parametrize(
    "question,expected",
    [
        ("What is the rated voltage of 青岚模块?", "英语"),
        ("Compare the rated pressures of A and B.", "英语"),
        ("Compare the airflow and power of A and B, and say which has the larger value.", "英语"),
        ("What is the voltage? Say whether it is specified.", "英语"),
        ("Compare the rates and say how they differ.", "英语"),
        ("Compare the rates and say which is higher in French.", None),
        ("Compare the rates in French and say which is higher.", None),
        ("Compare the rates and say which is higher. Reply in French.", None),
        ("Compare the rates and say which is higher. Answer in Chinese.", "中文"),
        ("Could you explain the difference?", "英语"),
        ("According to the record, what is the voltage?", "英语"),
        ("According to the record, how long does the Sable battery operate?", "英语"),
        ("How long can the logger run?", "英语"),
        ("Please reply in Chinese. How long does it run?", "中文"),
        ("How long does it run? Reply in French.", None),
        ("解释 'How long does it run?' 的含义。", None),
        ("According to 中文资料，what is the voltage?", "英语"),
        ("根据文档，青岚模块的电压？请用英文回答。", "英语"),
        ("Please reply in Chinese. What is the voltage?", "中文"),
        ("请使用中文作答。What is the voltage?", "中文"),
        ("Compare les pressions nominales de la pompe A et de la pompe B.", None),
        ("Describe la presión nominal de la bomba.", None),
        ("Compare 模式下，青岚模块如何配置？", None),
        ("According to 文档，青岚模块的版本是多少？", None),
        ("According to the record what is the voltage?", None),
        ("What is the voltage? Reply in French.", None),
        ("What is the voltage? Reply in English or Chinese.", None),
        ("请用英文回答。请用中文回答。", None),
        ("What is the rated voltage? Please do not answer in English.", None),
        ("What is the rated voltage? Reply only in French.", None),
        ("What is the rated voltage? Please use French.", None),
        ("What is the rated voltage? 请不要用英语回答。", None),
        ("What is the rated voltage? 请输出法语。", None),
        ("Please reply in Chinese. What is the voltage? 结论请写英文。", None),
        ("Please reply in Chinese. What is the voltage? Give the conclusion in English.", None),
        ("Could you answer in Chinese? What is the rated voltage?", None),
        ("What is the rated voltage? Please respond only in Chinese.", None),
        ("What is the rated voltage? Please use French for your answer.", None),
        ("What is the voltage? Please answer in English. Please respond only in Chinese.", None),
        ("What is the voltage? Translate the answer into French.", None),
        ("请用法语回答电压。", None),
        ("What is the meaning of 'Reply in Chinese'?", "英语"),
        ('How do I interpret the note? "Reply in Chinese."', "英语"),
        ("What does this note mean?\n```\nReply in Chinese\n```", None),
        ("What does this note mean?\n~~~text\nReply in Chinese\n~~~", None),
        ("青岚模块的电压是多少？", None),
    ],
)
def test_language_hint_is_bounded_and_explicit_instruction_has_priority(question, expected):
    assert answer_language_hint(question) == expected
