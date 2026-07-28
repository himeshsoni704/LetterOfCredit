"use client";

import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { FieldReviewRow } from "@/components/FieldReviewRow";
import { api, type Document, type ExtractedField } from "@/lib/api";
import { getAccessToken } from "@/lib/supabase";

export default function ReviewDocumentsPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const [documents, setDocuments] = useState<Document[]>([]);
  const [fieldsByDoc, setFieldsByDoc] = useState<Record<string, ExtractedField[]>>({});
  const [running, setRunning] = useState(false);

  useEffect(() => {
    async function load() {
      const token = await getAccessToken();
      api.setToken(token);
      const docs = await api.listDocuments(id);
      const supporting = docs.filter((d) => d.document_type !== "lc");
      setDocuments(supporting);

      const fieldsMap: Record<string, ExtractedField[]> = {};
      for (const doc of supporting) {
        const extraction = await api.getExtraction(id, doc.id);
        fieldsMap[doc.id] = extraction.fields;
      }
      setFieldsByDoc(fieldsMap);
    }
    load();
  }, [id]);

  async function handleSave(documentId: string, fieldId: string, value: string) {
    const token = await getAccessToken();
    api.setToken(token);
    await api.correctFields(id, documentId, [{ field_id: fieldId, corrected_value: value, verified: true }]);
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

  return (
    <AppShell>
      <h1 className="text-2xl font-bold text-brand-700">Review Document Fields</h1>
      <p className="mt-1 text-sm text-slate-500">Step 4 of 5 — Verify extracted values before running compliance checks</p>

      <div className="mt-8 space-y-8">
        {documents.map((doc) => (
          <section key={doc.id}>
            <h2 className="mb-4 font-semibold capitalize text-brand-600">
              {doc.document_type.replace(/_/g, " ")} — {doc.file_name}
            </h2>
            <div className="space-y-3">
              {(fieldsByDoc[doc.id] || []).map((field) => (
                <FieldReviewRow
                  key={field.id}
                  field={field}
                  onSave={(fieldId, value) => handleSave(doc.id, fieldId, value)}
                />
              ))}
            </div>
          </section>
        ))}
      </div>

      <button
        onClick={runCheck}
        disabled={running || documents.length === 0}
        className="mt-8 rounded-lg bg-brand-600 px-6 py-2.5 font-medium text-white hover:bg-brand-700 disabled:opacity-50"
      >
        {running ? "Running checks…" : "Run compliance check"}
      </button>
    </AppShell>
  );
}
