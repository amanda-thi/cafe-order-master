import { BarChart3, Boxes, RefreshCw, TriangleAlert } from 'lucide-react';
import { Link } from 'react-router';
import SalesChart from '../../components/reports/SalesChart.jsx';
import Badge from '../../components/ui/Badge.jsx';
import Button from '../../components/ui/Button.jsx';
import Card from '../../components/ui/Card.jsx';
import PageHeader from '../../components/ui/PageHeader.jsx';
import { EmptyState, ErrorState, Loading } from '../../components/ui/States.jsx';
import StatusBadge from '../../components/ui/StatusBadge.jsx';
import Table from '../../components/ui/Table.jsx';
import { errorMessage, useApi } from '../../hooks/useApi.js';
import { formatDate, formatDateTime } from '../../utils/formatDate.js';
import { formatIDR } from '../../utils/formatIDR.js';

export default function OverviewPage() {
  const { data, status, error, reload } = useApi('/admin/dashboard');

  if (status === 'loading' && !data) return <Loading label="Memuat ringkasan…" />;
  if (status === 'error' && !data) {
    return <ErrorState title="Ringkasan tidak dapat dimuat" description={errorMessage(error)} onRetry={() => reload()} />;
  }
  if (!data) return null;

  const { today, weekly, order_status_counts: counts = {}, low_stock_products: lowStock = [], recent_orders: recent = [] } = data;
  const metrics = [
    {
      label: 'Penjualan hari ini',
      value: formatIDR(today.summary.total_revenue),
      hint: `${today.summary.paid_orders} pesanan lunas · ${formatDate(today.start_date)}`,
    },
    {
      label: 'Pesanan aktif',
      value: data.active_orders,
      hint: `${counts.PENDING_PAYMENT || 0} menunggu bayar · ${counts.CONFIRMED || 0} dikonfirmasi`,
    },
    {
      label: 'Item terjual hari ini',
      value: today.summary.items_sold,
      hint: `Rata-rata pesanan ${formatIDR(today.summary.average_order_value)}`,
    },
    {
      label: 'Stok menipis',
      value: lowStock.length,
      hint: lowStock.length ? 'Perlu segera diisi ulang' : 'Semua stok di atas batas minimum',
    },
  ];

  const recentRows = recent.map((order) => ({
    id: order.id,
    number: <span className="font-bold">#{order.order_number}</span>,
    table: order.table_name || 'Tanpa meja',
    order_status: <StatusBadge status={order.order_status} />,
    payment_status: <StatusBadge status={order.payment_status} type="payment" />,
    total: <span className="font-semibold whitespace-nowrap">{formatIDR(order.grand_total)}</span>,
    time: <span className="text-xs whitespace-nowrap text-muted">{formatDateTime(order.created_at)}</span>,
    action: (
      <Link to={`/admin/orders/${order.id}`} className="font-semibold text-primary underline underline-offset-2">
        Detail
      </Link>
    ),
  }));

  return (
    <>
      <PageHeader
        title="Ringkasan"
        description="Kondisi cafe hari ini. Pendapatan hanya dihitung dari pesanan yang sudah lunas."
        actions={
          <Button variant="secondary" onClick={() => reload()} disabled={status === 'loading'}>
            <RefreshCw className="size-4" aria-hidden="true" /> Muat ulang
          </Button>
        }
      />

      <dl className="grid grid-cols-2 gap-px overflow-hidden rounded-2xl border border-line bg-line lg:grid-cols-4">
        {metrics.map((metric) => (
          <div key={metric.label} className="bg-surface p-4">
            <dt className="text-sm text-muted">{metric.label}</dt>
            <dd className="mt-2 text-2xl font-extrabold break-words">{metric.value}</dd>
            <p className="mt-1 text-xs text-muted">{metric.hint}</p>
          </div>
        ))}
      </dl>

      <div className="mt-4 grid gap-4 lg:grid-cols-[2fr_1fr]">
        <Card>
          <div className="border-b border-line p-4">
            <h2 className="font-bold">Tren penjualan 7 hari</h2>
            <p className="text-xs text-muted">
              Total {formatIDR(weekly.summary.total_revenue)} dari {weekly.summary.paid_orders} pesanan lunas.
            </p>
          </div>
          <div className="p-4">
            {weekly.summary.paid_orders === 0 ? (
              <EmptyState
                icon={BarChart3}
                title="Belum ada penjualan lunas"
                description="Grafik akan terisi setelah pembayaran pelanggan terverifikasi."
              />
            ) : (
              <SalesChart daily={weekly.daily} />
            )}
          </div>
        </Card>

        <Card>
          <div className="border-b border-line p-4">
            <h2 className="font-bold">Produk terlaris minggu ini</h2>
          </div>
          {weekly.top_products.length === 0 ? (
            <EmptyState icon={BarChart3} title="Belum ada produk terjual" />
          ) : (
            <ol className="divide-y divide-line">
              {weekly.top_products.map((item, index) => (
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

      <div className="mt-4 grid gap-4 lg:grid-cols-[1.6fr_1fr]">
        <Card>
          <div className="flex items-center justify-between gap-2 border-b border-line p-4">
            <h2 className="font-bold">Pesanan terbaru</h2>
            <Link to="/admin/orders" className="text-sm font-semibold text-primary underline underline-offset-2">
              Lihat semua
            </Link>
          </div>
          <Table
            caption="Pesanan terbaru"
            columns={[
              { key: 'number', label: 'No.' },
              { key: 'table', label: 'Meja' },
              { key: 'order_status', label: 'Status' },
              { key: 'payment_status', label: 'Pembayaran' },
              { key: 'total', label: 'Total' },
              { key: 'time', label: 'Waktu' },
              { key: 'action', label: '' },
            ]}
            rows={recentRows}
            empty={<EmptyState title="Belum ada pesanan" description="Pesanan dari QR maupun kasir akan tampil di sini." />}
          />
        </Card>

        <Card>
          <div className="flex items-center justify-between gap-2 border-b border-line p-4">
            <h2 className="flex items-center gap-2 font-bold">
              <TriangleAlert className="size-4 text-terracotta" aria-hidden="true" /> Stok menipis
            </h2>
            <Link to="/admin/inventory" className="text-sm font-semibold text-primary underline underline-offset-2">
              Kelola stok
            </Link>
          </div>
          {lowStock.length === 0 ? (
            <EmptyState icon={Boxes} title="Stok aman" description={`${data.product_count} produk aktif, ${data.active_table_count} meja aktif.`} />
          ) : (
            <ul className="divide-y divide-line">
              {lowStock.map((product) => (
                <li key={product.id} className="flex items-center justify-between gap-3 px-4 py-3">
                  <div className="min-w-0">
                    <p className="truncate text-sm font-semibold">{product.name}</p>
                    <p className="text-xs text-muted">Batas minimum {product.low_stock_threshold}</p>
                  </div>
                  <Badge tone={product.stock_quantity <= 0 ? 'danger' : 'warning'}>
                    {product.stock_quantity <= 0 ? 'Habis' : `Sisa ${product.stock_quantity}`}
                  </Badge>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </>
  );
}
