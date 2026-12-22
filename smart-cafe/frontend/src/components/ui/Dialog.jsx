import { X } from 'lucide-react';
import { useEffect, useId, useRef } from 'react';
import { cn } from '../../utils/cn.js';

const placements = {
  modal: 'm-auto w-[min(32rem,calc(100%-2rem))] rounded-2xl',
  wide: 'm-auto max-h-[92dvh] w-[min(60rem,calc(100%-2rem))] rounded-2xl',
  left: 'mr-auto h-dvh max-h-none w-72 max-w-[85%]',
  right: 'ml-auto h-dvh max-h-none w-96 max-w-[90%]',
  bottom: 'mt-auto mx-auto w-full max-w-xl max-h-[85dvh] rounded-t-2xl',
};

/** Modal or drawer on the native <dialog>: focus trapping and Escape come for free. */
export default function Dialog({ open, onClose, title, placement = 'modal', children }) {
  const ref = useRef(null);
  const titleId = useId();

  useEffect(() => {
    const dialog = ref.current;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }, [open]);

  return (
    <dialog
      ref={ref}
      aria-labelledby={titleId}
      onClose={onClose}
      onClick={(event) => event.target === ref.current && onClose()}
      className={cn('bg-surface p-0 text-ink backdrop:bg-ink/40', placements[placement])}
    >
      <div className="flex h-full flex-col">
        <div className="flex items-center justify-between border-b border-line px-4 py-2">
          <h2 id={titleId} className="font-bold">{title}</h2>
          <button type="button" onClick={onClose} aria-label="Tutup" className="grid size-11 place-items-center rounded-xl hover:bg-canvas">
            <X className="size-5" />
          </button>
        </div>
        <div className="flex-1 overflow-y-auto p-4">{children}</div>
      </div>
    </dialog>
  );
}
