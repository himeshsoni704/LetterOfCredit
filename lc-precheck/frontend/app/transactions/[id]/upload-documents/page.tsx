"use client";

import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { UploadDropzone } from "@/components/UploadDropzone";
import { api, type Document, type DocumentType } from "@/lib/api";
import { getAccessToken } from "@/lib/supabase";
import clsx from "clsx";

const DOC_TYPES: { type: DocumentType; label: string }[] = [
  { type: "commercial_invoice", label: "Commercial Invoice" },
  { type: "packing_list", label: "Packing List" },
  { type: "bill_of_lading", label: "Bill of Lading" },
  { type: "insurance_certificate", label: "Insurance Certificate" },
  { type: "certificate_of_origin", label: "Certificate of Origin" },
];

export default function UploadDocumentsPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const [documents, setDocuments] = useState<Document[]>([]);
  const [uploading, setUploading] = useState<DocumentType | null>(null);

  useEffect(() => {
    async function load() {
      const token = await getAccessToken();
      api.setToken(token);
      const docs = await api.listDocuments(id);
      setDocuments(docs.filter((d) => d.document_type !== "lc"));
    }
    load();
  }, [id]);

  async function handleUpload(type: DocumentType, file: File) {
    setUploading(type);
    try {
      const token = await getAccessToken();
      api.setToken(token);
      await api.uploadDocument(id, type, file);
      const docs = await api.listDocuments(id);
      setDocuments(docs.filter((d) => d.document_type !== "lc"));
    } finally {
      setUploading(null);
    }
  }

  const allUploaded = DOC_TYPES.every((dt) => documents.some((d) => d.document_type === dt.type && d.ocr_status === "done"));

  return (
    <AppShell>
      <h1 className="text-2xl font-bold text-brand-700">Upload Supporting Documents</h1>
      <p className="mt-1 text-sm text-slate-500">Step 3 of 5 — Upload invoice, packing list, B/L, and other required docs</p>

      <div className="mt-8 grid gap-6 md:grid-cols-2">
        {DOC_TYPES.map(({ type, label }) => {
          const doc = documents.find((d) => d.document_type === type);
          return (
            <div key={type} className="rounded-xl border bg-white p-4">
              <div className="mb-3 flex items-center justify-between">
                <h3 className="font-medium text-brand-700">{label}</h3>
                {doc && (
                  <span
                    className={clsx(
                      "rounded-full px-2 py-0.5 text-xs font-medium",
                      doc.ocr_status === "done" && "bg-green-100 text-green-800",
                      doc.ocr_status === "processing" && "bg-blue-100 text-blue-800",
                      doc.ocr_status === "failed" && "bg-red-100 text-red-800"
                    )}
                  >
                    {doc.ocr_status}
                  </span>
                )}
              </div>
              {doc ? (
                <p className="text-sm text-slate-600">{doc.file_name}</p>
              ) : (
                <UploadDropzone
                  label={`Upload ${label}`}
                  onFile={(f) => handleUpload(type, f)}
                  disabled={uploading === type}
                />
              )}
            </div>
          );
        })}
      </div>

      <button
        onClick={() => router.push(`/transactions/${id}/review-documents`)}
        disabled={documents.length === 0}
        className="mt-8 rounded-lg bg-brand-600 px-6 py-2.5 font-medium text-white hover:bg-brand-700 disabled:opacity-50"
      >
        Review extracted fields
      </button>
    </AppShell>
  );
}
