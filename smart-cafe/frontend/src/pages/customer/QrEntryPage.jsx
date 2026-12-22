import { useCallback, useEffect, useState } from 'react';
import { QrCode } from 'lucide-react';
import { useNavigate, useParams } from 'react-router';
import { ErrorState, Loading } from '../../components/ui/States.jsx';
import { apiRequest } from '../../services/apiClient.js';

/**
 * Entry point encoded in the table QR code: /qr/{public_token}
 * Resolves cafe + table server-side, stores the opaque session token, then
 * hands off to the menu page for that cafe slug.
 */
export default function QrEntryPage() {
  const { token } = useParams();
  const navigate = useNavigate();
  const [error, setError] = useState(null);

  const resolve = useCallback(async () => {
    setError(null);
    try {
      const data = await apiRequest(`/public/qr/${encodeURIComponent(token)}`, { auth: false });
      const stored = {
        session_token: data.session_token,
        cafe: data.cafe,
        table_id: data.table_id,
        table_name: data.table_name,
        expires_at: data.expires_at,
      };
      localStorage.setItem(`smart_cafe_customer_session_${data.cafe.slug}`, JSON.stringify(stored));
      navigate(`/menu/${encodeURIComponent(data.cafe.slug)}`, { replace: true });
    } catch (err) {
      setError(err);
    }
  }, [token, navigate]);

  useEffect(() => {
    resolve();
  }, [resolve]);

  if (error) {
    return (
      <main className="grid min-h-dvh place-items-center p-4">
        <ErrorState
          title="QR tidak valid"
          description={error.message || 'Kode QR meja tidak dikenali atau sudah tidak aktif. Minta bantuan staf.'}
          onRetry={resolve}
        />
      </main>
    );
  }

  return (
    <main className="grid min-h-dvh place-items-center p-4">
      <div className="text-center">
        <span className="mx-auto grid size-14 place-items-center rounded-2xl bg-primary-soft text-primary">
          <QrCode className="size-7" aria-hidden="true" />
        </span>
        <Loading label="Menghubungkan ke meja Anda…" />
      </div>
    </main>
  );
}
