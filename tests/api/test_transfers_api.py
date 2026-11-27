import pytest

from tests.api.helpers import assert_problem, make_client, request, units


# ---- requests
def test_request_returns_pending_card_and_moves_no_stock(client):
    r = request(client, "MET500", "heliopolis", "tanta", 20)
    assert r.status_code == 201
    card = r.json()
    assert card["id"] == "tr_1"
    assert (card["itemCode"], card["fromBranch"], card["toBranch"], card["quantity"]) == \
        ("MET500", "heliopolis", "tanta", 20)
    assert card["status"] == "pending"
    assert units(client, "heliopolis", "MET500") == 40
    assert units(client, "tanta", "MET500") == 2


def test_ids_follow_request_order(client):
    ids = [request(client, "AMOX250", "heliopolis", "tanta", 1).json()["id"] for _ in range(3)]
    assert ids == ["tr_1", "tr_2", "tr_3"]


def test_same_branch_is_422(client):
    r = request(client, "MET500", "heliopolis", "heliopolis", 1)
    assert_problem(r, 422, "/problems/same-branch")


@pytest.mark.parametrize("qty", [0, -3])
def test_quantity_below_one_is_validation_422(client, qty):
    r = request(client, "MET500", "heliopolis", "tanta", qty)
    assert_problem(r, 422, "/problems/validation")
    assert isinstance(r.json()["errors"], list) and r.json()["errors"]


def test_missing_field_is_validation_422(client):
    r = client.post("/v1/transfers", json={"itemCode": "MET500", "fromBranch": "heliopolis",
                                           "quantity": 1})
    assert_problem(r, 422, "/problems/validation")


def test_unknown_item_is_404(client):
    assert_problem(request(client, "NOPE", "heliopolis", "tanta", 1), 404, "/problems/unknown-item")


def test_unknown_branch_is_404(client):
    assert_problem(request(client, "MET500", "heliopolis", "aswan", 1), 404,
                   "/problems/unknown-branch")
    assert_problem(request(client, "MET500", "aswan", "tanta", 1), 404,
                   "/problems/unknown-branch")


def test_below_reserve_is_409_and_reserve_exactly_kept_is_201(client):
    # heliopolis MET500: 40 units, reserve 10
    assert_problem(request(client, "MET500", "heliopolis", "tanta", 31), 409,
                   "/problems/below-reserve")
    assert request(client, "MET500", "heliopolis", "tanta", 30).status_code == 201


# ---- priority from the destination
def test_priority_uses_destination_stock_and_sales(client):
    # tanta MET500: 2 units / 1.0 a day = 2 days, chronic -> urgent
    assert request(client, "MET500", "heliopolis", "tanta", 5).json()["priority"] == "urgent"
    # tanta AMOX250: 25 / 5.0 = 5 days, not chronic -> high
    assert request(client, "AMOX250", "heliopolis", "tanta", 5).json()["priority"] == "high"
    # heliopolis has no sales -> normal
    assert request(client, "AMOX250", "tanta", "heliopolis", 5).json()["priority"] == "normal"


def test_non_chronic_low_cover_is_high_through_api():
    c = make_client(stock={("a", "X"): 50, ("b", "X"): 1}, items={"X": {"chronic": False, "reserve": 0}},
                    sales={("b", "X"): 1.0})
    assert request(c, "X", "a", "b", 5).json()["priority"] == "high"


def test_exactly_three_days_is_high_through_api():
    c = make_client(stock={("a", "X"): 50, ("b", "X"): 3}, items={"X": {"chronic": True, "reserve": 0}},
                    sales={("b", "X"): 1.0})
    assert request(c, "X", "a", "b", 5).json()["priority"] == "high"


def test_no_destination_sales_is_normal_through_api():
    c = make_client(stock={("a", "X"): 50, ("b", "X"): 0}, items={"X": {"chronic": True, "reserve": 0}})
    assert request(c, "X", "a", "b", 5).json()["priority"] == "normal"


