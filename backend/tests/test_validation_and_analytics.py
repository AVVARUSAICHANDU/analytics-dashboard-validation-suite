"""
35-case automated PyTest regression suite covering:
  - Query accuracy (10 cases)
  - Invalid column references & bad aggregations (10 cases)
  - JSON schema validity (8 cases)
  - Edge cases & boundary conditions (7 cases)
"""

from __future__ import annotations

import tempfile
from pathlib import Path
from fastapi.testclient import TestClient

from app.db import Database
from app.main import create_app
from app.schemas import BreakdownResponse, HealthResponse, RecordsPageResponse, SummaryResponse, TimeSeriesResponse

SAMPLE_ROWS = [
    ("2026-01-10", "North America", "Diagnostics", "Direct", "Completed", 1000.00, 400.00, 10),
    ("2026-01-15", "North America", "Clinical Analytics", "Enterprise", "Completed", 2500.00, 1000.00, 25),
    ("2026-02-05", "Europe", "Diagnostics", "Partner", "Verified", 1500.00, 750.00, 15),
    ("2026-02-20", "APAC", "Data Services", "Self-Serve", "Pending", 800.00, 400.00, 8),
    ("2026-03-01", "Europe", "Compliance Suite", "Direct", "Completed", 3200.00, 1200.00, 20),
    ("2026-03-18", "LATAM", "Data Services", "Partner", "Completed", 1200.00, 600.00, 12),
]


def _build_client(seed_rows=SAMPLE_ROWS) -> TestClient:
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp.close()
    test_db = Database(f"sqlite:///{tmp.name}")
    test_db.init_schema()
    if seed_rows:
        with test_db.connect() as conn:
            conn.executemany(
                "INSERT INTO analytics_records (metric_date, region, category, channel, status, revenue, cost, units_sold) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                seed_rows,
            )
    app = create_app(database=test_db)
    return TestClient(app)


# ============================================================
# 1. QUERY ACCURACY TESTS (10 cases)
# ============================================================

def test_01_summary_unfiltered_totals():
    client = _build_client()
    res = client.get("/api/analytics/summary")
    assert res.status_code == 200
    data = res.json()
    assert data["total_records"] == 6
    assert data["total_revenue"] == 10200.0
    assert data["total_cost"] == 4350.0
    assert data["total_margin"] == 5850.0
    assert data["total_units"] == 90


def test_02_summary_region_filter_accuracy():
    client = _build_client()
    res = client.get("/api/analytics/summary", params={"region": "Europe"})
    assert res.status_code == 200
    data = res.json()
    assert data["total_records"] == 2
    assert data["total_revenue"] == 4700.0
    assert data["total_units"] == 35


def test_03_summary_category_filter_accuracy():
    client = _build_client()
    res = client.get("/api/analytics/summary", params={"category": "Diagnostics"})
    assert res.status_code == 200
    data = res.json()
    assert data["total_records"] == 2
    assert data["total_revenue"] == 2500.0


def test_04_summary_date_range_filter_accuracy():
    client = _build_client()
    res = client.get("/api/analytics/summary", params={"start_date": "2026-02-01", "end_date": "2026-02-28"})
    assert res.status_code == 200
    data = res.json()
    assert data["total_records"] == 2
    assert data["total_revenue"] == 2300.0


