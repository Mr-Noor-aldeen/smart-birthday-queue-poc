"""Tests for the FastAPI backend.

The backend source lives inside build_birthday_poc.py (the FILES dict), so the tests
load it from there into a temp folder and import it. No server needs to be running.
"""
import importlib.util
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import build_birthday_poc as build  # noqa: E402


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    out = tmp_path_factory.mktemp("poc")
    backend_dir = out / "backend"
    ext_dir = out / "extension"
    backend_dir.mkdir()
    ext_dir.mkdir()
    (backend_dir / "main.py").write_text(build.FILES[build.BACKEND_DIR / "main.py"], encoding="utf-8")
    (ext_dir / "mock_facebook.html").write_text(
        build.FILES[build.EXT_DIR / "mock_facebook.html"], encoding="utf-8"
    )
    spec = importlib.util.spec_from_file_location("poc_main", backend_dir / "main.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return TestClient(module.app)


FRIENDS = [
    {"id": "fb_101", "name": "Alex Dalley"},
    {"id": "fb_102", "name": "Sarah Jenkins"},
    {"id": "fb_103", "name": "Omar Farooq"},
    {"id": "fb_104", "name": "Liam Chen"},
]


def test_health(client):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_mock_page_is_served_with_sandbox_badge(client):
    res = client.get("/mock-fb")
    assert res.status_code == 200
    assert "Safe DOM Sandbox" in res.text
    assert "data-birthday-card" in res.text


@pytest.mark.parametrize("tone", ["casual", "funny", "formal"])
def test_generate_batch_gives_unique_personal_messages(client, tone):
    res = client.post("/generate-batch", json={"friends": FRIENDS, "tone": tone})
    assert res.status_code == 200
    items = res.json()["items"]
    assert [i["id"] for i in items] == [f["id"] for f in FRIENDS]
    messages = [i["message"] for i in items]
    assert len(set(messages)) == 4  # every friend gets a different wish
    for item, friend in zip(items, FRIENDS):
        assert friend["name"].split()[0] in item["message"]  # uses the first name


def test_default_tone_is_casual(client):
    res = client.post("/generate-batch", json={"friends": FRIENDS[:1]})
    assert res.status_code == 200
    assert "Alex" in res.json()["items"][0]["message"]


def test_templates_wrap_after_four_friends(client):
    many = [{"id": f"f{i}", "name": f"Name{i} Test"} for i in range(5)]
    items = client.post("/generate-batch", json={"friends": many, "tone": "formal"}).json()["items"]
    # Known limit: only 4 templates per tone, so the 5th friend reuses template 1.
    assert items[0]["message"].replace("Name0", "X") == items[4]["message"].replace("Name4", "X")


def test_invalid_tone_is_rejected(client):
    res = client.post("/generate-batch", json={"friends": FRIENDS, "tone": "angry"})
    assert res.status_code == 422


def test_missing_friend_name_is_rejected(client):
    res = client.post("/generate-batch", json={"friends": [{"id": "x"}], "tone": "casual"})
    assert res.status_code == 422


def test_log_delivery(client, capsys):
    res = client.post(
        "/log-delivery",
        json={"id": "fb_101", "name": "Alex Dalley", "delay_ms": 2310, "message": "Hi"},
    )
    assert res.status_code == 200
    assert res.json() == {"logged": True}
    assert "SENT" in capsys.readouterr().out
