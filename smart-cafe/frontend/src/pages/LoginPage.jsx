import { useState } from 'react';
import { useNavigate, Link } from 'react-router';
import Brand from '../components/nav/Brand.jsx';
import Button from '../components/ui/Button.jsx';
import Card from '../components/ui/Card.jsx';
import { Input } from '../components/ui/Field.jsx';
import { useSession } from '../hooks/useSession.jsx';
import { previewAllowed } from '../utils/previewAllowed.js';

export default function LoginPage() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);
  const { login } = useSession();
  const navigate = useNavigate();

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const sess = await login(email, password);
      // Redirect based on role of active cafe
      if (sess.role === 'ADMIN') {
        navigate('/admin', { replace: true });
      } else {
        navigate('/cashier', { replace: true });
      }
    } catch (err) {
      setError(err.message || 'Gagal masuk. Periksa kembali email dan kata sandi.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <main className="grid min-h-dvh place-items-center p-4 bg-background">
      <Card className="w-full max-w-sm p-6">
        <Brand />
        <h1 className="mt-6 text-2xl font-extrabold tracking-tight">Masuk staf</h1>
        <p className="mt-1 text-sm text-muted">Gunakan akun staf terdaftar untuk mengakses POS atau Admin.</p>

        {error && (
          <div className="mt-4 rounded-lg bg-red-50 p-3 text-sm text-red-600 border border-red-200">
            {error}
          </div>
        )}

        <form className="mt-6 space-y-4" onSubmit={handleSubmit}>
          <Input
            label="Email"
            type="email"
            name="email"
            autoComplete="username"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
          />
          <Input
            label="Kata sandi"
            type="password"
            name="password"
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
          <Button type="submit" className="w-full" disabled={loading}>
            {loading ? 'Memproses...' : 'Masuk'}
          </Button>
        </form>

        {previewAllowed && (
          <p className="mt-6 flex gap-4 border-t border-line pt-4 text-sm font-semibold text-primary">
            <Link to="/cashier" className="underline">Pratinjau kasir</Link>
            <Link to="/admin" className="underline">Pratinjau admin</Link>
          </p>
        )}
      </Card>
    </main>
  );
}
