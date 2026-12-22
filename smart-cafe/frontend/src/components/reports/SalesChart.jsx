import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { formatChartDay } from '../../utils/formatDate.js';
import { formatIDR } from '../../utils/formatIDR.js';

function ChartTooltip({ active, payload, label }) {
  if (!active || !payload?.length) return null;
  const point = payload[0].payload;
  return (
    <div className="rounded-xl border border-line bg-surface px-3 py-2 text-xs shadow-sm">
      <p className="font-bold">{formatChartDay(label)}</p>
      <p className="mt-1 font-semibold text-primary">{formatIDR(point.revenue)}</p>
      <p className="text-muted">{point.orders} pesanan lunas</p>
    </div>
  );
}

/** Daily paid revenue bar chart (Recharts). `daily` comes straight from the reports API. */
export default function SalesChart({ daily = [], height = 260 }) {
  const data = daily.map((row) => ({ ...row, label: formatChartDay(row.date) }));
  return (
    <div style={{ height }} className="w-full" role="img" aria-label="Grafik pendapatan harian dari pesanan lunas">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="var(--color-line)" vertical={false} />
          <XAxis dataKey="label" tick={{ fontSize: 12, fill: 'var(--color-muted)' }} tickLine={false} axisLine={false} interval="preserveStartEnd" />
          <YAxis
            width={64}
            tick={{ fontSize: 11, fill: 'var(--color-muted)' }}
            tickLine={false}
            axisLine={false}
            tickFormatter={(value) => (value >= 1000 ? `${Math.round(value / 1000)}rb` : String(value))}
          />
          <Tooltip content={<ChartTooltip />} cursor={{ fill: 'var(--color-primary-soft)', opacity: 0.5 }} />
          <Bar dataKey="revenue" fill="var(--color-forest)" radius={[6, 6, 0, 0]} maxBarSize={44} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
