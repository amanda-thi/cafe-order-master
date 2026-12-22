import { RefreshCw, ShoppingBag } from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router';
import CartSummary from '../../components/menu/CartSummary.jsx';
import CategoryNav from '../../components/menu/CategoryNav.jsx';
import ProductCard from '../../components/menu/ProductCard.jsx';
import ProductDetailModal from '../../components/menu/ProductDetailModal.jsx';
import Button from '../../components/ui/Button.jsx';
import Card from '../../components/ui/Card.jsx';
import Dialog from '../../components/ui/Dialog.jsx';
import { Input, Select, Textarea } from '../../components/ui/Field.jsx';
import { EmptyState, ErrorState, Loading } from '../../components/ui/States.jsx';
import { buildDemoMenu } from '../../data/demoMenu.js';
import { errorMessage } from '../../hooks/useApi.js';
import { cartLineKey } from '../../hooks/useCustomer.jsx';
import { useSession } from '../../hooks/useSession.jsx';
import { apiRequest } from '../../services/apiClient.js';
import { formatIDR } from '../../utils/formatIDR.js';
import { normalizeMenu } from '../../utils/normalizeMenu.js';

/**
 * Cashier point of sale: real menu via the public menu endpoint, tables via
 * /cashier/tables, and manual orders via POST /cashier/orders. In dev, without
 * a reachable backend (or in unauthenticated preview), the demo menu is shown
 * read-only with a "Data contoh" badge.
 */
