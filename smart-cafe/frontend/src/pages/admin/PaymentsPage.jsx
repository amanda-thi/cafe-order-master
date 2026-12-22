import { CreditCard, RefreshCw } from 'lucide-react';
import { useState } from 'react';
import { Link } from 'react-router';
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
import { PAYMENT_STATUS } from '../../utils/status.js';

export default function PaymentsPage() {
  const [statusFilter, setStatusFilter] = useState('ALL');
  const path = statusFilter === 'ALL' ? '/admin/payments' : `/admin/payments?status=${encodeURIComponent(statusFilter)}`;
  const { data: payments, status, error, reload } = useApi(path);

  const rows = (payments || []).map((payment) => ({
    id: payment.id,
    time: (
      <span className="text-xs whitespace-nowrap">
        {formatDateTime(payment.created_at)}
        <span className="block text-muted">Kedaluwarsa {formatDateTime(payment.expires_at)}</span>
      </span>
    ),
    order: (
      <div>
        <Link
          to={`/admin/orders/${payment.order_id}`}
          className="font-bold text-primary underline underline-offset-2"
        >
          #{payment.order_number}
        </Link>
        <p className="text-xs text-muted">ID {String(payment.id).slice(0, 8)}</p>
      </div>
    ),
    provider: (
      <div>
        <p className="font-semibold">{payment.provider === 'mock' ? 'Mock gateway (uji)' : payment.provider}</p>
        <p className="text-xs text-muted">{payment.payment_method || 'Metode default'}</p>
      </div>
    ),
    amount: <span className="font-bold whitespace-nowrap">{formatIDR(payment.amount)}</span>,
    status: <StatusBadge status={payment.status} type="payment" />,
    paid: (
      <span className="text-xs whitespace-nowrap text-muted">
        {payment.paid_at ? formatDateTime(payment.paid_at) : '—'}
      </span>
    ),
  }));

  return (
    <>
      <PageHeader
        title="Pembayaran"
        description="Semua transaksi pembayaran yang dibuat untuk pesanan di cafe ini. Pendapatan hanya dihitung dari status lunas."
        actions={
          <Button variant="secondary" onClick={() => reload()} disabled={status === 'loading'}>
            <RefreshCw className="size-4" aria-hidden="true" /> Muat ulang
          </Button>
        }
      />

      <Card className="p-4">
        <div className="mb-4 max-w-xs">
          <Select label="Status pembayaran" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
            <option value="ALL">Semua status</option>
            {Object.entries(PAYMENT_STATUS).map(([value, config]) => (
              <option key={value} value={value}>
                {config.label}
              </option>
            ))}
          </Select>
        </div>

        {status === 'loading' && !payments ? (
          <Loading label="Memuat pembayaran…" />
        ) : status === 'error' ? (
          <ErrorState title="Pembayaran tidak dapat dimuat" description={errorMessage(error)} onRetry={() => reload()} />
        ) : (
          <Table
            caption="Daftar pembayaran"
            columns={[
              { key: 'time', label: 'Dibuat' },
              { key: 'order', label: 'Pesanan' },
              { key: 'provider', label: 'Penyedia / metode' },
              { key: 'amount', label: 'Jumlah' },
              { key: 'status', label: 'Status' },
              { key: 'paid', label: 'Dibayar' },
            ]}
            rows={rows}
            empty={
              <EmptyState
                icon={CreditCard}
                title="Belum ada pembayaran"
                description="Permintaan pembayaran dari pesanan pelanggan atau kasir akan tampil di sini."
              />
            }
          />
        )}
      </Card>
    </>
  );
}
