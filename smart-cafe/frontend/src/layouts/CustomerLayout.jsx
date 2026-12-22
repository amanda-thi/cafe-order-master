import { BookOpen, ClipboardList, Coffee, ShoppingBag } from 'lucide-react';
import { useEffect, useState } from 'react';
import { NavLink, Outlet, useNavigate, useParams, useSearchParams } from 'react-router';
import AiChatWidget from '../components/ai/AiChatWidget.jsx';
import CartSummary from '../components/menu/CartSummary.jsx';
import Dialog from '../components/ui/Dialog.jsx';
import { Textarea } from '../components/ui/Field.jsx';
import Button from '../components/ui/Button.jsx';
import { CustomerProvider, useCustomer } from '../hooks/useCustomer.jsx';
import { formatIDR } from '../utils/formatIDR.js';
import { cn } from '../utils/cn.js';

const tab = 'flex min-h-14 flex-col items-center justify-center gap-0.5 text-xs font-semibold';
const tabClass = ({ isActive }) => cn(tab, isActive ? 'text-primary' : 'text-muted');

/** Phone-first shell. Cafe name and table come from the resolved QR session. */
export default function CustomerLayout() {
  const { slug } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const qrToken = searchParams.get('qr');

  // Keep the QR token for the first render only; store nothing else in the URL.
  const [initialQr] = useState(qrToken || null);

  useEffect(() => {
    if (qrToken) {
      const next = new URLSearchParams(searchParams);
      next.delete('qr');
      setSearchParams(next, { replace: true });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <CustomerProvider slug={slug} qrToken={initialQr}>
      <CustomerShell slug={slug} />
    </CustomerProvider>
  );
}

function CustomerShell({ slug }) {
  const { session, menu, cart, cartCount, cartTotal, updateQuantity, removeItem, placeOrder, status, isDemo } = useCustomer();
  const [cartOpen, setCartOpen] = useState(false);
  const [checkoutOpen, setCheckoutOpen] = useState(false);
  const [note, setNote] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState(null);
  const navigate = useNavigate();
  const base = `/menu/${encodeURIComponent(slug)}`;

  const cafeName = menu?.cafe?.name || session?.cafe?.name || slug;
  const tableName = menu?.table?.table_name || session?.table_name;

  const handleCheckout = async () => {
    setSubmitting(true);
    setSubmitError(null);
    try {
      await placeOrder(note);
      setCheckoutOpen(false);
      setCartOpen(false);
      setNote('');
      navigate(`${base}/status`, { replace: true });
    } catch (err) {
      setSubmitError(err.message || 'Pesanan gagal dibuat. Coba lagi.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto flex min-h-dvh max-w-3xl flex-col bg-canvas">
      <header className="flex items-center gap-3 bg-roast px-4 py-4 text-white">
        <span className="grid size-11 shrink-0 place-items-center rounded-full bg-white/15">
          <Coffee className="size-6" aria-hidden="true" />
        </span>
        <div className="min-w-0">
          <p className="truncate text-lg font-extrabold">{cafeName}</p>
          <p className="text-sm text-white/80">{tableName ? `Meja ${tableName}` : 'Pesan langsung dari meja'}</p>
        </div>
        {isDemo && (
          <span className="ml-auto shrink-0 rounded-full bg-gold px-2.5 py-1 text-xs font-bold text-forest">
            Data contoh
          </span>
        )}
      </header>

      <main className="flex-1 p-4">
        <Outlet />
      </main>

      <nav
        aria-label="Navigasi pelanggan"
        className="sticky bottom-0 grid grid-cols-3 border-t border-line bg-surface pb-[env(safe-area-inset-bottom)]"
      >
        <NavLink to={base} end className={tabClass}>
          <BookOpen className="size-5" aria-hidden="true" />
          Menu
        </NavLink>
        <button type="button" onClick={() => setCartOpen(true)} className={cn(tab, 'text-muted')}>
          <ShoppingBag className="size-5" aria-hidden="true" />
          Keranjang ({cartCount})
        </button>
        <NavLink to={`${base}/status`} className={tabClass}>
          <ClipboardList className="size-5" aria-hidden="true" />
          Status
        </NavLink>
      </nav>

      <Dialog open={cartOpen} onClose={() => setCartOpen(false)} title="Keranjang" placement="bottom">
        <CartSummary
          cart={cart}
          onUpdateQuantity={updateQuantity}
          onRemoveItem={removeItem}
          onCheckout={() => {
            setCartOpen(false);
            setCheckoutOpen(true);
          }}
          actionLabel={status === 'loading' ? 'Memuat…' : 'Lanjut ke konfirmasi'}
        />
      </Dialog>

      <Dialog open={checkoutOpen} onClose={() => setCheckoutOpen(false)} title="Konfirmasi Pesanan" placement="bottom">
        <div className="space-y-4">
          <div className="space-y-2">
            {cart.map((item, index) => (
              <div key={index} className="flex justify-between gap-3 text-sm">
                <span className="min-w-0">
                  <span className="font-semibold">{item.quantity}× {item.product.name}</span>
                  {item.selectedOptions?.length > 0 && (
                    <span className="block text-xs text-muted">
                      {item.selectedOptions.map((o) => o.value_name).filter(Boolean).join(', ')}
                    </span>
                  )}
                  {item.notes && <span className="block text-xs text-brown">Catatan: {item.notes}</span>}
                </span>
                <span className="shrink-0 font-semibold">{formatIDR(item.unitPrice * item.quantity)}</span>
              </div>
            ))}
          </div>

          <Textarea
            label="Catatan (opsional)"
            name="note"
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="Contoh: tanpa gula, es sedikit"
            maxLength={500}
          />

          <div className="flex justify-between border-t-2 border-dashed border-line pt-3 text-lg font-extrabold">
            <span>Total</span>
            <span className="text-primary">{formatIDR(cartTotal)}</span>
          </div>
          <p className="text-xs text-muted">
            Total akhir dihitung ulang oleh sistem setelah pesanan dikirim.
          </p>

          {submitError && (
            <p role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-600">
              {submitError}
            </p>
          )}

          <Button className="w-full" onClick={handleCheckout} disabled={submitting || cart.length === 0}>
            {submitting ? 'Mengirim pesanan…' : 'Kirim Pesanan'}
          </Button>
        </div>
      </Dialog>

      <AiChatWidget />
    </div>
  );
}
