"""Tests for the scoring engine (engine/). Run from the project folder: python -m pytest tests"""
import io
import json
import re
import socket
import subprocess
import sys
import zipfile
from pathlib import Path

import docx
import pytest
from reportlab.lib.pdfencrypt import StandardEncryption
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "engine"
FIXTURES = Path(__file__).resolve().parent / "fixtures"
sys.path.insert(0, str(SCRIPTS))
import analyze_resume as az  # noqa: E402
import extract_text as ex  # noqa: E402
import score_resume as sc  # noqa: E402

SAMPLE_RESUME = (FIXTURES / "sample_resume.txt").read_text(encoding="utf-8")
SAMPLE_JOB = (FIXTURES / "sample_job_description.txt").read_text(encoding="utf-8")
JOB = "Requirements:\n- Python and Flask\n- SQL\n- Docker\nNice to have:\n- AWS\n"


def run(resume, job, extra=(), layout=None):
    """Both stages, with the same JSON round trip the command line uses."""
    match = json.loads(json.dumps(az.analyze(resume, job, extra, layout)))
    return json.loads(json.dumps(sc.score(match)))


def status(report):
    return {s["skill"]: s["status"] for s in report["skills"]}


def priority(job):
    return {s["skill"]: s["priority"] for s in run("x", job)["skills"]}


def code_of(function, *args):
    with pytest.raises((az.InputError, sc.InputError, ex.InputError)) as caught:
        function(*args)
    return caught.value.code


def cli(script, *args, cwd=None, piped=False):
    path = SCRIPTS / script
    command = [sys.executable, "-" if piped else str(path), *map(str, args)]
    return subprocess.run(command, input=path.read_bytes() if piped else None,
                          capture_output=True, cwd=cwd, timeout=120)


def make_pdf(pages, encrypt=None):
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, encrypt=encrypt)
    for lines in pages:
        for i, line in enumerate(lines):
            pdf.drawString(50, 800 - 16 * i, line)
        pdf.showPage()
    pdf.save()
    return buffer.getvalue()


def make_docx(paragraphs, table=None, header=None, columns=1):
    document = docx.Document()
    for text in paragraphs:
        document.add_paragraph(text)
    if table:
        grid = document.add_table(rows=len(table), cols=len(table[0]))
        for r, row in enumerate(table):
            for c, value in enumerate(row):
                grid.cell(r, c).text = value
    if header:
        document.sections[0].header.paragraphs[0].text = header
    if columns > 1:
        from docx.oxml.ns import qn
        cols = document.sections[0]._sectPr.find(qn("w:cols"))
        cols.set(qn("w:num"), str(columns))
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


# ---------- reading documents ----------

def test_pdf_text_is_extracted_page_by_page():
    pytest.importorskip("pdfplumber")
    text, layout = ex.extract(make_pdf([["Skills Python"], ["Docker Kubernetes"]]), "cv.pdf")
    assert layout["format"] == "pdf"
    assert {"Python", "Docker", "Kubernetes"} <= set(status(run(text, "Python, Docker, Kubernetes")))
    assert set(status(run(text, "Python, Docker, Kubernetes")).values()) == {"listed"}


def test_docx_text_and_layout_facts():
    data = make_docx(["Asha"], table=[["Skills", "Python, SQL"]], header="asha@example.com Docker", columns=2)
    text, layout = ex.extract(data, "CV.DOCX")
    assert "Python, SQL" in text and "Docker" in text
    assert layout["tables"] == 1 and layout["columns"] == 2 and layout["contact_only_in_header"]
    points = sum(i["points"] for i in run(text, JOB, layout=layout)["readability"]["issues"])
    assert points >= 35  # table, columns, header-only contact


def test_text_box_is_counted_once():
    document = make_docx(["placeholder"])
    xml = ('<w:p><w:r><w:pict><v:textbox xmlns:v="urn:schemas-microsoft-com:vml">'
           '<w:txbxContent><w:p><w:r><w:t>Kubernetes</w:t></w:r></w:p></w:txbxContent>'
           '</v:textbox></w:pict></w:r></w:p>')
    source = zipfile.ZipFile(io.BytesIO(document))
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as target:
        for item in source.infolist():
            data = source.read(item.filename)
            if item.filename == "word/document.xml":
                data = data.replace(b"<w:body>", b"<w:body>" + xml.encode())
            target.writestr(item, data)
    text, layout = ex.extract(out.getvalue(), "cv.docx")
    assert text.count("Kubernetes") == 1 and layout["text_boxes"] == 1 and layout["images"] == 0


