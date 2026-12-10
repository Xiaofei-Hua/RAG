import pytest

from scripts.phm_system_eval.recorder import create_recorder


def test_fixed_upstream_rejects_password_with_empty_username_before_creating_archive(tmp_path):
    output = tmp_path / "records"
    with pytest.raises(ValueError, match="loopback HTTP origin"):
        create_recorder(
            output,
            "http://:synthetic-password@127.0.0.1:11434",
            "fixture:9b",
        )
    assert not output.exists()
