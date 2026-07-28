"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Plus } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { api, type Transaction } from "@/lib/api";
import { getAccessToken } from "@/lib/supabase";
import clsx from "clsx";

export default function DashboardPage() {
  const [transactions, setTransactions] = useState<Transaction[]>([]);
  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(false);

  useEffect(() => {
    async function load() {
      const token = await getAccessToken();
      api.setToken(token);
      try {
        const data = await api.listTransactions();
        setTransactions(data.items);
      } catch {
        setTransactions([]);
      } finally {
        setLoading(false);
      }
    }
    load();
  }, []);

  async function createTransaction() {
    setCreating(true);
    try {
      const token = await getAccessToken();
      api.setToken(token);
      const tx = await api.createTransaction();
      window.location.href = `/transactions/${tx.id}/upload-lc`;
    } finally {
      setCreating(false);
    }
  }

  const stats = {
    total: transactions.length,
    completed: transactions.filter((t) => t.status === "completed").length,
    inProgress: transactions.filter((t) => t.status !== "completed" && t.status !== "draft").length,
  };

  return (
    <AppShell>
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-brand-700">Dashboard</h1>
          <p className="text-sm text-slate-500">Your LC pre-check transactions</p>
        </div>
        <button
          onClick={createTransaction}
          disabled={creating}
          className="inline-flex items-center gap-2 rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700 disabled:opacity-50"
        >
          <Plus className="h-4 w-4" /> New transaction
        </button>
      </div>

      <div className="mt-8 grid gap-4 md:grid-cols-3">
        <StatCard label="Total transactions" value={stats.total} />
        <StatCard label="Completed checks" value={stats.completed} />
        <StatCard label="In progress" value={stats.inProgress} />
      </div>

      <div className="mt-8 overflow-hidden rounded-xl border bg-white">
        {loading ? (
          <p className="p-8 text-center text-slate-500">Loading…</p>
        ) : transactions.length === 0 ? (
          <p className="p-8 text-center text-slate-500">No transactions yet. Create your first LC pre-check.</p>
        ) : (
          <table className="w-full text-sm">
            <thead className="bg-slate-50 text-left text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">LC Reference</th>
                <th className="px-4 py-3">Beneficiary</th>
                <th className="px-4 py-3">Amount</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Created</th>
              </tr>
            </thead>
            <tbody className="divide-y">
              {transactions.map((tx) => (
                <tr key={tx.id} className="hover:bg-slate-50">
                  <td className="px-4 py-3">
                    <Link href={`/transactions/${tx.id}/upload-lc`} className="font-medium text-brand-600 hover:underline">
                      {tx.lc_reference_number || "Untitled LC"}
                    </Link>
                  </td>
                  <td className="px-4 py-3 text-slate-600">{tx.beneficiary?.slice(0, 40) || "—"}</td>
                  <td className="px-4 py-3 text-slate-600">
                    {tx.amount ? `${tx.currency || ""} ${tx.amount.toLocaleString()}` : "—"}
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge status={tx.status} />
                  </td>
                  <td className="px-4 py-3 text-slate-500">{new Date(tx.created_at).toLocaleDateString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </AppShell>
  );
}

function StatCard({ label, value }: { label: string; value: number }) {
  return (
    <div className="rounded-xl border bg-white p-6">
      <p className="text-sm text-slate-500">{label}</p>
      <p className="mt-1 text-3xl font-bold text-brand-700">{value}</p>
    </div>
  );
}

function StatusBadge({ status }: { status: string }) {
  return (
    <span
      className={clsx(
        "inline-block rounded-full px-2 py-0.5 text-xs font-semibold capitalize",
        status === "completed" && "bg-green-100 text-green-800",
        status === "processing" && "bg-blue-100 text-blue-800",
        status === "reviewed" && "bg-purple-100 text-purple-800",
        status === "draft" && "bg-slate-100 text-slate-700"
      )}
    >
      {status}
    </span>
  );
}
