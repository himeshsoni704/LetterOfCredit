const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

export type TransactionStatus = "draft" | "processing" | "reviewed" | "completed";
export type DocumentType =
  | "lc"
  | "commercial_invoice"
  | "packing_list"
  | "bill_of_lading"
  | "insurance_certificate"
  | "certificate_of_origin"
  | "inspection_certificate";

export interface Transaction {
  id: string;
  company_id: string;
  created_by: string;
  lc_reference_number: string | null;
  status: TransactionStatus;
  beneficiary: string | null;
  applicant: string | null;
  currency: string | null;
  amount: number | null;
  issue_date: string | null;
  expiry_date: string | null;
  latest_shipment_date: string | null;
  port_of_loading: string | null;
  port_of_discharge: string | null;
  required_documents: string | null;
  created_at: string;
  updated_at: string;
}

export interface Document {
  id: string;
  transaction_id: string;
  document_type: DocumentType;
  file_url: string;
  file_name: string;
  uploaded_by: string;
  uploaded_at: string;
  ocr_status: "pending" | "processing" | "done" | "failed";
  verification_status?: "verified" | "unverified" | "human_confirmed";
  classification_confidence?: number | null;
  classification_source?: "heuristic" | "llm" | "lookup_agent" | "manual";
}

export interface ExtractedField {
  id: string;
  document_id: string;
  field_name: string;
  field_value: string | null;
  confidence_score: number | null;
  raw_text_snippet: string | null;
  page_number: number | null;
  verified_by_user: boolean;
  corrected_value: string | null;
}

export interface ValidationResult {
  id: string;
  transaction_id: string;
  rule_id: string;
  status: "pass" | "fail" | "warning";
  expected_value: string | null;
  actual_value: string | null;
  severity: "major" | "minor";
  explanation: string;
  created_at: string;
  rule_code?: string;
  rule_description?: string;
}

export interface ComplianceReport {
  id: string;
  transaction_id: string;
  compliance_score: number;
  total_checks: number;
  passed: number;
  major_discrepancies: number;
  minor_discrepancies: number;
  missing_documents: string | null;
  generated_at: string;
  pdf_url: string | null;
  validation_results: ValidationResult[];
  excluded_documents?: { id: string; file_name: string; document_type: string; reason: string }[];
}

class ApiClient {
  private token: string | null = null;

  setToken(token: string | null) {
    this.token = token;
  }

  private async request<T>(path: string, options: RequestInit = {}): Promise<T> {
    const headers: Record<string, string> = {
      ...(options.headers as Record<string, string>),
    };
    if (this.token) headers["Authorization"] = `Bearer ${this.token}`;
    if (!(options.body instanceof FormData)) headers["Content-Type"] = "application/json";

    const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: res.statusText }));
      throw new Error(err.detail || "Request failed");
    }
    return res.json();
  }

  register(data: {
    email: string;
    name: string;
    auth_provider_id: string;
    company: { name: string; type: string; country?: string };
  }) {
    return this.request("/auth/register", { method: "POST", body: JSON.stringify(data) });
  }

  getMe() {
    return this.request("/auth/me");
  }

  createTransaction(lc_reference_number?: string) {
    return this.request<Transaction>("/transactions", {
      method: "POST",
      body: JSON.stringify({ lc_reference_number }),
    });
  }

  listTransactions() {
    return this.request<{ items: Transaction[]; total: number }>("/transactions");
  }

  getTransaction(id: string) {
    return this.request<Transaction>(`/transactions/${id}`);
  }

  uploadDocument(transactionId: string, documentType: DocumentType, file: File) {
    const form = new FormData();
    form.append("document_type", documentType);
    form.append("file", file);
    return this.request<Document>(`/transactions/${transactionId}/documents`, {
      method: "POST",
      body: form,
    });
  }

  uploadBatch(transactionId: string, files: File[]) {
    const form = new FormData();
    files.forEach((file) => {
      form.append("files", file);
    });
    return this.request<Document[]>(`/transactions/${transactionId}/documents/batch`, {
      method: "POST",
      body: form,
    });
  }

  confirmType(transactionId: string, documentId: string) {
    return this.request<Document>(`/transactions/${transactionId}/documents/${documentId}/confirm-type`, {
      method: "POST",
    });
  }

  listDocuments(transactionId: string) {
    return this.request<Document[]>(`/transactions/${transactionId}/documents`);
  }

  getExtraction(transactionId: string, documentId: string) {
    return this.request<{ document_id: string; ocr_status: string; fields: ExtractedField[] }>(
      `/transactions/${transactionId}/documents/${documentId}/extraction`
    );
  }

  correctFields(
    transactionId: string,
    documentId: string,
    corrections: { field_id: string; corrected_value: string; verified?: boolean }[]
  ) {
    return this.request(`/transactions/${transactionId}/documents/${documentId}/fields/correct`, {
      method: "POST",
      body: JSON.stringify({ corrections }),
    });
  }

  runValidation(transactionId: string) {
    return this.request<ComplianceReport>(`/transactions/${transactionId}/validate`, { method: "POST" });
  }

  getReport(transactionId: string) {
    return this.request<ComplianceReport>(`/transactions/${transactionId}/report`);
  }

  exportPdf(transactionId: string) {
    return this.request<{ message: string }>(`/transactions/${transactionId}/report/pdf`, { method: "POST" });
  }
}

export const api = new ApiClient();
