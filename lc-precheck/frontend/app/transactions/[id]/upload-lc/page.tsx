"use client";

import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { BatchUploadDropzone } from "@/components/BatchUploadDropzone";
import { api, type Document, type DocumentType } from "@/lib/api";
import { getAccessToken } from "@/lib/supabase";
import { CheckCircle2, AlertTriangle, ArrowRight, FileText, Check } from "lucide-react";
import clsx from "clsx";

const DOCUMENT_LABELS: Record<DocumentType | "lc", string> = {
  lc: "Letter of Credit",
  commercial_invoice: "Commercial Invoice",
  packing_list: "Packing List",
  bill_of_lading: "Bill of Lading",
  insurance_certificate: "Insurance Certificate",
  certificate_of_origin: "Certificate of Origin",
  inspection_certificate: "Inspection Certificate",
};

const DOC_TYPES: { type: DocumentType | "lc"; label: string }[] = [
  { type: "lc", label: "Letter of Credit" },
  { type: "commercial_invoice", label: "Commercial Invoice" },
  { type: "packing_list", label: "Packing List" },
  { type: "bill_of_lading", label: "Bill of Lading" },
  { type: "insurance_certificate", label: "Insurance Certificate" },
  { type: "certificate_of_origin", label: "Certificate of Origin" },
  { type: "inspection_certificate", label: "Inspection Certificate" },
];

