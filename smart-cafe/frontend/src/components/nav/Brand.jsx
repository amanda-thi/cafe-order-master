import { Coffee } from 'lucide-react';

export default function Brand() {
  return (
    <span className="flex items-center gap-2 text-lg font-extrabold tracking-tight">
      <span className="grid size-9 place-items-center rounded-xl bg-primary text-white">
        <Coffee className="size-5" aria-hidden="true" />
      </span>
      Suji Resto &amp; Cafe
    </span>
  );
}
