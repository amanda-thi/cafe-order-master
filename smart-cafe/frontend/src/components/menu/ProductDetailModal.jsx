import { useEffect, useState } from 'react';
import { formatIDR } from '../../utils/formatIDR.js';
import Button from '../ui/Button.jsx';
import Dialog from '../ui/Dialog.jsx';
import { Textarea } from '../ui/Field.jsx';

/**
 * Product customization sheet (mobile bottom sheet on phones).
 * Works on the normalized product model from useCustomer():
 * { id, name, description, imageUrl, price, options: [{ id, name, optionType, required, minSelect, maxSelect, values: [{ id, label, priceDelta, available }] }] }
 */
export default function ProductDetailModal({ product, open, onClose, onAddToCart }) {
  const [selected, setSelected] = useState({}); // optionId -> valueId[] (always arrays)
  const [quantity, setQuantity] = useState(1);
  const [notes, setNotes] = useState('');
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!open || !product) return;
    const initial = {};
    product.options.forEach((opt) => {
      const first = opt.values.find((v) => v.available);
      if (opt.required && first) initial[opt.id] = [first.id];
    });
    setSelected(initial);
    setQuantity(1);
    setNotes('');
    setError(null);
  }, [open, product]);

  if (!product) return null;

  const isMultiple = (opt) => opt.optionType === 'MULTIPLE';
  const chosenFor = (opt) => selected[opt.id] || [];

  const toggleValue = (opt, valueId) => {
    setSelected((prev) => {
      const current = prev[opt.id] || [];
      if (!isMultiple(opt)) return { ...prev, [opt.id]: [valueId] };
      if (current.includes(valueId)) {
        return { ...prev, [opt.id]: current.filter((id) => id !== valueId) };
      }
      const max = Math.max(1, opt.maxSelect || 1);
      const next = current.length >= max ? [...current.slice(1), valueId] : [...current, valueId];
      return { ...prev, [opt.id]: next };
    });
  };

  const optionDelta = product.options.reduce((acc, opt) => {
    return (
      acc +
      opt.values
        .filter((v) => chosenFor(opt).includes(v.id))
        .reduce((sum, v) => sum + v.priceDelta, 0)
    );
  }, 0);
  const unitPrice = product.price + optionDelta;
  const lineTotal = unitPrice * quantity;

  const handleAdd = () => {
    for (const opt of product.options) {
      const count = chosenFor(opt).length;
      if (opt.required && count === 0) {
        setError(`Pilih "${opt.name}" terlebih dahulu.`);
        return;
      }
      if (isMultiple(opt) && opt.minSelect > 0 && count < opt.minSelect) {
        setError(`Pilih minimal ${opt.minSelect} pilihan untuk "${opt.name}".`);
        return;
      }
    }
    const selectedOptions = product.options.flatMap((opt) =>
      chosenFor(opt).map((valueId) => {
        const val = opt.values.find((v) => v.id === valueId);
        return {
          option_id: opt.id,
          value_id: valueId,
          option_name: opt.name,
          value_name: val.label,
          price_delta: val.priceDelta,
        };
      }),
    );
    const cleanNotes = notes.trim().slice(0, 200) || null;
    onAddToCart({ product, quantity, selectedOptions, unitPrice, lineTotal, notes: cleanNotes });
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

        {product.options.map((opt) => {
          const chosen = chosenFor(opt);
          const multiple = isMultiple(opt);
          return (
            <div key={opt.id} className="border-t border-line pt-3">
              <div className="mb-2 flex items-center justify-between gap-2">
                <span className="text-sm font-bold">{opt.name}</span>
                <span className="shrink-0 text-xs font-semibold text-primary">
                  {multiple
                    ? `Pilih ${opt.minSelect || 0}–${opt.maxSelect || 1}`
                    : opt.required
                      ? 'Wajib'
                      : 'Opsional'}
                </span>
              </div>
              <div className="grid grid-cols-2 gap-2">
                {opt.values.map((val) => {
                  const isSelected = chosen.includes(val.id);
                  return (
                    <button
                      key={val.id}
                      type="button"
                      disabled={!val.available}
                      aria-pressed={isSelected}
                      onClick={() => toggleValue(opt, val.id)}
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
          );
        })}

        <div className="border-t border-line pt-3">
          <Textarea
            label="Catatan item (opsional)"
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            placeholder="Contoh: tanpa gula, es sedikit"
            maxLength={200}
            rows={2}
          />
        </div>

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
