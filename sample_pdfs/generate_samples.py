"""Generate realistic multi-page sample PDF documents for testing and demos."""

from pathlib import Path
from typing import List, Tuple

from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer


def build_pdf(output_path: Path, title: str, subtitle: str, pages: List[List[Tuple[str, str]]]) -> None:
    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=LETTER,
        leftMargin=0.9 * inch,
        rightMargin=0.9 * inch,
        topMargin=0.85 * inch,
        bottomMargin=0.85 * inch,
        title=title,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "DocTitle",
        parent=styles["Title"],
        fontSize=20,
        leading=24,
        spaceAfter=6,
    )
    subtitle_style = ParagraphStyle(
        "DocSubtitle",
        parent=styles["Normal"],
        fontSize=11,
        leading=15,
        textColor="#475569",
        spaceAfter=18,
    )
    heading_style = ParagraphStyle(
        "SectionHeading",
        parent=styles["Heading2"],
        fontSize=13,
        leading=17,
        spaceBefore=12,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "Body",
        parent=styles["Normal"],
        fontSize=10.5,
        leading=15.5,
        spaceAfter=10,
    )

    story = [Paragraph(title, title_style), Paragraph(subtitle, subtitle_style)]

    for page_idx, sections in enumerate(pages):
        if page_idx > 0:
            story.append(PageBreak())
        for heading, body in sections:
            story.append(Paragraph(heading, heading_style))
            for para in body.strip().split("\n\n"):
                story.append(Paragraph(para.strip(), body_style))
            story.append(Spacer(1, 4))

    doc.build(story)


