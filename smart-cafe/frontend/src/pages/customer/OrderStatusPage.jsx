import { ClipboardList, CreditCard, ExternalLink } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router';
import Badge from '../../components/ui/Badge.jsx';
import Button from '../../components/ui/Button.jsx';
import ConfirmDialog from '../../components/ui/ConfirmDialog.jsx';
import { EmptyState, ErrorState, Loading } from '../../components/ui/States.jsx';
import StatusBadge from '../../components/ui/StatusBadge.jsx';
import { DEMO_ORDER_TOKEN, orderStorageKey } from '../../hooks/useCustomer.jsx';
import { apiRequest } from '../../services/apiClient.js';
import { formatDateTime } from '../../utils/formatDate.js';
import { formatIDR } from '../../utils/formatIDR.js';

const POLL_MS = 10000;

const TIMELINE = ['PENDING_PAYMENT', 'CONFIRMED', 'PREPARING', 'READY', 'COMPLETED'];
const STEP_LABELS = {
  PENDING_PAYMENT: 'Diterima',
  CONFIRMED: 'Dikonfirmasi',
  PREPARING: 'Disiapkan',
  READY: 'Siap diambil',
  COMPLETED: 'Selesai',
};

function pathOf(url) {
  try {
    const parsed = new URL(url, window.location.origin);
    return `${parsed.pathname}${parsed.search}${parsed.hash}`;
  } catch {
    return null;
  }
}