export default function PosPage() {
  const { session } = useSession();
  const navigate = useNavigate();
  const slug = session?.activeCafe?.cafe_slug;

  const [menu, setMenu] = useState(null);
  const [tables, setTables] = useState([]);
  const [loadStatus, setLoadStatus] = useState('loading'); // loading | ready | error
  const [loadError, setLoadError] = useState(null);
  const [isDemo, setIsDemo] = useState(false);
  const [reloadTick, setReloadTick] = useState(0);

  const [activeCategory, setActiveCategory] = useState('all');
  const [query, setQuery] = useState('');
  const [cart, setCart] = useState([]);
  const [cartOpen, setCartOpen] = useState(false);
  const [selectedProduct, setSelectedProduct] = useState(null);
  const [checkoutOpen, setCheckoutOpen] = useState(false);
  const [tableId, setTableId] = useState('');
  const [orderNote, setOrderNote] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [checkoutError, setCheckoutError] = useState(null);
  const [demoNotice, setDemoNotice] = useState(false);

  useEffect(() => {
    setCart([]);
  }, [slug]);

  useEffect(() => {
    let cancelled = false;

    const useDemoData = () => {
      setMenu(normalizeMenu(buildDemoMenu()));
      setTables([]);
      setIsDemo(true);
      setLoadStatus('ready');
    };

    const load = async () => {
      setLoadStatus('loading');
      setLoadError(null);
      if (!slug || !session) {
        if (import.meta.env.DEV) {
          useDemoData();
          return;
        }
        setLoadError(new Error('Sesi cafe aktif tidak ditemukan. Silakan login kembali.'));
        setLoadStatus('error');
        return;
      }
      try {
        const [menuData, tableData] = await Promise.all([
          apiRequest(`/public/cafes/${encodeURIComponent(slug)}/menu`, { auth: false }),
          apiRequest('/cashier/tables'),
        ]);
        if (cancelled) return;
        const normalized = normalizeMenu(menuData);
        // Products with zero stock stay listed by the public API but cannot be ordered.
        normalized.products = normalized.products.map((product) => ({
          ...product,
          isAvailable: product.isAvailable && (product.stockQuantity == null || product.stockQuantity > 0),
        }));
        setMenu(normalized);
        setTables(tableData || []);
        setIsDemo(false);
        setLoadStatus('ready');
      } catch (err) {
        if (cancelled) return;
        // Dev preview fallback when the backend is unreachable (Vite proxy reports 500).
        if (import.meta.env.DEV && (!err.status || err.status >= 500)) {
          useDemoData();
          return;
        }
        setLoadError(err);
        setLoadStatus('error');
      }
    };

    load();
    return () => {
      cancelled = true;
    };
  }, [slug, session, reloadTick]);

  const categories = useMemo(
    () => (menu ? menu.categories.filter((c) => menu.products.some((p) => p.categoryId === c.id)) : []),
    [menu],
  );

  const products = useMemo(() => {
    if (!menu) return [];
    const needle = query.trim().toLowerCase();
    return menu.products.filter(
      (p) =>
        (activeCategory === 'all' || p.categoryId === activeCategory) &&
        (!needle || p.name.toLowerCase().includes(needle)),
    );
  }, [menu, activeCategory, query]);

  const addLine = (line) => {
    setCart((prev) => {
      const key = cartLineKey(line);
      if (prev.some((item) => cartLineKey(item) === key)) {
        return prev.map((item) =>
          cartLineKey(item) === key
            ? {
                ...item,
                quantity: item.quantity + line.quantity,
                lineTotal: item.unitPrice * (item.quantity + line.quantity),
              }
            : item,
        );
      }
      return [...prev, line];
    });
  };

  const updateQuantity = (index, quantity) => {
    setCart((prev) => {
      if (quantity < 1) return prev.filter((_, i) => i !== index);
      return prev.map((item, i) => (i === index ? { ...item, quantity, lineTotal: item.unitPrice * quantity } : item));
    });
  };

  const removeItem = (index) => setCart((prev) => prev.filter((_, i) => i !== index));

  const cartCount = cart.reduce((acc, item) => acc + item.quantity, 0);
  const cartTotal = cart.reduce((acc, item) => acc + item.unitPrice * item.quantity, 0);

  const startCheckout = () => {
    setCartOpen(false);
    if (isDemo) {
      setDemoNotice(true);
      return;
    }
    setCheckoutError(null);
    setCheckoutOpen(true);
  };

  const submitOrder = async (event) => {
    event.preventDefault();
    if (cart.length === 0) return;
    setSubmitting(true);
    setCheckoutError(null);
    try {
      const payload = {
        table_id: tableId || null,
        customer_note: orderNote.trim() || null,
        items: cart.map((item) => ({
          product_id: item.product.id,
          quantity: item.quantity,
          notes: item.notes || null,
          selected_options: (item.selectedOptions || []).map((option) => ({
            option_id: option.option_id,
            value_id: option.value_id,
          })),
        })),
      };
      const order = await apiRequest('/cashier/orders', { method: 'POST', body: JSON.stringify(payload) });
      setCart([]);
      setCheckoutOpen(false);
      setTableId('');
      setOrderNote('');
      navigate(`/cashier/orders/${order.id}`);
    } catch (err) {
      setCheckoutError(errorMessage(err, 'Pesanan gagal dibuat. Coba lagi.'));
    } finally {
      setSubmitting(false);
    }
  };

  if (loadStatus === 'loading' && !menu) return <Loading label="Memuat menu POS…" />;
  if (loadStatus === 'error') {
    return (
      <ErrorState
        title="Menu POS tidak dapat dimuat"
        description={errorMessage(loadError)}
        onRetry={() => setReloadTick((tick) => tick + 1)}
      />
    );
  }
  if (!menu) return null;

  const summary = (
    <CartSummary
      cart={cart}
      onUpdateQuantity={updateQuantity}
      onRemoveItem={removeItem}
      onCheckout={startCheckout}
      actionLabel="Proses pembayaran"
    />
  );

  return (
    <div className="grid items-start gap-6 xl:grid-cols-[1fr_20rem]">
      <section className="min-w-0">
        <div className="mb-4 flex flex-wrap items-center gap-2">
          <h1 className="text-2xl font-extrabold tracking-tight">Buat pesanan</h1>
          {isDemo ? (
            <span className="rounded-full bg-gold px-2.5 py-1 text-xs font-bold text-forest">Data contoh</span>
          ) : (
            <span className="rounded-full bg-primary-soft px-2.5 py-1 text-xs font-bold text-primary">
              {menu.cafe?.name || 'Cafe'}
            </span>
          )}
          <Button
            variant="secondary"
            className="ml-auto min-h-9 px-3"
            onClick={() => setReloadTick((tick) => tick + 1)}
            disabled={loadStatus === 'loading'}
          >
            <RefreshCw className="size-4" aria-hidden="true" /> Muat ulang menu
          </Button>
        </div>

        {isDemo && (
          <p className="mb-4 rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900">
            Mode pratinjau memakai menu contoh: backend belum terhubung atau Anda belum login. Login sebagai kasir/admin
            untuk membuat pesanan nyata.
          </p>
        )}

        <Input
          label="Cari produk"
          hideLabel
          type="search"
          placeholder="Cari produk"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          className="mb-3 max-w-sm"
        />
        <CategoryNav categories={categories} activeId={activeCategory} onSelect={setActiveCategory} />
        <p className="my-3 text-sm text-muted">
          {products.length} produk · {categories.length} kategori
        </p>

        {products.length === 0 ? (
          <EmptyState
            icon={ShoppingBag}
            title="Produk tidak ditemukan"
            description="Coba kata kunci lain atau pilih kategori lain."
            action={
              <Button
                variant="secondary"
                onClick={() => {
                  setQuery('');
                  setActiveCategory('all');
                }}
              >
                Reset filter
              </Button>
            }
          />
        ) : (
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-[repeat(auto-fill,minmax(11rem,1fr))] sm:gap-4">
            {products.map((product) => (
              <ProductCard key={product.id} product={product} onAdd={setSelectedProduct} />
            ))}
          </div>
        )}
      </section>

      <aside
        aria-label="Ringkasan pesanan"
        className="sticky top-[5.5rem] hidden h-[calc(100dvh-7rem)] flex-col drop-shadow-sm xl:flex"
      >
        <Card className="flex min-h-0 flex-1 flex-col rounded-b-none border-b-0 p-4">
          <h2 className="mb-2 font-extrabold">Pesanan saat ini</h2>
          <div className="min-h-0 flex-1 overflow-y-auto">{summary}</div>
        </Card>
        <div className="receipt-edge" aria-hidden="true" />
      </aside>

      <Button className="sticky bottom-4 w-full xl:hidden" onClick={() => setCartOpen(true)}>
        <ShoppingBag className="size-5" aria-hidden="true" />
        Lihat pesanan ({cartCount}) · {formatIDR(cartTotal)}
      </Button>

      <Dialog open={cartOpen} onClose={() => setCartOpen(false)} title="Pesanan saat ini" placement="right">
        {summary}
      </Dialog>

      <ProductDetailModal
        product={selectedProduct}
        open={Boolean(selectedProduct)}
        onClose={() => setSelectedProduct(null)}
        onAddToCart={addLine}
      />

      <Dialog
        open={checkoutOpen}
        onClose={submitting ? () => {} : () => setCheckoutOpen(false)}
        title="Konfirmasi pesanan kasir"
        placement="bottom"
      >
        <form className="space-y-4" onSubmit={submitOrder}>
          <div className="max-h-48 space-y-2 overflow-y-auto">
            {cart.map((item, index) => (
              <div key={index} className="flex justify-between gap-3 text-sm">
                <span className="min-w-0">
                  <span className="font-semibold">
                    {item.quantity}× {item.product.name}
                  </span>
                  {item.selectedOptions?.length > 0 && (
                    <span className="block text-xs text-muted">
                      {item.selectedOptions.map((o) => o.value_name).join(', ')}
                    </span>
                  )}
                  {item.notes && <span className="block text-xs text-brown">Catatan: {item.notes}</span>}
                </span>
                <span className="shrink-0 font-semibold">{formatIDR(item.lineTotal)}</span>
              </div>
            ))}
          </div>

          <Select label="Meja (opsional)" value={tableId} onChange={(e) => setTableId(e.target.value)}>
            <option value="">Tanpa meja (bawa pulang)</option>
            {tables.map((table) => (
              <option key={table.id} value={table.id}>
                Meja {table.table_name}
                {table.capacity ? ` · ${table.capacity} orang` : ''}
              </option>
            ))}
          </Select>
          {tables.length === 0 && (
            <p className="-mt-2 text-xs text-muted">
              Belum ada meja aktif di cafe ini. Pesanan akan dicatat tanpa meja.
            </p>
          )}

          <Textarea
            label="Catatan pesanan (opsional)"
            value={orderNote}
            onChange={(e) => setOrderNote(e.target.value)}
            maxLength={500}
            rows={2}
            placeholder="Contoh: dibungkus terpisah, tanpa es"
          />

          <div className="flex justify-between border-t-2 border-dashed border-line pt-3 text-lg font-extrabold">
            <span>Total</span>
            <span className="text-primary">{formatIDR(cartTotal)}</span>
          </div>
          <p className="text-xs text-muted">
            Total akhir dan ketersediaan stok divalidasi ulang oleh server saat pesanan dibuat.
          </p>

          {checkoutError && (
            <p role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
              {checkoutError}
            </p>
          )}

          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setCheckoutOpen(false)} disabled={submitting}>
              Batal
            </Button>
            <Button type="submit" disabled={submitting || cart.length === 0}>
              {submitting ? 'Mengirim pesanan…' : 'Kirim pesanan'}
            </Button>
          </div>
        </form>
      </Dialog>

      <Dialog open={demoNotice} onClose={() => setDemoNotice(false)} title="Mode data contoh">
        <div className="space-y-4">
          <p className="text-sm text-muted">
            Tampilan ini memakai data menu contoh sehingga pesanan tidak dapat dikirim. Login sebagai kasir atau admin
            dengan backend yang berjalan untuk membuat pesanan nyata, mencetak/menampilkan QR meja, dan menerima
            pembayaran.
          </p>
          <div className="flex justify-between border-t-2 border-dashed border-line pt-3 text-lg font-extrabold">
            <span>Total</span>
            <span className="text-primary">{formatIDR(cartTotal)}</span>
          </div>
          <Button className="w-full" onClick={() => setDemoNotice(false)}>
            Mengerti
          </Button>
        </div>
      </Dialog>
    </div>
  );
}
