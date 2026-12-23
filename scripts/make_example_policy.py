"""Write demo/example_policy.pdf, a fictional policy for trying the "your policy" upload.

It copies the awkward parts of real policies: a table of details, a header and footer on every
page, clause numbers such as C.1, standard exclusion codes, and lists that run over a page.

Run from the project folder:  python scripts/make_example_policy.py
"""
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

TARGET = Path(__file__).resolve().parent.parent / "demo" / "example_policy.pdf"
NUMBER = "EX/1042/77120/2026/00"

BODY = ParagraphStyle("body", fontName="Helvetica", fontSize=9, leading=12, spaceAfter=3)
BOLD = ParagraphStyle("bold", parent=BODY, fontName="Helvetica-Bold", spaceBefore=5, keepWithNext=1)
MAIN = ParagraphStyle("main", parent=BOLD, fontSize=11, leading=15, spaceBefore=9)
ITEM = ParagraphStyle("item", parent=BODY, leftIndent=12, spaceAfter=1)

SCHEDULE = [
    ["Policy Number", NUMBER, "Plan Name", "Meadow Health Secure"],
    ["Policyholder", "Asha Verma", "Mobile", "90000 00000"],
    ["Email", "asha.verma@example.com", "Period", "01/04/2026 to 31/03/2027"],
    ["Policy Type", "Family floater", "Sum Insured", "Rs 7,50,000"],
    ["Room Category", "Single private room", "Co-payment", "10% of each claim"],
    ["Total Premium", "Rs 24,680", "Cumulative Bonus", "Rs 1,12,500"],
]
PEOPLE = [
    ["Insured Person", "Relationship", "Date of Birth", "Pre-existing Disease"],
    ["Asha Verma", "Self", "14/08/1984", "Type 2 diabetes"],
    ["Rohan Verma", "Spouse", "02/11/1982", "None declared"],
    ["Tara Verma", "Daughter", "23/05/2015", "None declared"],
]
OPTIONS = [
    ["Optional Cover", "Chosen", "Limit"],
    ["Consumables Cover", "Yes", "Up to Sum Insured"],
    ["Maternity Cover", "No", "Not applicable"],
    ["Hospital Daily Cash", "Yes", "Rs 1,500 per day"],
]