def test_plain_text_and_powershell_utf16():
    assert ex.extract(b"\xef\xbb\xbfPython developer", "cv.txt")[0] == "Python developer"
    assert ex.extract("Python developer".encode("utf-16"), "cv.txt")[0] == "Python developer"


def test_windows_line_endings_and_paths_with_spaces(tmp_path):
    folder = tmp_path / "My Resume Files"
    folder.mkdir()
    (folder / "my cv.txt").write_bytes(SAMPLE_RESUME.replace("\n", "\r\n").encode("utf-8"))
    (folder / "the job.txt").write_bytes(SAMPLE_JOB.replace("\n", "\r\n").encode("utf-8"))
    first = cli("analyze_resume.py", "--resume", folder / "my cv.txt", "--job", folder / "the job.txt")
    (folder / "match.json").write_bytes(first.stdout)
    second = cli("score_resume.py", "--match", folder / "match.json")
    assert json.loads(second.stdout) == run(SAMPLE_RESUME, SAMPLE_JOB)


def test_utf16_files_work_in_both_stages(tmp_path):
    (tmp_path / "cv.txt").write_text(SAMPLE_RESUME, encoding="utf-16")
    (tmp_path / "job.txt").write_text(SAMPLE_JOB, encoding="utf-16")
    first = cli("analyze_resume.py", "--resume", "cv.txt", "--job", "job.txt", cwd=tmp_path)
    (tmp_path / "match.json").write_text(first.stdout.decode(), encoding="utf-16")
    second = cli("score_resume.py", "--match", "match.json", cwd=tmp_path)
    assert json.loads(second.stdout)["overall_score"] == run(SAMPLE_RESUME, SAMPLE_JOB)["overall_score"]


# ---------- bad input ----------

def test_empty_inputs():
    assert code_of(az.analyze, "  \n", JOB) == "empty_resume"
    assert code_of(az.analyze, "Python", "  \n") == "empty_job"
    assert code_of(ex.extract, b"", "cv.txt") == "no_text"
    assert code_of(ex.extract, make_pdf([[]]), "cv.pdf") in ("no_text", "pdf_reader_unavailable")
    assert code_of(ex.extract, make_docx([]), "cv.docx") == "no_text"


def test_invalid_documents():
    assert code_of(ex.extract, b"hello", "cv.doc") == "unsupported_type"
    assert code_of(ex.extract, b"not a pdf", "cv.pdf") == "invalid_file"
    assert code_of(ex.extract, b"not a docx", "cv.docx") == "invalid_file"
    assert code_of(ex.extract, b"PKgarbage", "cv.docx") == "invalid_file"
    assert code_of(ex.extract, b"x" * (ex.MAX_FILE_BYTES + 1), "cv.txt") == "file_too_large"
    assert code_of(ex.extract, b"a " * ex.MAX_CHARS, "cv.txt") == "file_too_large"


def test_locked_and_long_pdf():
    pytest.importorskip("pdfplumber")
    locked = make_pdf([["Python"]], encrypt=StandardEncryption("secret"))
    assert code_of(ex.extract, locked, "cv.pdf") == "invalid_file"
    assert code_of(ex.extract, make_pdf([["a"]] * 16), "cv.pdf") == "too_many_pages"


def test_missing_pdf_library_is_explained(monkeypatch):
    monkeypatch.setitem(sys.modules, "pypdf", None)
    monkeypatch.setitem(sys.modules, "pdfplumber", None)
    assert code_of(ex.extract, make_pdf([["Python"]]), "cv.pdf") == "pdf_reader_unavailable"


def test_hostile_docx_xml_and_expansion():
    for body in (b'<!DOCTYPE x [<!ENTITY a "aaaa">]><x>&a;</x>', b"0" * (ex.MAX_PART_BYTES + 1)):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("word/document.xml", body)
        assert code_of(ex.extract, buffer.getvalue(), "cv.docx") in ("invalid_file", "file_too_large")


