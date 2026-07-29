"use client";

import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import Link from "next/link";
import { AppShell } from "@/components/AppShell";
import { ReportTable } from "@/components/ReportTable";
import { api, type ComplianceReport, type Transaction } from "@/lib/api";
import { getAccessToken } from "@/lib/supabase";
import clsx from "clsx";

export default function ReportPage() {
  const { id } = useParams<{ id: string }>();
  const [report, setReport] = useState<ComplianceReport | null>(null);
  const [transaction, setTransaction] = useState<Transaction | null>(null);
  const [exporting, setExporting] = useState(false);

  useEffect(() => {
    async function load() {
      const token = await getAccessToken();
      api.setToken(token);
      const [r, t] = await Promise.all([api.getReport(id), api.getTransaction(id)]);
      setReport(r);
      setTransaction(t);
    }
    load();
  }, [id]);

  async function handleExport() {
    setExporting(true);
    try {
      const token = await getAccessToken();
      api.setToken(token);
      const result = await api.exportPdf(id);
      if (result.message.startsWith("http") || result.message.startsWith("file://")) {
        window.open(result.message, "_blank");
      }
    } finally {
      setExporting(false);
    }
  }

  if (!report) {
    return (
      <AppShell>
        <p className="text-slate-500">Loading report…</p>
      </AppShell>
    );
  }

  const scoreColor =
    report.compliance_score >= 80 ? "text-green-600" : report.compliance_score >= 50 ? "text-amber-600" : "text-red-600";

  return (
    <AppShell>
      <div className="flex items-start justify-between">
        <div>
          <h1 className="text-2xl font-bold text-brand-700">Compliance Report</h1>
          <p className="mt-1 text-sm text-slate-500">
            {transaction?.lc_reference_number || "LC Pre-Check"} — advisory pre-check results
          </p>
        </div>
        <div className="flex gap-3">
          <button
            onClick={handleExport}
            disabled={exporting}
            className="rounded-lg border border-brand-600 px-4 py-2 text-sm font-medium text-brand-600 hover:bg-brand-50 disabled:opacity-50"
          >
            {exporting ? "Exporting…" : "Export PDF"}
          </button>
          <Link
            href="/dashboard"
            className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700"
          >
            Back to dashboard
          </Link>
        </div>
      </div>

      <div className="mt-8 grid gap-6 md:grid-cols-4">
        <ScoreCard label="Score" value={`${report.compliance_score}%`} className={scoreColor} />
        <ScoreCard label="Checks passed" value={`${report.passed}/${report.total_checks}`} />
        <ScoreCard label="Major issues" value={String(report.major_discrepancies)} className="text-red-600" />
        <ScoreCard label="Minor issues" value={String(report.minor_discrepancies)} className="text-amber-600" />
      </div>

      {report.excluded_documents && report.excluded_documents.length > 0 && (
        <div className="mt-8 rounded-xl border border-amber-200 bg-amber-50/50 p-5">
          <div className="flex gap-2">
            <span className="inline-block rounded-full bg-amber-100 p-1 text-amber-800 self-start">
              ⚠️
            </span>
            <div>
              <h3 className="font-semibold text-amber-900 text-sm">
                Unverified Supporting Documents Excluded from Score ({report.excluded_documents.length})
              </h3>
              <p className="text-xs text-amber-700 mt-1">
                The compliance engine did not evaluate the following documents because their document types were not verified. You can verify them on the document review page to include them.
              </p>
              <ul className="mt-3 space-y-1.5 text-xs text-slate-700 list-disc list-inside">
                {report.excluded_documents.map((doc) => (
                  <li key={doc.id} className="font-medium">
                    {doc.file_name} <span className="text-slate-400 font-normal">({doc.document_type.replace(/_/g, " ")})</span>
                  </li>
                ))}
              </ul>
              <Link
                href={`/transactions/${id}/review-documents`}
                className="mt-3 inline-block text-xs font-semibold text-brand-600 hover:text-brand-700"
              >
                Go to review documents page &rarr;
              </Link>
            </div>
          </div>
        </div>
      )}

      <div className="mt-8">
        <ReportTable results={report.validation_results} />
      </div>

      <p className="mt-8 rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800">
        This is an advisory pre-check only. It does not guarantee bank acceptance. A qualified trade finance
        professional should review all documents before submission.
      </p>
    </AppShell>
  );
}

function ScoreCard({ label, value, className }: { label: string; value: string; className?: string }) {
  return (
    <div className="rounded-xl border bg-white p-6">
      <p className="text-sm text-slate-500">{label}</p>
      <p className={clsx("mt-1 text-3xl font-bold", className || "text-brand-700")}>{value}</p>
    </div>
  );
}
