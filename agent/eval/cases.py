from __future__ import annotations

from agent.eval.types import EvalCase


def get_default_eval_cases() -> list[EvalCase]:
    """Return independent built-in evaluation cases when no golden dataset is available."""

    def lookup(case_id, query, keywords, difficulty="medium"):
        return EvalCase(
            id=case_id,
            query=query,
            expected_keywords=keywords,
            expected_min_sources=1,
            difficulty=difficulty,
        )

    def chat(case_id, query, keywords=None):
        return EvalCase(
            id=case_id,
            query=query,
            expected_keywords=keywords or [],
            expected_intent="general_chat",
            difficulty="easy",
        )

    return [
        lookup(
            "fact_python_gil_01",
            "Python 的 GIL 是什么？它对多线程有什么影响？",
            ["GIL", "线程", "全局解释器锁"],
        ),
        lookup(
            "fact_http_https_02",
            "HTTP 和 HTTPS 有什么区别？HTTPS 是如何保证安全的？",
            ["HTTPS", "加密", "TLS", "证书"],
            difficulty="easy",
        ),
        lookup(
            "fact_git_rebase_03",
            "git rebase 和 git merge 有什么区别？各适合什么场景？",
            ["rebase", "merge", "历史", "分支"],
        ),
        lookup(
            "fact_docker_image_04",
            "Docker 镜像是如何实现分层存储的？分层有什么好处？",
            ["镜像", "分层", "层", "复用"],
        ),
        lookup(
            "fact_index_db_05",
            "数据库索引为什么会加快查询？它有什么代价？",
            ["索引", "查询", "写入", "B树"],
        ),
        lookup(
            "proc_backup_06",
            "如何对一台 Linux 服务器进行定期备份？请给出步骤。",
            ["备份", "cron", "rsync", "恢复"],
        ),
        lookup(
            "proc_deploy_07",
            "把一个 Web 应用部署到生产环境，通常需要哪些步骤？",
            ["部署", "构建", "环境变量", "健康检查"],
        ),
        lookup(
            "proc_code_review_08",
            "一次高质量的代码评审应该关注哪些方面？",
            ["评审", "正确性", "可读性", "测试"],
            difficulty="easy",
        ),
        lookup(
            "compare_sql_nosql_09",
            "关系型数据库和 NoSQL 数据库各自适合什么场景？",
            ["关系型", "NoSQL", "事务", "场景"],
            difficulty="hard",
        ),
        lookup(
            "compare_rest_graphql_10",
            "REST 和 GraphQL 各自的优缺点是什么？",
            ["REST", "GraphQL", "接口", "过度获取"],
            difficulty="hard",
        ),
        chat("chat_greeting_11", "你好，请介绍一下你能做什么？", ["知识库", "问答", "检索"]),
        chat("chat_capability_12", "你能回答哪些类型的问题？", ["问答", "知识库", "回答"]),
        EvalCase("edge_ambiguous_13", "异常", difficulty="hard"),
        EvalCase("edge_short_14", "部署", expected_keywords=["部署"], difficulty="hard"),
        chat("edge_offtopic_15", "今天天气怎么样？"),
    ]
