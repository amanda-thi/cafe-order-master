import { Link } from 'react-router';
import Brand from '../components/nav/Brand.jsx';
import Button from '../components/ui/Button.jsx';
import Card from '../components/ui/Card.jsx';
import { Input } from '../components/ui/Field.jsx';
import { previewAllowed } from '../utils/previewAllowed.js';

export default function LoginPage() {
  return (
    <main className="grid min-h-dvh place-items-center p-4">
      <Card className="w-full max-w-sm p-6">
        <Brand />
        <h1 className="mt-6 text-2xl font-extrabold tracking-tight">Masuk staf</h1>
        <p className="mt-1 text-sm text-muted">Login aktif setelah backend autentikasi tersambung.</p>
        <form className="mt-6 space-y-4" onSubmit={(event) => event.preventDefault()}>
          <Input label="Email" type="email" name="email" autoComplete="username" />
          <Input label="Kata sandi" type="password" name="password" autoComplete="current-password" />
          <Button type="submit" className="w-full" disabled>Masuk</Button>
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
