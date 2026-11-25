"""Build the D1-D7 PDFs from the Markdown files in docs/src.

    pip install markdown
    python docs/build_docs.py

Fill in docs/group_info.json first - names, roll numbers and group number go
on every cover page. Output: docs/build/*.html and docs/pdf/*.pdf.
PDFs are printed with Microsoft Edge or Google Chrome (headless). Diagrams are
Mermaid and need an internet connection while building.
"""
import html
import json
import re
import shutil
import subprocess
from datetime import date
from pathlib import Path

import markdown

DOCS = Path(__file__).resolve().parent
SRC, BUILD, PDF = DOCS / "src", DOCS / "build", DOCS / "pdf"
INFO = json.loads((DOCS / "group_info.json").read_text(encoding="utf-8"))
MEMBERS = INFO["members"]

BROWSERS = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser",
]

EVIDENCE = [
    ("Scenario 1 - pay before due date", [
        ("04_checkout.png", "Payment page: fee, late fee Rs 0, amount held 15 minutes"),
        ("05_payment_received.png", "Payment received, pass issued"),
        ("06_receipt.png", "E-receipt"),
        ("07_bus_pass.png", "Digital bus pass with QR code")]),
    ("Scenario 2 - pay after due date", [
        ("39_office_semester_rule.png", "Office sets due date in the past, Rs 100/day, max Rs 2,000"),
        ("41_late_fee_checkout.png", "Student now sees a Rs 400 late fee (4 days)"),
        ("41b_late_fee_receipt.png", "Receipt shows the late fee line")]),
    ("Scenario 3 - gateway times out after deducting (constraint A)", [
        ("10_timeout_confirming.png", "Card 4000 0000 0000 9995: payment held as 'Confirming with your bank'"),
        ("11_timeout_home.png", "Home page tells the student not to pay again"),
        ("26_timeout_now_confirmed.png", "After the bank confirms, the same payment turns to paid")]),
    ("Scenario 4 - Pay clicked twice", [
        ("12_pay_again_goes_to_status.png", "Opening the pay page again while processing goes to the status page; no second charge (TC-04 series)")]),
    ("Scenario 5 - route change mid-semester (constraint B)", [
        ("13_change_route_options.png", "Difference shown for every route (prorated)"),
        ("14_change_route_checkout.png", "R-02 to R-03: Rs 4,440 for 112 of 126 days left"),
        ("16_new_pass.png", "New pass for R-03"),
        ("17_check_old_pass_cancelled.png", "Old pass rejected on the R-02 bus"),
        ("18_check_new_pass_valid.png", "New pass accepted on the R-03 bus"),
        ("37_change_cheaper_refund.png", "Cheaper route: switched at once, refund queued"),
        ("38_office_refund_pending.png", "Refund waiting in the office")]),
    ("Scenario 6 - expired, fake or other-route pass", [
        ("19_check_fake.png", "Made-up code rejected (security check)"),
        ("20_check_wrong_route.png", "R-01 pass on an R-03 bus rejected, both routes named"),
        ("21_staff_report_form.png", "Report form pre-filled after a rejection")]),
    ("Scenario 7 - bad login", [
        ("43_login_unknown.png", "Unregistered roll number"),
        ("44_login_wrong_password.png", "Wrong password - same message"),
        ("45_login_locked.png", "Locked after 5 attempts")]),
    ("Scenario 8 - fee changed while paying", [
        ("22_fee_change_checkout_before.png", "Student opens payment page at Rs 24,000"),
        ("23_office_fee_changed.png", "Office changes R-04 fee to Rs 26,000"),
        ("24_fee_change_paid_old_amount.png", "Student is charged the quoted Rs 24,000"),
        ("25_fee_change_receipt.png", "Receipt confirms Rs 24,000")]),
    ("Office screens", [
        ("30_office_dashboard.png", "Overview"),
        ("32_office_verified.png", "Payment verified against the gateway"),
        ("33_office_roster.png", "Route-wise paid / unpaid list"),
        ("42_office_report_defaulters.png", "Semester report with defaulters"),
        ("36_office_incidents.png", "Reports from bus staff")]),
]

