"use client";

import { useState } from "react";
import clsx from "clsx";
import type { ExtractedField } from "@/lib/api";

interface FieldReviewRowProps {
  field: ExtractedField;
  onSave: (fieldId: string, value: string) => void;
}

export function FieldReviewRow({ field, onSave }: FieldReviewRowProps) {
  const effectiveValue = field.corrected_value ?? field.field_value ?? "";
  const [value, setValue] = useState(effectiveValue);
  const lowConfidence = (field.confidence_score ?? 0) < 0.75;

  return (
    <div
      className={clsx(
        "rounded-lg border p-4",
        lowConfidence ? "border-amber-300 bg-amber-50" : "border-slate-200 bg-white"
      )}
    >
      <div className="flex items-start justify-between gap-4">
        <div className="flex-1">
          <label className="text-xs font-semibold uppercase tracking-wide text-slate-500">
            {field.field_name.replace(/_/g, " ")}
          </label>
          <input
            type="text"
            value={value}
            onChange={(e) => setValue(e.target.value)}
            onBlur={() => {
              if (value !== effectiveValue) onSave(field.id, value);
            }}
            className="mt-1 w-full rounded border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
          />
          {field.raw_text_snippet && (
            <p className="mt-2 rounded bg-slate-100 p-2 font-mono text-xs text-slate-600">
              Source (p.{field.page_number ?? "?"}): {field.raw_text_snippet.slice(0, 200)}
            </p>
          )}
        </div>
        <div className="text-right">
          <span
            className={clsx(
              "inline-block rounded-full px-2 py-0.5 text-xs font-medium",
              lowConfidence ? "bg-amber-200 text-amber-800" : "bg-green-100 text-green-800"
            )}
          >
            {field.confidence_score != null ? `${Math.round(field.confidence_score * 100)}%` : "—"}
          </span>
          {field.verified_by_user && (
            <p className="mt-1 text-xs text-green-600">Verified</p>
          )}
        </div>
      </div>
    </div>
  );
}
