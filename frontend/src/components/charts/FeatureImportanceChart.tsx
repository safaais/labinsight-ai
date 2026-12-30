import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { FeatureContribution } from "../../services/types";

export default function FeatureImportanceChart({ contributions }: { contributions: FeatureContribution[] }) {
  const data = [...contributions]
    .sort((a, b) => Math.abs(b.contribution) - Math.abs(a.contribution))
    .map((c) => ({ feature: c.feature, contribution: c.contribution }));

  return (
    <ResponsiveContainer width="100%" height={Math.max(160, data.length * 40)}>
      <BarChart data={data} layout="vertical" margin={{ left: 8, right: 24, top: 4, bottom: 4 }}>
        <CartesianGrid stroke="#E2E6E3" horizontal={false} />
        <XAxis type="number" tick={{ fontSize: 11, fill: "#5B655F" }} axisLine={{ stroke: "#E2E6E3" }} tickLine={false} />
        <YAxis
          type="category"
          dataKey="feature"
          tick={{ fontSize: 12, fill: "#12181B" }}
          axisLine={false}
          tickLine={false}
          width={90}
        />
        <Tooltip
          formatter={(value: number) => [value.toFixed(4), "Influence on prediction"]}
          contentStyle={{ fontSize: 12, borderRadius: 8, border: "1px solid #E2E6E3" }}
        />
        <Bar dataKey="contribution" radius={[0, 4, 4, 0]}>
          {data.map((entry, idx) => (
            <Cell key={idx} fill={entry.contribution >= 0 ? "#0E7A8C" : "#B03A2E"} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}
