import { useId } from 'react';
import { cn } from '../../utils/cn.js';

const control =
  'w-full rounded-xl border border-line bg-surface px-3 text-sm placeholder:text-muted disabled:bg-canvas disabled:text-muted aria-invalid:border-red-600';

function Field({ as: Control, label, hideLabel, error, className, controlClass, ...props }) {
  const id = useId();
  const errorId = `${id}-error`;
  return (
    <div className={className}>
      <label htmlFor={id} className={cn('mb-1.5 block text-sm font-semibold', hideLabel && 'sr-only')}>
        {label}
      </label>
      <Control
        id={id}
        className={cn(control, controlClass)}
        aria-invalid={error ? true : undefined}
        aria-describedby={error ? errorId : undefined}
        {...props}
      />
      {error && (
        <p id={errorId} className="mt-1 text-sm text-red-700">
          {error}
        </p>
      )}
    </div>
  );
}

export const Input = (props) => <Field as="input" controlClass="h-11" {...props} />;
export const Select = (props) => <Field as="select" controlClass="h-11" {...props} />;
export const Textarea = (props) => <Field as="textarea" controlClass="min-h-28 py-2" {...props} />;
