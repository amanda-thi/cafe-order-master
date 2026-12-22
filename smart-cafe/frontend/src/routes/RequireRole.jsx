import { Navigate, Outlet } from 'react-router';
import { useSession } from '../hooks/useSession.js';
import { previewAllowed } from '../utils/previewAllowed.js';

/** UI guard only. The backend must enforce roles and cafe membership on every request. */
export default function RequireRole({ roles }) {
  const session = useSession();
  const allowed = session ? roles.includes(session.role) : previewAllowed;
  return allowed ? <Outlet /> : <Navigate to="/login" replace />;
}