def generate_all(output_dir: Path) -> List[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    created: List[Path] = []

    # 1. Enterprise Employee Handbook (3 pages)
    handbook_path = output_dir / "enterprise_employee_handbook.pdf"
    build_pdf(
        handbook_path,
        "NovaTech Solutions — Employee Handbook (2026 Edition)",
        "Internal People Operations & Compliance Policy | Document Code: HR-POL-2026",
        pages=[
            [
                (
                    "1. Company Overview & Work Schedule",
                    "NovaTech Solutions operates on a hybrid-first engineering and operations model. "
                    "Standard core collaboration hours are 10:00 AM to 4:00 PM in the employee's primary time zone, "
                    "Monday through Friday. Employees are expected to work 40 hours per week unless an approved "
                    "part-time arrangement is documented with Human Resources.\n\n"
                    "New hires complete a 90-day onboarding period that includes security awareness training, "
                    "architecture orientation, and bi-weekly milestone reviews with their hiring manager.",
                ),
                (
                    "2. Remote Work & Home Office Stipend",
                    "Full-time employees are eligible for a one-time home office setup stipend of $1,500 USD "
                    "during their first 60 days of employment. Receipts must be submitted through the Expensify "
                    "portal within 30 days of purchase. Eligible items include ergonomic chairs, standing desks, "
                    "external monitors, noise-canceling headsets, and dock adapters.\n\n"
                    "In addition, NovaTech provides a recurring monthly remote connectivity allowance of $85 USD "
                    "to cover high-speed internet and mobile data expenses.",
                ),
            ],
            [
                (
                    "3. Paid Time Off (PTO) & Parental Leave",
                    "All full-time employees accrue 22 days of Paid Time Off (PTO) per calendar year, accrued "
                    "monthly on a pro-rata basis. Up to 5 unused PTO days may be carried over into the following "
                    "calendar year; any remaining excess days expire on December 31.\n\n"
                    "Employees also receive 12 paid company holidays and up to 10 paid sick days per year. "
                    "Parental leave provides 16 weeks of 100% paid leave for primary and secondary caregivers "
                    "following the birth or adoption of a child, available after 6 months of continuous service.",
                ),
                (
                    "4. Learning & Professional Development Budget",
                    "NovaTech invests $2,400 USD per employee each fiscal year for conferences, technical "
                    "certifications, books, and accredited university coursework. Requests above $1,000 require "
                    "written pre-approval from the employee's department director at least 14 days prior to registration.",
                ),
            ],
            [
                (
                    "5. Information Security & Acceptable Use",
                    "All company laptops must enable full-disk encryption (FileVault or BitLocker) and automatic "
                    "screen locking after 5 minutes of inactivity. Multi-Factor Authentication (MFA) via hardware "
                    "security key or authenticator app is mandatory for GitHub, AWS, Google Workspace, and VPN access.\n\n"
                    "Suspected security incidents, phishing attempts, or lost devices must be reported to "
                    "security@novatech.example within 2 hours of discovery. Failure to report a lost device "
                    "within 24 hours may result in disciplinary action.",
                ),
            ],
        ],
    )
    created.append(handbook_path)

    # 2. Commercial SaaS MSA Contract (3 pages)
    contract_path = output_dir / "commercial_saas_msa_contract.pdf"
    build_pdf(
        contract_path,
        "Master Subscription Agreement (MSA) — CloudVault Enterprise",
        "Agreement Reference: MSA-CV-2026-089 | Confidential Legal Instrument",
        pages=[
            [
                (
                    "Article 1. Definitions and Scope of Services",
                    "This Master Subscription Agreement ('Agreement') is entered into between CloudVault Systems Inc. "
                    "('Provider') and Meridian Legal Group LLP ('Customer'). Provider grants Customer a non-exclusive, "
                    "non-transferable right to access and use the CloudVault Enterprise Document Platform during the "
                    "Subscription Term solely for Customer's internal business operations.\n\n"
                    "The Initial Subscription Term is twenty-four (24) months commencing on the Effective Date of "
                    "January 15, 2026, with automatic twelve (12) month renewal terms unless either party delivers "
                    "written notice of non-renewal at least sixty (60) days prior to the end of the then-current term.",
                ),
                (
                    "Article 2. Fees and Payment Terms",
                    "Annual subscription fees are $48,000 USD per year for up to 150 named seats, invoiced annually "
                    "in advance. All undisputed invoices are payable within thirty (30) calendar days of invoice date "
                    "(Net 30). Overdue amounts accrue late interest at 1.25% per month or the maximum rate permitted by law.",
                ),
            ],
            [
                (
                    "Article 3. Service Level Agreement (SLA) & Uptime Credits",
                    "Provider guarantees a Monthly Uptime Percentage of at least 99.95% excluding scheduled "
                    "maintenance windows announced at least 72 hours in advance. If Monthly Uptime falls between "
                    "99.0% and 99.94%, Customer is entitled to a service credit equal to 10% of the monthly pro-rata fee. "
                    "If Monthly Uptime falls below 99.0%, Customer is entitled to a 25% service credit.\n\n"
                    "Critical Severity-1 production outages carry a guaranteed initial engineering response time of "
                    "thirty (30) minutes, 24 hours per day, 7 days per week.",
                ),
                (
                    "Article 4. Data Security, Residency, and Privacy",
                    "Customer retains sole ownership of all Customer Data uploaded to the platform. Provider shall "
                    "encrypt Customer Data in transit using TLS 1.3 and at rest using AES-256 encryption. "
                    "By default, all Customer Data and vector indexes are stored exclusively within the US-East "
                    "and EU-Central sovereign cloud regions as selected by Customer.\n\n"
                    "Provider shall notify Customer in writing within forty-eight (48) hours of confirming any "
                    "unauthorized access or security breach affecting Customer Data.",
                ),
            ],
            [
                (
                    "Article 5. Limitation of Liability & Governing Law",
                    "Except for indemnification obligations, confidentiality breaches, or gross negligence, "
                    "neither party's aggregate cumulative liability arising out of this Agreement shall exceed "
                    "the total fees actually paid by Customer to Provider during the twelve (12) months immediately "
                    "preceding the event giving rise to liability.\n\n"
                    "Either party may terminate this Agreement for material breach if the breaching party fails to "
                    "cure such breach within thirty (30) days after receiving written notice. Upon termination, "
                    "Provider will make Customer Data available for export for forty-five (45) days before permanent deletion.\n\n"
                    "This Agreement is governed by and construed in accordance with the laws of the State of Delaware, "
                    "United States, without regard to conflict-of-law principles.",
                ),
            ],
        ],
    )
    created.append(contract_path)

    # 3. University AI Course Syllabus (2 pages)
    syllabus_path = output_dir / "university_ai_course_syllabus.pdf"
    build_pdf(
        syllabus_path,
        "CS-418: Applied Natural Language Processing & Retrieval-Augmented Systems",
        "Apex Institute of Technology | Department of Computer Science | Fall Semester 2026",
        pages=[
            [
                (
                    "Course Information & Instructor Office Hours",
                    "Instructor: Dr. Ananya Deshmukh (a.deshmukh@apex-tech.edu). "
                    "Lectures take place every Tuesday and Thursday from 2:00 PM to 3:30 PM in Turing Hall, Room 204. "
                    "Dr. Deshmukh holds weekly office hours on Wednesdays from 3:00 PM to 5:00 PM in Gates Building, "
                    "Suite 412, or via Zoom by appointment.\n\n"
                    "Prerequisites: CS-205 Data Structures & Algorithms, MATH-210 Linear Algebra, and proficiency in Python.",
                ),
                (
                    "Grading Breakdown & Late Submission Policy",
                    "Final course grades are computed using the following weighted distribution: "
                    "Programming Assignments (4 assignments, 35% total), Midterm Examination (20%), "
                    "Capstone RAG Engineering Project (30%), and Weekly Paper Reading Quizzes (15%).\n\n"
                    "Each student receives a total of four (4) late grace days across the entire semester for "
                    "programming assignments, with a maximum of 2 grace days used on any single assignment. "
                    "Late work submitted after grace days are exhausted incurs a 15% penalty per day.",
                ),
            ],
            [
                (
                    "Capstone Project Requirements & Schedule",
                    "Teams of 2 to 3 students will design and deploy an end-to-end Retrieval-Augmented Generation "
                    "application over domain-specific documents. Systems must demonstrate quantitative retrieval "
                    "evaluation (Recall@5 and Mean Reciprocal Rank), hallucination mitigation, and inline source citations.\n\n"
                    "Key Deadlines: Team Formation & Proposal due October 9, 2026; Midterm Checkpoint Demo due "
                    "November 6, 2026; Final Live Demo and 8-page Technical Report due December 11, 2026.",
                ),
                (
                    "Academic Integrity Policy",
                    "Students may discuss high-level algorithmic concepts with peers, but all submitted code and "
                    "written analysis must be the original work of the student or capstone team. External open-source "
                    "libraries must be explicitly cited in the repository README. Plagiarism or undisclosed copying "
                    "results in an automatic zero on the assignment and referral to the Academic Honor Board.",
                ),
            ],
        ],
    )
    created.append(syllabus_path)

    return created


if __name__ == "__main__":
    out_dir = Path(__file__).resolve().parent
    files = generate_all(out_dir)
    for f in files:
        print(f"Generated: {f} ({f.stat().st_size:,} bytes)")
