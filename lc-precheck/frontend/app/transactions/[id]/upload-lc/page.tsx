"use client";

import { useParams, useRouter } from "next/navigation";
import { useState } from "react";
import { AppShell } from "@/components/AppShell";
import { UploadDropzone } from "@/components/UploadDropzone";
import { ProcessingState } from "@/components/ProcessingState";
import { api } from "@/lib/api";
import { getAccessToken } from "@/lib/supabase";

const SAMPLE_SWIFT_TEXT = `Report Header
Application Alliance Message Management
Report type Message File - Message Details Report
Operator ROBOUSE1
Alliance Server Instance SAA_PROD
Date - Time 2025/09/26 11:47:32
Report Content
Message Details #1
Message Identifier
Message Preparation Application: Applic. Interface
Unique Message Identifier: I BKCHCNBJ92F 700 ILC00021891HOTR (suffix 2509263656087)
Message Header
Status: Deletable
Format: Swift Sub-Format: Input
Identifier: fin.700 Expansion: Issue of a Documentary Credit
Application FIN Nature: Financial
Sender: NBSHAEASXXX LT: A
Receiver: BKCHCNBJ92F LT: X
Transaction Reference: ILC00021891HOTR
Priority: Normal
Monitoring: None
MUR: 252692HQVK55378
Amount: 70100, Currency: USD Value Date:
ACK/NAK Reception Date/Time (GMT): 2025/09/26 07:38:54
Sender / Receiver:
Sender Institution: NBSHAEASXXX Expansion: SHARJAH ISLAMIC BANK
SHARJAH
AE
UNITED ARAB EMIRATES
Receiver Institution: BKCHCNBJ92F Expansion: BANK OF CHINA
JIAXING BRANCH
314001 JIAXING
JIAXING
CN
CHINA
Message Text
Block 4
F27: Sequence of Total
Number: 1/
Total: 2
F40A: Form of Documentary Credit
IRREVOCABLE
F20: Documentary Credit Number
ILC00021891HOTR
F31C: Date of Issue
250926 2025 Sep 26
Page 1 of 5
F40E: Applicable Rules
Applicable Rules: UCP LATEST VERSION
F31D: Date and Place of Expiry
Date: 251115 2025 Nov 15
Place: P.R. OF CHINA
F50: Applicant
TESCO INDUSTRIES L.L.C
P.O.BOX :6720
SHARJAH, U.A.E.
F59: Beneficiary
Name and Address:
ZHEJIANG YOUFENG NEW MATERIAL
CO., LTD.
REFER TO ADD. COND. NO. 17
F32B: Currency Code, Amount
Currency: USD US DOLLAR
Amount: 70100,00 #70100,00#
F39A: Percentage Credit Amount Tolerance
Tolerance 1: 10/
Tolerance 2: 10
F41A: Available With ... By ... - Identifier Code - Code
Identifier Code:
BKCHCNBJ92F
BANK OF CHINA
JIAXING BRANCH
JIAXING CN
Code: BY PAYMENT
F43P: Partial Shipments
NOT ALLOWED
F43T: Transhipment
NOT ALLOWED
F44E: Port of Loading/Airport of Departure
SHANGHAI SEAPORT, P.R. OF CHINA
F44F: Port of Discharge/Airport of Destination
JEBEL ALI PORT, DUBAI, U.A.E.
F44C: Latest Date of Shipment
251031 2025 Oct 31
F45A: Description of Goods and/or Services
ALUMINIUM HOUSEHOLD FOIL:
.
ALL OTHER DETAILS ARE AS PER BENEFICIARY'S PROFORMA INVOICE NO.
YFSC2025096 DATED 13/09/2025
.
CIF JEBEL ALI PORT, DUBAI, U.A.E., INCOTERMS 2020.
F46A: Documents Required
1. MANUALLY SIGNED INVOICES IN ONE ORIGINAL PLUS THREE COPIES:
(A) STATING THAT THE CONTENTS ARE TRUE AND CORRECT.
(B) STATING GOODS ARE P.R. OF CHINA ORIGIN.
(C) SHOWING NAME AND ADDRESS OF THE MANUFACTURER OR PRODUCER.
.
2. FULL SET OF CLEAN SHIPPED ON BOARD PORT-TO-PORT BILLS OF
LADING, MADE OUT TO THE ORDER OF SHARJAH ISLAMIC BANK, P. O. BOX
4, SHARJAH, UAE, MARKED FREIGHT PREPAID AND NOTIFY:
(I) SHARJAH ISLAMIC BANK, P.O.BOX 4, SHARJAH, UAE.
(II) TESCO INDUSTRIES LLC, P.O.BOX 6720, SHARJAH, UAE.
.
3. CERTIFICATE ISSUED BY THE CARRIER OR THEIR NAMED AGENTS.
.
4. CERTIFICATE OF ORIGIN ISSUED BY LOCAL CHAMBER OF COMMERCE.
.
5. BENEFICIARY'S PACKING LIST IN ONE ORIGINAL PLUS THREE COPIES.
.
6. CERTIFICATE OF WEIGHT IN ONE ORIGINAL PLUS THREE COPIES.
.
7. INSURANCE POLICY IN ORIGINAL(S) FOR THE FULL CIF GROSS VALUE.
`;

export default function UploadLCPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState("");
  const [rawText, setRawText] = useState("");

  async function handleUpload(file: File) {
    setUploading(true);
    setError("");
    try {
      const token = await getAccessToken();
      api.setToken(token);
      const doc = await api.uploadDocument(id, "lc", file);
      router.push(`/transactions/${id}/review-lc?doc=${doc.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed");
      setUploading(false);
    }
  }

  async function handleTextSubmit() {
    if (!rawText.trim()) return;
    const file = new File([rawText], "swift_mt700_lc.txt", { type: "text/plain" });
    await handleUpload(file);
  }

  async function handleLoadExample() {
    setRawText(SAMPLE_SWIFT_TEXT);
    const file = new File([SAMPLE_SWIFT_TEXT], "example_mt700_lc.txt", { type: "text/plain" });
    await handleUpload(file);
  }

  return (
    <AppShell>
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Upload Letter of Credit</h1>
          <p className="mt-1 text-sm text-slate-500">Step 1 of 5 — Upload your LC PDF or paste SWIFT MT700 message</p>
        </div>
        <button
          onClick={handleLoadExample}
          disabled={uploading}
          className="rounded-lg bg-emerald-600 px-4 py-2 text-sm font-semibold text-white shadow-sm hover:bg-emerald-700 disabled:opacity-50"
        >
          ⚡ Load Example MT700 LC
        </button>
      </div>

      <div className="mt-8 grid grid-cols-1 gap-8 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          <h2 className="text-lg font-semibold text-slate-800">Option A: Upload LC File</h2>
          <p className="mt-1 text-xs text-slate-500 mb-4">Supported formats: PDF, TXT (Max 10MB)</p>
          {uploading ? (
            <ProcessingState title="Extracting LC terms" message="Parsing amount, dates, ports, required documents…" />
          ) : (
            <>
              {error && <p className="mb-4 rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
              <UploadDropzone label="Drop your LC PDF or TXT here" onFile={handleUpload} />
            </>
          )}
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm flex flex-col">
          <h2 className="text-lg font-semibold text-slate-800">Option B: Paste SWIFT MT700 Text</h2>
          <p className="mt-1 text-xs text-slate-500 mb-4">Paste raw SWIFT MT700 LC report text directly</p>
          <textarea
            rows={10}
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
      </div>
    </AppShell>
  );
}
