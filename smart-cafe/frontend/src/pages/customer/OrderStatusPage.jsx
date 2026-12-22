import { ClipboardList } from 'lucide-react';
import { EmptyState } from '../../components/ui/States.jsx';

export default function OrderStatusPage() {
  return (
    <>
      <h1 className="text-xl font-extrabold">Status pesanan</h1>
      <EmptyState icon={ClipboardList} title="Belum ada pesanan" description="Pantau pesananmu di sini setelah memesan." />
    </>
  );
}
