import { BarChart3 } from 'lucide-react';
import Card from '../../components/ui/Card.jsx';
import PageHeader from '../../components/ui/PageHeader.jsx';
import { EmptyState } from '../../components/ui/States.jsx';

const metrics = ['Penjualan hari ini', 'Jumlah pesanan', 'Pesanan aktif', 'Stok menipis'];

export default function OverviewPage() {
  return (
    <>
      <PageHeader title="Ringkasan" description="Kondisi cafe hari ini." />
      <dl className="grid grid-cols-2 gap-px overflow-hidden rounded-2xl border border-line bg-line lg:grid-cols-4">
        {metrics.map((metric) => (
          <div key={metric} className="bg-surface p-4">
            <dt className="text-sm text-muted">{metric}</dt>
            <dd className="mt-2 text-2xl font-extrabold">
              <span aria-hidden="true">—</span>
              <span className="sr-only">Belum ada data</span>
            </dd>
          </div>
        ))}
      </dl>
      <div className="mt-4 grid gap-4 lg:grid-cols-[2fr_1fr]">
        <Card>
          <h2 className="border-b border-line p-4 font-bold">Tren penjualan</h2>
          <EmptyState icon={BarChart3} title="Belum ada data penjualan" />
        </Card>
        <Card>
          <h2 className="border-b border-line p-4 font-bold">Produk terlaris</h2>
          <EmptyState title="Belum ada data produk" />
        </Card>
      </div>
    </>
  );
}
