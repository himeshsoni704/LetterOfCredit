"use client";

import { Loader2 } from "lucide-react";

interface ProcessingStateProps {
  title?: string;
  message?: string;
}

export function ProcessingState({
  title = "Processing document",
  message = "Extracting fields with AI — this usually takes 15–30 seconds.",
}: ProcessingStateProps) {
  return (
    <div className="flex flex-col items-center justify-center rounded-xl border bg-white py-16">
      <Loader2 className="h-10 w-10 animate-spin text-brand-500" />
      <h2 className="mt-4 text-lg font-semibold text-brand-700">{title}</h2>
      <p className="mt-2 max-w-md text-center text-sm text-slate-500">{message}</p>
    </div>
  );
}
