import { Coffee, Plus } from 'lucide-react';
import { cn } from '../../utils/cn.js';
import { formatIDR } from '../../utils/formatIDR.js';

/**
 * layout: "tile" (POS grid) or "row" (phone menu).
 * Without `product` it renders an empty slot.
 */
export default function ProductCard({ product, layout = 'tile', onAdd }) {
  const row = layout === 'row';
  const available = Boolean(product?.isAvailable);

  return (
    <article
      aria-hidden={product ? undefined : true}
      className={cn('overflow-hidden rounded-2xl border bg-surface', product ? 'border-line' : 'border-dashed border-line', row && 'flex gap-3 p-3')}
    >
      <div className={cn('grid shrink-0 place-items-center bg-roast-soft text-roast/50', row ? 'size-24 rounded-xl' : 'aspect-[4/3]')}>
        {product?.imageUrl ? (
          <img src={product.imageUrl} alt={product.name} className="size-full object-cover" />
        ) : (
          <Coffee className="size-8" aria-hidden="true" />
        )}
      </div>
      <div className={cn('flex min-w-0 flex-1 flex-col', !row && 'p-3')}>
        {product ? (
          <>
            <h3 className="truncate font-bold">{product.name}</h3>
            {product.description && (
              <p className="line-clamp-2 text-sm text-muted">{product.description}</p>
            )}
          </>
        ) : (
          <>
            <span className="h-4 w-3/4 rounded bg-canvas" />
            <span className="mt-2 h-3 w-1/2 rounded bg-canvas" />
          </>
        )}
        <div className="mt-auto flex items-center justify-between gap-2 pt-3">
          {product ? (
            <span className="font-extrabold">{available ? formatIDR(product.price) : 'Habis'}</span>
          ) : (
            <span className="h-4 w-16 rounded bg-canvas" />
          )}
          <button
            type="button"
            disabled={!available || !onAdd}
            onClick={() => onAdd(product)}
            aria-label={product ? `Tambah ${product.name}` : 'Tambah'}
            className="grid size-11 place-items-center rounded-full bg-primary text-white disabled:bg-canvas disabled:text-muted"
          >
            <Plus className="size-5" />
          </button>
        </div>
      </div>
    </article>
  );
}
