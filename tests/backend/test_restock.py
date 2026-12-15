"""
Tests for restocking API endpoints (recommendations and restock orders).
"""
from datetime import datetime, timedelta

import pytest

import main

# Full cost of every priced forecast item at its recommended quantity.
FULL_RESTOCK_COST = 4102.78


@pytest.fixture(autouse=True)
def clear_restock_orders():
    """Restock orders are stored in memory; start each test with none."""
    main.restock_orders.clear()
    yield
    main.restock_orders.clear()


class TestRestockRecommendations:
    """Test suite for GET /api/restock/recommendations."""

    def test_zero_budget_recommends_nothing(self, client):
        """A zero budget returns no items."""
        response = client.get("/api/restock/recommendations?budget=0")
        assert response.status_code == 200

        data = response.json()
        assert data["items"] == []
        assert data["total_cost"] == 0
        assert data["remaining_budget"] == 0

    def test_large_budget_covers_every_item(self, client):
        """A budget above the full cost recommends every item in full."""
        response = client.get("/api/restock/recommendations?budget=100000")
        data = response.json()

        assert len(data["items"]) == 9
        assert data["total_cost"] == FULL_RESTOCK_COST
        assert data["remaining_budget"] == round(100000 - FULL_RESTOCK_COST, 2)
        assert all(not item["partial"] for item in data["items"])

    def test_rising_demand_is_prioritised(self, client):
        """Increasing-trend items come before stable, and stable before decreasing."""
        data = client.get("/api/restock/recommendations?budget=100000").json()
        order = {"increasing": 0, "stable": 1, "decreasing": 2}
        ranks = [order[item["trend"]] for item in data["items"]]
        assert ranks == sorted(ranks)

    def test_limited_budget_fills_greedily_with_partials(self, client):
        """A $2,000 budget fills the top item, then partially fills the next ones."""
        data = client.get("/api/restock/recommendations?budget=2000").json()
        items = {item["item_sku"]: item for item in data["items"]}

        # WDG-001 (150 units x $12.50) fits in full.
        assert items["WDG-001"]["quantity"] == 150
        assert items["WDG-001"]["partial"] is False

        # The $125 left buys 14 FLT-405 filters, then 2 GSK-203 gaskets.
        assert items["FLT-405"]["quantity"] == 14
        assert items["FLT-405"]["partial"] is True
        assert items["GSK-203"]["quantity"] == 2

        assert data["total_cost"] == 1998.10
        assert data["remaining_budget"] == 1.90

    @pytest.mark.parametrize("budget", [50, 333.33, 1500, 2600, 4102.78])
    def test_total_never_exceeds_budget(self, client, budget):
        """Recommended totals always fit within the budget."""
        data = client.get(f"/api/restock/recommendations?budget={budget}").json()

        assert data["total_cost"] <= budget
        line_sum = round(sum(item["line_total"] for item in data["items"]), 2)
        assert line_sum == data["total_cost"]
        for item in data["items"]:
            assert 0 < item["quantity"] <= item["recommended_quantity"]

    def test_negative_budget_is_rejected(self, client):
        """A negative budget fails validation."""
        response = client.get("/api/restock/recommendations?budget=-10")
        assert response.status_code == 422

    def test_missing_budget_is_rejected(self, client):
        """The budget parameter is required."""
        response = client.get("/api/restock/recommendations")
        assert response.status_code == 422


class TestRestockOrders:
    """Test suite for /api/restock-orders."""

    def test_no_orders_initially(self, client):
        """The list starts empty."""
        response = client.get("/api/restock-orders")
        assert response.status_code == 200
        assert response.json() == []

    def test_create_restock_order(self, client):
        """Submitting an order prices it on the server and sets the lead time."""
        payload = {
            "budget": 5000,
            "items": [
                {"item_sku": "WDG-001", "quantity": 10},  # $12.50, 14 days
                {"item_sku": "MTR-304", "quantity": 2},   # $245.00, 21 days
            ],
        }
        response = client.post("/api/restock-orders", json=payload)
        assert response.status_code == 201

        order = response.json()
        assert order["status"] == "Submitted"
        assert order["order_number"].startswith("RST-")
        assert order["total_value"] == 615.0
        assert len(order["items"]) == 2

        # Lead time is the slowest item's lead time.
        assert order["lead_time_days"] == 21
        order_date = datetime.fromisoformat(order["order_date"])
        expected = datetime.fromisoformat(order["expected_delivery"])
        assert expected - order_date == timedelta(days=21)

    def test_created_orders_are_listed_newest_first(self, client):
        """GET returns submitted orders, most recent first."""
        for qty in (1, 2):
            client.post("/api/restock-orders", json={
                "budget": 1000,
                "items": [{"item_sku": "GSK-203", "quantity": qty}],
            })

        orders = client.get("/api/restock-orders").json()
        assert len(orders) == 2
        assert orders[0]["items"][0]["quantity"] == 2
        assert orders[1]["items"][0]["quantity"] == 1
        assert orders[0]["order_number"] != orders[1]["order_number"]

    def test_recommendations_can_be_submitted(self, client):
        """An order built from recommendations is accepted as-is."""
        recs = client.get("/api/restock/recommendations?budget=2000").json()
        payload = {
            "budget": 2000,
            "items": [{"item_sku": i["item_sku"], "quantity": i["quantity"]} for i in recs["items"]],
        }
        response = client.post("/api/restock-orders", json=payload)
        assert response.status_code == 201
        assert response.json()["total_value"] == recs["total_cost"]

    def test_unknown_sku_is_rejected(self, client):
        """An item that isn't in the forecast returns 400."""
        response = client.post("/api/restock-orders", json={
            "budget": 1000,
            "items": [{"item_sku": "NOPE-999", "quantity": 1}],
        })
        assert response.status_code == 400
        assert "NOPE-999" in response.json()["detail"]

    def test_order_over_budget_is_rejected(self, client):
        """An order costing more than the budget returns 400 and isn't stored."""
        response = client.post("/api/restock-orders", json={
            "budget": 100,
            "items": [{"item_sku": "MTR-304", "quantity": 1}],
        })
        assert response.status_code == 400
        assert client.get("/api/restock-orders").json() == []

    @pytest.mark.parametrize("payload", [
        {"budget": 1000, "items": []},
        {"budget": 1000, "items": [{"item_sku": "WDG-001", "quantity": 0}]},
        {"budget": 0, "items": [{"item_sku": "WDG-001", "quantity": 1}]},
    ])
    def test_invalid_payloads_are_rejected(self, client, payload):
        """Empty orders, zero quantities and zero budgets fail validation."""
        response = client.post("/api/restock-orders", json=payload)
        assert response.status_code == 422


class TestForecastPricing:
    """Demand forecasts now carry the fields restocking needs."""

    def test_forecasts_include_cost_and_lead_time(self, client):
        """Every forecast has a positive unit cost and lead time."""
        for forecast in client.get("/api/demand").json():
            assert forecast["unit_cost"] > 0
            assert forecast["lead_time_days"] > 0
