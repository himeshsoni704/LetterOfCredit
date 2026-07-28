"use client";

import { AppShell } from "@/components/AppShell";

export default function SettingsPage() {
  return (
    <AppShell>
      <h1 className="text-2xl font-bold text-brand-700">Account Settings</h1>
      <p className="mt-1 text-sm text-slate-500">Manage your company profile and preferences</p>

      <div className="mt-8 max-w-lg space-y-6 rounded-xl border bg-white p-6">
        <div>
          <label className="text-sm font-medium text-slate-700">Company name</label>
          <input className="mt-1 w-full rounded-lg border px-3 py-2" placeholder="Your company" disabled />
        </div>
        <div>
          <label className="text-sm font-medium text-slate-700">Country</label>
          <input className="mt-1 w-full rounded-lg border px-3 py-2" placeholder="UAE" disabled />
        </div>
        <p className="text-xs text-slate-500">Billing and team settings coming in Phase 6.</p>
      </div>
    </AppShell>
  );
}
