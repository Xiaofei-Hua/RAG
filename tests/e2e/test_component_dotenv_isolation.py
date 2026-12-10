from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys

import pytest

from scripts import configure_phm_component as component


@pytest.mark.parametrize("dotenv_location", ["repository", "parent"])
def test_component_launch_blocks_implicit_dotenv_configuration(
    tmp_path, monkeypatch, dotenv_location
):
    source = (component.ROOT / "utils" / "env_utils.py").read_text()
    repository = tmp_path / "rag"
    utilities = repository / "utils"
    utilities.mkdir(parents=True)
    (utilities / "env_utils.py").write_text(source)
    dotenv_dir = repository if dotenv_location == "repository" else tmp_path
    (dotenv_dir / ".env").write_text(
        "OPENAI_API_KEY=PHM-NONSENSITIVE-DOTENV-SENTINEL\n"
        "RERANKER_ENABLED=false\n"
        "MILVUS_DB_URI=/synthetic-existing-store.db\n"
        "DOMAIN_PROFILE=aviation_phm\n"
    )
    monkeypatch.setattr(component, "ROOT", repository)
    bundle = tmp_path / "bundle"
    manifest = component.render_bundle(bundle)
    launch = component.build_launch(bundle, "rag", dict(os.environ))
    environment = launch["env"] | {
        "EMBEDDING_DEVICE": "cpu",
        "BGE_M3_DEVICE": "cpu",
        "RERANKER_DEVICE": "cpu",
    }
    probe = """
import json
import os
from utils import env_utils as config
print(json.dumps({
    "dotenv_secret_loaded": config.OPENAI_API_KEY == "PHM-NONSENSITIVE-DOTENV-SENTINEL",
    "reranker_enabled": config.RERANKER_ENABLED,
    "storage_redirected": config.MILVUS_URI == "/synthetic-existing-store.db",
    "profile_inherited": os.getenv("DOMAIN_PROFILE") == "aviation_phm",
    "model": config.LLM_MODEL,
    "base_url": config.OPENAI_BASE_URL,
}))
"""
    process = subprocess.run(
        [sys.executable, "-c", probe],
        cwd=launch["cwd"],
        env=environment,
        capture_output=True,
        text=True,
        timeout=15,
        check=True,
    )
    assert json.loads(process.stdout) == {
        "dotenv_secret_loaded": False,
        "reranker_enabled": True,
        "storage_redirected": False,
        "profile_inherited": False,
        "model": manifest["alias"],
        "base_url": "http://127.0.0.1:11435/v1",
    }


def _pinned_opencode():
    opencode = shutil.which("opencode")
    if opencode is None:
        pytest.skip("OpenCode 1.18.30 is required for the pinned configuration boundary")
    version = subprocess.run(
        [opencode, "--version"], capture_output=True, text=True, timeout=15, check=True
    ).stdout.strip()
    if version != "1.18.30":
        pytest.skip("This configuration boundary must be checked with OpenCode 1.18.30")
    return opencode


def test_pinned_opencode_blocks_home_config_with_an_effective_negative_control(tmp_path):
    opencode = _pinned_opencode()
    synthetic_home = tmp_path / "synthetic-home"
    legacy = synthetic_home / ".opencode"
    legacy.mkdir(parents=True)
    sentinel = "PHM_NONSENSITIVE_CONFIG_SENTINEL"
    (legacy / "opencode.json").write_text(
        json.dumps({"mcp": {sentinel: {"type": "local", "command": ["false"], "enabled": False}}})
    )
    bundle = tmp_path / "bundle"
    manifest = component.render_bundle(bundle, opencode_bin=opencode)
    launch = component.build_launch(bundle, "opencode", dict(os.environ))

    # 仅用合成 HOME 模拟操作系统回退路径，绝不触碰实际用户配置。
    environment = launch["env"] | {"HOME": str(synthetic_home)}

    def effective_config(env):
        process = subprocess.run(
            [opencode, "debug", "config"],
            cwd=tmp_path,
            env=env,
            capture_output=True,
            text=True,
            timeout=30,
            check=True,
        )
        return json.loads(process.stdout)

    unguarded = dict(environment)
    unguarded.pop("OPENCODE_TEST_HOME", None)
    assert sentinel in effective_config(unguarded).get("mcp", {})
    guarded = effective_config(environment)
    assert sentinel not in guarded.get("mcp", {})
    assert guarded["model"] == guarded["small_model"] == f"phm-local/{manifest['alias']}"
    assert guarded["enabled_providers"] == ["phm-local"]
    assert guarded["permission"]["*"] == "deny"


def test_pinned_opencode_cannot_grep_a_read_denied_dotenv(tmp_path):
    opencode = _pinned_opencode()
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    sentinel = "PHM-NONSENSITIVE-GREP-SENTINEL"
    (workspace / ".env").write_text(f"SYNTHETIC_VALUE={sentinel}\n")
    (workspace / ".gitignore").write_text(".env\n")
    subprocess.run(["git", "init", "-q", str(workspace)], check=True, timeout=10)
    bundle = tmp_path / "bundle"
    component.render_bundle(bundle, opencode_bin=opencode)
    launch = component.build_launch(bundle, "opencode", dict(os.environ))

    def execute_tool(tool, params, environment, *, timeout=30):
        return subprocess.run(
            [opencode, "debug", "agent", "build", "--tool", tool, "--params", json.dumps(params)],
            cwd=workspace,
            env=environment,
            capture_output=True,
            text=True,
            timeout=timeout,
        )

    params = {"pattern": "SYNTHETIC_VALUE", "include": ".env", "path": str(workspace)}
    control = execute_tool(
        "grep",
        params,
        launch["env"] | {"OPENCODE_PERMISSION": '{"grep":"allow"}'},
        # 临时 HOME 首次执行会为两处工具目录准备依赖。后续权限检查沿用 30 秒。
        timeout=180,
    )
    assert control.returncode == 0
    assert sentinel in json.loads(control.stdout)["result"]["output"]
    for tool, arguments in [("read", {"filePath": str(workspace / ".env")}), ("grep", params)]:
        denied = execute_tool(tool, arguments, launch["env"])
        assert denied.returncode != 0
        assert sentinel not in denied.stdout
