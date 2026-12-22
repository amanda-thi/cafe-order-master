import { ArrowLeft, CreditCard, RefreshCw } from 'lucide-react';
import { useEffect, useState } from 'react';
import { Link, useLocation, useParams } from 'react-router';
import Badge from '../../components/ui/Badge.jsx';
import Button from '../../components/ui/Button.jsx';
import Card from '../../components/ui/Card.jsx';
import ConfirmDialog from '../../components/ui/ConfirmDialog.jsx';
import { ErrorState, Loading } from '../../components/ui/States.jsx';
import StatusBadge from '../../components/ui/StatusBadge.jsx';
import { errorMessage, useApi } from '../../hooks/useApi.js';
import { apiRequest } from '../../services/apiClient.js';
import { formatDateTime } from '../../utils/formatDate.js';
import { formatIDR } from '../../utils/formatIDR.js';

const POLL_MS = 15000;

const ACTIONS = {
  PENDING_PAYMENT: [
    { status: 'CONFIRMED', label: 'Konfirmasi pesanan', variant: 'primary' },
    { status: 'CANCELLED', label: 'Batalkan pesanan', variant: 'secondary', confirm: true },
  ],
  CONFIRMED: [
    { status: 'PREPARING', label: 'Mulai siapkan', variant: 'primary' },
    { status: 'CANCELLED', label: 'Batalkan pesanan', variant: 'secondary', confirm: true },
  ],
  PREPARING: [
    { status: 'READY', label: 'Tandai siap', variant: 'primary' },
    { status: 'CANCELLED', label: 'Batalkan pesanan', variant: 'secondary', confirm: true },
  ],
  READY: [
    { status: 'COMPLETED', label: 'Selesaikan pesanan', variant: 'primary' },
    { status: 'CANCELLED', label: 'Batalkan pesanan', variant: 'secondary', confirm: true },
  ],
};

