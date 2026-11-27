from datetime import UTC, datetime

from fastapi.testclient import TestClient

from nour_transfers.app import create_app

NOW = datetime(2026, 11, 3, 9, 30, tzinfo=UTC)


def make_client(stock, items, sales=None, now=None):
    return TestClient(create_app(stock=stock, items=items, sales=sales or {},
                                 now=now or (lambda: NOW)))


def request(client, item, src, dst, qty):
    return client.post("/v1/transfers", json={"itemCode": item, "fromBranch": src,
                                              "toBranch": dst, "quantity": qty})


def units(client, branch, item):
    r = client.get(f"/v1/branches/{branch}/stock/{item}")
    assert r.status_code == 200
    return r.json()["units"]


def assert_problem(r, status, type_):
    assert r.status_code == status, r.text
    assert r.headers["content-type"].split(";")[0].strip() == "application/problem+json"
    body = r.json()
    assert body["type"] == type_
    assert body["status"] == status
    assert "title" in body
