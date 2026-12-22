import { cn } from '../../utils/cn.js';

const tones = {
  neutral: 'bg-slate-100 text-slate-700',
  info: 'bg-primary-soft text-primary-strong',
  success: 'bg-emerald-50 text-emerald-800',
  warning: 'bg-amber-50 text-amber-800',
  danger: 'bg-red-50 text-red-700',
};

export default function Badge({ tone = 'neutral', icon: Icon, children }) {
  return (
    <span className={cn('inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-xs font-semibold', tones[tone])}>
      {Icon && <Icon className="size-3.5" aria-hidden="true" />}
      {children}
    </span>
  );
}
