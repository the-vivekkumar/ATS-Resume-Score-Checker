"""Tests for the website (app.py). Run from the project folder: python -m pytest tests"""
import hashlib
import io
import logging
import re
import tempfile
from pathlib import Path

import pytest

import app as web
import test_engine as e

ROOT = Path(__file__).resolve().parents[1]
FETCH = {"X-Requested-With": "fetch"}
# SHA-256 checks for the selected replacement background images.
BACKGROUND_ART = {
    "resume-ats-bg-v2.jpg": "781d8efb8fab4ae230d0c8aea74ee483b0f8983336d6398dde6036b6fed3da62",
    "resume-ats-result-bg-v2.jpg": "f16c77a45df97429350442939a94dc1acd80c542d22869270e1cb70d310934d5",
}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(web, "limiter", web.RateLimiter(0))  # no rate limit unless a test asks for one
    web.app.config["TESTING"] = True
    return web.app.test_client()


def post(client, data=None, name="cv.txt", job=e.SAMPLE_JOB, headers=None, **fields):
    data = e.SAMPLE_RESUME.encode() if data is None else data
    form = {"resume": (io.BytesIO(data), name), "jobdesc": job, **fields}
    return client.post("/result", data=form, content_type="multipart/form-data", headers=headers or {})


def score_of(response):
    return int(re.search(r'data-score="(\d+)"', response.get_data(as_text=True)).group(1))


# --- pages, headers, assets ---------------------------------------------------------------

def test_pages_load_with_security_headers(client):
    for path in ("/", "/how-scoring-works", "/static/style.css", "/static/app.js", "/static/favicon.svg"):
        response = client.get(path)
        assert response.status_code == 200, path
        assert "default-src 'self'" in response.headers["Content-Security-Policy"]
        assert response.headers["X-Content-Type-Options"] == "nosniff"
        assert response.headers["X-Frame-Options"] == "DENY"
    assert client.get("/").headers["Cache-Control"] == "no-store"
    assert "no-store" not in client.get("/static/style.css").headers.get("Cache-Control", "")
    assert client.get("/result").status_code == 302


def test_health_check(client):
    assert client.get("/healthz").get_json() == {"status": "ok", "version": web.VERSION}


def test_replacement_background_art_is_served(client):
    for name, digest in BACKGROUND_ART.items():
        assert hashlib.sha256((ROOT / "static" / name).read_bytes()).hexdigest() == digest, name
        assert client.get(f"/static/{name}").status_code == 200
    css = (ROOT / "static" / "style.css").read_text(encoding="utf-8")
    assert "resume-ats-bg-v2.jpg" in css and "resume-ats-result-bg-v2.jpg" in css


def test_pages_have_one_h1_a_language_and_a_viewport(client):
    for path in ("/", "/how-scoring-works", "/nope"):
        html = client.get(path).get_data(as_text=True)
        assert '<html lang="en">' in html and 'name="viewport"' in html, path
        assert html.count("<h1") == 1, path
    assert 'for="jobdesc"' in client.get("/").get_data(as_text=True)


def test_no_inline_code_and_no_outside_requests():
    """The content security policy forbids inline code, so nothing may rely on it; nothing may load from elsewhere."""
    for path in [*(ROOT / "templates").glob("*.html"), ROOT / "static" / "style.css", ROOT / "static" / "app.js"]:
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"https?://", text), f"{path.name} mentions an outside address"
        if path.suffix == ".html":
            assert not re.search(r"<script(?![^>]*\bsrc=)", text), f"{path.name} has an inline script"
            assert " style=" not in text and not re.search(r"\son[a-z]+=", text), f"{path.name} has inline code"


def test_every_file_the_pages_refer_to_exists():
    static = ROOT / "static"
    named = set()
    for path in (ROOT / "templates").glob("*.html"):
        named |= set(re.findall(r"filename=['\"]([^'\"]+)['\"]", path.read_text(encoding="utf-8")))
    css = (static / "style.css").read_text(encoding="utf-8")
    named |= {m.split("?")[0].split("#")[0] for m in re.findall(r"url\(['\"]?([^)'\"]+)", css) if not m.startswith("data:")}
    assert {"style.css", "app.js", "favicon.svg"} <= {Path(n).name for n in named}
    for name in named:
        target = (static / name).resolve() if not name.startswith("../") else (static / name).resolve()
        assert target.is_file(), name


def test_reduced_motion_is_respected_in_css_and_script():
    assert "prefers-reduced-motion: reduce" in (ROOT / "static" / "style.css").read_text(encoding="utf-8")
    assert "prefers-reduced-motion" in (ROOT / "static" / "app.js").read_text(encoding="utf-8")


# --- real analysis through the website -------------------------------------------------------

