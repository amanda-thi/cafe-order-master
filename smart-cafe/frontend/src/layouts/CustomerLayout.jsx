import { BookOpen, ClipboardList, Coffee, ShoppingBag } from 'lucide-react';
import { useState } from 'react';
import { NavLink, Outlet, useParams } from 'react-router';
import CartSummary from '../components/menu/CartSummary.jsx';
import Dialog from '../components/ui/Dialog.jsx';
import { cn } from '../utils/cn.js';

const tab = 'flex min-h-14 flex-col items-center justify-center gap-0.5 text-xs font-semibold';
const tabClass = ({ isActive }) => cn(tab, isActive ? 'text-primary' : 'text-muted');

/** Phone-first shell. Cafe name and table come from the public API in the ordering phase. */
export default function CustomerLayout() {
  const { slug } = useParams();
  const [cartOpen, setCartOpen] = useState(false);
  const base = `/menu/${encodeURIComponent(slug)}`;

  return (
    <div className="mx-auto flex min-h-dvh max-w-3xl flex-col bg-canvas">
      <header className="flex items-center gap-3 bg-roast px-4 py-4 text-white">
        <span className="grid size-11 shrink-0 place-items-center rounded-full bg-white/15">
          <Coffee className="size-6" aria-hidden="true" />
        </span>
        <div className="min-w-0">
          <p className="truncate text-lg font-extrabold">{slug}</p>
          <p className="text-sm text-white/80">Meja belum terhubung</p>
        </div>
      </header>

      <main className="flex-1 p-4">
        <Outlet />
      </main>

      <nav aria-label="Navigasi pelanggan" className="sticky bottom-0 grid grid-cols-3 border-t border-line bg-surface pb-[env(safe-area-inset-bottom)]">
        <NavLink to={base} end className={tabClass}>
          <BookOpen className="size-5" aria-hidden="true" />
          Menu
        </NavLink>
        <button type="button" onClick={() => setCartOpen(true)} className={cn(tab, 'text-muted')}>
          <ShoppingBag className="size-5" aria-hidden="true" />
          Keranjang (0)
        </button>
        <NavLink to={`${base}/status`} className={tabClass}>
          <ClipboardList className="size-5" aria-hidden="true" />
          Status
        </NavLink>
      </nav>

      <Dialog open={cartOpen} onClose={() => setCartOpen(false)} title="Keranjang" placement="bottom">
        <CartSummary actionLabel="Lanjut ke pembayaran" />
      </Dialog>
    </div>
  );
}