# ---- approve
def test_approve_moves_stock_exactly_once(client):
    tid = request(client, "MET500", "heliopolis", "tanta", 20).json()["id"]
    r = client.post(f"/v1/transfers/{tid}/approve")
    assert r.status_code == 200
    assert r.json()["status"] == "approved" and r.json()["id"] == tid
    assert units(client, "heliopolis", "MET500") == 20
    assert units(client, "tanta", "MET500") == 22


def test_approving_twice_is_409_not_pending_and_moves_nothing(client):
    tid = request(client, "AMOX250", "heliopolis", "tanta", 5).json()["id"]
    assert client.post(f"/v1/transfers/{tid}/approve").status_code == 200
    r = client.post(f"/v1/transfers/{tid}/approve")
    assert_problem(r, 409, "/problems/not-pending")
    assert units(client, "heliopolis", "AMOX250") == 25
    assert units(client, "tanta", "AMOX250") == 30


def test_approve_unknown_transfer_is_404(client):
    assert_problem(client.post("/v1/transfers/tr_999/approve"), 404, "/problems/unknown-transfer")


def test_approve_after_stock_changed_is_409_below_reserve(client):
    # two requests each fine alone; together they break the reserve (40 units, reserve 10)
    first = request(client, "MET500", "heliopolis", "tanta", 20).json()["id"]
    second = request(client, "MET500", "heliopolis", "tanta", 20).json()["id"]
    assert client.post(f"/v1/transfers/{first}/approve").status_code == 200
    r = client.post(f"/v1/transfers/{second}/approve")
    assert_problem(r, 409, "/problems/below-reserve")
    assert units(client, "heliopolis", "MET500") == 20
    assert units(client, "tanta", "MET500") == 22
    inbox = client.get("/v1/branches/tanta/transfers").json()["items"]
    assert {c["id"]: c["status"] for c in inbox}[second] == "pending"


def test_approve_credits_destination_with_no_prior_stock():
    c = make_client(stock={("a", "X"): 10, ("b", "Y"): 0}, items={"X": {"chronic": False, "reserve": 0}})
    tid = request(c, "X", "a", "b", 4).json()["id"]
    assert c.post(f"/v1/transfers/{tid}/approve").status_code == 200
    assert units(c, "a", "X") == 6
    assert units(c, "b", "X") == 4


# ---- inbox
def test_inbox_sorted_by_priority_then_request_order():
    c = make_client(
        stock={("hub", "C"): 100, ("hub", "N"): 100, ("hub", "Q"): 100,
               ("shop", "C"): 1, ("shop", "N"): 1, ("shop", "Q"): 100},
        items={"C": {"chronic": True, "reserve": 0}, "N": {"chronic": False, "reserve": 0},
               "Q": {"chronic": False, "reserve": 0}},
        sales={("shop", "C"): 1.0, ("shop", "N"): 1.0, ("shop", "Q"): 1.0},
    )
    plan = ["Q", "N", "C", "Q", "C", "N"]  # normal, high, urgent, normal, urgent, high
    ids = [request(c, item, "hub", "shop", 1).json()["id"] for item in plan]
    r = c.get("/v1/branches/shop/transfers")
    assert r.status_code == 200
    got = [(x["id"], x["priority"]) for x in r.json()["items"]]
    assert got == [(ids[2], "urgent"), (ids[4], "urgent"), (ids[1], "high"), (ids[5], "high"),
                   (ids[0], "normal"), (ids[3], "normal")]


def test_inbox_only_holds_transfers_to_that_branch_including_approved(client):
    a = request(client, "AMOX250", "heliopolis", "tanta", 5).json()["id"]
    request(client, "AMOX250", "tanta", "heliopolis", 5)
    client.post(f"/v1/transfers/{a}/approve")
    items = client.get("/v1/branches/tanta/transfers").json()["items"]
    assert [(x["id"], x["status"]) for x in items] == [(a, "approved")]


def test_inbox_of_branch_without_transfers_is_empty(client):
    assert client.get("/v1/branches/tanta/transfers").json() == {"items": []}
    assert client.get("/v1/branches/aswan/transfers").json() == {"items": []}


def test_stock_of_unknown_pair_is_zero(client):
    assert client.get("/v1/branches/aswan/stock/MET500").json() == \
        {"branch": "aswan", "itemCode": "MET500", "units": 0}
