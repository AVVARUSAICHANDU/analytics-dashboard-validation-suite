import React, { useMemo, useRef } from "react";
import { TimeSeriesPoint } from "../types/analytics";

interface Props {
  points: TimeSeriesPoint[];
}

/**
 * Wrapped in React.memo + useMemo for scaled SVG bar calculations so unrelated
 * state updates (such as toggling UI notes or changing breakdown dimension)
 * never trigger unnecessary chart re-renders.
 */
export const RevenueChart: React.FC<Props> = React.memo(({ points }) => {
  const renderCount = useRef(0);
  renderCount.current += 1;

  const chartBars = useMemo(() => {
    const maxRevenue = Math.max(...points.map((p) => p.revenue), 1);
    return points.map((p) => ({
      ...p,
      heightPct: Math.max(4, Math.round((p.revenue / maxRevenue) * 100)),
    }));
  }, [points]);

  return (
    <div style={{ background: "#fff", borderRadius: 12, padding: 20, border: "1px solid #e2e8f0" }}>
      <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 14 }}>
        <h3 style={{ margin: 0, fontSize: 16 }}>Monthly Revenue Trend</h3>
        <span style={{ fontSize: 12, color: "#475569", background: "#f1f5f9", padding: "2px 8px", borderRadius: 999 }}>
          Chart renders: {renderCount.current}
        </span>
      </div>
      {chartBars.length === 0 ? (
        <p style={{ color: "#64748b" }}>No data for selected filters.</p>
      ) : (
        <div style={{ display: "flex", alignItems: "flex-end", gap: 8, height: 180, paddingTop: 12 }}>
          {chartBars.map((bar) => (
            <div key={bar.period} style={{ flex: 1, textAlign: "center" }}>
              <div
                title={`${bar.period}: $${bar.revenue.toLocaleString()} (${bar.record_count} rows)`}
                style={{
                  height: `${bar.heightPct * 1.4}px`,
                  background: "#2563eb",
                  borderRadius: "6px 6px 0 0",
                  transition: "height 0.2s ease",
                }}
              />
              <div style={{ fontSize: 11, color: "#475569", marginTop: 6 }}>{bar.period}</div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
});