@pytest.mark.parametrize("script,args,expected", [
    ("analyze_resume.py", [], "bad_arguments"),
    ("analyze_resume.py", ["--resume", "cv.txt"], "bad_arguments"),
    ("analyze_resume.py", ["--resume", "none.txt", "--job", "cv.txt"], "file_not_found"),
    ("analyze_resume.py", ["--resume", "cv.docx", "--job", "cv.txt"], "unsupported_type"),
    ("analyze_resume.py", ["--resume", "bad.json", "--job", "cv.txt"], "invalid_input"),
    ("analyze_resume.py", ["--resume", "big.txt", "--job", "cv.txt"], "input_too_large"),
    ("score_resume.py", [], "bad_arguments"),
    ("score_resume.py", ["--match", "cv.txt"], "invalid_input"),
    ("score_resume.py", ["--match", "failed.json"], "invalid_input"),
    ("score_resume.py", ["--match", "partial.json"], "invalid_input"),
    ("extract_text.py", [], "bad_arguments"),
    ("extract_text.py", ["none.pdf"], "file_not_found"),
])
def test_errors_are_json_with_exit_status_2(tmp_path, script, args, expected):
    files = {"cv.txt": b"Python", "cv.docx": make_docx(["Python"]), "bad.json": b'{"words": 1}',
             "big.txt": b"a" * (az.MAX_BYTES + 1), "failed.json": b'{"ok": false}',
             "partial.json": b'{"stage": "match", "version": "2.0.0"}'}
    for name, data in files.items():
        (tmp_path / name).write_bytes(data)
    result = cli(script, *args, cwd=tmp_path)
    assert result.returncode == 2, result.stdout + result.stderr
    assert json.loads(result.stdout)["error"]["code"] == expected


# ---------- matching ----------

@pytest.mark.parametrize("text,expected", [
    ("Skills: C, C++, C#, R, Go", {"C", "C++", "C#", "R", "Go"}),
    ("Built with ASP.NET and Node.js.", {".NET", "Node.js"}),
    ("PYTHON, REACT, SQL", {"Python", "React", "SQL"}),
    ("We use CI/CD and T-SQL", {"CI/CD", "SQL"}),
])
def test_technical_skills_are_recognised(text, expected):
    assert expected <= {n for n, _, patterns in az.SKILLS if az.found(patterns, text)}


@pytest.mark.parametrize("text", [
    "I want to go to market quickly", "I would like to express interest", "Vivek C. Kumar",
    "Joined in Spring 2024", "Take the rest of the day", "mail me at someone@mail.net",
])
def test_ordinary_english_is_not_a_skill(text):
    assert not [n for n, _, patterns in az.SKILLS if az.found(patterns, text)]


def test_demonstrated_listed_learning_and_negated():
    resume = ("Skills\nPython, Docker\nProjects\n- Built a Flask service for 10 users\n"
              "Summary\nCurrently learning AWS. I have no experience with SQL.")
    assert status(run(resume, JOB)) == {"Flask": "demonstrated", "Python": "listed", "Docker": "listed",
                                        "AWS": "learning", "SQL": "missing"}


def test_negation_does_not_count_as_a_skill():
    report = run("I have no experience with Docker. Python and Flask.", "Python, Flask, Docker")
    assert status(report)["Docker"] == "missing"


def test_listed_scores_less_than_demonstrated():
    listed = run("Skills\nPython, Flask, Docker", "Python, Flask, Docker")
    shown = run("Projects\n- Built a Python and Flask app with Docker", "Python, Flask, Docker")
    assert listed["scores"]["skills_alignment"]["score"] == 60
    assert shown["scores"]["skills_alignment"]["score"] == 100
    assert listed["scores"]["experience_relevance"]["score"] == 0


def test_either_or():
    job = "Requirements: Python, Flask or Django, and SQL."
    report = run("Skills: Python, Flask, SQL", job)
    assert status(report)["Django"] == "not_needed" and "Django" not in report["keywords"]["missing"]
    assert report["scores"]["job_match"]["score"] == 100
    listed = run("Skills: Python, Flask, SQL", job)["scores"]
    assert listed["skills_alignment"]["score"] == 60 and listed["experience_relevance"]["score"] == 0
    neither = run("Python SQL", "Python, SQL, Power BI or Tableau.")
    assert neither["scores"]["job_match"]["score"] == 67


