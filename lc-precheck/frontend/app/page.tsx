import Link from "next/link";
import { ArrowRight, CheckCircle, FileSearch, Shield } from "lucide-react";

export default function LandingPage() {
  return (
    <div className="min-h-screen">
      <header className="border-b bg-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
          <span className="text-xl font-bold text-brand-600">LC Pre-Check</span>
          <nav className="flex gap-4">
            <Link href="/login" className="text-sm text-slate-600 hover:text-brand-600">
              Log in
            </Link>
            <Link
              href="/signup"
              className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700"
            >
              Start free
            </Link>
          </nav>
        </div>
      </header>

      <main>
        <section className="mx-auto max-w-6xl px-6 py-20 text-center">
          <h1 className="text-4xl font-bold tracking-tight text-brand-700 md:text-5xl">
            Catch LC discrepancies before your bank does
          </h1>
          <p className="mx-auto mt-6 max-w-2xl text-lg text-slate-600">
            Upload your Letter of Credit and shipping documents. Get a mechanical pre-check in minutes —
            dates, amounts, quantities, ports, missing documents — before you submit to the bank.
          </p>
          <div className="mt-8 flex justify-center gap-4">
            <Link
              href="/signup"
              className="inline-flex items-center gap-2 rounded-lg bg-brand-600 px-6 py-3 font-medium text-white hover:bg-brand-700"
            >
              Start pre-checking <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
          <p className="mt-4 text-sm text-slate-500">
            Advisory tool only — not a compliance certification or bank guarantee.
          </p>
        </section>

        <section className="border-t bg-white py-16">
          <div className="mx-auto grid max-w-6xl gap-8 px-6 md:grid-cols-3">
            <Feature
              icon={<FileSearch className="h-8 w-8 text-brand-500" />}
              title="AI extraction + human review"
              description="We extract LC terms and document fields. You verify every value before checks run."
            />
            <Feature
              icon={<CheckCircle className="h-8 w-8 text-brand-500" />}
              title="Deterministic rule checks"
              description="Date, amount, quantity, port, and missing-document checks — no LLM guesswork on pass/fail."
            />
            <Feature
              icon={<Shield className="h-8 w-8 text-brand-500" />}
              title="Export-ready report"
              description="Plain-language explanations per flag. Export PDF to share with your team."
            />
          </div>
        </section>
      </main>

      <footer className="border-t py-8 text-center text-sm text-slate-500">
        © {new Date().getFullYear()} LC Pre-Check — Advisory pre-check for trade documents
      </footer>
    </div>
  );
}

function Feature({ icon, title, description }: { icon: React.ReactNode; title: string; description: string }) {
  return (
    <div className="rounded-xl border p-6">
      <div className="mb-4">{icon}</div>
      <h3 className="font-semibold text-brand-700">{title}</h3>
      <p className="mt-2 text-sm text-slate-600">{description}</p>
    </div>
  );
}
