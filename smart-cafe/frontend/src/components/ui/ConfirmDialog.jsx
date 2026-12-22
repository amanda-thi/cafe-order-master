import Button from './Button.jsx';
import Dialog from './Dialog.jsx';

/** Small confirmation modal for destructive or irreversible staff actions. */
export default function ConfirmDialog({
  open,
  title,
  description,
  confirmLabel = 'Ya, lanjutkan',
  cancelLabel = 'Batal',
  tone = 'danger',
  loading = false,
  error = null,
  onConfirm,
  onClose,
}) {
  return (
    <Dialog open={open} onClose={loading ? () => {} : onClose} title={title}>
      <div className="space-y-4">
        {description && <p className="text-sm text-muted">{description}</p>}
        {error && (
          <p role="alert" className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700">
            {error}
          </p>
        )}
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={onClose} disabled={loading}>
            {cancelLabel}
          </Button>
          <Button
            onClick={onConfirm}
            disabled={loading}
            className={tone === 'danger' ? 'bg-red-700 hover:bg-red-800' : undefined}
          >
            {loading ? 'Memproses…' : confirmLabel}
          </Button>
        </div>
      </div>
    </Dialog>
  );
}
