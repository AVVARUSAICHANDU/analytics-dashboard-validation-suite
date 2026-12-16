import React, { useCallback, useMemo, useState } from "react";
import { RevenueChart } from "./components/RevenueChart";
import { useAnalyticsData } from "./hooks/useAnalyticsData";
import { AnalyticsFilters } from "./types/analytics";

const REGIONS = ["", "North America", "Europe", "APAC", "LATAM"];
const CATEGORIES = ["", "Diagnostics", "Clinical Analytics", "Data Services", "Compliance Suite"];
const CHANNELS = ["", "Direct", "Partner", "Self-Serve", "Enterprise"];

export function App() {
  const [filters, setFilters] = useState<AnalyticsFilters>({
    region: "",
    category: "",
    channel: "",
    startDate: "",
    endDate: "",
    groupBy: "region",
  });

  const { summary, timeseries, breakdown, loading, error } = useAnalyticsData(filters);

  const updateFilter = useCallback(<K extends keyof AnalyticsFilters>(key: K, value: AnalyticsFilters[K]) => {
    setFilters((prev) => ({ ...prev, [key]: value }));
  }, []);

  const kpiCards = useMemo(() => {
    if (!summary) return [];
    return [
      { label: "Matched Records", value: summary.total_records.toLocaleString() },
      { label: "Total Revenue", value: `$${summary.total_revenue.toLocaleString()}` },
      { label: "Gross Margin", value: `$${summary.total_margin.toLocaleString()} (${summary.avg_margin_pct}%)` },
      { label: "Units Sold", value: summary.total_units.toLocaleString() },
    ];
  }, [summary]);

  return (
    <div style={{ fontFamily: "system-ui, sans-serif", maxWidth: 1120, margin: "0 auto", padding: 24, color: "#0f172a" }}>
      <header style={{ marginBottom: 20 }}>
        <h1 style={{ margin: 0, fontSize: 24 }}>Analytics Dashboard & Automated Validation Suite</h1>
        <p style={{ margin: "6px 0 0", color: "#475569" }}>
          Validated SQL analytics over 100K+ PostgreSQL records with memoized React rendering.
        </p>
      </header>

      <section
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(170px, 1fr))",
          gap: 12,
          background: "#f8fafc",
          padding: 16,
          borderRadius: 12,
          border: "1px solid #e2e8f0",
          marginBottom: 20,
        }}
      >
        <label>
          <div style={{ fontSize: 12, fontWeight: 600 }}>Region</div>
          <select value={filters.region} onChange={(e) => updateFilter("region", e.target.value)} style={{ width: "100%", padding: 6 }}>
            {REGIONS.map((r) => (
              <option key={r} value={r}>{r || "All Regions"}</option>
            ))}
          </select>
        </label>

        <label>
          <div style={{ fontSize: 12, fontWeight: 600 }}>Category</div>
          <select value={filters.category} onChange={(e) => updateFilter("category", e.target.value)} style={{ width: "100%", padding: 6 }}>
            {CATEGORIES.map((c) => (
              <option key={c} value={c}>{c || "All Categories"}</option>
            ))}
          </select>
        </label>

        <label>
          <div style={{ fontSize: 12, fontWeight: 600 }}>Channel</div>
          <select value={filters.channel} onChange={(e) => updateFilter("channel", e.target.value)} style={{ width: "100%", padding: 6 }}>
            {CHANNELS.map((c) => (
              <option key={c} value={c}>{c || "All Channels"}</option>
            ))}
          </select>
        </label>

        <label>
          <div style={{ fontSize: 12, fontWeight: 600 }}>Breakdown Dimension</div>
          <select
            value={filters.groupBy}
            onChange={(e) => updateFilter("groupBy", e.target.value as AnalyticsFilters["groupBy"])}
            style={{ width: "100%", padding: 6 }}
          >
            <option value="region">Region</option>
            <option value="category">Category</option>
            <option value="channel">Channel</option>
            <option value="status">Status</option>
          </select>
        </label>
      </section>

      {error && (
        <div style={{ background: "#fef2f2", color: "#991b1b", padding: 12, borderRadius: 8, marginBottom: 16 }}>
          API Error: {error}
        </div>
      )}

      <section style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))", gap: 14, marginBottom: 20 }}>
        {kpiCards.map((card) => (
          <div key={card.label} style={{ background: "#fff", border: "1px solid #e2e8f0", borderRadius: 12, padding: 16 }}>
            <div style={{ fontSize: 12, color: "#64748b" }}>{card.label}</div>
            <div style={{ fontSize: 22, fontWeight: 700, marginTop: 6 }}>{loading ? "..." : card.value}</div>
          </div>
        ))}
      </section>

      <div style={{ display: "grid", gridTemplateColumns: "2fr 1fr", gap: 16 }}>
        <RevenueChart points={timeseries} />
        <div style={{ background: "#fff", borderRadius: 12, padding: 20, border: "1px solid #e2e8f0" }}>
          <h3 style={{ margin: "0 0 12px", fontSize: 16 }}>Revenue by {filters.groupBy}</h3>
          {breakdown.map((item) => (
            <div key={item.dimension_value} style={{ display: "flex", justifyContent: "space-between", padding: "8px 0", borderBottom: "1px solid #f1f5f9" }}>
              <span>{item.dimension_value}</span>
              <strong>${item.metric_value.toLocaleString()}</strong>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
