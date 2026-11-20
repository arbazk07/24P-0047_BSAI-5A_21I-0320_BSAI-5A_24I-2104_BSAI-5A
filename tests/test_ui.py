"""Tests for the bonus web interface (src/ui): engine and HTTP API."""

import json
import threading
import time
import urllib.error
import urllib.request

import pytest

from src.campaign import MASTER_RELEASE
from src.ui.engine import Engine, UserError

pytestmark = pytest.mark.skipif(not MASTER_RELEASE.is_file(), reason="master release not present")


@pytest.fixture(scope="module")
def engine():
    return Engine(MASTER_RELEASE)


def test_info_and_index(engine):
    info = engine.info()
    assert info["valid"] and info["case_count"] == 3622
    assert list(info["tiers"]) == ["S", "M", "L", "X"]
    assert info["samples"]["X"] == ["2-47", "4-46", "6-49", "8-48"]


def test_overview_and_every_module_on_every_day(engine):
    overview = engine.overview("1-05")
    assert overview["targets"] == [4, 8, 3] and len(overview["network"]["nodes"]) == 11
    for day in range(1, 8):
        result = engine.run("1-05", list("ABCDEFGHI"), day)
        assert all(r["ok"] for r in result["results"].values()), result
    a = engine.run("1-05", ["A"], 1)["results"]["A"]
    assert a["primary"]["value"] == 460 and a["primary"]["weight"] <= a["capacity"]


def test_unreachable_destination_is_a_message_not_a_crash(engine):
    b = engine.run("1-05", ["B"], 6)["results"]["B"]
    assert b["ok"] and any("cannot be reached" in m for m in b["messages"])


@pytest.mark.parametrize("call", [
    lambda e: e.case("99-99"), lambda e: e.case(""),
    lambda e: e.run("1-05", [], 1), lambda e: e.run("1-05", ["Z"], 1), lambda e: e.run("1-05", ["A"], 9),
])
def test_invalid_input_raises_user_error(engine, call):
    with pytest.raises(UserError):
        call(engine)


def test_campaign_matches_command_line(engine):
    result = engine.campaign("1-05")
    assert result["totals"]["value_delivered"] == 2953 and result["totals"]["trips_skipped"] == 1


def test_http_api_round_trip():
    from src.ui.server import make_server
    server = make_server(MASTER_RELEASE, 0)
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{port}"

    def call(path, body=None):
        data = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(base + path, data=data, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return response.status, json.loads(response.read())
        except urllib.error.HTTPError as error:
            return error.code, json.loads(error.read())

    try:
        with urllib.request.urlopen(base + "/", timeout=30) as response:
            assert b"LIFELINE relief command" in response.read()
        assert call("/api/info")[1]["case_count"] == 3622
        status, body = call("/api/run", {"case_id": "1-05", "modules": ["A", "B"], "day": 2})
        assert status == 202
        for _ in range(200):
            status, job = call("/api/jobs/" + body["job"])
            if job["status"] != "running":
                break
            time.sleep(0.1)
        assert job["status"] == "done" and job["result"]["day"] == 2
        status, body = call("/api/run", {"case_id": "nope", "modules": ["A"], "day": 1})
        for _ in range(200):
            status, job = call("/api/jobs/" + body["job"])
            if job["status"] != "running":
                break
            time.sleep(0.1)
        assert job["status"] == "failed" and "not in" in job["error"]
        assert call("/api/run", {"case_id": "1-05", "modules": ["A"], "day": "x"})[0] == 400
    finally:
        server.shutdown()
