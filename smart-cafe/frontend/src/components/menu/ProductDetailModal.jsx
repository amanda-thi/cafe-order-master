import { useEffect, useState } from 'react';
import { formatIDR } from '../../utils/formatIDR.js';
import Button from '../ui/Button.jsx';
import Dialog from '../ui/Dialog.jsx';

/**
 * Product customization sheet (mobile bottom sheet on phones).
 * Works on the normalized product model from useCustomer():
 * { id, name, description, imageUrl, price, options: [{ id, name, required, values: [{ id, label, priceDelta, available }] }] }
 */
export default function ProductDetailModal({ product, open, onClose, onAddToCart }) {
  const [selected, setSelected] = useState({});
  const [quantity, setQuantity] = useState(1);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!open || !product) return;
    const initial = {};
    product.options.forEach((opt) => {
      const first = opt.values.find((v) => v.available);
      if (opt.required && first) initial[opt.id] = first.id;
    });
    setSelected(initial);
    setQuantity(1);
    setError(null);
  }, [open, product]);

  if (!product) return null;

  const optionDelta = product.options.reduce((acc, opt) => {
    const value = opt.values.find((v) => v.id === selected[opt.id]);
    return acc + (value ? value.priceDelta : 0);
  }, 0);
  const unitPrice = product.price + optionDelta;
  const lineTotal = unitPrice * quantity;

  const handleAdd = () => {
    for (const opt of product.options) {
      if (opt.required && !selected[opt.id]) {
        setError(`Pilih "${opt.name}" terlebih dahulu.`);
        return;
      }
    }
    const selectedOptions = Object.entries(selected).map(([optionId, valueId]) => {
      const opt = product.options.find((o) => o.id === optionId);
      const val = opt.values.find((v) => v.id === valueId);
      return {
        option_id: optionId,
        value_id: valueId,
        option_name: opt.name,
        value_name: val.label,
        price_delta: val.priceDelta,
      };
    });
    onAddToCart({ product, quantity, selectedOptions, unitPrice, lineTotal });
    onClose();
  };

  return (
    <Dialog open={open} onClose={onClose} title={product.name} placement="bottom">
      <div className="space-y-4">
        {product.imageUrl && (
          <img src={product.imageUrl} alt={product.name} className="h-44 w-full rounded-xl object-cover" />
        )}
        {product.description && <p className="text-sm text-muted">{product.description}</p>}
        <p className="text-lg font-extrabold text-primary">{formatIDR(product.price)}</p>

        {product.options.map((opt) => (
          <div key={opt.id} className="border-t border-line pt-3">
            <div className="mb-2 flex items-center justify-between">
              <span className="text-sm font-bold">{opt.name}</span>
              {opt.required && <span className="text-xs font-semibold text-primary">Wajib</span>}
            </div>
            <div className="grid grid-cols-2 gap-2">
              {opt.values.map((val) => {
                const isSelected = selected[opt.id] === val.id;
                return (
                  <button
                    key={val.id}
                    type="button"
                    disabled={!val.available}
                    aria-pressed={isSelected}
                    onClick={() => setSelected((prev) => ({ ...prev, [opt.id]: val.id }))}
                    className={`rounded-xl border p-3 text-left text-sm transition-colors ${
                      isSelected
                        ? 'border-primary bg-primary-soft font-bold text-primary'
                        : 'border-line bg-surface text-ink hover:bg-canvas'
                    } ${!val.available ? 'cursor-not-allowed opacity-50' : ''}`}
                  >
                    <div>{val.label}</div>
                    {val.priceDelta > 0 && (
                      <div className="mt-0.5 text-xs text-muted">+{formatIDR(val.priceDelta)}</div>
                    )}
                  </button>
                );
              })}
            </div>
          </div>
        ))}

        <div className="flex items-center justify-between border-t border-line pt-4">
          <span className="font-bold">Jumlah</span>
          <div className="flex items-center gap-3">
            <Button variant="secondary" className="size-10 rounded-full p-0" onClick={() => setQuantity(Math.max(1, quantity - 1))} aria-label="Kurangi jumlah">
              −
            </Button>
            <span className="w-6 text-center text-lg font-extrabold">{quantity}</span>
            <Button variant="secondary" className="size-10 rounded-full p-0" onClick={() => setQuantity(quantity + 1)} aria-label="Tambah jumlah">
              +
            </Button>
          </div>
        </div>

        {error && <p role="alert" className="text-sm font-semibold text-red-600">{error}</p>}

        <Button className="w-full" onClick={handleAdd}>
          Tambah ke Keranjang · {formatIDR(lineTotal)}
        </Button>
      </div>
    </Dialog>
  );
}
