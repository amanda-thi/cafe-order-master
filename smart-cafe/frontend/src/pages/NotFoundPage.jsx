import { SearchX } from 'lucide-react';
import { Link } from 'react-router';
import { EmptyState } from '../components/ui/States.jsx';

export default function NotFoundPage() {
  return (
    <main className="grid min-h-dvh place-items-center">
      <EmptyState
        icon={SearchX}
        title="Halaman tidak ditemukan"
        description="Periksa alamatnya, atau pindai ulang kode QR di meja."
        action={<Link to="/login" className="font-semibold text-primary underline">Masuk sebagai staf</Link>}
      />
    </main>
  );
}
