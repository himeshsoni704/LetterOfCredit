"""PDF compliance report generation."""

from __future__ import annotations

import uuid
from datetime import datetime
from pathlib import Path

from jinja2 import Template

from app.services.rule_engine import RuleCheckResult
from app.services.storage_service import storage_service

REPORT_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <style>
    body { font-family: Arial, sans-serif; margin: 40px; color: #1a1a1a; }
    h1 { color: #1e3a5f; border-bottom: 2px solid #1e3a5f; padding-bottom: 8px; }
    .score { font-size: 48px; font-weight: bold; color: {{ score_color }}; }
    .meta { color: #666; margin-bottom: 24px; }
    table { width: 100%; border-collapse: collapse; margin-top: 16px; }
    th, td { border: 1px solid #ddd; padding: 10px; text-align: left; }
    th { background: #f5f5f5; }
    .pass { color: #16a34a; }
    .fail { color: #dc2626; }
    .warning { color: #ca8a04; }
    .disclaimer { margin-top: 40px; font-size: 12px; color: #888; border-top: 1px solid #eee; padding-top: 16px; }
  </style>
</head>
<body>
  <h1>LC Pre-Check Report</h1>
  <p class="meta">
    LC Reference: <strong>{{ lc_reference }}</strong><br>
    Generated: {{ generated_at }}<br>
    Beneficiary: {{ beneficiary }}<br>
    Applicant: {{ applicant }}
  </p>

  <div class="score">{{ compliance_score }}%</div>
  <p>{{ passed }} of {{ total_checks }} checks passed
     {% if major_discrepancies > 0 %} — <strong>{{ major_discrepancies }} major issue(s)</strong>{% endif %}
  </p>

  <h2>Check Results</h2>
  <table>
    <tr>
      <th>Check</th>
      <th>Status</th>
      <th>Severity</th>
      <th>Expected</th>
      <th>Actual</th>
      <th>Explanation</th>
    </tr>
    {% for r in results %}
    <tr>
      <td>{{ r.rule_description }}</td>
      <td class="{{ r.status }}">{{ r.status | upper }}</td>
      <td>{{ r.severity }}</td>
      <td>{{ r.expected_value or '—' }}</td>
      <td>{{ r.actual_value or '—' }}</td>
      <td>{{ r.explanation }}</td>
    </tr>
    {% endfor %}
  </table>

  <p class="disclaimer">
    This report is an advisory pre-check only. It does not constitute a compliance certification
    or guarantee of bank acceptance. A qualified trade finance professional should review all
    documents before submission.
  </p>
</body>
</html>
"""


class ReportService:
    def generate_pdf(
        self,
        transaction_id: uuid.UUID,
        lc_reference: str | None,
        beneficiary: str | None,
        applicant: str | None,
        score_data: dict,
        results: list[RuleCheckResult],
    ) -> str:
        score = score_data["compliance_score"]
        score_color = "#16a34a" if score >= 80 else "#ca8a04" if score >= 50 else "#dc2626"

        html = Template(REPORT_TEMPLATE).render(
            lc_reference=lc_reference or "N/A",
            beneficiary=beneficiary or "N/A",
            applicant=applicant or "N/A",
            generated_at=datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC"),
            compliance_score=score,
            score_color=score_color,
            passed=score_data["passed"],
            total_checks=score_data["total_checks"],
            major_discrepancies=score_data["major_discrepancies"],
            results=results,
        )

        try:
            from weasyprint import HTML

            pdf_bytes = HTML(string=html).write_pdf()
        except Exception:
            # Fallback: store HTML if WeasyPrint unavailable
            pdf_bytes = html.encode("utf-8")

        key = storage_service.make_key(transaction_id, "reports", f"compliance_report_{transaction_id}.pdf")
        return storage_service.upload_file(pdf_bytes, key, "application/pdf")


report_service = ReportService()
