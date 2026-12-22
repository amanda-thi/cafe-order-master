import { CreditCard, ShieldCheck } from 'lucide-react';
import { useState } from 'react';
import { Link, useParams } from 'react-router';
import Button from '../../components/ui/Button.jsx';
import Card from '../../components/ui/Card.jsx';
import { apiRequest } from '../../services/apiClient.js';

/**
 * Dev-only simulation of the mock payment gateway page. The backend refuses
 * mock providers in production, so this route only does something in dev/test.
 */
export default function MockPayPage() {
  const { externalPaymentId } = useParams();
  const [busy, setBusy] = useState(null);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);

  const settle = async (status) => {
    setBusy(status);
    setError(null);
    try {
      await apiRequest(`/dev/mock-payments/${encodeURIComponent(externalPaymentId)}/settle`, {
        method: 'POST',
        auth: false,
        body: JSON.stringify({ status }),
      });
      setResult(status);
    } catch (err) {
      setError(err?.message || 'Gagal memproses pembayaran uji.');
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="mx-auto flex min-h-dvh max-w-md flex-col justify-center bg-canvas p-4">
      <Card className="p-6">
        <div className="mb-4 flex items-center gap-3">
          <span className="grid size-11 shrink-0 place-items-center rounded-full bg-primary-soft text-primary">
            <CreditCard className="size-5" aria-hidden="true" />
          </span>
          <div>
            <h1 className="text-lg font-extrabold">Pembayaran Uji</h1>
            <p className="text-xs text-muted">Mock gateway · hanya untuk pengembangan</p>
          </div>
        </div>

        {result ? (
          <div className="space-y-4">
            <p
              role="status"
              className={`rounded-xl border p-3 text-sm ${
                result === 'PAID'
                  ? 'border-emerald-200 bg-emerald-50 text-emerald-900'
                  : 'border-amber-200 bg-amber-50 text-amber-900'
              }`}
            >
              {result === 'PAID'
                ? 'Simulasi pembayaran berhasil dikirim. Kembali ke halaman status pesanan untuk melihat pembaruan.'
                : 'Simulasi pembayaran gagal dikirim. Kembali ke halaman status untuk mencoba lagi.'}
            </p>
            <Link
              to="/"
              onClick={(event) => {
                if (window.history.length > 1) {
                  event.preventDefault();
                  window.history.back();
                }
              }}
              className="inline-flex min-h-11 w-full items-center justify-center rounded-xl bg-primary px-4 text-sm font-semibold text-white hover:bg-primary-strong"
            >
              Kembali ke status pesanan
            </Link>
          </div>
        ) : (
          <div className="space-y-4">
            <p className="flex items-start gap-2 rounded-xl bg-canvas p-3 text-xs text-muted">
              <ShieldCheck className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
              Halaman ini meniru gateway pembayaran. Tidak ada dana nyata yang ditarik. ID transaksi:{' '}
              <code className="break-all">{externalPaymentId}</code>
            </p>
            <Button className="w-full" onClick={() => settle('PAID')} disabled={Boolean(busy)}>
              {busy === 'PAID' ? 'Memproses…' : 'Bayar sekarang (simulasi berhasil)'}
            </Button>
            <Button variant="secondary" className="w-full" onClick={() => settle('FAILED')} disabled={Boolean(busy)}>
              {busy === 'FAILED' ? 'Memproses…' : 'Simulasikan pembayaran gagal'}
            </Button>
            {error && (
              <p role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
                {error}
              </p>
            )}
          </div>
        )}
      </Card>
    </div>
  );
}
