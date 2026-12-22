import { CircleAlert, Inbox, LoaderCircle } from 'lucide-react';
import Button from './Button.jsx';

export function Loading({ label = 'Memuat…' }) {
  return (
    <div role="status" className="flex items-center justify-center gap-2 p-8 text-sm text-muted">
      <LoaderCircle className="size-5 animate-spin motion-reduce:animate-none" aria-hidden="true" />
      {label}
    </div>
  );
}

export function EmptyState({ icon: Icon = Inbox, title, description, action }) {
  return (
    <div className="flex flex-col items-center px-4 py-10 text-center">
      <span className="grid size-12 place-items-center rounded-full bg-roast-soft text-roast">
        <Icon className="size-6" aria-hidden="true" />
      </span>
      <p className="mt-3 font-bold">{title}</p>
      {description && <p className="mt-1 max-w-sm text-sm text-muted">{description}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function ErrorState({ title = 'Data tidak dapat dimuat', description, onRetry }) {
  return (
    <div role="alert">
      <EmptyState
        icon={CircleAlert}
        title={title}
        description={description}
        action={onRetry && <Button variant="secondary" onClick={onRetry}>Coba lagi</Button>}
      />
    </div>
  );
}
