import CategoryNav from '../../components/menu/CategoryNav.jsx';
import ProductCard from '../../components/menu/ProductCard.jsx';

export default function MenuPage() {
  return (
    <>
      <h1 className="mb-3 text-xl font-extrabold">Menu</h1>
      <CategoryNav />
      <p className="my-3 text-sm text-muted">Daftar menu belum tersedia.</p>
      <div className="grid gap-3 sm:grid-cols-2">
        {[0, 1, 2, 3].map((slot) => <ProductCard key={slot} layout="row" />)}
      </div>
    </>
  );
}