# "# " main heading, "## " clause heading, "- " list item, anything else is a paragraph.
WORDING = """
# SECTION A. PREAMBLE
This Policy is a contract between You and Example General Insurance Company Limited. It is based on the information You gave in the proposal form. The Policy Schedule, this wording and any endorsement must be read together. If the Schedule and the wording differ, the Schedule applies.
# SECTION B. DEFINITIONS
B.1 Accident means a sudden, unforeseen and involuntary event caused by external, visible and violent means.
B.2 Co-payment means a cost sharing requirement under which You bear a specified percentage of the admissible claim amount. A co-payment does not reduce the Sum Insured.
B.3 Hospital means an institution with at least 10 in-patient beds in towns with a population below 10 lakh, and at least 15 in-patient beds in all other places, with qualified nursing staff on duty round the clock.
B.4 Medically Necessary Treatment means treatment which is required for the medical management of the illness or injury, does not exceed the level of care necessary, and has been prescribed by a medical practitioner.
B.5 Pre-existing Disease means any condition, ailment, injury or disease that was diagnosed by a physician, or for which medical advice or treatment was received, within 36 months before the first policy with Us began.
# SECTION C. BENEFITS COVERED UNDER THE POLICY
## C.1 In-patient Treatment
We will pay the Medical Expenses for Hospitalisation of more than 24 hours. Room rent is covered for the room category shown in the Schedule. Intensive care unit charges are covered at actuals. If You choose a higher room category, We will pay the associated medical expenses in the same proportion as the eligible room rent bears to the actual room rent.
## C.2 Pre-hospitalisation Expenses
We will pay medical expenses incurred in the 45 days immediately before admission, provided the in-patient claim is accepted.
## C.3 Post-hospitalisation Expenses
We will pay medical expenses incurred in the 75 days immediately after discharge, provided the in-patient claim is accepted.
## C.4 Day Care Treatment
We will pay for listed procedures that need less than 24 hours of Hospitalisation because of technological advancement. Out-patient treatment is not covered under this benefit.
## C.5 Road Ambulance
We will pay up to Rs 3,000 per Hospitalisation for transfer by a registered ambulance to the nearest suitable Hospital.
## C.6 Cataract Treatment
Expenses for cataract surgery are limited to Rs 35,000 per eye, in each Policy Year, after the waiting period in Clause E.2.
## C.7 AYUSH Treatment
In-patient treatment under Ayurveda, Yoga, Unani, Siddha and Homeopathy is covered up to 50% of the Sum Insured in an AYUSH hospital.
## C.8 Organ Donor Expenses
We will pay the donor's in-patient expenses for harvesting an organ donated to an Insured Person. The donor's pre and post hospitalisation expenses and the cost of the organ are not covered.
## C.9 Domiciliary Treatment
Treatment at home is covered up to 10% of the Sum Insured if the patient cannot be moved to a Hospital or no room is available, and the treatment lasts more than 3 days.
# SECTION D. OPTIONAL COVERS
The covers in this Section apply only if the Schedule shows that they have been chosen.
## D.1 Consumables Cover
We will pay for the items in Annexure I that are otherwise not payable.
## D.2 Maternity Cover
We will pay up to Rs 45,000 for a normal delivery and up to Rs 60,000 for a caesarean delivery, after 36 months of continuous coverage. This cover is limited to two deliveries.
## D.3 Hospital Daily Cash
We will pay the daily amount shown in the Schedule for each completed day of Hospitalisation, from the second day, for a maximum of 30 days in a Policy Year.
# SECTION E. WAITING PERIODS
## E.1 Pre-Existing Diseases (Code- Excl01)
Expenses related to the treatment of a pre-existing disease and its direct complications shall be excluded until the expiry of 24 months of continuous coverage after the date of inception of the first policy with Us. Coverage after the expiry of 24 months is subject to the disease being declared at the time of application and accepted by Us.
## E.2 Specified Disease or Procedure Waiting Period (Code- Excl02)
Expenses related to the treatment of the conditions listed below shall be excluded until the expiry of 12 months of continuous coverage. This exclusion shall not apply to claims arising due to an accident.
- a) Cataract and other disorders of the lens
- b) Hernia of all types, and hydrocele
- c) Benign prostatic enlargement
- d) Gallbladder and kidney stones
- e) Piles, fissure and fistula
- f) Sinusitis, tonsillitis and deviated nasal septum
- g) Joint replacement, unless needed because of an accident
- h) Varicose veins and varicose ulcers
## E.3 30-Day Waiting Period (Code- Excl03)
Expenses related to the treatment of any illness within 30 days from the first policy commencement date shall be excluded, except claims arising due to an accident.
# SECTION F. EXCLUSIONS
We will not pay for any expense arising from or caused by any of the following.
## F.1 Standard Exclusions
Investigation and Evaluation (Code- Excl04)
Expenses for admission primarily for diagnostics and evaluation only.
Obesity and Weight Control (Code- Excl06)
Expenses for surgical treatment of obesity, unless the body mass index is 40 or more, or is 35 or more with a severe related illness, and the surgery is advised by a doctor.
Cosmetic or Plastic Surgery (Code- Excl08)
Expenses for cosmetic or plastic surgery to change appearance, unless for reconstruction following an accident, burns or cancer.
Hazardous or Adventure Sports (Code- Excl09)
Expenses for treatment needed because of taking part as a professional in hazardous or adventure sports, including para-jumping, rock climbing, mountaineering, rafting, scuba diving and hand gliding.
Refractive Error (Code- Excl15)
Expenses for the correction of eyesight due to refractive error less than 7.5 dioptres.
Sterility and Infertility (Code- Excl17)
Expenses related to sterility and infertility, including assisted reproduction services such as IVF.
## F.2 Specific Exclusions
- a) Any dental treatment or surgery, unless it needs Hospitalisation because of an accident.
- b) Spectacles, contact lenses, hearing aids, walking aids and any external medical equipment used at home.
- c) Treatment taken outside India.
- d) Vaccination, except after an animal bite.
- e) Treatment by a person who is not a registered medical practitioner, or by a member of the insured person's own family.
- f) Circumcision, unless needed to treat an illness or because of an accident.
- g) Stem cell therapy, except for bone marrow transplants for blood disorders.
- h) Injury or illness caused by war, invasion, act of a foreign enemy, civil war, rebellion or military power.
- i) Injury or illness caused by nuclear, chemical or biological weapons, or by radiation from nuclear fuel or waste.
- j) Intentional self-injury, or any injury while committing or trying to commit a crime with criminal intent.
- k) Charges for registration, administration, surcharges, medical records and non-medical services.
- l) Sleep apnoea treatment and sleep studies.
- m) Personal comfort items, including television, telephone, internet, laundry and food for visitors.
- n) Hair loss treatment, wigs and hair transplants of any kind.
- o) Treatment at a hospital that We have removed from Our list and told You about, except in a life threatening emergency until the patient is stable.
# SECTION G. CLAIMS PROCEDURE
## G.1 Cashless Claims
For planned treatment, You must send the pre-authorisation request at least 72 hours before admission. In an emergency, You must inform Us within 48 hours of admission or before discharge, whichever is earlier.
## G.2 Reimbursement Claims
You must send the claim form and all original documents to Us within 20 days of discharge. We may accept a delay if You show that it was beyond Your control.
## G.3 Settlement
We will settle or reject a claim within 15 days of receiving the last necessary document. If We are late, We will pay interest at 2% above the bank rate.
# SECTION H. GENERAL TERMS AND CONDITIONS
## H.1 Cumulative Bonus
The Sum Insured increases by 15% for each claim free Policy Year, up to a maximum of 75%. After a claim, the bonus is reduced at the same rate.
## H.2 Restoration of Sum Insured
If the Sum Insured is exhausted, We will restore it in full once in a Policy Year. The restored amount cannot be used for the same illness for which a claim was already paid.
## H.3 Free Look Period
You may return the Policy within 30 days of receiving it if You disagree with any of its terms.
## H.4 Grace Period
The grace period for paying the renewal premium is 30 days. If the premium is paid in instalments every month, it is 15 days.
## H.5 Changing the Sum Insured
You can ask to change the Sum Insured only at renewal. The waiting periods apply afresh to the increased amount.
## H.6 Complaints
Write to the Grievance Officer at care@example.com or call 1800-000-0000. If You are not satisfied within 14 days, You may approach the Insurance Ombudsman.
# ANNEXURE I ITEMS THAT ARE NOT PAYABLE UNLESS CONSUMABLES COVER IS CHOSEN
Gloves, masks, syringes, cotton, bandages, nebulisation kit, spirometer, blankets, baby food, tissue paper, admission kit, attendant charges and thermometer.
"""


