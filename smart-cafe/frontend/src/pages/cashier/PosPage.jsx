import { ShoppingBag } from 'lucide-react';
import { useState } from 'react';
import CartSummary from '../../components/menu/CartSummary.jsx';
import CategoryNav from '../../components/menu/CategoryNav.jsx';
import ProductCard from '../../components/menu/ProductCard.jsx';
import Button from '../../components/ui/Button.jsx';
import Card from '../../components/ui/Card.jsx';
import Dialog from '../../components/ui/Dialog.jsx';
import { Input } from '../../components/ui/Field.jsx';

export default function PosPage() {
  const [cartOpen, setCartOpen] = useState(false);

  return (
    <div className="grid items-start gap-6 xl:grid-cols-[1fr_20rem]">
      <section className="min-w-0">
        <h1 className="mb-4 text-2xl font-extrabold tracking-tight">Buat pesanan</h1>
        <Input label="Cari produk" hideLabel type="search" placeholder="Cari produk" disabled className="mb-3 max-w-sm" />
        <CategoryNav />
        <p className="my-3 text-sm text-muted">Produk tampil setelah data menu tersambung.</p>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-[repeat(auto-fill,minmax(11rem,1fr))] sm:gap-4">
          {[0, 1, 2, 3, 4, 5, 6, 7].map((slot) => <ProductCard key={slot} />)}
        </div>
      </section>

      <aside aria-label="Ringkasan pesanan" className="sticky top-[5.5rem] hidden h-[calc(100dvh-7rem)] flex-col drop-shadow-sm xl:flex">
        <Card className="flex min-h-0 flex-1 flex-col rounded-b-none border-b-0 p-4">
          <h2 className="font-extrabold">Pesanan saat ini</h2>
          <div className="min-h-0 flex-1 overflow-y-auto">
            <CartSummary actionLabel="Proses pembayaran" />
          </div>
        </Card>
        <div className="receipt-edge" aria-hidden="true" />
      </aside>

      <Button className="sticky bottom-4 w-full xl:hidden" onClick={() => setCartOpen(true)}>
        <ShoppingBag className="size-5" aria-hidden="true" />
        Lihat pesanan (0)
      </Button>
      <Dialog open={cartOpen} onClose={() => setCartOpen(false)} title="Pesanan saat ini" placement="right">
        <CartSummary actionLabel="Proses pembayaran" />
      </Dialog>
    </div>
  );
}