GANTT_TASKS = [
    ("Planning", [("Problem, scope, stakeholders", "M1", "2026-11-02", "4d"),
                  ("Feasibility study", "M2", "2026-11-02", "4d"),
                  ("Risks & Gantt", "M3", "2026-11-04", "3d"),
                  ("D1 review & submit (M1 milestone)", "M4", "2026-11-07", "1d")]),
    ("Requirements", [("Student survey (10+)", "M2", "2026-11-06", "5d"),
                      ("Transport staff interview", "M4", "2026-11-09", "2d"),
                      ("FRs, NFRs, user stories", "M1", "2026-11-10", "4d"),
                      ("Use cases & traceability", "M3", "2026-11-11", "3d")]),
    ("Design", [("Architecture & tech choice", "M1", "2026-11-12", "3d"),
                ("ERD & schema", "M3", "2026-11-12", "4d"),
                ("Sequence diagrams (constraint A/B)", "M1", "2026-11-15", "3d"),
                ("Wireframes", "M2", "2026-11-13", "4d"),
                ("Class & security design", "M4", "2026-11-14", "3d")]),
    ("Development", [("Database, models, repositories", "M3", "2026-11-17", "4d"),
                     ("Payments, mock gateway, reconcile", "M1", "2026-11-18", "8d"),
                     ("Student screens & CSS", "M2", "2026-11-19", "8d"),
                     ("Office screens & reports", "M3", "2026-11-21", "8d"),
                     ("Auth, passes, bus staff, route change", "M4", "2026-11-19", "9d")]),
    ("Testing", [("Unit & scenario tests", "M1", "2026-11-26", "6d"),
                 ("Load test, bug log", "M3", "2026-11-28", "4d"),
                 ("Manual tests & screenshots", "M2", "2026-11-28", "4d"),
                 ("Security tests", "M4", "2026-11-29", "3d")]),
    ("Deployment & maintenance", [("Deployment guide", "M4", "2026-12-02", "3d"),
                                  ("User guide (all roles)", "M2", "2026-12-02", "4d"),
                                  ("Maintenance plan", "M3", "2026-12-03", "3d"),
                                  ("Demo video", "M1", "2026-12-05", "3d"),
                                  ("Final submission & viva prep", "M4", "2026-12-08", "3d")]),
]

CSS = """
@page { size: A4; margin: 18mm 16mm 18mm 16mm; }
body { font-family: "Segoe UI", Calibri, Arial, sans-serif; font-size: 10.5pt; color: #1d2733; line-height: 1.45; }
h1 { font-size: 18pt; color: #17324d; border-bottom: 3px solid #f4b400; padding-bottom: 4px; }
h2 { font-size: 14pt; color: #17324d; margin-top: 22px; border-bottom: 1px solid #d8dde3; padding-bottom: 3px; page-break-after: avoid; }
h3 { font-size: 11.5pt; color: #17324d; page-break-after: avoid; }
table { border-collapse: collapse; width: 100%; margin: 8px 0 14px; font-size: 9pt; page-break-inside: auto; }
tr { page-break-inside: avoid; }
th { background: #17324d; color: #fff; text-align: left; padding: 5px 6px; font-weight: 600; }
td { border-bottom: 1px solid #dfe3e8; padding: 4px 6px; vertical-align: top; }
tr:nth-child(even) td { background: #f7f8f6; }
code { font-family: Consolas, monospace; font-size: 8.8pt; background: #f1f2ee; padding: 0 3px; }
pre { background: #f4f5f1; border: 1px solid #dfe3e8; padding: 8px 10px; font-size: 8.5pt; white-space: pre-wrap; page-break-inside: avoid; }
pre code { background: none; padding: 0; }
blockquote { border-left: 4px solid #f4b400; background: #fff7dc; margin: 10px 0; padding: 6px 12px; }
.mermaid { text-align: center; margin: 10px 0 16px; page-break-inside: avoid; }
figure { margin: 10px 0 16px; text-align: center; page-break-inside: avoid; }
figure img { max-width: 100%; border: 1px solid #c9ced4; }
figure.narrow img { max-width: 48%; }
figcaption { font-size: 8.8pt; color: #5c6875; margin-top: 3px; }
.cover { height: 250mm; display: flex; flex-direction: column; page-break-after: always; }
.cover .top { border-top: 10px solid #17324d; border-bottom: 4px solid #f4b400; padding: 14px 0; }
.cover .uni { font-size: 12pt; color: #5c6875; letter-spacing: .5px; }
.cover .doc { font-size: 30pt; font-weight: 700; color: #17324d; margin-top: 60mm; }
.cover .sub { font-size: 16pt; color: #1d2733; margin-top: 4px; }
.cover .phase { font-size: 11pt; color: #9a5b00; margin-top: 6px; text-transform: uppercase; letter-spacing: 1px; }
.cover table { margin-top: auto; font-size: 10.5pt; }
.cover td { background: none !important; }
.wf-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
.wf { border: 1.5px solid #555; padding: 8px; font-family: Consolas, monospace; font-size: 8pt; background: #fff; page-break-inside: avoid; }
.wf-title { font-family: "Segoe UI", sans-serif; font-weight: 700; font-size: 9pt; margin-bottom: 6px; }
.wf-bar { background: #888; color: #fff; padding: 3px 6px; margin-bottom: 6px; }
.wf-row { display: flex; gap: 6px; align-items: flex-start; margin: 3px 0; }
.wf-box { border: 1px dashed #777; padding: 5px; margin: 4px 0; background: #f4f4f4; }
.wf-box.dark { background: #777; color: #fff; border-style: solid; }
.wf-box.sel { border: 2px solid #333; }
.wf-box.yellow { background: #ddd; border-style: solid; font-weight: bold; }
.wf-box.red { border: 2px solid #333; background: #e8e8e8; }
.wf-box.note, .note { font-style: italic; }
.wf-input { border: 1px solid #777; height: 14px; margin: 2px 0 5px; background: #fff; }
.wf-label { margin-top: 3px; }
.wf-btn { background: #444; color: #fff; text-align: center; padding: 4px; margin: 5px 0; }
.wf-btn.ghost { background: #fff; color: #333; border: 1px solid #444; }
.wf-tabs { border-bottom: 1px solid #777; margin-bottom: 4px; }
.wf-h { font-weight: bold; margin: 4px 0; }
.wf-small { font-size: 7pt; color: #555; }
.wf-qr { width: 54px; height: 54px; border: 1px solid #333; background: repeating-linear-gradient(45deg,#bbb 0 3px,#fff 3px 6px); display: flex; align-items: center; justify-content: center; font-weight: bold; }
.wf-phone { width: 62%; margin: 0 auto; border: 2px solid #333; border-radius: 10px; padding: 8px; }
"""


