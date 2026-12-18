from subprocess import CompletedProcess

import pytest
from fastapi import HTTPException

from satval_web import v2


def test_disconnected_docker_is_reported_before_xsb(tmp_path, monkeypatch):
    stderr = ("failed to connect to the docker API at npipe:////./pipe/dockerDesktopLinuxEngine; "
              "The system cannot find the file specified.")
    monkeypatch.setattr(v2.subprocess, "run", lambda *a, **kw: CompletedProcess([], 1, "", stderr))
    with pytest.raises(HTTPException) as exc:
        v2.evaluate(tmp_path, {}, None)
    assert exc.value.status_code == 503
    assert "Cannot connect to the Docker engine" in exc.value.detail


def test_completed_no_path_is_distinct_from_engine_failure(tmp_path, monkeypatch):
    (tmp_path / "xsb_log.txt").write_text("evaluation complete", encoding="utf8")
    (tmp_path / "trace_output.P").touch()
    monkeypatch.setattr(v2.subprocess, "run", lambda *a, **kw: CompletedProcess([], 1, "No attack paths found.\n", ""))
    assert v2.evaluate(tmp_path, {}, None)["reachable"] is False
