"""Unit tests for SWIFT MT700 LC text extraction parser."""

from app.services.extraction_service import extraction_service
from app.services.rule_engine import parse_date, normalize_amount

SAMPLE_SWIFT_LC = """
Report Header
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
.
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
(II) TESCO INDUSTRIES LLC, P.O.BOX 6720, SHARJAH, UAE,
BILL OF LADING MUST ALSO STATE:
(A) NAME, FULL ADDRESS AND TELEPHONE NUMBER OF THE CARRIERS
AGENT IN U.A.E.
(B) NAME, FULL ADDRESS AND TELEPHONE NUMBER OF ISSUER OF THE
BILL OF LADING
(C) SHIPMENT EFFECTED IN 1X20' FCL CLOSED CONTAINER .
(D) CONTAINER AND SEAL NUMBER(S).
(E) VESSEL IMO NUMBER.
(F) SHIPPING MARKS: TESCO/SHJ/UAE.
.
3. CERTIFICATE ISSUED BY THE CARRIER OR THEIR NAMED AGENTS,
Page 2 of 5
CONFIRMING THAT:
(A) SHIPMENT IS EFFECTED BY REGULAR OR CONFERENCE LINER VESSEL
ONLY.
(B) CARRYING VESSEL HOLDS VALID 'DOCUMENTS OF COMPLIANCE'(DOC)
OF I.S.M. CODE CERTIFICATION, COVERED UNDER INSTITUTE
CLASSIFICATION CLAUSE AND ENTERED INTO AN INTERNATIONAL GROUP
P AND I CLUB.
(C) CARRYING VESSEL IS ALLOWED TO ENTER THE U.A.E. PORTS.
(D) VESSEL IS LESS THAN 25 YEARS OF AGE AT THE TIME OF SAILING.
..
4. CERTIFICATE OF ORIGIN ISSUED BY LOCAL CHAMBER OF COMMERCE AND
INDUSTRY OR ''CHINA COUNCIL FOR THE PROMOTION OF INTERNATIONAL
TRADE'' IN THE EXPORTING COUNTRY:
(A) STATING GOODS ARE OF P.R. OF CHINA ORIGIN.
(B) SHOWING NAME AND ADDRESS OF THE MANUFACTURER OR PRODUCER.
.
5. BENEFICIARY'S PACKING LIST IN ONE ORIGINAL PLUS THREE COPIES.
.
6. CERTIFICATE OF WEIGHT IN ONE ORIGINAL PLUS THREE COPIES.
.
7. INSURANCE POLICY IN ORIGINAL(S) FOR THE FULL CIF GROSS VALUE
OF GOODS PLUS 10 % IN THE CURRENCY OF LETTER OF
CREDIT, SHOWING ASSURED/INSURED AS SHARJAH ISLAMIC BANK,
U.A.E., COVERING INSTITUTE CARGO CLAUSES 'A' - 1/1/09 ,
INSTITUTE WAR CLAUSES (CARGO) -1/1/09, INSTITUTE STRIKE
CLAUSES (CARGO) - 1/1/09, SHOWING FULL NAME,ADDRESS AND
TELEPHONE NUMBER OF THE INSURANCE COMPANY'S SETTLEMENT AGENT IN
U.A.E, AND STATING/CONFIRMING THE FOLLOWING:
(A) ALL CLAIMS UNDER THIS POLICY ARE PAYABLE IN DUBAI UAE IN THE
CURRENCY OF LETTER OF CREDIT TO THE ORDER OF SHARJAH ISLAMIC
BANK, U.A.E, ONLY.
(B) THAT THE COVER IS NOT SUBJECT TO ANY FRANCHISE OR AN
EXCESS(DEDUCTIBLE).
(C) FULL PREMIUM PRE-PAID.
(D) SHARJAH ISLAMIC BANK , U.A.E. OR THEIR AGENTS, SHALL ALWAYS
HAVE THE RIGHT TO CLAIM UNDER THIS POLICY,WHEN NECESSARY.
"""


def test_parse_swift_lc():
    fields = extraction_service._parse_swift_lc_text(SAMPLE_SWIFT_LC)
    field_map = {f["field_name"]: f["field_value"] for f in fields}

    assert field_map.get("lc_reference_number") == "ILC00021891HOTR"
    assert field_map.get("currency") == "USD"
    assert normalize_amount(field_map.get("amount")) == 70100.0
    assert "SHANGHAI" in field_map.get("port_of_loading", "").upper()
    assert "JEBEL ALI" in field_map.get("port_of_discharge", "").upper()
    assert "TESCO" in field_map.get("applicant", "").upper()
    assert "ZHEJIANG YOUFENG" in field_map.get("beneficiary", "").upper()

    issue_date = parse_date(field_map.get("issue_date"))
    expiry_date = parse_date(field_map.get("expiry_date"))
    shipment_date = parse_date(field_map.get("latest_shipment_date"))

    assert issue_date is not None and issue_date.year == 2025 and issue_date.month == 9
    assert expiry_date is not None and expiry_date.year == 2025 and expiry_date.month == 11
    assert shipment_date is not None and shipment_date.year == 2025 and shipment_date.month == 10
