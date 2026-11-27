import json
import pathlib
import re
from datetime import UTC, datetime, timedelta, timezone

from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator

from nour_transfers.app import create_app

SCHEMA = json.loads((pathlib.Path(__file__).parents[2] / "contracts/transfer_card.schema.json").read_text())
VALIDATOR = Draft202012Validator(SCHEMA, format_checker=Draft202012Validator.FORMAT_CHECKER)
FIELDS = {"id", "itemCode", "fromBranch", "toBranch", "quantity", "priority", "status", "requestedAt"}


def post(client, item="AMOX250", src="heliopolis", dst="tanta", qty=5):
    return client.post("/v1/transfers", json={"itemCode": item, "fromBranch": src,
                                              "toBranch": dst, "quantity": qty})


def check(card):
    VALIDATOR.validate(card)
    assert set(card) == FIELDS
    assert not any("_" in k for k in card)


def test_created_card_matches_schema(client):
    check(post(client).json())


def test_approved_card_matches_schema(client):
    tid = post(client).json()["id"]
    check(client.post(f"/v1/transfers/{tid}/approve").json())


def test_inbox_cards_match_schema(client):
    post(client)
    post(client, item="MET500", qty=1)
    items = client.get("/v1/branches/tanta/transfers").json()["items"]
    assert len(items) == 2
    for card in items:
        check(card)


def test_requested_at_is_now_in_utc_with_z(client):
    card = post(client).json()
    assert card["requestedAt"] == "2026-11-03T09:30:00Z"


def test_requested_at_keeps_a_non_utc_offset():
    cairo = timezone(timedelta(hours=2))
    c = TestClient(create_app(stock={("a", "X"): 10, ("b", "X"): 0},
                              items={"X": {"chronic": False, "reserve": 0}}, sales={},
                              now=lambda: datetime(2026, 11, 3, 11, 30, tzinfo=cairo)))
    card = post(c, item="X", src="a", dst="b", qty=1).json()
    check(card)
    assert re.search(r"(Z|[+-]\d{2}:\d{2})$", card["requestedAt"])
    parsed = datetime.fromisoformat(card["requestedAt"].replace("Z", "+00:00"))
    assert parsed == datetime(2026, 11, 3, 9, 30, tzinfo=UTC)


def test_error_bodies_are_problem_documents(client):
    r = post(client, item="NOPE")
    assert r.headers["content-type"].startswith("application/problem+json")
    assert {"type", "title", "status"} <= set(r.json())
    r = post(client, qty=0)
    assert r.headers["content-type"].startswith("application/problem+json")
    assert all({"loc", "msg"} <= set(e) for e in r.json()["errors"])
