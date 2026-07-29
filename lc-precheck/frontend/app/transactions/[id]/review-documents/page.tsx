"use client";

import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { FieldReviewRow } from "@/components/FieldReviewRow";
import { api, type Document, type ExtractedField } from "@/lib/api";
import { getAccessToken } from "@/lib/supabase";
import { AlertTriangle, Check } from "lucide-react";
import clsx from "clsx";

export default function ReviewDocumentsPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const [documents, setDocuments] = useState<Document[]>([]);
  const [fieldsByDoc, setFieldsByDoc] = useState<Record<string, ExtractedField[]>>({});
  const [running, setRunning] = useState(false);
  const [confirmingDocId, setConfirmingDocId] = useState<string | null>(null);

  async function load() {
    const token = await getAccessToken();
    api.setToken(token);
    const docs = await api.listDocuments(id);
    const supporting = docs.filter((d) => d.document_type !== "lc");
    setDocuments(supporting);

    const fieldsMap: Record<string, ExtractedField[]> = {};
    for (const doc of supporting) {
      try {
        const extraction = await api.getExtraction(id, doc.id);
        fieldsMap[doc.id] = extraction.fields;
      } catch (err) {
        console.error(`Failed to load fields for doc ${doc.id}`, err);
        fieldsMap[doc.id] = [];
      }
    }
    setFieldsByDoc(fieldsMap);
  }

  useEffect(() => {
    load();
  }, [id]);

  async function handleSave(documentId: string, fieldId: string, value: string) {
    const token = await getAccessToken();
    api.setToken(token);
    await api.correctFields(id, documentId, [{ field_id: fieldId, corrected_value: value, verified: true }]);
  }

  async function handleConfirmType(docId: string) {
    setConfirmingDocId(docId);
    try {
      const token = await getAccessToken();
      api.setToken(token);
      await api.confirmType(id, docId);
      await load();
    } catch (err) {
      console.error("Failed to confirm type", err);
    } finally {
      setConfirmingDocId(null);
    }
  }

  async function runCheck() {
    setRunning(true);
    try {
      const token = await getAccessToken();
      api.setToken(token);

      for (const doc of documents) {
        const fields = fieldsByDoc[doc.id] || [];
        const corrections = fields.map((f) => ({
          field_id: f.id,
          corrected_value: f.corrected_value ?? f.field_value ?? "",
          verified: true,
        }));
        if (corrections.length) await api.correctFields(id, doc.id, corrections);
      }

      await api.runValidation(id);
      router.push(`/transactions/${id}/report`);
    } finally {
      setRunning(false);
    }
  }

  const unverifiedDocs = documents.filter((d) => d.verification_status === "unverified");
  const hasUnverified = unverifiedDocs.length > 0;

  return (
    <AppShell>
      <h1 className="text-2xl font-bold text-brand-700">Review Document Fields</h1>
      <p className="mt-1 text-sm text-slate-500">Step 4 of 5 — Verify extracted values before running compliance checks</p>

      {hasUnverified && (
        <div className="mt-6 rounded-lg border border-amber-200 bg-amber-50 p-4 flex items-start gap-3">
          <AlertTriangle className="h-5 w-5 text-amber-600 shrink-0 mt-0.5" />
          <div>
            <h4 className="font-semibold text-amber-800 text-sm">Unverified Document Types Detected</h4>
            <p className="text-xs text-amber-700 mt-1">
              Some documents could not be automatically verified. They will be **excluded from the automated compliance score** unless confirmed by a human.
            </p>
            <div className="mt-3 flex flex-wrap gap-2">
              {unverifiedDocs.map((doc) => (
                <button
                  key={doc.id}
                  onClick={() => handleConfirmType(doc.id)}
                  disabled={confirmingDocId === doc.id}
                  className="rounded bg-amber-600 hover:bg-amber-700 text-white font-semibold text-xs px-2.5 py-1 flex items-center gap-1 shadow-sm disabled:opacity-50"
                >
                  {confirmingDocId === doc.id ? "Confirming..." : `Verify ${doc.file_name}`}
                </button>
              ))}
            </div>
          </div>
        </div>
      )}

      <div className="mt-8 space-y-8">
        {documents.map((doc) => {
          const isUnverified = doc.verification_status === "unverified";
          return (
            <section key={doc.id} className={clsx("rounded-xl border p-6 bg-white shadow-sm", isUnverified && "border-amber-200 bg-amber-50/20")}>
              <div className="flex items-center justify-between mb-4 pb-2 border-b border-slate-100">
                <h2 className="font-semibold capitalize text-brand-600 flex items-center gap-2">
                  {doc.document_type.replace(/_/g, " ")} — {doc.file_name}
                  {isUnverified && (
                    <span className="text-xs font-semibold px-2 py-0.5 bg-amber-100 text-amber-800 rounded-full border border-amber-200">
                      Excluded (Unverified Type)
                    </span>
                  )}
                </h2>
                {isUnverified && (
                  <button
                    onClick={() => handleConfirmType(doc.id)}
                    disabled={confirmingDocId === doc.id}
                    className="text-xs font-bold text-brand-600 hover:text-brand-700 bg-brand-50 border border-brand-200 rounded px-2.5 py-1"
                  >
                    Confirm & Include in Check
                  </button>
                )}
              </div>
              <div className="space-y-3">
                {(fieldsByDoc[doc.id] || []).length === 0 ? (
                  <p className="text-xs text-slate-500 italic">No fields extracted for this document type.</p>
                ) : (
                  (fieldsByDoc[doc.id] || []).map((field) => (
                    <FieldReviewRow
                      key={field.id}
                      field={field}
                      onSave={(fieldId, value) => handleSave(doc.id, fieldId, value)}
                    />
                  ))
                )}
              </div>
            </section>
          );
        })}
      </div>

      <button
        onClick={runCheck}
        disabled={running || documents.length === 0}
        className="mt-8 rounded-lg bg-brand-600 px-6 py-2.5 font-medium text-white hover:bg-brand-700 disabled:opacity-50 flex items-center gap-2"
      >
        {running ? "Running checks…" : "Run compliance check"}
      </button>
    </AppShell>
  );
}