export default function OrderStatusPage() {
  const { slug } = useParams();
  const navigate = useNavigate();
  const [order, setOrder] = useState(null);
  const [status, setStatus] = useState('idle');
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(null);
  const [actionError, setActionError] = useState(null);
  const [confirmCancel, setConfirmCancel] = useState(false);

  const [stored] = useState(() => {
    try {
      return JSON.parse(localStorage.getItem(orderStorageKey(slug)));
    } catch {
      return null;
    }
  });
  const token = stored?.order_token ?? null;
  const isDemoOrder = token === DEMO_ORDER_TOKEN;

  const load = useCallback(
    async ({ silent = false } = {}) => {
      if (!token) {
        setStatus('empty');
        return;
      }
      // Demo preview: the order was created locally, no backend to poll.
      if (isDemoOrder) {
        setOrder(stored);
        setStatus('ready');
        return;
      }
      if (!silent) setStatus((prev) => (prev === 'idle' ? 'loading' : prev));
      try {
        const data = await apiRequest(`/public/orders/${encodeURIComponent(token)}`, { auth: false });
        setOrder(data);
        setError(null);
        setStatus('ready');
      } catch (err) {
        if (!silent) {
          setError(err);
          setStatus('error');
        }
      }
    },
    [token, isDemoOrder, stored],
  );

  useEffect(() => {
    load();
    if (!token || isDemoOrder) return undefined;
    const timer = setInterval(() => load({ silent: true }), POLL_MS);
    return () => clearInterval(timer);
  }, [load, token, isDemoOrder]);

  const runAction = async (key, action) => {
    setBusy(key);
    setActionError(null);
    try {
      await action();
      await load({ silent: true });
      return true;
    } catch (err) {
      setActionError(err?.message || 'Terjadi kesalahan. Coba lagi.');
      return false;
    } finally {
      setBusy(null);
    }
  };

  const payNow = () =>
    runAction('pay', () =>
      apiRequest(`/public/orders/${encodeURIComponent(order.id)}/payment?token=${encodeURIComponent(token)}`, {
        method: 'POST',
        auth: false,
        body: JSON.stringify({}),
      }),
    );

  const settleMock = (externalId, settleStatus) =>
    runAction(`mock-${settleStatus}`, () =>
      apiRequest(`/dev/mock-payments/${encodeURIComponent(externalId)}/settle`, {
        method: 'POST',
        auth: false,
        body: JSON.stringify({ status: settleStatus }),
      }),
    );

  const cancelOrder = () =>
    runAction('cancel', () =>
      apiRequest(`/public/orders/${encodeURIComponent(order.id)}/cancel?token=${encodeURIComponent(token)}`, {
        method: 'POST',
        auth: false,
      }),
    );

  if (!token) {
    return (
      <>
        <h1 className="text-xl font-extrabold">Status pesanan</h1>
        <EmptyState
          icon={ClipboardList}
          title="Belum ada pesanan"
          description="Pesanan yang Anda buat akan tampil di sini."
          action={<Button onClick={() => navigate(`/menu/${encodeURIComponent(slug)}`)}>Lihat menu</Button>}
        />
      </>
    );
  }

  if (status === 'idle' || status === 'loading') return <Loading label="Memuat status pesanan…" />;
  if (status === 'error') {
    return <ErrorState title="Status tidak dapat dimuat" description={error?.message} onRetry={() => load()} />;
  }
  if (!order) return null;

  const stepIndex = TIMELINE.indexOf(order.order_status);
  const terminal = order.order_status === 'CANCELLED' || order.order_status === 'EXPIRED';
  const payments = order.payments || [];
  const pendingPayment = payments.find((p) => p.status === 'PENDING');
  const latestPayment = payments[0];
  const isPaid = order.payment_status === 'PAID' || Boolean(order.paid_at);
  const awaitingPayment = order.order_status === 'PENDING_PAYMENT';
  const isMock = pendingPayment?.provider === 'mock';
  const mockPath = pendingPayment?.payment_url ? pathOf(pendingPayment.payment_url) : null;
  const retryPayment = latestPayment && ['FAILED', 'EXPIRED'].includes(latestPayment.status);

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-extrabold">Pesanan #{order.order_number}</h1>
          {order.table_name && <p className="text-sm text-muted">Meja {order.table_name}</p>}
        </div>
        <StatusBadge status={order.order_status} />
      </div>

      {!terminal && (
        <ol className="space-y-2" aria-label="Progres pesanan">
          {TIMELINE.map((step, index) => {
            const reached = index <= stepIndex;
            return (
              <li key={step} className="flex items-center gap-3">
                <span
                  aria-hidden="true"
                  className={`grid size-7 shrink-0 place-items-center rounded-full text-xs font-bold ${
                    reached ? 'bg-primary text-white' : 'bg-canvas text-muted'
                  }`}
                >
                  {index + 1}
                </span>
                <span className={reached ? 'font-semibold' : 'text-muted'}>{STEP_LABELS[step]}</span>
              </li>
            );
          })}
        </ol>
      )}

      <section className="rounded-2xl border border-line bg-surface p-4" aria-labelledby="payment-heading">
        <div className="mb-3 flex items-center justify-between gap-2">
          <h2 id="payment-heading" className="flex items-center gap-2 font-bold">
            <CreditCard className="size-4" aria-hidden="true" /> Pembayaran
          </h2>
          <StatusBadge status={order.payment_status} type="payment" />
        </div>

        {actionError && (
          <p role="alert" className="mb-3 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
            {actionError}
          </p>
        )}

        {isDemoOrder ? (
          <p className="rounded-xl bg-canvas p-3 text-sm text-muted">
            Mode data contoh: status pembayaran tidak tersedia. Pesanan contoh tidak terhubung ke server.
          </p>
        ) : isPaid ? (
          <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-900">
            <p className="font-bold">Pembayaran berhasil diterima.</p>
            <p className="mt-0.5 text-xs">
              {order.paid_at ? `Dibayar pada ${formatDateTime(order.paid_at)}.` : 'Pesanan sudah lunas.'} Terima kasih!
            </p>
          </div>
        ) : awaitingPayment ? (
          <div className="space-y-3">
            {pendingPayment ? (
              <>
                <div className="rounded-xl bg-canvas p-3 text-sm">
                  <div className="flex justify-between gap-2">
                    <span className="text-muted">Jumlah tagihan</span>
                    <span className="font-extrabold">{formatIDR(pendingPayment.amount)}</span>
                  </div>
                  {pendingPayment.expires_at && (
                    <p className="mt-1 text-xs text-muted">
                      Selesaikan sebelum {formatDateTime(pendingPayment.expires_at)}.
                    </p>
                  )}
                </div>

                {isMock ? (
                  <div className="space-y-2 rounded-xl border border-amber-200 bg-amber-50 p-3">
                    <p className="text-xs font-semibold text-amber-900">
                      Mode uji coba: gateway pembayaran tiruan. Tidak ada dana nyata yang ditarik. Tekan tombol di
                      bawah untuk menyimulasikan pembayaran berhasil.
                    </p>
                    <Button className="w-full" onClick={() => settleMock(pendingPayment.external_payment_id, 'PAID')} disabled={Boolean(busy)}>
                      {busy === 'mock-PAID' ? 'Memproses pembayaran…' : 'Simulasikan pembayaran berhasil'}
                    </Button>
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <button
                        type="button"
                        onClick={() => settleMock(pendingPayment.external_payment_id, 'FAILED')}
                        disabled={Boolean(busy)}
                        className="min-h-9 text-xs font-semibold text-amber-900 underline underline-offset-2 disabled:opacity-50"
                      >
                        {busy === 'mock-FAILED' ? 'Memproses…' : 'Simulasikan pembayaran gagal'}
                      </button>
                      {mockPath && (
                        <Link
                          to={mockPath}
                          className="inline-flex min-h-9 items-center gap-1 text-xs font-semibold text-amber-900 underline underline-offset-2"
                        >
                          Buka halaman pembayaran uji <ExternalLink className="size-3" aria-hidden="true" />
                        </Link>
                      )}
                    </div>
                  </div>
                ) : pendingPayment.payment_url ? (
                  <a
                    href={pendingPayment.payment_url}
                    className="inline-flex min-h-11 w-full items-center justify-center gap-2 rounded-xl bg-primary px-4 text-sm font-semibold text-white hover:bg-primary-strong"
                  >
                    Lanjutkan ke pembayaran <ExternalLink className="size-4" aria-hidden="true" />
                  </a>
                ) : (
                  <p className="text-sm text-muted">Selesaikan pembayaran Anda sesuai instruksi dari penyedia pembayaran.</p>
                )}
              </>
            ) : (
              <div className="space-y-3">
                <p className="text-sm text-muted">
                  {retryPayment
                    ? 'Pembayaran sebelumnya belum berhasil. Anda dapat mencoba lagi.'
                    : 'Pesanan sudah diterima. Buat permintaan pembayaran untuk menyelesaikan pesanan.'}
                </p>
                <Button className="w-full" onClick={payNow} disabled={Boolean(busy)}>
                  {busy === 'pay' ? 'Menyiapkan pembayaran…' : retryPayment ? 'Coba bayar lagi' : 'Bayar sekarang'}
                </Button>
              </div>
            )}

            <Button
              variant="secondary"
              className="w-full"
              onClick={() => setConfirmCancel(true)}
              disabled={Boolean(busy)}
            >
              Batalkan pesanan
            </Button>
          </div>
        ) : order.order_status === 'CANCELLED' ? (
          <p className="rounded-xl bg-canvas p-3 text-sm text-muted">
            Pesanan telah dibatalkan. Stok produk yang sempat direservasi sudah dikembalikan.
          </p>
        ) : order.order_status === 'EXPIRED' ? (
          <p className="rounded-xl bg-canvas p-3 text-sm text-muted">
            Pesanan kedaluwarsa karena pembayaran tidak diselesaikan dalam batas waktu.
          </p>
        ) : (
          <p className="rounded-xl bg-canvas p-3 text-sm text-muted">
            {order.payment_status === 'PENDING'
              ? 'Pembayaran sedang diproses. Halaman ini akan diperbarui otomatis.'
              : 'Pembayaran belum tercatat. Silakan selesaikan pembayaran di kasir.'}
          </p>
        )}
      </section>

      <section className="rounded-2xl border border-line bg-surface p-4">
        <h2 className="mb-3 font-bold">Rincian</h2>
        <div className="space-y-2">
          {order.items.map((item) => (
            <div key={item.id} className="flex justify-between gap-3 text-sm">
              <span className="min-w-0">
                <span className="font-semibold">{item.quantity}× {item.product_name}</span>
                {item.options.length > 0 && (
                  <span className="block text-xs text-muted">
                    {item.options.map((o) => o.value_name).join(', ')}
                  </span>
                )}
                {item.notes && <span className="block text-xs text-brown">Catatan: {item.notes}</span>}
              </span>
              <span className="shrink-0 font-semibold">{formatIDR(item.line_total)}</span>
            </div>
          ))}
        </div>
        <dl className="mt-3 space-y-1 border-t border-line pt-3 text-sm">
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
          <p className="mt-3 rounded-lg bg-canvas p-3 text-sm text-muted">Catatan: {order.customer_note}</p>
        )}
      </section>

      <div className="flex items-center gap-2">
        <Badge tone="info">Diperbarui otomatis</Badge>
        <p className="text-xs text-muted">Status pesanan dan pembayaran diperiksa setiap 10 detik.</p>
      </div>

      <Button variant="secondary" className="w-full" onClick={() => navigate(`/menu/${encodeURIComponent(slug)}`)}>
        Kembali ke menu
      </Button>

      <ConfirmDialog
        open={confirmCancel}
        title="Batalkan pesanan?"
        description="Pesanan akan dibatalkan dan stok produk dikembalikan. Tindakan ini tidak dapat diurungkan."
        confirmLabel="Ya, batalkan pesanan"
        cancelLabel="Tidak"
        loading={busy === 'cancel'}
        error={actionError}
        onClose={() => {
          setConfirmCancel(false);
          setActionError(null);
        }}
        onConfirm={async () => {
          const ok = await cancelOrder();
          if (ok) setConfirmCancel(false);
        }}
      />
    </div>
  );
}