def test_required_preferred_and_headings():
    assert priority(JOB) == {"Python": "required", "Flask": "required", "SQL": "required",
                             "Docker": "required", "AWS": "preferred"}
    for heading in ("Good to have skills:", "Nice to Have Skills", "**Preferred Skills**"):
        assert priority(heading + "\nDocker") == {"Docker": "preferred"}
    assert priority("Preferred Skills\nAWS\nMust Have Skills\nGit") == {"AWS": "preferred", "Git": "required"}
    assert set(priority("Required: Python, C#")) == {"Python", "C#"}
    duties = "Responsibilities:\n- Deploy with Docker on AWS\nRequirements:\n- Git\nNice to have:\n- AWS"
    assert priority(duties) == {"Docker": "required", "Git": "required", "AWS": "preferred"}
    assert priority("Python\nWhat we offer:\nDocker training and AWS credits") == {"Python": "required"}


def test_extra_skills_must_appear_in_the_job():
    job = "Accountant: Tally, GST filing, ledger reconciliation and payroll."
    report = run("Tally and payroll work", job, ["ledger reconciliation", "payroll", "Kafka", "MS Excel"])
    assert {"Tally", "GST", "ledger reconciliation", "payroll"} == set(status(report))
    assert any("Kafka" in w for w in report["warnings"])


def test_missing_keywords_and_other_skills():
    report = run("Python and Java", "Python, Docker, Kubernetes. Dashboards, dashboards.")
    assert {"Docker", "Kubernetes", "dashboard"} <= set(report["keywords"]["missing"])
    assert report["other_resume_skills"] == ["Java"]


def test_nonmatching_resume():
    chef = "I am a chef and have cooked in a hotel kitchen for five years."
    report = run(chef, JOB)
    assert report["overall_score"] <= 15 and report["scores"]["job_match"]["score"] == 0
    assert report["rating"] == "Low match"


def test_too_few_requirements_means_no_overall_score():
    report = run("I sell things", "We need a friendly shop assistant.")
    assert report["overall_score"] is None and report["rating"] is None and report["warnings"]


def test_job_with_very_many_requirements():
    names = [n for n, _, _ in az.SKILLS]
    job = "Requirements:\n" + "\n".join(f"- {n}" for n in names * 3)
    report = run("Python developer", job)
    assert len(report["skills"]) > 80 and len(report["keywords"]["found"]) + len(report["keywords"]["missing"]) >= 80
    assert 0 <= report["overall_score"] <= 100


# ---------- qualifications, sections, readability ----------

def test_years_ignore_company_history_and_use_dates():
    job = "We have 25 years of experience in the industry. You need 2+ years of experience in Python."
    report = run("Experience\nIntern, Jan 2022 - Dec 2022\nDeveloper, 2023 - 2024", job)
    assert report["experience_years"] == {"required": 2.0, "found": 2.0, "source": "estimated from dates"}


def test_years_written_in_words():
    job = "Minimum three years of experience with Python."
    report = run("Summary\nTwo years of experience building Python tools.", job)
    assert report["experience_years"] == {"required": 3.0, "found": 2.0, "source": "stated"}
    assert sc.stated_years("No one has experience here, only 5 years of experience in sales") == 5.0
    assert sc.stated_years("Experience: one of the best teams") is None


def test_overlapping_dates_count_once():
    lines = [("experience", "Jan 2022 - Dec 2022"), ("experience", "Jun 2022 - Dec 2022")]
    assert sc.dated_years(lines) == 1.0
    assert sc.dated_years([("education", "2019 - 2023")]) is None


def test_degrees():
    report = run("Education\nMCA, pursuing, 2026", "Bachelor's degree. Python, SQL, Git")
    assert report["education"] == {"required": "Bachelor's", "found": "Master's",
                                   "in_progress": True, "meets": True}
    assert sc.degrees("Scrum Master in charge of MS Office") == []


def test_certifications():
    job = "Requirements:\n- AWS Certified Cloud Practitioner certification\n- Python"
    held = run("Certifications\nAWS Certified Cloud Practitioner", job)
    other = run("Certifications\nDiploma in yoga certificate", job)
    assert held["certifications"]["asked"][0]["status"] == "found"
    assert other["certifications"]["asked"][0]["status"] == "not found"


