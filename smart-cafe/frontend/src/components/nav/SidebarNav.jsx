import { LogOut } from 'lucide-react';
import { Link, NavLink } from 'react-router';
import { cn } from '../../utils/cn.js';

export default function SidebarNav({ items, label, onNavigate }) {
  return (
    <div className="flex h-full flex-col">
      <nav aria-label={label} className="flex-1 space-y-1">
        {items.map(({ to, label: text, icon: Icon }) => (
          <NavLink
            key={to}
            to={to}
            onClick={onNavigate}
            className={({ isActive }) =>
              cn(
                'flex min-h-11 items-center gap-3 rounded-xl px-3 text-sm font-semibold',
                isActive ? 'bg-primary text-white' : 'text-muted hover:bg-canvas hover:text-ink',
              )
            }
          >
            <Icon className="size-5" aria-hidden="true" />
            {text}
          </NavLink>
        ))}
      </nav>
      <Link to="/login" onClick={onNavigate} className="mt-4 flex min-h-11 items-center gap-3 rounded-xl border-t border-line px-3 text-sm font-semibold text-muted hover:text-ink">
        <LogOut className="size-5" aria-hidden="true" />
        Ke halaman masuk
      </Link>
    </div>
  );
}
