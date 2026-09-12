from __future__ import annotations

import json

from scripts.configure_phm_component import build_launch, render_bundle


def test_web_launcher_consumes_external_adapter_with_query_boundaries(tmp_path):
    bundle = tmp_path / "bundle"
    manifest = render_bundle(bundle, frontend_dir=tmp_path / "immutable-web")
    launch = build_launch(bundle, "web", {"PATH": "/bin"})
    assert "--config" in launch["argv"]
    config = bundle / "web.vite.config.mts"
    assert launch["argv"][launch["argv"].index("--config") + 1] == str(config)
    text = config.read_text()
    assert json.dumps(manifest["frontend_dir"] + "/vite.config.ts") in text
    assert "(?=/|[?]|$)" in text
    assert "analysis/(pipelines|models|results|alarms)" in text
    assert "auto-imports.d.ts" in text and "components.d.ts" in text
    assert "cacheDir" in text and "outDir" in text
    assert not (tmp_path / "immutable-web").exists()


def test_recommended_shared_profile_defaults_to_cpu_reranker(tmp_path):
    bundle = tmp_path / "bundle"
    render_bundle(bundle)
    assert build_launch(bundle, "rag", {})["env"]["RERANKER_DEVICE"] == "cpu"


def test_entity_launcher_keeps_runtime_assets_inside_rag_bundle(tmp_path):
    bundle = tmp_path / "bundle"
    source = tmp_path / "immutable-entity"
    render_bundle(bundle, entity_dir=source)
    launch = build_launch(bundle, "entity", {})
    assert launch["cwd"] == str(bundle / "entity-runtime")
    assert launch["argv"][launch["argv"].index("--app-dir") + 1] == str(source)
    assert not source.exists()
