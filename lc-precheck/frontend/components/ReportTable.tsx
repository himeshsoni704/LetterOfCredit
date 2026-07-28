import clsx from "clsx";
import type { ValidationResult } from "@/lib/api";

export function ReportTable({ results }: { results: ValidationResult[] }) {
  if (results.length === 0) {
    return <p className="text-slate-500">No validation results yet.</p>;
  }

  return (
    <div className="overflow-hidden rounded-xl border bg-white">
      <table className="w-full text-sm">
        <thead className="bg-slate-50 text-left text-xs uppercase text-slate-500">
          <tr>
            <th className="px-4 py-3">Check</th>
            <th className="px-4 py-3">Status</th>
            <th className="px-4 py-3">Severity</th>
            <th className="px-4 py-3">Expected</th>
            <th className="px-4 py-3">Actual</th>
            <th className="px-4 py-3">Explanation</th>
          </tr>
        </thead>
        <tbody className="divide-y">
          {results.map((r) => (
            <tr key={r.id}>
              <td className="px-4 py-3 font-medium">{r.rule_description || r.rule_code}</td>
              <td className="px-4 py-3">
                <StatusBadge status={r.status} />
              </td>
              <td className="px-4 py-3 capitalize">{r.severity}</td>
              <td className="px-4 py-3 text-slate-600">{r.expected_value || "—"}</td>
              <td className="px-4 py-3 text-slate-600">{r.actual_value || "—"}</td>
              <td className="px-4 py-3 text-slate-600">{r.explanation}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function StatusBadge({ status }: { status: string }) {
  return (
    <span
      className={clsx(
        "inline-block rounded-full px-2 py-0.5 text-xs font-semibold uppercase",
        status === "pass" && "bg-green-100 text-green-800",
        status === "fail" && "bg-red-100 text-red-800",
        status === "warning" && "bg-amber-100 text-amber-800"
      )}
    >
      {status}
    </span>
  );
}
