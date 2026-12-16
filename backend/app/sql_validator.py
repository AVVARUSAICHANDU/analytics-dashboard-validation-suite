from __future__ import annotations

import re
from datetime import date
from typing import Any, Dict, List, Optional, Tuple


class QueryValidationError(ValueError):
    """Raised when a query requests invalid columns, bad aggregations, or unsafe inputs."""

    def __init__(self, errors: List[str]):
        self.errors = errors
        super().__init__("; ".join(errors))


ALLOWED_DIMENSIONS = frozenset({"region", "category", "channel", "status"})
NUMERIC_METRICS = frozenset({"revenue", "cost", "units_sold"})
ALL_COLUMNS = frozenset(
    {"id", "metric_date", "region", "category", "channel", "status", "revenue", "cost", "units_sold"}
)
ALLOWED_AGGREGATIONS = frozenset({"SUM", "AVG", "COUNT", "MIN", "MAX"})
NUMERIC_ONLY_AGGREGATIONS = frozenset({"SUM", "AVG"})
ALLOWED_SORT_COLUMNS = frozenset({"metric_date", "revenue", "cost", "units_sold", "id"})
ALLOWED_SORT_ORDERS = frozenset({"ASC", "DESC"})

IDENTIFIER_PATTERN = re.compile(r"^[a-z_][a-z0-9_]*$")
ISO_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def validate_date_str(value: Optional[str], field_name: str, errors: List[str]) -> Optional[date]:
    if value is None or value == "":
        return None
    if not ISO_DATE_PATTERN.match(value):
        errors.append(f"Invalid {field_name} format '{value}'; expected YYYY-MM-DD.")
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        errors.append(f"Invalid calendar date for {field_name}: '{value}'.")
        return None


def validate_filters(
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    region: Optional[str] = None,
    category: Optional[str] = None,
    channel: Optional[str] = None,
    status: Optional[str] = None,
) -> Dict[str, Any]:
    errors: List[str] = []
    parsed_start = validate_date_str(start_date, "start_date", errors)
    parsed_end = validate_date_str(end_date, "end_date", errors)

    if parsed_start and parsed_end and parsed_start > parsed_end:
        errors.append("start_date cannot be after end_date.")

    cleaned: Dict[str, Any] = {
        "start_date": parsed_start.isoformat() if parsed_start else None,
        "end_date": parsed_end.isoformat() if parsed_end else None,
        "region": region.strip() if region and region.strip() else None,
        "category": category.strip() if category and category.strip() else None,
        "channel": channel.strip() if channel and channel.strip() else None,
        "status": status.strip() if status and status.strip() else None,
    }

    for key in ("region", "category", "channel", "status"):
        val = cleaned[key]
        if val and len(val) > 64:
            errors.append(f"Filter '{key}' exceeds maximum length of 64 characters.")

    if errors:
        raise QueryValidationError(errors)
    return cleaned


def validate_breakdown_query(
    group_by: str,
    metric: str,
    aggregation: str,
) -> Tuple[str, str, str]:
    errors: List[str] = []

    norm_group = (group_by or "").strip().lower()
    norm_metric = (metric or "").strip().lower()
    norm_agg = (aggregation or "").strip().upper()

    if not norm_group or not IDENTIFIER_PATTERN.match(norm_group) or norm_group not in ALLOWED_DIMENSIONS:
        errors.append(
            f"Invalid group_by column '{group_by}'. Allowed dimensions: {sorted(ALLOWED_DIMENSIONS)}."
        )

    if not norm_metric or not IDENTIFIER_PATTERN.match(norm_metric) or norm_metric not in ALL_COLUMNS:
        errors.append(
            f"Invalid metric column '{metric}'. Allowed columns: {sorted(ALL_COLUMNS)}."
        )

    if norm_agg not in ALLOWED_AGGREGATIONS:
        errors.append(
            f"Invalid aggregation '{aggregation}'. Allowed aggregations: {sorted(ALLOWED_AGGREGATIONS)}."
        )
    elif norm_metric in ALL_COLUMNS and norm_agg in NUMERIC_ONLY_AGGREGATIONS and norm_metric not in NUMERIC_METRICS:
        errors.append(
            f"Bad aggregation: {norm_agg} cannot be applied to non-numeric column '{norm_metric}'."
        )

    if errors:
        raise QueryValidationError(errors)

    return norm_group, norm_metric, norm_agg


def validate_pagination_and_sort(
    limit: int,
    offset: int,
    sort_by: str,
    sort_order: str,
) -> Tuple[int, int, str, str]:
    errors: List[str] = []
    if limit < 1 or limit > 200:
        errors.append("limit must be between 1 and 200.")
    if offset < 0:
        errors.append("offset must be >= 0.")

    norm_sort = (sort_by or "").strip().lower()
    norm_order = (sort_order or "").strip().upper()

    if norm_sort not in ALLOWED_SORT_COLUMNS:
        errors.append(f"Invalid sort_by column '{sort_by}'. Allowed: {sorted(ALLOWED_SORT_COLUMNS)}.")
    if norm_order not in ALLOWED_SORT_ORDERS:
        errors.append(f"Invalid sort_order '{sort_order}'. Allowed: ASC, DESC.")

    if errors:
        raise QueryValidationError(errors)

    return limit, offset, norm_sort, norm_order


def build_where_clause(filters: Dict[str, Any], placeholder: str = "?") -> Tuple[str, List[Any]]:
    clauses: List[str] = []
    params: List[Any] = []

    if filters.get("start_date"):
        clauses.append(f"metric_date >= {placeholder}")
        params.append(filters["start_date"])
    if filters.get("end_date"):
        clauses.append(f"metric_date <= {placeholder}")
        params.append(filters["end_date"])
    for col in ("region", "category", "channel", "status"):
        if filters.get(col):
            clauses.append(f"{col} = {placeholder}")
            params.append(filters[col])

    if not clauses:
        return "", params
    return "WHERE " + " AND ".join(clauses), params