@pytest.mark.parametrize("name,maker", [
    ("cv.txt", lambda: e.SAMPLE_RESUME.encode()),
    ("cv.docx", lambda: e.make_docx(e.SAMPLE_RESUME.splitlines())),
    ("cv.pdf", lambda: e.make_pdf([e.SAMPLE_RESUME.splitlines()])),
])
def test_each_format_gives_the_engine_score(client, name, maker):
    expected = e.run(e.SAMPLE_RESUME, e.SAMPLE_JOB)["overall_score"]
    response = post(client, maker(), name)
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert score_of(response) == expected == 75
    for part in ("Score breakdown", "What to fix first", "Skills the job asks for", "AWS"):
        assert part in html, part


def test_score_follows_the_resume_it_is_not_a_fixed_number(client):
    strong = score_of(post(client))
    bare = score_of(post(client, b"Alex Doe\nalex@example.com\nExperience\nWorked in a shop for two years.\n"))
    assert strong == 75 and bare < strong
    assert score_of(post(client)) == strong  # the same input always gives the same score


def test_resume_only_review_has_no_job_score(client):
    response = post(client, job="")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "data-score=" not in html  # there is nothing to match against, so no match score is invented
    assert "Add a job description to get a match score" in html


def test_extra_skills_are_used(client):
    resume = e.SAMPLE_RESUME.encode() + b"\nSkills: Kubernetes\n"
    html = post(client, resume, job="Requirements:\n- Python\n- Kubernetes\n- Flask\n").get_data(as_text=True)
    assert "Kubernetes" in html


def test_script_requests_get_a_fragment_and_plain_posts_a_full_page(client):
    fragment = post(client, headers=FETCH).get_data(as_text=True)
    page = post(client).get_data(as_text=True)
    assert "<html" not in fragment and 'id="report-title"' in fragment
    assert "<html" in page and 'id="report-title"' in page


# --- bad input -------------------------------------------------------------------------------

def test_missing_file_is_explained(client):
    response = client.post("/result", data={"jobdesc": "x"}, content_type="multipart/form-data")
    assert response.status_code == 400 and "Choose a resume file" in response.get_data(as_text=True)
    as_json = client.post("/result", data={"jobdesc": "x"}, content_type="multipart/form-data", headers=FETCH)
    assert as_json.status_code == 400 and "Choose a resume file" in as_json.get_json()["error"]


@pytest.mark.parametrize("name", ["cv.exe", "cv.doc", "cv.png", "cv", "cv.pdf.exe", "../../etc/passwd"])
def test_wrong_file_types_are_refused(client, name):
    response = post(client, b"Python Flask SQL", name, headers=FETCH)
    assert response.status_code == 400
    assert "PDF, DOCX or TXT" in response.get_json()["error"]


def test_damaged_files_are_explained_not_crashed(client):
    for name, data in (("cv.pdf", b"%PDF-1.4 this is not really a pdf"), ("cv.docx", b"PK not a zip"),
                       ("cv.docx", b"plain text pretending to be docx")):
        response = post(client, data, name, headers=FETCH)
        assert response.status_code == 400, name
        assert "could not be opened" in response.get_json()["error"], name


def test_empty_and_image_only_resumes_are_explained(client):
    for data in (b"", b"   \n\n  "):
        response = post(client, data, "cv.txt", headers=FETCH)
        assert response.status_code == 400 and "No text could be read" in response.get_json()["error"]
    blank_pdf = e.make_pdf([[]])
    assert post(client, blank_pdf, "cv.pdf", headers=FETCH).status_code == 400


def test_password_protected_pdf_is_explained(client):
    from reportlab.lib.pdfencrypt import StandardEncryption
    locked = e.make_pdf([["Python Flask SQL"]], encrypt=StandardEncryption("secret", canPrint=0))
    response = post(client, locked, "cv.pdf", headers=FETCH)
    assert response.status_code == 400 and "password" in response.get_json()["error"]


