"use client";

import { useParams, useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { FieldReviewRow } from "@/components/FieldReviewRow";
import { ProcessingState } from "@/components/ProcessingState";
import { api, type ExtractedField } from "@/lib/api";
import { getAccessToken } from "@/lib/supabase";

export default function ReviewLCPage() {
  const { id } = useParams<{ id: string }>();
  const searchParams = useSearchParams();
  const router = useRouter();
  const docId = searchParams.get("doc");

  const [fields, setFields] = useState<ExtractedField[]>([]);
  const [status, setStatus] = useState("processing");
  const [saving, setSaving] = useState(false);

  const loadExtraction = useCallback(async () => {
    if (!docId) return;
    const token = await getAccessToken();
    api.setToken(token);
    const data = await api.getExtraction(id, docId);
    setStatus(data.ocr_status);
    setFields(data.fields);
  }, [docId, id]);

  useEffect(() => {
    loadExtraction();
    const interval = setInterval(() => {
      if (status === "processing" || status === "pending") loadExtraction();
    }, 2000);
    return () => clearInterval(interval);
  }, [loadExtraction, status]);

  async function handleSave(fieldId: string, value: string) {
    if (!docId) return;
    const token = await getAccessToken();
    api.setToken(token);
    await api.correctFields(id, docId, [{ field_id: fieldId, corrected_value: value, verified: true }]);
    await loadExtraction();
  }

  async function handleContinue() {
    if (!docId) return;
    setSaving(true);
    try {
      const token = await getAccessToken();
      api.setToken(token);
      const corrections = fields.map((f) => ({
        field_id: f.id,
        corrected_value: f.corrected_value ?? f.field_value ?? "",
        verified: true,
      }));
      await api.correctFields(id, docId, corrections);
      router.push(`/transactions/${id}/upload-documents`);
    } finally {
      setSaving(false);
    }
  }

  if (!docId) return <AppShell><p>Missing document ID</p></AppShell>;

  return (
    <AppShell>
      <h1 className="text-2xl font-bold text-brand-700">Review LC Extraction</h1>
      <p className="mt-1 text-sm text-slate-500">
        Step 2 of 5 — Verify extracted fields. Low-confidence fields are highlighted.
      </p>

      <div className="mt-8 space-y-4">
        {status === "processing" || status === "pending" ? (
          <ProcessingState />
        ) : status === "failed" ? (
          <p className="text-red-600">Extraction failed. Please re-upload the LC.</p>
        ) : (
          <>
            {fields.map((field) => (
              <FieldReviewRow key={field.id} field={field} onSave={handleSave} />
            ))}
            <button
              onClick={handleContinue}
              disabled={saving || fields.length === 0}
              className="mt-4 rounded-lg bg-brand-600 px-6 py-2.5 font-medium text-white hover:bg-brand-700 disabled:opacity-50"
            >
              {saving ? "Saving…" : "Confirm & upload supporting documents"}
            </button>
          </>
        )}
      </div>
    </AppShell>
  );
}