def members_table():
    rows = "\n".join(f"| {m['id']} | {m['name']} | {m['roll']} | {m['role']} |" for m in MEMBERS)
    return "| ID | Name | Roll no | Main responsibility |\n|---|---|---|---|\n" + rows


def gantt():
    names = {m["id"]: m["name"] for m in MEMBERS}
    lines = ["```mermaid", "gantt", "  title Project schedule (each bar shows the responsible member)",
             "  dateFormat YYYY-MM-DD", "  axisFormat %d %b"]
    table = ["| Phase | Task | Member | Start | Duration |", "|---|---|---|---|---|"]
    for phase, tasks in GANTT_TASKS:
        lines.append(f"  section {phase}")
        for task, mid, start, dur in tasks:
            lines.append(f"  {task} [{mid}] : {start}, {dur}")
            table.append(f"| {phase} | {task} | {mid} - {names.get(mid, mid)} | {start} | {dur} |")
    lines.append("```")
    return "\n".join(lines) + "\n\n" + "\n".join(table)


def evidence():
    out = []
    for title, shots in EVIDENCE:
        out.append(f"### {title}\n")
        for file, caption in shots:
            out.append(figure(file, caption))
    return "\n".join(out)


def figure(file, caption, cls=""):
    return (f'\n<figure class="{cls}"><img src="../screenshots/{file}">'
            f'<figcaption>{html.escape(caption)}</figcaption></figure>\n')


def fill(text):
    text = text.replace("{{MEMBERS_TABLE}}", members_table()).replace("{{GANTT}}", gantt())
    text = text.replace("{{GITHUB}}", INFO["github"]).replace("{{EVIDENCE}}", evidence())
    results = DOCS / "evidence" / "load_test_results.txt"
    text = text.replace("{{LOAD_RESULTS}}", results.read_text(encoding="utf-8").strip() if results.exists()
                        else "run load_test.py and copy load_test_results.txt to docs/evidence/")
    for i, m in enumerate(MEMBERS, start=1):
        text = text.replace(f"{{{{M{i}}}}}", f"{m['id']}<br>{m['name']}")
    for i in range(len(MEMBERS) + 1, 5):
        text = text.replace(f" {{{{M{i}}}}} |", " - |")
    text = text.replace("{{SIGN_ROWS}}", "\n".join(f"| {m['name']} | {m['roll']} | | |" for m in MEMBERS))
    text = re.sub(r"\{\{IMG:([^|}]+)\|([^|}]+)(?:\|(\w+))?\}\}",
                  lambda mm: figure(mm.group(1), mm.group(2), mm.group(3) or ""), text)
    return text