export default function UploadLCPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const [documents, setDocuments] = useState<Document[]>([]);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState("");
  const [rawText, setRawText] = useState("");
  const [confirmingDocId, setConfirmingDocId] = useState<string | null>(null);

  async function loadDocuments() {
    try {
      const token = await getAccessToken();
      api.setToken(token);
      const docs = await api.listDocuments(id);
      setDocuments(docs);
    } catch (err) {
      console.error("Failed to load documents", err);
    }
  }

  useEffect(() => {
    loadDocuments();
    // Poll documents status while processing
    const interval = setInterval(() => {
      const hasProcessing = documents.some((d) => d.ocr_status === "pending" || d.ocr_status === "processing");
      if (hasProcessing) {
        loadDocuments();
      }
    }, 3000);
    return () => clearInterval(interval);
  }, [id, documents.length]);

  async function handleBatchUpload(files: File[]) {
    setUploading(true);
    setError("");
    try {
      const token = await getAccessToken();
      api.setToken(token);
      await api.uploadBatch(id, files);
      await loadDocuments();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Batch upload failed");
    } finally {
      setUploading(false);
    }
  }

  async function handleTextSubmit() {
    if (!rawText.trim()) return;
    const file = new File([rawText], "swift_mt700_lc.txt", { type: "text/plain" });
    setUploading(true);
    try {
      const token = await getAccessToken();
      api.setToken(token);
      await api.uploadBatch(id, [file]);
      await loadDocuments();
      setRawText("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Text submission failed");
    } finally {
      setUploading(false);
    }
  }

  async function handleConfirmType(docId: string) {
    setConfirmingDocId(docId);
    try {
      const token = await getAccessToken();
      api.setToken(token);
      await api.confirmType(id, docId);
      await loadDocuments();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to confirm document type");
    } finally {
      setConfirmingDocId(null);
    }
  }

  const hasLC = documents.some((d) => d.document_type === "lc");
  const hasDocuments = documents.length > 0;

  return (
    <AppShell>
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Upload Transaction Documents</h1>
          <p className="mt-1 text-sm text-slate-500">
            Step 1 of 5 — Drop all files (LC + invoice, packing list, B/L, etc.) at once.
          </p>
        </div>
      </div>

      <div className="mt-8 grid grid-cols-1 gap-8 lg:grid-cols-3">
        {/* Left 2 Cols: Main Dropzone & Upload List */}
        <div className="lg:col-span-2 space-y-6">
          <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
            <h2 className="text-lg font-semibold text-slate-800 mb-4">Auto-Upload supporting documents</h2>
            {error && <p className="mb-4 rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
            <BatchUploadDropzone onFiles={handleBatchUpload} disabled={uploading} />
          </div>

          {hasDocuments && (
            <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
              <h3 className="text-lg font-semibold text-slate-800 mb-4">Uploaded Documents</h3>
              <div className="divide-y divide-slate-100">
                {documents.map((doc) => {
                  const isUnverified = doc.verification_status === "unverified";
                  const isConfirmed = doc.verification_status === "human_confirmed";

                  return (
                    <div key={doc.id} className="py-4 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                      <div className="flex items-start gap-3">
                        <div className="p-2 bg-slate-50 rounded-lg text-slate-400">
                          <FileText className="h-6 w-6" />
                        </div>
                        <div>
                          <p className="font-semibold text-slate-800 text-sm">{doc.file_name}</p>
                          <div className="flex flex-wrap items-center gap-2 mt-1">
                            <span className="text-xs font-medium px-2 py-0.5 rounded-full bg-slate-100 text-slate-700">
                              Type: {DOCUMENT_LABELS[doc.document_type as DocumentType] || doc.document_type}
                            </span>
                            {doc.ocr_status === "done" && (
                              <span className="inline-flex items-center gap-1 text-xs font-medium text-emerald-700 bg-emerald-50 px-2 py-0.5 rounded-full">
                                <CheckCircle2 className="h-3 w-3" /> Ready
                              </span>
                            )}
                            {doc.ocr_status === "processing" && (
                              <span className="text-xs font-medium text-blue-700 bg-blue-50 px-2 py-0.5 rounded-full animate-pulse">
                                Processing...
                              </span>
                            )}
                            {doc.ocr_status === "pending" && (
                              <span className="text-xs font-medium text-slate-600 bg-slate-50 px-2 py-0.5 rounded-full">
                                Queued
                              </span>
                            )}
                          </div>
                        </div>
                      </div>

                      <div className="flex items-center gap-3">
                        {isUnverified ? (
                          <div className="flex items-center gap-2 bg-amber-50 border border-amber-200 rounded-lg p-2">
                            <AlertTriangle className="h-4 w-4 text-amber-600 shrink-0" />
                            <span className="text-xs font-semibold text-amber-800 mr-2">Unverified Type</span>
                            <button
                              onClick={() => handleConfirmType(doc.id)}
                              disabled={confirmingDocId === doc.id}
                              className="rounded bg-amber-600 hover:bg-amber-700 text-white font-semibold text-xs px-2.5 py-1 flex items-center gap-1 shadow-sm disabled:opacity-50"
                            >
                              {confirmingDocId === doc.id ? "Confirming..." : "Confirm Type"}
                            </button>
                          </div>
                        ) : isConfirmed ? (
                          <span className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-800 bg-emerald-100 border border-emerald-200 px-3 py-1 rounded-lg">
                            <Check className="h-3 w-3" /> Human Verified
                          </span>
                        ) : (
                          <span className="text-xs text-slate-400 font-medium">Auto-verified</span>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}
        </div>

        {/* Right Col: Paste SWIFT MT700 Text & Next button */}
        <div className="space-y-6">
          <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm flex flex-col">
            <h2 className="text-lg font-semibold text-slate-800 mb-2">Option B: Paste SWIFT Text</h2>
            <p className="text-xs text-slate-500 mb-4">Paste raw SWIFT MT700 LC report text directly</p>
            <textarea
              rows={8}
              value={rawText}
              onChange={(e) => setRawText(e.target.value)}
              placeholder="Paste raw SWIFT MT700 message text here (e.g. F20: ILC00021891HOTR ...)"
              className="w-full flex-1 rounded-lg border border-slate-300 p-3 text-xs font-mono text-slate-800 focus:border-brand-500 focus:outline-none"
            />
            <button
              onClick={handleTextSubmit}
              disabled={uploading || !rawText.trim()}
              className="mt-4 w-full rounded-lg bg-brand-600 py-2.5 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-50"
            >
              {uploading ? "Processing..." : "Process SWIFT MT700 Text"}
            </button>
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
            <h3 className="text-lg font-semibold text-slate-800">Process Progress</h3>
            <div className="space-y-3">
              <div className="flex items-center justify-between text-sm">
                <span className="text-slate-600">Letter of Credit uploaded:</span>
                <span className={clsx("font-semibold", hasLC ? "text-emerald-600" : "text-amber-600")}>
                  {hasLC ? "Yes" : "No"}
                </span>
              </div>
              <div className="flex items-center justify-between text-sm">
                <span className="text-slate-600">Supporting documents:</span>
                <span className="font-semibold text-slate-800">
                  {documents.filter((d) => d.document_type !== "lc").length}
                </span>
              </div>
            </div>

            <button
              onClick={() => router.push(`/transactions/${id}/review-lc`)}
              disabled={!hasLC}
              className="w-full rounded-lg bg-brand-600 py-3 px-4 font-semibold text-white hover:bg-brand-700 disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center gap-2 shadow-sm"
            >
              Review Extracted Terms <ArrowRight className="h-4 w-4" />
            </button>
            {!hasLC && (
              <p className="text-xs text-slate-500 text-center">
                Please upload or paste a Letter of Credit to proceed.
              </p>
            )}
          </div>
        </div>
      </div>
    </AppShell>
  );
}
