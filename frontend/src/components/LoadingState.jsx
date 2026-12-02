import { Loader2 } from "lucide-react";

export default function LoadingState({ message = "Loading data..." }) {
  return (
    <div
      role="status"
      aria-live="polite"
      className="flex flex-col items-center justify-center py-12 text-slate-500"
    >
      <Loader2 className="h-8 w-8 animate-spin text-indigo-600" aria-hidden="true" />
      <p className="mt-3 text-sm font-medium">{message}</p>
    </div>
  );
}
