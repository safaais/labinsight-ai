import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceArea,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { LabResultRecord } from "../../services/types";

interface Props {
  records: LabResultRecord[];
  height?: number;
}

/**
 * Format an ISO timestamp as YYYY-MM-DD.
 * Avoids locale-dependent output (e.g. Arabic month names) that some
 * browsers produce with toLocaleDateString().
 */
function formatDate(iso: string): string {
  try {
    const d = new Date(iso);
    if (isNaN(d.getTime())) return iso;
    const yyyy = d.getFullYear();
    const mm = String(d.getMonth() + 1).padStart(2, "0");
    const dd = String(d.getDate()).padStart(2, "0");
    return `${yyyy}-${mm}-${dd}`;
  } catch {
    return iso;
  }
}

export default function TrendChart({ records, height = 220 }: Props) {
  if (records.length === 0) {
    return (
      <div className="flex h-[220px] items-center justify-center text-sm text-muted">
        No data points for this test yet.
      </div>
    );
  }

  const sorted = [...records].sort((a, b) => a.timestamp.localeCompare(b.timestamp));

  // Single-point case: render the point with a symmetric y-axis window
  // around it, so the chart doesn't collapse to a degenerate domain.
  const isSinglePoint = sorted.length === 1;

  const data = sorted.map((r) => ({
    date: formatDate(r.timestamp),
    value: r.value,
  }));

  const latest = sorted[sorted.length - 1];
  const low = latest.reference_low;
  const high = latest.reference_high;

  const values = sorted.map((r) => r.value);

  // Build the y-domain robustly:
  // 1. Start from the data range.
  // 2. Widen it to include the reference range if present.
  // 3. Ensure a non-zero span so Recharts can render ticks.
  let yMin = Math.min(...values);
  let yMax = Math.max(...values);

  if (low !== null) yMin = Math.min(yMin, low);
  if (high !== null) yMax = Math.max(yMax, high);

  if (yMax === yMin) {
    // No usable span (e.g. single point with no reference range).
    // Fall back to a fixed window around the value.
    const center = yMax;
    const halfWindow = Math.max(Math.abs(center) * 0.1, 1);
    yMin = center - halfWindow;
    yMax = center + halfWindow;
  } else {
    // Add proportional padding so dots aren't glued to the frame.
    const pad = (yMax - yMin) * 0.15;
    yMin = yMin - pad;
    yMax = yMax + pad;
  }

  return (
    <ResponsiveContainer width="100%" height={height}>
      <LineChart data={data} margin={{ top: 8, right: 16, bottom: 0, left: 0 }}>
        <CartesianGrid stroke="#E2E6E3" vertical={false} />
        <XAxis
          dataKey="date"
          tick={{ fontSize: 11, fill: "#5B655F" }}
          axisLine={{ stroke: "#E2E6E3" }}
          tickLine={false}
        />
        <YAxis
          domain={[yMin, yMax]}
          tick={{ fontSize: 11, fill: "#5B655F" }}
          axisLine={false}
          tickLine={false}
          width={48}
          tickFormatter={(v: number) => {
            // Avoid absurd precision on small ranges.
            if (Math.abs(v) >= 100) return v.toFixed(0);
            if (Math.abs(v) >= 1) return v.toFixed(2);
            return v.toFixed(3);
          }}
        />
        {low !== null && high !== null && (
          <ReferenceArea
            y1={low}
            y2={high}
            fill="#0E7A8C"
            fillOpacity={0.08}
            strokeOpacity={0}
          />
        )}
        <Tooltip
          contentStyle={{
            fontSize: 12,
            borderRadius: 8,
            border: "1px solid #E2E6E3",
            boxShadow: "0 2px 8px rgba(0,0,0,0.06)",
          }}
        />
        <Line
          type="monotone"
          dataKey="value"
          stroke="#0B5F6E"
          strokeWidth={2}
          dot={{ r: isSinglePoint ? 5 : 3, fill: "#0B5F6E" }}
          activeDot={{ r: 5 }}
          // When there's only one point, don't try to draw a line.
          isAnimationActive={!isSinglePoint}
        />
      </LineChart>
    </ResponsiveContainer>
  );
}