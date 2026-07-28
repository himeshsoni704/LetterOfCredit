# LC Pre-Check API Contract v0.1

Base URL: `http://localhost:8000/api/v1`

All authenticated endpoints require: `Authorization: Bearer <jwt_token>`

In local dev with `DEBUG=true`, use `Authorization: Bearer dev-token`.

---

## Auth

### POST /auth/register
Register user + company after Supabase signup.

```json
{
  "email": "user@company.com",
  "name": "Jane Exporter",
  "auth_provider_id": "supabase-user-uuid",
  "company": {
    "name": "Acme Trading LLC",
    "type": "exporter",
    "country": "AE"
  }
}
```

**Response 201:** User object

### GET /auth/me
**Response 200:** Current user

### GET /auth/company
**Response 200:** Company object

---

## Transactions

### POST /transactions
Create new LC transaction.

```json
{ "lc_reference_number": "ILC00021891HOTR" }
```

**Response 201:** Transaction object

### GET /transactions?skip=0&limit=50
**Response 200:**
```json
{ "items": [...], "total": 10 }
```

### GET /transactions/{id}
**Response 200:** Transaction object

### PATCH /transactions/{id}
Update transaction fields or status.

---

## Documents

### POST /transactions/{id}/documents
Multipart form upload.

- `document_type`: `lc` | `commercial_invoice` | `packing_list` | `bill_of_lading` | `insurance_certificate` | ...
- `file`: PDF file

**Response 201:** Document object (triggers async extraction)

### GET /transactions/{id}/documents
**Response 200:** Array of documents

### DELETE /transactions/{id}/documents/{doc_id}
**Response 200:** `{ "message": "Document deleted" }`

---

## Extraction

### GET /transactions/{id}/documents/{doc_id}/extraction
Poll extraction status + fields.

**Response 200:**
```json
{
  "document_id": "uuid",
  "ocr_status": "done",
  "fields": [
    {
      "id": "uuid",
      "field_name": "amount",
      "field_value": "70100",
      "confidence_score": 0.95,
      "raw_text_snippet": "Amount: 70100,00",
      "page_number": 1,
      "verified_by_user": false,
      "corrected_value": null
    }
  ]
}
```

### POST /transactions/{id}/documents/{doc_id}/fields/correct
Submit human corrections.

```json
{
  "corrections": [
    { "field_id": "uuid", "corrected_value": "70100.00", "verified": true }
  ]
}
```

---

## Validation & Reports

### POST /transactions/{id}/validate
Run deterministic rule engine. Requires reviewed LC + supporting docs.

**Response 200:** ComplianceReport with embedded validation_results

### GET /transactions/{id}/report
Get latest compliance report.

### POST /transactions/{id}/report/pdf
Generate and store PDF. Returns `{ "message": "<pdf_url>" }`

---

## Transaction Object

```json
{
  "id": "uuid",
  "company_id": "uuid",
  "created_by": "uuid",
  "lc_reference_number": "ILC00021891HOTR",
  "status": "draft|processing|reviewed|completed",
  "beneficiary": "ZHEJIANG YOUFENG NEW MATERIAL CO., LTD.",
  "applicant": "TESCO INDUSTRIES L.L.C",
  "currency": "USD",
  "amount": 70100.0,
  "issue_date": "2025-09-26",
  "expiry_date": "2025-11-15",
  "latest_shipment_date": "2025-10-31",
  "port_of_loading": "SHANGHAI SEAPORT, P.R. OF CHINA",
  "port_of_discharge": "JEBEL ALI PORT, DUBAI, U.A.E.",
  "required_documents": "...",
  "created_at": "2025-09-26T10:00:00Z",
  "updated_at": "2025-09-26T10:00:00Z"
}
```

---

## Health

### GET /health
**Response:** `{ "status": "ok", "service": "LC Pre-Check API" }`
