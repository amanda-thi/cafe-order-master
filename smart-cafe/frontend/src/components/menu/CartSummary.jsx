import { ShoppingBag } from 'lucide-react';
import { formatIDR } from '../../utils/formatIDR.js';
import Button from '../ui/Button.jsx';
import { EmptyState } from '../ui/States.jsx';

/** Empty-state summary. Line items and totals arrive with the ordering phase. */
export default function CartSummary({ actionLabel }) {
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