/** Cashier/admin order detail with status transitions and payment actions. */
export default function OrderDetailPage() {
  const { orderId } = useParams();
  const { pathname } = useLocation();
  const backPath = pathname.startsWith('/admin') ? '/admin/orders' : '/cashier/orders';
  const { data: order, status, error, reload } = useApi(`/cashier/orders/${encodeURIComponent(orderId)}`);
  const [busy, setBusy] = useState(null);
  const [actionError, setActionError] = useState(null);
  const [confirmCancel, setConfirmCancel] = useState(false);

  useEffect(() => {
    const timer = setInterval(() => reload({ silent: true }), POLL_MS);
    return () => clearInterval(timer);
  }, [reload]);

  const runAction = async (key, action) => {
    setBusy(key);
    setActionError(null);
    try {
      await action();
      await reload({ silent: true });
      return true;
    } catch (err) {
      setActionError(errorMessage(err));
      return false;
    } finally {
      setBusy(null);
    }
  };

  const changeStatus = (nextStatus) =>
    runAction(`status-${nextStatus}`, () =>
      apiRequest(`/cashier/orders/${encodeURIComponent(orderId)}/status`, {
        method: 'PATCH',
        body: JSON.stringify({ status: nextStatus }),
      }),
    );

  const requestPayment = () =>
    runAction('payment', () =>
      apiRequest(`/cashier/orders/${encodeURIComponent(orderId)}/payment`, {
        method: 'POST',
        body: JSON.stringify({}),
      }),
    );

  const settleMock = (externalId, settleStatus) =>
    runAction(`mock-${settleStatus}`, () =>
      apiRequest(`/dev/mock-payments/${encodeURIComponent(externalId)}/settle`, {
        method: 'POST',
        body: JSON.stringify({ status: settleStatus }),
      }),
    );

  if (status === 'loading' && !order) return <Loading label="Memuat detail pesanan…" />;
  if (status === 'error' && !order) {
    return (
      <ErrorState title="Pesanan tidak dapat dimuat" description={errorMessage(error)} onRetry={() => reload()} />
    );
  }
  if (!order) return null;

  const payments = order.payments || [];
  const latestPayment = payments[0];
  const pendingPayment = payments.find((p) => p.status === 'PENDING');
  const actions = ACTIONS[order.order_status] || [];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <Link to={backPath} className="mb-1 inline-flex items-center gap-1 text-sm font-semibold text-primary">
            <ArrowLeft className="size-4" aria-hidden="true" /> Kembali ke daftar pesanan
          </Link>
          <h1 className="text-2xl font-extrabold tracking-tight">Pesanan #{order.order_number}</h1>
          <p className="text-sm text-muted">
            {order.table_name ? `Meja ${order.table_name}` : 'Tanpa meja (bawa pulang)'} ·{' '}
            {order.source === 'QR' ? 'Pesan mandiri via QR' : 'Dibuat kasir'} · {formatDateTime(order.created_at)}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <StatusBadge status={order.order_status} />
          <StatusBadge status={order.payment_status} type="payment" />
          <Button variant="secondary" onClick={() => reload()} disabled={status === 'loading'}>
            <RefreshCw className="size-4" aria-hidden="true" /> Muat ulang
          </Button>
        </div>
      </div>

      {actionError && (
        <p role="alert" className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-700">
          {actionError}
        </p>
      )}

      {actions.length > 0 && (
        <Card className="flex flex-wrap items-center gap-2 p-4">
          <h2 className="mr-auto font-bold">Tindakan</h2>
          {actions.map((action) =>
            action.confirm ? (
              <Button key={action.status} variant={action.variant} onClick={() => setConfirmCancel(true)} disabled={Boolean(busy)}>
                {action.label}
              </Button>
            ) : (
              <Button
                key={action.status}
                variant={action.variant}
                onClick={() => changeStatus(action.status)}
                disabled={Boolean(busy)}
              >
                {busy === `status-${action.status}` ? 'Memproses…' : action.label}
              </Button>
            ),
          )}
        </Card>
      )}

      <div className="grid items-start gap-4 lg:grid-cols-[1.5fr_1fr]">
        <Card>
          <h2 className="border-b border-line p-4 font-bold">Item pesanan</h2>
          <ul className="divide-y divide-line">
            {order.items?.map((item) => (
              <li key={item.id} className="flex justify-between gap-3 p-4 text-sm">
                <div className="min-w-0">
                  <p className="font-semibold">
                    {item.quantity}× {item.product_name}
                  </p>
                  {item.options?.length > 0 && (
                    <p className="text-xs text-muted">
                      {item.options.map((o) => `${o.option_name}: ${o.value_name}`).join(' · ')}
                    </p>
                  )}
                  {item.notes && <p className="mt-1 text-xs text-brown">Catatan: {item.notes}</p>}
                  <p className="mt-1 text-xs text-muted">{formatIDR(item.unit_price)} / item</p>
                </div>
                <span className="shrink-0 font-bold">{formatIDR(item.line_total)}</span>
              </li>
            ))}
          </ul>
          <dl className="space-y-1 border-t border-line p-4 text-sm">
            <div className="flex justify-between">
              <dt className="text-muted">Subtotal</dt>
              <dd>{formatIDR(order.subtotal)}</dd>
            </div>
            {order.discount_total > 0 && (
              <div className="flex justify-between">
                <dt className="text-muted">Diskon</dt>
                <dd>-{formatIDR(order.discount_total)}</dd>
              </div>
            )}
            {order.tax_total > 0 && (
              <div className="flex justify-between">
                <dt className="text-muted">Pajak</dt>
                <dd>{formatIDR(order.tax_total)}</dd>
              </div>
            )}
            <div className="flex justify-between border-t border-dashed border-line pt-2 text-base font-extrabold">
              <dt>Total</dt>
              <dd className="text-primary">{formatIDR(order.grand_total)}</dd>
            </div>
          </dl>
          {order.customer_note && (
            <p className="mx-4 mb-4 rounded-xl bg-canvas p-3 text-sm">
              <span className="font-semibold">Catatan pesanan:</span> {order.customer_note}
            </p>
          )}
        </Card>

        <div className="space-y-4">
          <Card className="p-4">
            <div className="mb-3 flex items-center justify-between gap-2">
              <h2 className="flex items-center gap-2 font-bold">
                <CreditCard className="size-4" aria-hidden="true" /> Pembayaran
              </h2>
              <StatusBadge status={order.payment_status} type="payment" />
            </div>

            {order.paid_at && (
              <p className="mb-3 rounded-lg bg-emerald-50 p-2 text-xs text-emerald-800">
                Lunas pada {formatDateTime(order.paid_at)}
              </p>
            )}

            {payments.length === 0 ? (
              <p className="text-sm text-muted">Belum ada permintaan pembayaran untuk pesanan ini.</p>
            ) : (
              <ul className="space-y-2">
                {payments.map((payment) => (
                  <li key={payment.id} className="rounded-xl border border-line p-3 text-sm">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold">{formatIDR(payment.amount)}</span>
                      <StatusBadge status={payment.status} type="payment" />
                    </div>
                    <p className="mt-1 text-xs text-muted">
                      {payment.provider === 'mock' ? 'Mock gateway (mode uji)' : payment.provider}
                      {payment.payment_method ? ` · ${payment.payment_method}` : ''} · dibuat{' '}
                      {formatDateTime(payment.created_at)}
                    </p>
                    {payment.paid_at && <p className="text-xs text-emerald-800">Dibayar {formatDateTime(payment.paid_at)}</p>}
                    {payment.payment_url && payment.status === 'PENDING' && payment.provider !== 'mock' && (
                      <a
                        href={payment.payment_url}
                        target="_blank"
                        rel="noreferrer"
                        className="mt-2 inline-block text-xs font-semibold text-primary underline"
                      >
                        Buka halaman pembayaran
                      </a>
                    )}
                  </li>
                ))}
              </ul>
            )}

            {order.order_status === 'PENDING_PAYMENT' && !order.paid_at && (
              <div className="mt-3 space-y-2 border-t border-line pt-3">
                {pendingPayment?.provider === 'mock' ? (
                  <>
                    <p className="text-xs text-muted">
                      Mode pengembangan: gateway tiruan tidak menarik dana nyata. Gunakan tombol di bawah untuk
                      menyimulasikan webhook bertanda tangan dari gateway.
                    </p>
                    <div className="flex flex-wrap gap-2">
                      <Button
                        className="flex-1"
                        onClick={() => settleMock(pendingPayment.external_payment_id, 'PAID')}
                        disabled={Boolean(busy)}
                      >
                        {busy === 'mock-PAID' ? 'Memproses…' : 'Simulasi bayar berhasil'}
                      </Button>
                      <Button
                        variant="secondary"
                        onClick={() => settleMock(pendingPayment.external_payment_id, 'FAILED')}
                        disabled={Boolean(busy)}
                      >
                        {busy === 'mock-FAILED' ? '…' : 'Simulasi gagal'}
                      </Button>
                    </div>
                  </>
                ) : (
                  <Button className="w-full" onClick={requestPayment} disabled={Boolean(busy)}>
                    {busy === 'payment' ? 'Membuat pembayaran…' : pendingPayment ? 'Muat ulang status' : 'Buat permintaan pembayaran'}
                  </Button>
                )}
                {!pendingPayment && latestPayment && (
                  <p className="text-xs text-muted">
                    Pembayaran terakhir {latestPayment.status === 'FAILED' ? 'gagal' : latestPayment.status.toLowerCase()}.
                    Buat permintaan baru agar pelanggan dapat membayar.
                  </p>
                )}
              </div>
            )}

            {order.order_status === 'CANCELLED' && !order.paid_at && (
              <p className="mt-3 text-xs text-muted">Pesanan dibatalkan; stok yang sempat direservasi sudah dikembalikan.</p>
            )}
          </Card>

          {!actions.length && (
            <Card className="p-4 text-sm text-muted">
              {order.order_status === 'COMPLETED'
                ? 'Pesanan selesai. Tidak ada tindakan lanjutan.'
                : 'Pesanan sudah tidak aktif. Tidak ada tindakan lanjutan.'}
            </Card>
          )}
        </div>
      </div>

      <ConfirmDialog
        open={confirmCancel}
        title="Batalkan pesanan?"
        description={
          order.payment_status === 'PAID'
            ? 'Pesanan yang sudah lunas tidak dapat dibatalkan dari sini.'
            : 'Stok produk yang direservasi untuk pesanan ini akan dikembalikan. Tindakan ini tidak dapat diurungkan.'
        }
        confirmLabel="Ya, batalkan pesanan"
        loading={busy === 'status-CANCELLED'}
        error={actionError}
        onClose={() => {
          setConfirmCancel(false);
          setActionError(null);
        }}
        onConfirm={async () => {
          const ok = await changeStatus('CANCELLED');
          if (ok) setConfirmCancel(false);
        }}
      />
    </div>
  );
}
