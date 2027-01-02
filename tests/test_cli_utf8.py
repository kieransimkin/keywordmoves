"""Offline regression tests for Windows-style redirected stdout code pages."""

import io
import json
import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import quote

import pytest

from keywordmoves.cli_output import write_utf8_stdout

PHRASE = "çağrı 日本語 🎵"
SOURCE_ROOT = Path(__file__).resolve().parents[1] / "src"


def _legacy_env():
    # Exercise the real module entry point with a legacy text encoding regardless
    # of the host OS or its UTF-8 locale. Capture bytes, not locale-decoded text.
    env = dict(os.environ, PYTHONUTF8="0", PYTHONIOENCODING="cp1252")
    env["PYTHONPATH"] = os.pathsep.join(
        filter(None, (str(SOURCE_ROOT), env.get("PYTHONPATH")))
    )
    return env


def _run(*args):
    completed = subprocess.run(
        [sys.executable, "-m", "keywordmoves", *args],
        env=_legacy_env(), capture_output=True, check=True, timeout=30,
    )
    assert PHRASE.encode("utf-8") in completed.stdout
    assert completed.stdout.endswith(b"\n")
    assert not completed.stdout.startswith(b"\xef\xbb\xbf")
    assert b"keywordmoves: starting selected plugin operation" in completed.stderr
    assert b"keywordmoves:" not in completed.stdout
    return json.loads(completed.stdout.decode("utf-8"))


@pytest.fixture
def observations(tmp_path):
    path = tmp_path / "observations.json"
    path.write_text(json.dumps({
        "schema": "keywordmoves-observations/v1",
        "observations": [{
            "phrase": PHRASE,
            "source": "synthetic",
            "metric": "ordinal",
            "value": 1,
            "unit": "rank",
            "observed_at": "2026-01-01",
            "platform": "test",
        }],
    }, ensure_ascii=False), encoding="utf-8")
    return path


@pytest.mark.parametrize("output_format", ["json", "keywords"])
def test_cli_unicode_observations_on_cp1252_pipe(observations, output_format):
    result = _run(
        "run", "observed-evidence", "--operation", "import-observations",
        "--input", str(observations), "--format", output_format,
    )
    if output_format == "json":
        assert result["keywords"][0]["phrase"] == PHRASE
    else:
        assert result == [PHRASE]


def test_completed_batch_unicode_results_on_cp1252_pipe(tmp_path, observations):
    plan = tmp_path / "plan.json"
    plan.write_text(json.dumps({
        "schema": "keywordmoves-research-batch/v1",
        "tasks": [{
            "id": "synthetic-one",
            "subject": "Synthetic example",
            "plugin": "observed-evidence",
            "operation": "import-observations",
            "inputs": [str(observations)],
        }],
    }), encoding="utf-8")
    result = _run(
        "run", "research-batch", "--operation", "collect",
        "--input", str(plan), "--format", "json",
    )
    assert result["keywords"][0]["phrase"] == PHRASE
    assert result["metadata"]["tasks"][0]["availability"] == "returned"


def test_utf8_writer_does_not_replace_text_only_stdout(monkeypatch):
    stream = io.StringIO()
    monkeypatch.setattr(sys, "stdout", stream)
    write_utf8_stdout(PHRASE + "\n")
    assert sys.stdout is stream
    assert stream.getvalue() == PHRASE + "\n"


def test_monitor_unicode_output_receipt_on_cp1252_pipe(tmp_path):
    output_path = tmp_path / (PHRASE + ".json")
    completed = subprocess.run(
        [sys.executable, "-m", "keywordmoves", "monitor", "--store",
         str(tmp_path / "monitor.sqlite"), "init", "--output", str(output_path)],
        env=_legacy_env(), capture_output=True, check=True, timeout=30,
    )
    assert PHRASE.encode("utf-8") in completed.stdout
    assert json.loads(completed.stdout.decode("utf-8"))["output"] == str(output_path)
    assert json.loads(output_path.read_text(encoding="utf-8"))["schema_version"] == 1


def test_browser_capture_unicode_result_on_cp1252_pipe():
    receipt = {
        "schema": "keywordmoves-trends-browser/v1",
        "source": "google-trends",
        "source_url": "https://trends.google.com/trends/explore",
        "page_url": (
            "https://trends.google.com/trends/explore?gprop=youtube&q="
            + quote(PHRASE) + "&hl=en"
        ),
        "seed": PHRASE,
        "observed_at": "2026-10-13T12:00:00Z",
        "country": "GLB",
        "window": "today 12-m",
        "chart": "interest",
        "csv": (
            f"Category: All categories\n\nWeek,{PHRASE}: (Worldwide)\n"
            "2026-10-04,25\n2026-10-11,100\n"
        ),
        "controls": {
            "seed": PHRASE, "country": "Worldwide",
            "window": "Past 12 months", "property": "YouTube Search",
            "category": "All categories", "term_type": "Search term",
        },
    }
    completed = subprocess.run(
        [sys.executable, "-m", "keywordmoves.browser_capture"],
        input=json.dumps(receipt, ensure_ascii=False).encode("utf-8"),
        env=_legacy_env(), capture_output=True, check=True, timeout=30,
    )
    assert PHRASE.encode("utf-8") in completed.stdout
    assert json.loads(completed.stdout.decode("utf-8"))["keywords"][0]["phrase"] == PHRASE
