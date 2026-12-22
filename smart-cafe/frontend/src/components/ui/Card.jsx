import { cn } from '../../utils/cn.js';

export default function Card({ className, ...props }) {
  return <section className={cn('rounded-2xl border border-line bg-surface', className)} {...props} />;
}
