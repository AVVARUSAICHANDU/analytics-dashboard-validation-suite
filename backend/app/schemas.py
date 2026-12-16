from datetime import date
from typing import Dict, List, Optional
from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str
    database_backend: str
    total_records: int = Field(ge=0)


class SummaryResponse(BaseModel):
    total_records: int = Field(ge=0)
    total_revenue: float = Field(ge=0)
    total_cost: float = Field(ge=0)
    total_margin: float
    avg_margin_pct: float
    total_units: int = Field(ge=0)
    applied_filters: Dict[str, Optional[str]]


class TimeSeriesPoint(BaseModel):
    period: str
    revenue: float = Field(ge=0)
    units_sold: int = Field(ge=0)
    record_count: int = Field(ge=0)


class TimeSeriesResponse(BaseModel):
    points: List[TimeSeriesPoint]
    applied_filters: Dict[str, Optional[str]]


class BreakdownItem(BaseModel):
    dimension_value: str
    metric_value: float
    record_count: int = Field(ge=0)


class BreakdownResponse(BaseModel):
    group_by: str
    metric: str
    aggregation: str
    items: List[BreakdownItem]


class AnalyticsRecordItem(BaseModel):
    id: int
    metric_date: date
    region: str
    category: str
    channel: str
    status: str
    revenue: float
    cost: float
    units_sold: int


class RecordsPageResponse(BaseModel):
    total: int = Field(ge=0)
    limit: int = Field(ge=1, le=200)
    offset: int = Field(ge=0)
    items: List[AnalyticsRecordItem]


class QueryValidationRequest(BaseModel):
    group_by: str
    metric: str
    aggregation: str
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    region: Optional[str] = None
    category: Optional[str] = None
    channel: Optional[str] = None
    status: Optional[str] = None


class QueryValidationResponse(BaseModel):
    valid: bool
    errors: List[str]
    compiled_preview: Optional[str] = None
