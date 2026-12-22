import { cn } from '../../utils/cn.js';

/** Category chips. Without data, shows "Semua" plus empty slots. */
export default function CategoryNav({ categories = [], activeId = 'all', onSelect }) {
  const items = [{ id: 'all', name: 'Semua' }, ...categories];
  return (
    <nav aria-label="Kategori menu" className="flex gap-2 overflow-x-auto py-1">
      {items.map((category) => (
        <button
          key={category.id}
          type="button"
          aria-pressed={category.id === activeId}
          onClick={() => onSelect?.(category.id)}
          className={cn(
            'min-h-11 shrink-0 rounded-full border px-5 text-sm font-semibold',
            category.id === activeId ? 'border-primary bg-primary-soft text-primary' : 'border-line bg-surface text-muted',
          )}
        >
          {category.name}
        </button>
      ))}
      {categories.length === 0 &&
        [0, 1, 2].map((slot) => <span key={slot} aria-hidden="true" className="h-11 w-24 shrink-0 rounded-full border border-dashed border-line" />)}
    </nav>
  );
}