def mermaid_blocks(text):
    return re.sub(r"```mermaid\n(.*?)```",
                  lambda m: f'\n<div class="mermaid">\n{html.escape(m.group(1))}</div>\n', text, flags=re.S)


def cover(meta):
    rows = "".join(f"<tr><td>{html.escape(m['name'])}</td><td>{html.escape(m['roll'])}</td></tr>" for m in MEMBERS)
    return f"""
<div class="cover">
  <div class="top"><div class="uni">NATIONAL UNIVERSITY OF COMPUTER &amp; EMERGING SCIENCES &middot; {html.escape(INFO['campus'])}</div></div>
  <div class="doc">{html.escape(meta['title'])}</div>
  <div class="sub">{html.escape(meta.get('subtitle', ''))}</div>
  <div class="phase">{html.escape(meta.get('phase', ''))}</div>
  <table>
    <tr><th colspan="2">Submitted by - Group {html.escape(INFO['group_no'])}</th></tr>
    <tr><td><b>Name</b></td><td><b>Roll no</b></td></tr>
    {rows}
    <tr><td>Course</td><td>{html.escape(INFO['course'])}</td></tr>
    <tr><td>Instructor</td><td>{html.escape(INFO['instructor'])}</td></tr>
    <tr><td>Date</td><td>{html.escape(INFO['submission_date'])}</td></tr>
    <tr><td>Repository</td><td>{html.escape(INFO['github'])}</td></tr>
  </table>
</div>"""


def build_html(path):
    raw = path.read_text(encoding="utf-8")
    meta = {}
    m = re.match(r"---\n(.*?)\n---\n", raw, re.S)
    if m:
        for line in m.group(1).splitlines():
            key, _, value = line.partition(":")
            meta[key.strip()] = value.strip()
        raw = raw[m.end():]
    body = markdown.markdown(mermaid_blocks(fill(raw)), extensions=["tables", "fenced_code"])
    page = f"""<!doctype html><html><head><meta charset="utf-8"><title>{html.escape(meta.get('title', path.stem))}</title>
<style>{CSS}</style></head><body>
{cover(meta)}
<h1>{html.escape(meta.get('title', ''))}</h1>
{body}
<script src="https://cdn.jsdelivr.net/npm/mermaid@10.9.1/dist/mermaid.min.js"></script>
<script>mermaid.initialize({{startOnLoad: true, theme: "neutral", securityLevel: "loose",
  gantt: {{barHeight: 16, fontSize: 10, sectionFontSize: 11, leftPadding: 170}}}});</script>
</body></html>"""
    out = BUILD / f"{path.stem}.html"
    out.write_text(page, encoding="utf-8")
    return out


def find_browser():
    for b in BROWSERS:
        if Path(b).exists():
            return b
    return shutil.which("msedge") or shutil.which("google-chrome") or shutil.which("chromium")


def main():
    BUILD.mkdir(exist_ok=True)
    PDF.mkdir(exist_ok=True)
    browser = find_browser()
    profile = BUILD / ".browser-profile"
    for src in sorted(SRC.glob("*.md")):
        page = build_html(src)
        if not browser:
            print(f"built {page.name} (no Edge/Chrome found, open it and Print -> Save as PDF)")
            continue
        target = PDF / f"{src.stem}.pdf"
        subprocess.run([browser, "--headless=new", "--disable-gpu", f"--user-data-dir={profile}",
                        "--no-pdf-header-footer", "--virtual-time-budget=20000", "--run-all-compositor-stages-before-draw",
                        f"--print-to-pdf={target}", page.resolve().as_uri()],
                       check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180)
        print(f"{target.relative_to(DOCS.parent)}  {'ok' if target.exists() else 'FAILED'}")
    shutil.rmtree(profile, ignore_errors=True)


if __name__ == "__main__":
    main()
