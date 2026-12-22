import { useMemo, useState } from 'react';
import { ShoppingBag } from 'lucide-react';
import CategoryNav from '../../components/menu/CategoryNav.jsx';
import ProductCard from '../../components/menu/ProductCard.jsx';
import ProductDetailModal from '../../components/menu/ProductDetailModal.jsx';
import { ErrorState, EmptyState, Loading } from '../../components/ui/States.jsx';
import { useCustomer } from '../../hooks/useCustomer.jsx';

export default function MenuPage() {
  const { menu, status, error, addToCart, reload } = useCustomer();
  const [activeCategory, setActiveCategory] = useState('all');
  const [selectedProduct, setSelectedProduct] = useState(null);

  const products = useMemo(() => {
    if (!menu) return [];
    if (activeCategory === 'all') return menu.products;
    return menu.products.filter((p) => p.categoryId === activeCategory);
  }, [menu, activeCategory]);

  if (status === 'loading' || status === 'idle') {
    return <Loading label="Memuat menu…" />;
  }

  if (status === 'error') {
    return (
      <ErrorState
        title="Menu tidak dapat dimuat"
        description={error?.message || 'Periksa koneksi lalu coba lagi.'}
        onRetry={reload}
      />
    );
  }

  const availableCategories = menu.categories.filter((c) =>
    menu.products.some((p) => p.categoryId === c.id),
  );

  return (
    <>
      {menu.table && (
        <p className="mb-1 text-sm text-muted">Anda memesan untuk meja {menu.table.table_name}.</p>
      )}
      <h1 className="mb-1 text-xl font-extrabold">Menu</h1>
      <p className="mb-2 text-sm text-muted">Ketuk produk untuk memilih opsi dan menambah ke keranjang.</p>

      <CategoryNav
        categories={availableCategories}
        activeId={activeCategory}
        onSelect={setActiveCategory}
      />

      {products.length === 0 ? (
        <EmptyState
          icon={ShoppingBag}
          title="Belum ada produk"
          description="Menu untuk kategori ini belum tersedia."
        />
      ) : (
        <div className="mt-3 grid gap-3 sm:grid-cols-2">
          {products.map((product) => (
            <ProductCard
              key={product.id}
              product={product}
              layout="row"
              onAdd={() => setSelectedProduct(product)}
            />
          ))}
        </div>
      )}

      <ProductDetailModal
        product={selectedProduct}
        open={Boolean(selectedProduct)}
        onClose={() => setSelectedProduct(null)}
        onAddToCart={addToCart}
      />
    </>
  );
}
