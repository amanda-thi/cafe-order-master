import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react';
import { apiRequest } from '../services/apiClient.js';

/**
 * Public customer store for the QR ordering flow.
 * The backend resolves the cafe/table from the QR token; the browser only
 * ever holds an opaque session token. Totals are display-only here and are
 * always recalculated by the backend on order creation.
 */

const CustomerContext = createContext(null);

const storageKey = (slug, suffix) => `smart_cafe_${suffix}_${slug}`;

function readJSON(key) {
  try {
    return JSON.parse(localStorage.getItem(key));
  } catch {
    return null;
  }
}

function writeJSON(key, value) {
  if (value == null) localStorage.removeItem(key);
  else localStorage.setItem(key, JSON.stringify(value));
}

/** Map API products/options to the UI model used by shared menu components. */
function normalizeMenu(data) {
  return {
    cafe: data.cafe,
    table: data.table,
    categories: (data.categories || []).map((c) => ({
      id: c.id,
      name: c.name,
      description: c.description,
      sortOrder: c.sort_order,
    })),
    products: (data.products || []).map((p) => ({
      id: p.id,
      categoryId: p.category_id,
      name: p.name,
      description: p.description,
      imageUrl: p.image_url,
      price: Number(p.price),
      stockQuantity: p.stock_quantity,
      isAvailable: Boolean(p.is_available),
      options: (p.options || []).map((o) => ({
        id: o.id,
        name: o.name,
        required: Boolean(o.is_required),
        minSelect: o.min_select,
        maxSelect: o.max_select,
        values: (o.values || []).map((v) => ({
          id: v.id,
          label: v.label,
          priceDelta: Number(v.price_delta),
          available: Boolean(v.is_available),
        })),
      })),
    })),
  };
}

export function cartLineKey(item) {
  const optionIds = [...(item.selectedOptions || [])]
    .map((o) => `${o.option_id}:${o.value_id}`)
    .sort()
    .join('|');
  return `${item.product.id}::${optionIds}`;
}

export function CustomerProvider({ slug, qrToken = null, children }) {
  const [session, setSession] = useState(() => readJSON(storageKey(slug, 'customer_session')));
  const [menu, setMenu] = useState(null);
  const [cart, setCart] = useState(() => readJSON(storageKey(slug, 'cart')) || []);
  const [status, setStatus] = useState('idle'); // idle | loading | ready | error
  const [error, setError] = useState(null);
  const initialised = useRef(false);

  useEffect(() => {
    writeJSON(storageKey(slug, 'cart'), cart);
  }, [cart, slug]);

  const persistSession = useCallback(
    (next) => {
      setSession(next);
      writeJSON(storageKey(slug, 'customer_session'), next);
    },
    [slug],
  );

  const startSession = useCallback(
    async (qrToken) => {
      const data = qrToken
        ? await apiRequest(`/public/qr/${encodeURIComponent(qrToken)}`, { auth: false })
        : await apiRequest('/public/sessions', {
            method: 'POST',
            auth: false,
            body: JSON.stringify({ slug }),
          });
      const next = {
        session_token: data.session_token,
        cafe: data.cafe,
        table_id: data.table_id,
        table_name: data.table_name,
        expires_at: data.expires_at,
      };
      persistSession(next);
      return next;
    },
    [slug, persistSession],
  );

  const fetchMenu = useCallback(
    async (token) =>
      apiRequest(`/public/sessions/${encodeURIComponent(token)}/menu`, { auth: false }),
    [],
  );

  const load = useCallback(
    async (qrToken) => {
      setStatus('loading');
      setError(null);
      try {
        let active = qrToken ? await startSession(qrToken) : session;
        if (!active?.session_token) active = await startSession(null);

        let data;
        try {
          data = await fetchMenu(active.session_token);
        } catch (err) {
          if (err.status === 401 || err.status === 404) {
            // Expired/invalid session: transparently start a new one.
            active = await startSession(null);
            data = await fetchMenu(active.session_token);
          } else {
            throw err;
          }
        }
        setMenu(normalizeMenu(data));
        setSession((prev) => ({
          ...prev,
          cafe: data.cafe,
          table_name: data.table?.table_name ?? prev?.table_name,
        }));
        setStatus('ready');
      } catch (err) {
        setError(err);
        setStatus('error');
      }
    },
    [session, startSession, fetchMenu],
  );

  useEffect(() => {
    if (initialised.current) return;
    initialised.current = true;
    load(qrToken);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const addToCart = useCallback((line) => {
    setCart((prev) => {
      const key = cartLineKey(line);
      if (prev.some((item) => cartLineKey(item) === key)) {
        return prev.map((item) =>
          cartLineKey(item) === key
            ? { ...item, quantity: item.quantity + line.quantity, lineTotal: item.unitPrice * (item.quantity + line.quantity) }
            : item,
        );
      }
      return [...prev, line];
    });
  }, []);

  const updateQuantity = useCallback((index, quantity) => {
    setCart((prev) => {
      if (quantity < 1) return prev.filter((_, i) => i !== index);
      return prev.map((item, i) =>
        i === index ? { ...item, quantity, lineTotal: item.unitPrice * quantity } : item,
      );
    });
  }, []);

  const removeItem = useCallback((index) => {
    setCart((prev) => prev.filter((_, i) => i !== index));
  }, []);

  const clearCart = useCallback(() => setCart([]), []);

  const placeOrder = useCallback(
    async (customerNote) => {
      const token = session?.session_token;
      if (!token) throw new Error('Sesi pesanan tidak ditemukan. Muat ulang halaman.');
      const payload = {
        customer_note: customerNote || null,
        items: cart.map((item) => ({
          product_id: item.product.id,
          quantity: item.quantity,
          selected_options: item.selectedOptions.map((o) => ({
            option_id: o.option_id,
            value_id: o.value_id,
          })),
        })),
      };
      const order = await apiRequest(`/public/sessions/${encodeURIComponent(token)}/orders`, {
        method: 'POST',
        auth: false,
        body: JSON.stringify(payload),
      });
      writeJSON(storageKey(slug, 'order'), order);
      clearCart();
      return order;
    },
    [session, cart, clearCart, slug],
  );

  const cartTotal = useMemo(
    () => cart.reduce((acc, item) => acc + item.unitPrice * item.quantity, 0),
    [cart],
  );
  const cartCount = useMemo(() => cart.reduce((acc, item) => acc + item.quantity, 0), [cart]);
  const reload = useCallback(() => load(), [load]);

  const value = {
    session,
    menu,
    cart,
    cartTotal,
    cartCount,
    status,
    error,
    addToCart,
    updateQuantity,
    removeItem,
    clearCart,
    placeOrder,
    reload,
  };

  return <CustomerContext.Provider value={value}>{children}</CustomerContext.Provider>;
}

export function useCustomer() {
  const ctx = useContext(CustomerContext);
  if (!ctx) throw new Error('useCustomer must be used within CustomerProvider');
  return ctx;
}

export function orderStorageKey(slug) {
  return storageKey(slug, 'order');
}
