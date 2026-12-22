import { Menu } from 'lucide-react';
import { useState } from 'react';
import { Outlet, useLocation } from 'react-router';
import Brand from '../components/nav/Brand.jsx';
import SidebarNav from '../components/nav/SidebarNav.jsx';
import Badge from '../components/ui/Badge.jsx';
import Dialog from '../components/ui/Dialog.jsx';
import { useSession } from '../hooks/useSession.js';

/** Shared shell for staff areas: fixed sidebar on desktop, drawer on smaller screens. */
export default function StaffLayout({ area, items }) {
  const [menuOpen, setMenuOpen] = useState(false);
  const session = useSession();
  const { pathname } = useLocation();
  const current = items.find((item) => pathname.startsWith(item.to));
  const close = () => setMenuOpen(false);

  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[15rem_1fr]">
      <a href="#content" className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-20 focus:rounded-lg focus:bg-surface focus:p-3">
        Lewati ke konten
      </a>
      <aside className="sticky top-0 hidden h-dvh flex-col border-r border-line bg-surface p-4 lg:flex">
        <div className="mb-8"><Brand /></div>
        <div className="min-h-0 flex-1 overflow-y-auto">
          <SidebarNav items={items} label={`Navigasi ${area}`} />
        </div>
      </aside>

      <div className="flex min-w-0 flex-col">
        <header className="sticky top-0 z-10 flex h-16 items-center gap-3 border-b border-line bg-surface px-4 lg:px-6">
          <button type="button" onClick={() => setMenuOpen(true)} aria-label="Buka navigasi" className="grid size-11 place-items-center rounded-xl border border-line lg:hidden">
            <Menu className="size-5" />
          </button>
          <p className="truncate font-bold">
            {area}
            {current && <span className="hidden font-medium text-muted sm:inline"> / {current.label}</span>}
          </p>
          {!session && (
            <span className="ml-auto shrink-0"><Badge tone="warning">Pratinjau tanpa login</Badge></span>
          )}
        </header>
        <main id="content" className="flex-1 p-4 lg:p-6">
          <Outlet />
        </main>
      </div>

      <Dialog open={menuOpen} onClose={close} title="Menu" placement="left">
        <SidebarNav items={items} label={`Navigasi ${area}`} onNavigate={close} />
      </Dialog>
    </div>
  );
}
