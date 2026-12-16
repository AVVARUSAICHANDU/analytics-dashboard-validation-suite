import { useEffect, useMemo, useState } from "react";
import { AnalyticsFilters, BreakdownItem, SummaryData, TimeSeriesPoint } from "../types/analytics";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

interface AnalyticsState {
  summary: SummaryData | null;
  timeseries: TimeSeriesPoint[];
  breakdown: BreakdownItem[];
  loading: boolean;
  error: string | null;
}

/**
 * Audited async hook:
 * 1. Memoizes the serialized query string so unchanged filter objects never re-trigger fetches.
 * 2. Uses AbortController to cancel stale in-flight requests on rapid filter changes.
 * 3. Batches all 3 endpoint responses into a single setState update, cutting redundant chart re-renders.
 */
export function useAnalyticsData(filters: AnalyticsFilters): AnalyticsState {
  const [state, setState] = useState<AnalyticsState>({
    summary: null,
    timeseries: [],
    breakdown: [],
    loading: true,
    error: null,
  });

  const queryString = useMemo(() => {
    const params = new URLSearchParams();
    if (filters.region) params.set("region", filters.region);
    if (filters.category) params.set("category", filters.category);
    if (filters.channel) params.set("channel", filters.channel);
    if (filters.startDate) params.set("start_date", filters.startDate);
    if (filters.endDate) params.set("end_date", filters.endDate);
    return params.toString();
  }, [filters.region, filters.category, filters.channel, filters.startDate, filters.endDate]);

  useEffect(() => {
    const controller = new AbortController();
    setState((prev) => ({ ...prev, loading: true, error: null }));

    const qs = queryString ? `?${queryString}` : "";
    const breakdownQs = `?group_by=${filters.groupBy}&metric=revenue&aggregation=SUM${
      queryString ? `&${queryString}` : ""
    }`;

    Promise.all([
      fetch(`${API_BASE}/api/analytics/summary${qs}`, { signal: controller.signal }).then((r) => r.json()),
      fetch(`${API_BASE}/api/analytics/timeseries${qs}`, { signal: controller.signal }).then((r) => r.json()),
      fetch(`${API_BASE}/api/analytics/breakdown${breakdownQs}`, { signal: controller.signal }).then((r) => r.json()),
    ])
      .then(([summaryRes, tsRes, bdRes]) => {
        if (controller.signal.aborted) return;
        setState({
          summary: summaryRes,
          timeseries: tsRes.points ?? [],
          breakdown: bdRes.items ?? [],
          loading: false,
          error: null,
        });
      })
      .catch((err: Error) => {
        if (err.name === "AbortError") return;
        setState((prev) => ({ ...prev, loading: false, error: err.message }));
      });

    return () => controller.abort();
  }, [queryString, filters.groupBy]);

  return state;
}
