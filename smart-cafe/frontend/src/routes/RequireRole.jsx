import { Navigate, Outlet, useLocation, useNavigate } from 'react-router';
import { ShieldAlert } from 'lucide-react';
import Button from '../components/ui/Button.jsx';
import { EmptyState } from '../components/ui/States.jsx';
import { useSession } from '../hooks/useSession.jsx';
import { previewAllowed } from '../utils/previewAllowed.js';

/**
 * UI guard only. The backend must enforce roles and cafe membership on every request.
 * In dev preview (no backend session) placeholder pages remain reachable for layout work.
 */
export default function RequireRole({ roles }) {
  const { session, logout } = useSession();
  const { pathname } = useLocation();
  const navigate = useNavigate();

  if (session) {
    if (roles.includes(session.role)) return <Outlet />;

    // Authenticated but wrong area for this role.
    if (session.role === 'ADMIN') return <Navigate to="/admin" replace />;
    if (session.role === 'CASHIER') return <Navigate to="/cashier" replace />;

    // Authenticated but no active cafe membership at all.
    return (
      <main className="grid min-h-dvh place-items-center p-4">
        <EmptyState
          icon={ShieldAlert}
          title="Belum ada akses kafe"
          description="Akun Anda belum terdaftar sebagai staf di kafe mana pun. Hubungi admin kafe."
          action={
            <Button
              variant="secondary"
              onClick={async () => {
                await logout();
                navigate('/login', { replace: true });
              }}
            >
              Keluar
            </Button>
          }
        />
      </main>
    );
  }

  if (previewAllowed) {
    return <Outlet />;
  }

  return <Navigate to="/login" replace state={{ from: pathname }} />;
}
