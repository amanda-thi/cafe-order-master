import { ShoppingBag, Trash2 } from 'lucide-react';
import { formatIDR } from '../../utils/formatIDR.js';
import Button from '../ui/Button.jsx';
import { EmptyState } from '../ui/States.jsx';

export default function CartSummary({
  cart = [],
  onUpdateQuantity,
  onRemoveItem,
  onCheckout,
  actionLabel,
}) {
  const subtotal = cart.reduce((acc, item) => acc + item.lineTotal, 0);

  if (cart.length === 0) {
    return (
      <div className="flex h-full flex-col">
        <div className="flex flex-1 items-center justify-center">
          <EmptyState icon={ShoppingBag} title="Belum ada item" description="Item yang dipilih akan tampil di sini." />
        </div>
        <div className="border-t-2 border-dashed border-line pt-4">
          <div className="mb-3 flex justify-between font-extrabold">
            <span>Total</span>
            <span>{formatIDR(0)}</span>
          </div>
          <Button className="w-full" disabled>
            {actionLabel}
          </Button>
        </div>
      </div>
    );
  }

  return (
    <div className="flex h-full flex-col">
      <div className="flex-1 space-y-4 overflow-y-auto pr-1">
        {cart.map((item, index) => (
          <div key={index} className="flex items-center justify-between border-b border-line pb-3">
            <div className="min-w-0 flex-1 pr-3">
              <p className="font-bold truncate">{item.product.name}</p>
              {item.selectedOptions?.length > 0 && (
                <p className="text-xs text-muted truncate">
                  {item.selectedOptions.map(opt => opt.value_name || opt.value_id).join(', ')}
                </p>
              )}
              {item.notes && <p className="text-xs text-brown truncate">Catatan: {item.notes}</p>}
              <p className="text-sm font-semibold text-primary mt-1">{formatIDR(item.lineTotal)}</p>
            </div>
            <div className="flex items-center gap-2 shrink-0">
              <div className="flex items-center gap-1.5 bg-canvas rounded-lg p-1 border border-line">
                <button
                  type="button"
                  className="size-7 rounded bg-surface grid place-items-center font-bold text-sm shadow-sm"
                  onClick={() => onUpdateQuantity(index, item.quantity - 1)}
                >
                  -
                </button>
                <span className="w-6 text-center text-sm font-bold">{item.quantity}</span>
                <button
                  type="button"
                  className="size-7 rounded bg-surface grid place-items-center font-bold text-sm shadow-sm"
                  onClick={() => onUpdateQuantity(index, item.quantity + 1)}
                >
                  +
                </button>
              </div>
              <button
                type="button"
                className="text-muted hover:text-red-600 p-1"
                onClick={() => onRemoveItem(index)}
              >
                <Trash2 className="size-4" />
              </button>
            </div>
          </div>
        ))}
      </div>

      <div className="border-t-2 border-dashed border-line pt-4 mt-2">
        <div className="mb-3 flex justify-between font-extrabold text-lg">
          <span>Total</span>
          <span className="text-primary">{formatIDR(subtotal)}</span>
        </div>
        <Button className="w-full" onClick={onCheckout}>
          {actionLabel}
        </Button>
      </div>
    </div>
  );
}
