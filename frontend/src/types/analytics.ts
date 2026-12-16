export interface AnalyticsFilters {
  region: string;
  category: string;
  channel: string;
  startDate: string;
  endDate: string;
  groupBy: "region" | "category" | "channel" | "status";
}

export interface SummaryData {
  total_records: number;
  total_revenue: number;
  total_cost: number;
  total_margin: number;
  avg_margin_pct: number;
  total_units: number;
}

export interface TimeSeriesPoint {
  period: string;
  revenue: number;
  units_sold: number;
  record_count: number;
}

export interface BreakdownItem {
  dimension_value: string;
  metric_value: number;
  record_count: number;
}
