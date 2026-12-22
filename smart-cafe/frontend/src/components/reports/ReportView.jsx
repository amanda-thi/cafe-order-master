import { BarChart3, ReceiptText } from 'lucide-react';
import { formatDate } from '../../utils/formatDate.js';
import { formatIDR } from '../../utils/formatIDR.js';
import Card from '../ui/Card.jsx';
import { EmptyState } from '../ui/States.jsx';
import SalesChart from './SalesChart.jsx';

/** Paid-sales report: summary metrics, daily revenue chart and top products. */
export default function ReportView({ report }) {
  const { summary, daily = [], top_products: topProducts = [], start_date: startDate, end_date: endDate, timezone } = report;
  const cards = [
    { label: 'Total pendapatan', value: formatIDR(summary.total_revenue), hint: 'Hanya pesanan lunas' },
    { label: 'Pesanan lunas', value: summary.paid_orders, hint: 'Transaksi terverifikasi' },
    { label: 'Item terjual', value: summary.items_sold, hint: 'Total kuantitas' },
    { label: 'Rata-rata pesanan', value: formatIDR(summary.average_order_value), hint: 'Per pesanan lunas' },
  ];

  return (
    <div className="space-y-4">
      <p className="text-sm text-muted">
        Periode {formatDate(startDate)} – {formatDate(endDate)}
        {timezone ? ` · zona waktu ${timezone}` : ''}
      </p>

      <dl className="grid grid-cols-2 gap-px overflow-hidden rounded-2xl border border-line bg-line lg:grid-cols-4">
        {cards.map((card) => (
          <div key={card.label} className="bg-surface p-4">
            <dt className="text-sm text-muted">{card.label}</dt>
            <dd className="mt-2 text-xl font-extrabold break-words sm:text-2xl">{card.value}</dd>
            <p className="mt-1 text-xs text-muted">{card.hint}</p>
          </div>
        ))}
      </dl>

      <div className="grid gap-4 lg:grid-cols-[2fr_1fr]">
        <Card>
          <div className="border-b border-line p-4">
            <h2 className="font-bold">Pendapatan harian</h2>
            <p className="text-xs text-muted">Nilai pesanan berstatus lunas, dikelompokkan per hari.</p>
          </div>
          <div className="p-4">
            {summary.paid_orders === 0 ? (
              <EmptyState
                icon={BarChart3}
                title="Belum ada penjualan lunas"
                description="Grafik akan terisi setelah ada pembayaran yang terverifikasi pada periode ini."
              />
            ) : (
              <SalesChart daily={daily} />
            )}
          </div>
        </Card>

        <Card>
          <div className="border-b border-line p-4">
            <h2 className="font-bold">Produk terlaris</h2>
            <p className="text-xs text-muted">Berdasarkan omzet pesanan lunas.</p>
          </div>
          {topProducts.length === 0 ? (
            <EmptyState icon={ReceiptText} title="Belum ada produk terjual" />
          ) : (
            <ol className="divide-y divide-line">
              {topProducts.map((item, index) => (
                <li key={item.product_name} className="flex items-center gap-3 px-4 py-3">
                  <span className="grid size-7 shrink-0 place-items-center rounded-full bg-primary-soft text-xs font-bold text-primary">
                    {index + 1}
                  </span>
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-semibold">{item.product_name}</p>
                    <p className="text-xs text-muted">{item.quantity} terjual</p>
                  </div>
                  <span className="shrink-0 text-sm font-bold">{formatIDR(item.revenue)}</span>
                </li>
              ))}
            </ol>
          )}
        </Card>
      </div>
    </div>
  );
}