def table(rows: list[list[str]], widths: list[int], head: bool) -> Table:
    style = [("FONT", (0, 0), (-1, -1), "Helvetica", 9), ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
             ("VALIGN", (0, 0), (-1, -1), "TOP")]
    if head:
        style.append(("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 9))
    return Table(rows, colWidths=[w * mm for w in widths], style=TableStyle(style), hAlign="LEFT")


def edges(canvas, document) -> None:
    canvas.saveState()
    canvas.setFont("Helvetica", 7.5)
    canvas.drawString(18 * mm, 286 * mm, f"Meadow Health Secure | Policy No. {NUMBER} | UIN: EXAMPLE00000V012627")
    canvas.drawString(18 * mm, 283 * mm, "FICTIONAL EXAMPLE. NOT A REAL POLICY, INSURER OR CUSTOMER.")
    canvas.drawString(18 * mm, 10 * mm, "Example General Insurance Company Limited, 1 Example Road, Example City")
    canvas.drawRightString(192 * mm, 10 * mm, f"Page {document.page}")
    canvas.restoreState()


def make(target: Path = TARGET, encrypt=None) -> Path:
    story = [
        Paragraph("POLICY SCHEDULE", MAIN), table(SCHEDULE, [32, 50, 34, 56], head=False), Spacer(1, 8),
        Paragraph("INSURED PERSON DETAILS", BOLD), table(PEOPLE, [45, 35, 35, 57], head=True), Spacer(1, 8),
        Paragraph("OPTIONAL COVERS CHOSEN", BOLD), table(OPTIONS, [60, 40, 72], head=True), Spacer(1, 8),
    ]
    for line in WORDING.strip().splitlines():
        for mark, style in (("## ", BOLD), ("# ", MAIN), ("- ", ITEM), ("", BODY)):
            if line.startswith(mark):
                story.append(Paragraph(escape(line[len(mark):]), style))
                break
    target.parent.mkdir(parents=True, exist_ok=True)
    SimpleDocTemplate(
        str(target), pagesize=A4, title="Fictional example policy", author="PolicyLens project", invariant=1,
        leftMargin=18 * mm, rightMargin=18 * mm, topMargin=18 * mm, bottomMargin=18 * mm, encrypt=encrypt,
    ).build(story, onFirstPage=edges, onLaterPages=edges)
    return target


if __name__ == "__main__":
    print("wrote", make())