def test_sections_contact_and_lines_to_improve():
    report = run(SAMPLE_RESUME, SAMPLE_JOB)
    assert all(report["sections"].values()) and all(report["contact"].values())
    assert report["lines_to_improve"][0]["reason"] == "weak opening"
    assert not run("Worked 2019 - 2022", JOB)["contact"]["phone"]


# ---------- scoring consistency ----------

def test_overall_is_the_stated_weighted_average():
    report = run(SAMPLE_RESUME, SAMPLE_JOB)
    scores = report["scores"].values()
    assert sum(s["weight"] for s in scores) == 100
    assert report["overall_score"] == int(sum(s["score"] * s["weight"] for s in scores) / 100 + 0.5)


def test_same_input_same_output_and_repetition_adds_nothing():
    assert run(SAMPLE_RESUME, SAMPLE_JOB) == run(SAMPLE_RESUME, SAMPLE_JOB)
    once, many = run("Skills\nPython Flask", JOB), run("Skills\n" + "Python Flask " * 40, JOB)
    for name in ("job_match", "skills_alignment", "keyword_coverage", "experience_relevance"):
        assert once["scores"][name] == many["scores"][name]


def test_adding_real_evidence_never_lowers_a_score():
    before = run(SAMPLE_RESUME, SAMPLE_JOB)
    after = run(SAMPLE_RESUME.replace("Projects\n", "Projects\n- Deployed a Docker service on AWS for 50 users\n"),
                SAMPLE_JOB)
    for name, value in before["scores"].items():
        assert after["scores"][name]["score"] >= value["score"], name
    assert after["overall_score"] > before["overall_score"]


# ---------- end to end, privacy and safety ----------

@pytest.mark.parametrize("piped", [False, True])
def test_pipeline_from_the_command_line(tmp_path, piped):
    (tmp_path / "cv.docx").write_bytes(make_docx(SAMPLE_RESUME.splitlines()))
    (tmp_path / "job.txt").write_text(SAMPLE_JOB, encoding="utf-8")
    steps = [("extract_text.py", ["cv.docx"], "cv.json"),
             ("analyze_resume.py", ["--resume", "cv.json", "--job", "job.txt"], "match.json"),
             ("score_resume.py", ["--match", "match.json"], "report.json")]
    for script, args, output in steps:
        result = cli(script, *args, cwd=tmp_path, piped=piped)
        assert result.returncode == 0, result.stdout
        (tmp_path / output).write_bytes(result.stdout)
    report = json.loads((tmp_path / "report.json").read_text(encoding="utf-8"))
    assert report["ok"] and report["overall_score"] == run(SAMPLE_RESUME, SAMPLE_JOB)["overall_score"]
    assert sorted(p.name for p in tmp_path.iterdir()) == ["cv.docx", "cv.json", "job.txt", "match.json",
                                                          "report.json"]


def test_report_holds_no_contact_details_or_full_text():
    text = json.dumps(run(SAMPLE_RESUME.replace("40 staff", "40 staff, call +91 98765 43210"), SAMPLE_JOB))
    assert "example@example.com" not in text and "98765 43210" not in text and "90000 00000" not in text
    assert "resume_text" not in text


def test_no_network(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("network used")
    monkeypatch.setattr(socket, "socket", refuse)
    assert run(SAMPLE_RESUME, SAMPLE_JOB)["ok"]


def test_planted_modules_in_the_working_folder_are_ignored(tmp_path):
    for module in ("json.py", "re.py", "argparse.py", "zipfile.py", "math.py"):
        (tmp_path / module).write_text("raise SystemExit('planted code ran')", encoding="utf-8")
    (tmp_path / "cv.txt").write_text(SAMPLE_RESUME, encoding="utf-8")
    (tmp_path / "job.txt").write_text(SAMPLE_JOB, encoding="utf-8")
    result = cli("analyze_resume.py", "--resume", "cv.txt", "--job", "job.txt", cwd=tmp_path, piped=True)
    assert result.returncode == 0, result.stdout + result.stderr


def test_scripts_have_no_risky_calls():
    banned = r"\b(?:subprocess|socket|urllib|requests|http\.client|os\.system|os\.environ|getenv|eval\(|exec\(|shutil)\b"
    for script in SCRIPTS.glob("*.py"):
        assert not re.search(banned, script.read_text(encoding="utf-8")), script.name
