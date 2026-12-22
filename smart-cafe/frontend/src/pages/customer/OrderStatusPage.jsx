import { ClipboardList } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router';
import { EmptyState, ErrorState, Loading } from '../../components/ui/States.jsx';
import StatusBadge from '../../components/ui/StatusBadge.jsx';
import Badge from '../../components/ui/Badge.jsx';
import Button from '../../components/ui/Button.jsx';
import { orderStorageKey } from '../../hooks/useCustomer.jsx';
import { apiRequest } from '../../services/apiClient.js';
import { formatIDR } from '../../utils/formatIDR.js';

const POLL_MS = 15000;

const TIMELINE = ['PENDING_PAYMENT', 'CONFIRMED', 'PREPARING', 'READY', 'COMPLETED'];

export default function OrderStatusPage() {
  const { slug } = useParams();
  const navigate = useNavigate();
  const [order, setOrder] = useState(null);
  const [status, setStatus] = useState('idle');
  const [error, setError] = useState(null);

  const token = (() => {
    try {
      return JSON.parse(localStorage.getItem(orderStorageKey(slug)))?.order_token ?? null;
    } catch {
      return null;
    }
  })();

  const load = useCallback(async () => {
    if (!token) {
      setStatus('empty');
      return;
    }
    try {
      const data = await apiRequest(`/public/orders/${encodeURIComponent(token)}`, { auth: false });
      setOrder(data);
      setStatus('ready');
    } catch (err) {
      setError(err);
      setStatus('error');
    }
  }, [token]);

  useEffect(() => {
    load();
    if (!token) return undefined;
    const timer = setInterval(load, POLL_MS);
    return () => clearInterval(timer);
  }, [load, token]);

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
    return <ErrorState title="Status tidak dapat dimuat" description={error?.message} onRetry={load} />;
  }
  if (!order) return null;

  const stepIndex = TIMELINE.indexOf(order.order_status);
  const terminal = order.order_status === 'CANCELLED' || order.order_status === 'EXPIRED';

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
            const config = {
              PENDING_PAYMENT: 'Diterima',
              CONFIRMED: 'Dikonfirmasi',
              PREPARING: 'Disiapkan',
              READY: 'Siap diambil',
              COMPLETED: 'Selesai',
            }[step];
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
                <span className={reached ? 'font-semibold' : 'text-muted'}>{config}</span>
              </li>
            );
          })}
        </ol>
      )}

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
              </span>
              <span className="shrink-0 font-semibold">{formatIDR(item.line_total)}</span>
            </div>
          ))}
        </div>
        <div className="mt-3 flex justify-between border-t border-line pt-3 font-extrabold">
          <span>Total</span>
          <span className="text-primary">{formatIDR(order.grand_total)}</span>
        </div>
        {order.customer_note && (
          <p className="mt-3 rounded-lg bg-canvas p-3 text-sm text-muted">Catatan: {order.customer_note}</p>
        )}
      </section>

      <div className="flex items-center gap-2">
        <Badge tone="info">Pembayaran belum tersedia</Badge>
        <p className="text-xs text-muted">Pembayaran akan hadir pada fase berikutnya.</p>
      </div>

      <Button variant="secondary" className="w-full" onClick={() => navigate(`/menu/${encodeURIComponent(slug)}`)}>
        Kembali ke menu
      </Button>
    </div>
  );
}