def test_05_summary_multi_filter_intersection():
    client = _build_client()
    res = client.get(
        "/api/analytics/summary",
        params={"region": "North America", "channel": "Enterprise", "status": "Completed"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["total_records"] == 1
    assert data["total_revenue"] == 2500.0


def test_06_summary_margin_percentage_calculation():
    client = _build_client()
    res = client.get("/api/analytics/summary", params={"region": "LATAM"})
    assert res.status_code == 200
    data = res.json()
    assert data["avg_margin_pct"] == 50.0


def test_07_timeseries_monthly_grouping_and_order():
    client = _build_client()
    res = client.get("/api/analytics/timeseries")
    assert res.status_code == 200
    points = res.json()["points"]
    assert [p["period"] for p in points] == ["2026-01", "2026-02", "2026-03"]
    assert points[0]["revenue"] == 3500.0
    assert points[1]["revenue"] == 2300.0
    assert points[2]["revenue"] == 4400.0


def test_08_breakdown_sum_by_region_descending():
    client = _build_client()
    res = client.get("/api/analytics/breakdown", params={"group_by": "region", "metric": "revenue", "aggregation": "SUM"})
    assert res.status_code == 200
    items = res.json()["items"]
    assert items[0]["dimension_value"] == "Europe"
    assert items[0]["metric_value"] == 4700.0
    assert items[1]["dimension_value"] == "North America"
    assert items[1]["metric_value"] == 3500.0


def test_09_breakdown_avg_units_by_category():
    client = _build_client()
    res = client.get("/api/analytics/breakdown", params={"group_by": "category", "metric": "units_sold", "aggregation": "AVG"})
    assert res.status_code == 200
    lookup = {i["dimension_value"]: i["metric_value"] for i in res.json()["items"]}
    assert lookup["Data Services"] == 10.0
    assert lookup["Diagnostics"] == 12.5


def test_10_records_pagination_and_sorting():
    client = _build_client()
    res = client.get("/api/analytics/records", params={"limit": 2, "offset": 0, "sort_by": "revenue", "sort_order": "DESC"})
    assert res.status_code == 200
    data = res.json()
    assert data["total"] == 6
    assert len(data["items"]) == 2
    assert data["items"][0]["revenue"] == 3200.0
    assert data["items"][1]["revenue"] == 2500.0


# ============================================================
# 2. INVALID COLUMN & BAD AGGREGATION TESTS (10 cases)
# ============================================================

def test_11_reject_invalid_group_by_column():
    client = _build_client()
    res = client.get("/api/analytics/breakdown", params={"group_by": "nonexistent_col", "metric": "revenue", "aggregation": "SUM"})
    assert res.status_code == 400
    assert "Invalid group_by column" in res.json()["detail"]["errors"][0]


def test_12_reject_sql_injection_in_group_by():
    client = _build_client()
    res = client.get("/api/analytics/breakdown", params={"group_by": "region; DROP TABLE analytics_records;--", "metric": "revenue", "aggregation": "SUM"})
    assert res.status_code == 400


def test_13_reject_invalid_metric_column():
    client = _build_client()
    res = client.get("/api/analytics/breakdown", params={"group_by": "region", "metric": "secret_salary", "aggregation": "SUM"})
    assert res.status_code == 400
    assert "Invalid metric column" in res.json()["detail"]["errors"][0]


def test_14_reject_sum_on_text_column_region():
    client = _build_client()
    res = client.get("/api/analytics/breakdown", params={"group_by": "category", "metric": "region", "aggregation": "SUM"})
    assert res.status_code == 400
    assert "Bad aggregation" in res.json()["detail"]["errors"][0]


def test_15_reject_avg_on_text_column_status():
    client = _build_client()
    res = client.get("/api/analytics/breakdown", params={"group_by": "region", "metric": "status", "aggregation": "AVG"})
    assert res.status_code == 400
    assert "Bad aggregation" in res.json()["detail"]["errors"][0]


def test_16_reject_unsupported_aggregation_function():
    client = _build_client()
    res = client.get("/api/analytics/breakdown", params={"group_by": "region", "metric": "revenue", "aggregation": "MEDIAN"})
    assert res.status_code == 400
    assert "Invalid aggregation" in res.json()["detail"]["errors"][0]


def test_17_reject_numeric_column_as_group_by():
    client = _build_client()
    res = client.get("/api/analytics/breakdown", params={"group_by": "revenue", "metric": "revenue", "aggregation": "SUM"})
    assert res.status_code == 400


def test_18_reject_invalid_sort_by_column():
    client = _build_client()
    res = client.get("/api/analytics/records", params={"sort_by": "password_hash"})
    assert res.status_code == 400


def test_19_reject_invalid_sort_order():
    client = _build_client()
    res = client.get("/api/analytics/records", params={"sort_order": "SIDEWAYS"})
    assert res.status_code == 400


def test_20_validate_query_endpoint_catches_multiple_errors():
    client = _build_client()
    res = client.post(
        "/api/analytics/validate-query",
        json={"group_by": "bad_dim", "metric": "region", "aggregation": "SUM", "start_date": "2026-99-99"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["valid"] is False
    assert len(data["errors"]) >= 3


# ============================================================
# 3. JSON SCHEMA VALIDITY TESTS (8 cases)
# ============================================================

def test_21_health_response_matches_pydantic_schema():
    client = _build_client()
    res = client.get("/api/health")
    assert res.status_code == 200
    parsed = HealthResponse(**res.json())
    assert parsed.status == "ok"
    assert parsed.total_records == 6


def test_22_summary_response_matches_pydantic_schema():
    client = _build_client()
    res = client.get("/api/analytics/summary")
    assert res.status_code == 200
    parsed = SummaryResponse(**res.json())
    assert isinstance(parsed.total_revenue, float)


def test_23_timeseries_response_matches_pydantic_schema():
    client = _build_client()
    res = client.get("/api/analytics/timeseries")
    assert res.status_code == 200
    parsed = TimeSeriesResponse(**res.json())
    assert len(parsed.points) == 3


def test_24_breakdown_response_matches_pydantic_schema():
    client = _build_client()
    res = client.get("/api/analytics/breakdown")
    assert res.status_code == 200
    parsed = BreakdownResponse(**res.json())
    assert parsed.group_by == "region"
    assert parsed.aggregation == "SUM"


def test_25_records_response_matches_pydantic_schema():
    client = _build_client()
    res = client.get("/api/analytics/records")
    assert res.status_code == 200
    parsed = RecordsPageResponse(**res.json())
    assert parsed.total == 6


def test_26_validate_query_returns_compiled_preview_when_valid():
    client = _build_client()
    res = client.post(
        "/api/analytics/validate-query",
        json={"group_by": "region", "metric": "revenue", "aggregation": "SUM", "region": "Europe"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["valid"] is True
    assert data["errors"] == []
    assert "SELECT region, SUM(revenue)" in data["compiled_preview"]


def test_27_count_aggregation_allowed_on_text_column():
    client = _build_client()
    res = client.get("/api/analytics/breakdown", params={"group_by": "region", "metric": "status", "aggregation": "COUNT"})
    assert res.status_code == 200
    parsed = BreakdownResponse(**res.json())
    assert sum(i.metric_value for i in parsed.items) == 6


def test_28_error_payload_has_structured_errors_list():
    client = _build_client()
    res = client.get("/api/analytics/summary", params={"start_date": "not-a-date"})
    assert res.status_code == 400
    detail = res.json()["detail"]
    assert "errors" in detail and isinstance(detail["errors"], list) and len(detail["errors"]) == 1


# ============================================================
# 4. EDGE CASES & BOUNDARY TESTS (7 cases)
# ============================================================

def test_29_reject_reversed_date_range():
    client = _build_client()
    res = client.get("/api/analytics/summary", params={"start_date": "2026-04-01", "end_date": "2026-01-01"})
    assert res.status_code == 400
    assert "start_date cannot be after end_date" in res.json()["detail"]["errors"][0]


def test_30_reject_limit_exceeding_maximum():
    client = _build_client()
    res = client.get("/api/analytics/records", params={"limit": 500})
    assert res.status_code == 400


def test_31_reject_negative_offset():
    client = _build_client()
    res = client.get("/api/analytics/records", params={"offset": -10})
    assert res.status_code == 400


def test_32_unknown_filter_value_returns_zero_gracefully():
    client = _build_client()
    res = client.get("/api/analytics/summary", params={"region": "Antarctica"})
    assert res.status_code == 200
    data = res.json()
    assert data["total_records"] == 0
    assert data["total_revenue"] == 0.0
    assert data["avg_margin_pct"] == 0.0


def test_33_empty_database_handles_summary_and_timeseries():
    client = _build_client(seed_rows=[])
    s = client.get("/api/analytics/summary")
    t = client.get("/api/analytics/timeseries")
    assert s.status_code == 200 and s.json()["total_records"] == 0
    assert t.status_code == 200 and t.json()["points"] == []


def test_34_whitespace_padded_filters_are_trimmed():
    client = _build_client()
    res = client.get("/api/analytics/summary", params={"region": "  Europe  "})
    assert res.status_code == 200
    assert res.json()["total_records"] == 2


def test_35_reject_overlong_filter_value():
    client = _build_client()
    res = client.get("/api/analytics/summary", params={"region": "X" * 100})
    assert res.status_code == 400
