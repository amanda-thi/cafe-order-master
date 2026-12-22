import { ClipboardList, RefreshCw } from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { Link, useLocation } from 'react-router';
import Badge from '../../components/ui/Badge.jsx';
import Button from '../../components/ui/Button.jsx';
import Card from '../../components/ui/Card.jsx';
import { Select } from '../../components/ui/Field.jsx';
import PageHeader from '../../components/ui/PageHeader.jsx';
import { EmptyState, ErrorState, Loading } from '../../components/ui/States.jsx';
import StatusBadge from '../../components/ui/StatusBadge.jsx';
import Table from '../../components/ui/Table.jsx';
import { errorMessage, useApi } from '../../hooks/useApi.js';
import { formatDateTime } from '../../utils/formatDate.js';
import { formatIDR } from '../../utils/formatIDR.js';
import { ORDER_STATUS, PAYMENT_STATUS } from '../../utils/status.js';

const POLL_MS = 20000;

/** Order queue shared by the cashier and admin areas (both may call /cashier/orders). */
export default function OrdersPage() {
  const { pathname } = useLocation();
  const basePath = pathname.startsWith('/admin') ? '/admin/orders' : '/cashier/orders';
  const { data: orders, status, error, reload } = useApi('/cashier/orders');
  const [statusFilter, setStatusFilter] = useState('ACTIVE');
  const [paymentFilter, setPaymentFilter] = useState('ALL');

  useEffect(() => {
    const timer = setInterval(() => reload({ silent: true }), POLL_MS);
    return () => clearInterval(timer);
  }, [reload]);

  const rows = useMemo(() => {
    const list = orders || [];
    return list
      .filter((order) => {
        if (statusFilter === 'ACTIVE') {
          return ['PENDING_PAYMENT', 'CONFIRMED', 'PREPARING', 'READY'].includes(order.order_status);
        }
        return statusFilter === 'ALL' || order.order_status === statusFilter;
      })
      .filter((order) => paymentFilter === 'ALL' || order.payment_status === paymentFilter)
      .map((order) => ({
        id: order.id,
        number: (
          <div>
            <p className="font-bold">#{order.order_number}</p>
            <p className="text-xs text-muted">{formatDateTime(order.created_at)}</p>
          </div>
        ),
        table: (
          <div className="flex flex-wrap items-center gap-1.5">
            <span>{order.table_name || 'Tanpa meja'}</span>
            <Badge tone={order.source === 'QR' ? 'info' : 'neutral'}>
              {order.source === 'QR' ? 'QR' : 'Kasir'}
            </Badge>
          </div>
        ),
        order_status: <StatusBadge status={order.order_status} />,
        payment_status: <StatusBadge status={order.payment_status} type="payment" />,
        total: <span className="font-bold whitespace-nowrap">{formatIDR(order.grand_total)}</span>,
        items: <span className="whitespace-nowrap">{order.item_count} item</span>,
        action: (
          <Link to={`${basePath}/${order.id}`} className="font-semibold text-primary underline underline-offset-2">
            Detail
          </Link>
        ),
      }));
  }, [orders, statusFilter, paymentFilter, basePath]);

  return (
    <>
      <PageHeader
        title="Pesanan"
        description="Pantau pesanan masuk dari QR pelanggan dan kasir, lalu perbarui statusnya."
        actions={
          <Button variant="secondary" onClick={() => reload()} disabled={status === 'loading'}>
            <RefreshCw className="size-4" aria-hidden="true" /> Muat ulang
          </Button>
        }
      />

      <Card className="p-4">
        <div className="mb-4 grid gap-3 sm:grid-cols-2 lg:max-w-xl">
          <Select label="Status pesanan" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
            <option value="ACTIVE">Pesanan aktif</option>
            <option value="ALL">Semua status</option>
            {Object.entries(ORDER_STATUS).map(([value, config]) => (
              <option key={value} value={value}>
                {config.label}
              </option>
            ))}
          </Select>
          <Select label="Status pembayaran" value={paymentFilter} onChange={(e) => setPaymentFilter(e.target.value)}>
            <option value="ALL">Semua pembayaran</option>
            {Object.entries(PAYMENT_STATUS).map(([value, config]) => (
              <option key={value} value={value}>
                {config.label}
              </option>
            ))}
          </Select>
        </div>

        {status === 'loading' && !orders ? (
          <Loading label="Memuat pesanan…" />
        ) : status === 'error' ? (
          <ErrorState
            title="Pesanan tidak dapat dimuat"
            description={errorMessage(error)}
            onRetry={() => reload()}
          />
        ) : (
          <Table
            caption="Daftar pesanan"
            columns={[
              { key: 'number', label: 'No. pesanan' },
              { key: 'table', label: 'Meja / sumber' },
              { key: 'order_status', label: 'Status pesanan' },
              { key: 'payment_status', label: 'Pembayaran' },
              { key: 'items', label: 'Item' },
              { key: 'total', label: 'Total' },
              { key: 'action', label: 'Aksi' },
            ]}
            rows={rows}
            empty={
              <EmptyState
                icon={ClipboardList}
                title="Tidak ada pesanan"
                description="Belum ada pesanan yang cocok dengan filter ini."
              />
            }
          />
        )}
      </Card>
    </>
  );
}
