from __future__ import annotations

import json
import os
import subprocess

from scripts.configure_phm_component import build_launch, render_bundle


def test_entity_argv_loads_external_app_and_keeps_relative_database_in_bundle(tmp_path):
    upstream = tmp_path / "upstream-entity"
    app = upstream / "app"
    app.mkdir(parents=True)
    (app / "__init__.py").write_text("")
    source = app / "main.py"
    source.write_text(
        "import json, sqlite3\n"
        "from pathlib import Path\n"
        "connection = sqlite3.connect('phm_entity.db')\n"
        "connection.execute('CREATE TABLE tasks (task_id INTEGER PRIMARY KEY)')\n"
        "connection.commit()\n"
        "connection.close()\n"
        "print(json.dumps({'cwd': str(Path.cwd()), 'source': __file__}))\n"
        "raise SystemExit(0)\n"
    )
    before = source.read_bytes()
    bundle = tmp_path / "bundle"
    render_bundle(bundle, entity_dir=upstream)
    launch = build_launch(bundle, "entity", dict(os.environ))
    # 真实执行 uvicorn 参数解析和 app 导入，在绑定 socket 前退出；不加载外部服务。
    result = subprocess.run(
        launch["argv"],
        cwd=launch["cwd"],
        env={**launch["env"], "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True,
        text=True,
        timeout=15,
        check=True,
    )
    probe = json.loads(result.stdout)
    assert probe == {"cwd": str(bundle / "entity-runtime"), "source": str(source)}
    assert (bundle / "entity-runtime/phm_entity.db").is_file()
    assert not (upstream / "phm_entity.db").exists()
    assert source.read_bytes() == before
