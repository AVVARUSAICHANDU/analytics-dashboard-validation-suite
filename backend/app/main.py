from __future__ import annotations

from typing import Optional
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from app.db import Database, db as default_db
from app.schemas import (
    AnalyticsRecordItem,
    BreakdownItem,
    BreakdownResponse,
    HealthResponse,
    QueryValidationRequest,
    QueryValidationResponse,
    RecordsPageResponse,
    SummaryResponse,
    TimeSeriesPoint,
    TimeSeriesResponse,
)
from app.sql_validator import (
    QueryValidationError,
    build_where_clause,
    validate_breakdown_query,
    validate_filters,
    validate_pagination_and_sort,
)


def create_app(database: Optional[Database] = None) -> FastAPI:
    app = FastAPI(
        title="Analytics Dashboard & Automated Validation Suite",
        version="1.0.0",
        description="Validated SQL analytics API querying 100K+ PostgreSQL records.",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    active_db = database or default_db
    active_db.init_schema()
    app.state.db = active_db

    @app.get("/api/health", response_model=HealthResponse)
    def health_check() -> HealthResponse:
        row = active_db.fetch_one("SELECT COUNT(*) AS cnt FROM analytics_records")
        total = int(row["cnt"]) if row else 0
        return HealthResponse(
            status="ok",
            database_backend="postgresql" if active_db.is_postgres else "sqlite",
            total_records=total,
        )

    @app.post("/api/analytics/validate-query", response_model=QueryValidationResponse)
    def validate_query_endpoint(payload: QueryValidationRequest) -> QueryValidationResponse:
        errors = []
        norm_group = norm_metric = norm_agg = None
        filters = {}
        try:
            norm_group, norm_metric, norm_agg = validate_breakdown_query(
                payload.group_by, payload.metric, payload.aggregation
            )
        except QueryValidationError as exc:
            errors.extend(exc.errors)

        try:
            filters = validate_filters(
                start_date=payload.start_date,
                end_date=payload.end_date,
                region=payload.region,
                category=payload.category,
                channel=payload.channel,
                status=payload.status,
            )
        except QueryValidationError as exc:
            errors.extend(exc.errors)

        if errors:
            return QueryValidationResponse(valid=False, errors=errors, compiled_preview=None)

        where_sql, _ = build_where_clause(filters, placeholder=active_db.placeholder)
        preview = (
            f"SELECT {norm_group}, {norm_agg}({norm_metric}) AS metric_value, COUNT(*) AS record_count "
            f"FROM analytics_records {where_sql} GROUP BY {norm_group} ORDER BY metric_value DESC"
        ).strip()
        return QueryValidationResponse(valid=True, errors=[], compiled_preview=preview)

    @app.get("/api/analytics/summary", response_model=SummaryResponse)
    def get_summary(
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        region: Optional[str] = None,
        category: Optional[str] = None,
        channel: Optional[str] = None,
        status: Optional[str] = None,
    ) -> SummaryResponse:
        try:
            filters = validate_filters(start_date, end_date, region, category, channel, status)
        except QueryValidationError as exc:
            raise HTTPException(status_code=400, detail={"errors": exc.errors})

        where_sql, params = build_where_clause(filters, placeholder=active_db.placeholder)
        query = f"""
            SELECT
                COUNT(*) AS total_records,
                COALESCE(SUM(revenue), 0) AS total_revenue,
                COALESCE(SUM(cost), 0) AS total_cost,
                COALESCE(SUM(units_sold), 0) AS total_units
            FROM analytics_records
            {where_sql}
        """
        row = active_db.fetch_one(query, params) or {}
        total_revenue = round(float(row.get("total_revenue") or 0.0), 2)
        total_cost = round(float(row.get("total_cost") or 0.0), 2)
        total_margin = round(total_revenue - total_cost, 2)
        avg_margin_pct = round((total_margin / total_revenue) * 100, 2) if total_revenue > 0 else 0.0

        return SummaryResponse(
            total_records=int(row.get("total_records") or 0),
            total_revenue=total_revenue,
            total_cost=total_cost,
            total_margin=total_margin,
            avg_margin_pct=avg_margin_pct,
            total_units=int(row.get("total_units") or 0),
            applied_filters=filters,
        )

    @app.get("/api/analytics/timeseries", response_model=TimeSeriesResponse)
    def get_timeseries(
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        region: Optional[str] = None,
        category: Optional[str] = None,
        channel: Optional[str] = None,
        status: Optional[str] = None,
    ) -> TimeSeriesResponse:
        try:
            filters = validate_filters(start_date, end_date, region, category, channel, status)
        except QueryValidationError as exc:
            raise HTTPException(status_code=400, detail={"errors": exc.errors})

        where_sql, params = build_where_clause(filters, placeholder=active_db.placeholder)
        period_expr = "TO_CHAR(metric_date, 'YYYY-MM')" if active_db.is_postgres else "SUBSTR(metric_date, 1, 7)"
        query = f"""
            SELECT
                {period_expr} AS period,
                COALESCE(SUM(revenue), 0) AS revenue,
                COALESCE(SUM(units_sold), 0) AS units_sold,
                COUNT(*) AS record_count
            FROM analytics_records
            {where_sql}
            GROUP BY {period_expr}
            ORDER BY period ASC
        """
        rows = active_db.fetch_all(query, params)
        points = [
            TimeSeriesPoint(
                period=str(r["period"]),
                revenue=round(float(r["revenue"]), 2),
                units_sold=int(r["units_sold"]),
                record_count=int(r["record_count"]),
            )
            for r in rows
        ]
        return TimeSeriesResponse(points=points, applied_filters=filters)

    @app.get("/api/analytics/breakdown", response_model=BreakdownResponse)
    def get_breakdown(
        group_by: str = Query(default="region"),
        metric: str = Query(default="revenue"),
        aggregation: str = Query(default="SUM"),
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        region: Optional[str] = None,
        category: Optional[str] = None,
        channel: Optional[str] = None,
        status: Optional[str] = None,
    ) -> BreakdownResponse:
        try:
            norm_group, norm_metric, norm_agg = validate_breakdown_query(group_by, metric, aggregation)
            filters = validate_filters(start_date, end_date, region, category, channel, status)
        except QueryValidationError as exc:
            raise HTTPException(status_code=400, detail={"errors": exc.errors})

        where_sql, params = build_where_clause(filters, placeholder=active_db.placeholder)
        query = f"""
            SELECT
                {norm_group} AS dimension_value,
                COALESCE({norm_agg}({norm_metric}), 0) AS metric_value,
                COUNT(*) AS record_count
            FROM analytics_records
            {where_sql}
            GROUP BY {norm_group}
            ORDER BY metric_value DESC, dimension_value ASC
        """
        rows = active_db.fetch_all(query, params)
        items = [
            BreakdownItem(
                dimension_value=str(r["dimension_value"]),
                metric_value=round(float(r["metric_value"]), 2),
                record_count=int(r["record_count"]),
            )
            for r in rows
        ]
        return BreakdownResponse(
            group_by=norm_group,
            metric=norm_metric,
            aggregation=norm_agg,
            items=items,
        )

    @app.get("/api/analytics/records", response_model=RecordsPageResponse)
    def get_records(
        limit: int = Query(default=25),
        offset: int = Query(default=0),
        sort_by: str = Query(default="metric_date"),
        sort_order: str = Query(default="DESC"),
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        region: Optional[str] = None,
        category: Optional[str] = None,
        channel: Optional[str] = None,
        status: Optional[str] = None,
    ) -> RecordsPageResponse:
        try:
            limit, offset, norm_sort, norm_order = validate_pagination_and_sort(limit, offset, sort_by, sort_order)
            filters = validate_filters(start_date, end_date, region, category, channel, status)
        except QueryValidationError as exc:
            raise HTTPException(status_code=400, detail={"errors": exc.errors})

        where_sql, params = build_where_clause(filters, placeholder=active_db.placeholder)
        count_row = active_db.fetch_one(f"SELECT COUNT(*) AS cnt FROM analytics_records {where_sql}", params)
        total = int(count_row["cnt"]) if count_row else 0

        ph = active_db.placeholder
        data_query = f"""
            SELECT id, metric_date, region, category, channel, status, revenue, cost, units_sold
            FROM analytics_records
            {where_sql}
            ORDER BY {norm_sort} {norm_order}, id ASC
            LIMIT {ph} OFFSET {ph}
        """
        rows = active_db.fetch_all(data_query, params + [limit, offset])
        items = [AnalyticsRecordItem(**r) for r in rows]
        return RecordsPageResponse(total=total, limit=limit, offset=offset, items=items)

    return app


app = create_app()