def test_upload_size_limits(client):
    limit = web.MAX_UPLOAD_BYTES
    at_limit = post(client, b"Python " * (limit // 7), "cv.txt", headers=FETCH)
    assert at_limit.status_code == 400  # inside the byte limit, but past the reader's text-length limit
    assert "too large" in at_limit.get_json()["error"]
    over = post(client, b"a" * (limit + 10), "cv.txt", headers=FETCH)
    assert over.status_code == 400 and "too large" in over.get_json()["error"]
    way_over = post(client, b"a" * (limit + 3 * 1024 * 1024), "cv.txt", headers=FETCH)
    assert way_over.status_code == 413 and "5 MB" in way_over.get_json()["error"]
    page = post(client, b"a" * (limit + 3 * 1024 * 1024), "cv.txt")
    assert page.status_code == 413 and "5 MB" in page.get_data(as_text=True)


def test_job_description_limit_and_typed_text_is_returned(client):
    job = "Python " * 10_000
    response = post(client, job=job)
    html = response.get_data(as_text=True)
    assert response.status_code == 400 and "50,000 characters" in html
    assert "Python Python" in html  # what the person typed comes back in the form


def test_unknown_pages_and_methods_use_the_site_design(client):
    missing = client.get("/nope")
    assert missing.status_code == 404 and "does not exist" in missing.get_data(as_text=True)
    assert "Content-Security-Policy" in missing.headers
    assert client.post("/").status_code == 405


# --- safety ----------------------------------------------------------------------------------

def test_text_from_the_resume_and_job_is_escaped(client):
    evil = "<script>alert(1)</script>"
    resume = e.SAMPLE_RESUME.replace("Developed REST APIs in Flask", f"Developed {evil} REST APIs in Flask")
    html = post(client, resume.encode(), job=e.SAMPLE_JOB + f"\n- {evil}\n- <img src=x onerror=alert(2)>\n",
                extra=f"{evil},<b>bold</b>").get_data(as_text=True)
    assert evil not in html and "<img src=x" not in html and "<b>bold</b>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html  # shown as text, not run
    assert not re.search(r"<script(?![^>]*\bsrc=)", html)


def test_rate_limit(client, monkeypatch):
    monkeypatch.setattr(web, "limiter", web.RateLimiter(3))
    codes = [post(client, headers=FETCH).status_code for _ in range(5)]
    assert codes == [200, 200, 200, 429, 429]
    blocked = post(client, headers=FETCH)
    assert blocked.headers["Retry-After"] == "60" and "Too many checks" in blocked.get_json()["error"]
    assert client.get("/").status_code == 200  # only checking a resume is limited


def test_rate_limit_window_moves_on():
    limiter = web.RateLimiter(2)
    assert limiter.allow("a", 0) and limiter.allow("a", 1) and not limiter.allow("a", 2)
    assert limiter.allow("b", 2)  # another visitor is unaffected
    assert limiter.allow("a", 61)  # the first hit is a minute old
    assert web.RateLimiter(0).allow("a")  # 0 turns the limit off


def test_unexpected_failure_is_friendly_and_logs_no_resume_text(client, monkeypatch, caplog):
    def boom(*args, **kwargs):
        raise RuntimeError("SECRET RESUME TEXT jane@example.com")
    monkeypatch.setattr(web.analyze_resume, "analyze", boom)
    web.app.config["PROPAGATE_EXCEPTIONS"] = False
    with caplog.at_level(logging.DEBUG):
        response = post(client, headers=FETCH)
    assert response.status_code == 500 and "Something went wrong" in response.get_json()["error"]
    body = response.get_data(as_text=True) + caplog.text
    assert "SECRET RESUME TEXT" not in body and "Traceback" not in body
    assert "RuntimeError" in caplog.text


@pytest.mark.parametrize("name,maker", [
    ("cv.txt", lambda: e.SAMPLE_RESUME.encode()),
    ("cv.docx", lambda: e.make_docx(e.SAMPLE_RESUME.splitlines())),
    ("cv.pdf", lambda: e.make_pdf([e.SAMPLE_RESUME.splitlines()])),
])
def test_uploads_never_touch_the_disk(client, monkeypatch, tmp_path, name, maker):
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    monkeypatch.setenv("TMPDIR", str(tmp_path))
    assert post(client, maker(), name).status_code == 200
    assert post(client, b"damaged", "cv.pdf").status_code == 400
    assert list(tmp_path.iterdir()) == []


# --- configuration ---------------------------------------------------------------------------

def test_every_setting_the_app_reads_is_in_env_example():
    source = (ROOT / "app.py").read_text(encoding="utf-8")
    used = set(re.findall(r'env_number\("([A-Z_]+)"', source)) | set(re.findall(r'environ\.get\("([A-Z_]+)"', source))
    listed = set(re.findall(r"^#?\s*([A-Z_]+)=", (ROOT / ".env.example").read_text(encoding="utf-8"), re.M))
    assert used and used <= listed, used - listed


def test_env_example_holds_no_secrets():
    text = (ROOT / ".env.example").read_text(encoding="utf-8")
    assert not re.search(r"(?i)(key|token|secret|password)\s*=\s*\S", text)


def test_bad_numeric_settings_fall_back_to_the_default(monkeypatch):
    for value, expected in (("7", 7), ("999999", 5), ("-4", 5), ("0", 5), ("banana", 5), ("", 5)):
        monkeypatch.setenv("X_TEST", value)
        assert web.env_number("X_TEST", 5, 1, 10) == expected, value
    monkeypatch.delenv("X_TEST")
    assert web.env_number("X_TEST", 5, 1, 10) == 5
    monkeypatch.setenv("X_TEST", "0")
    assert web.env_number("X_TEST", 30, 0, 100) == 0  # 0 is allowed where the range includes it


def test_production_defaults():
    assert web.app.debug is False
    source = (ROOT / "app.py").read_text(encoding="utf-8")
    assert "debug=True" in source and source.count("debug=True") == 1  # only in the FLASK_DEBUG=1 branch
    assert web.MAX_UPLOAD_BYTES <= 5 * 1024 * 1024
