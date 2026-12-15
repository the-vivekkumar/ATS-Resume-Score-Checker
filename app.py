"""ATS Resume Score Checker: the website.

Local:       python app.py            then open http://127.0.0.1:5000
Production:  waitress-serve --host=0.0.0.0 --port=$PORT app:app   (see Procfile)

Settings come from environment variables; see .env.example. Uploaded resumes are read in
memory, scored, and never written to disk or kept.
"""
import io
import os
import threading
import time
import traceback
from collections import defaultdict, deque
from pathlib import Path

from flask import Flask, Request, jsonify, make_response, redirect, render_template, request, url_for
from werkzeug.exceptions import HTTPException, RequestEntityTooLarge
from werkzeug.middleware.proxy_fix import ProxyFix

from engine import analyze_resume, extract_text, score_resume

VERSION = "2.0.0"
NO_JOB = "No job description."
MAX_JOB_CHARS = 50_000


def env_number(name, default, low, high):
    """Read an integer setting, falling back to the default when it is missing or silly."""
    try:
        value = int(os.environ.get(name, default))
    except ValueError:
        return default
    return value if low <= value <= high else default


MAX_UPLOAD_BYTES = env_number("MAX_UPLOAD_MB", 5, 1, 5) * 1024 * 1024  # the reader's own limit is 5 MB
RATE_LIMIT = env_number("RATE_LIMIT_PER_MINUTE", 30, 0, 100_000)  # 0 turns the limit off


class MemoryUploadRequest(Request):
    """Keep uploads in memory. The default would spill files over 500 KB into temporary files."""

    def _get_file_stream(self, total_content_length, content_type, filename=None, content_length=None):
        return io.BytesIO()


app = Flask(__name__)
app.request_class = MemoryUploadRequest
app.config.update(
    MAX_CONTENT_LENGTH=MAX_UPLOAD_BYTES + 1024 * 1024,  # the file plus the text fields
    MAX_FORM_MEMORY_SIZE=512 * 1024,
    SEND_FILE_MAX_AGE_DEFAULT=86400,
)
if os.environ.get("TRUST_PROXY") == "1":  # only behind a proxy you control, such as a hosting platform
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

SCORE_NAMES = {
    "job_match": "Job description match",
    "skills_alignment": "Skills alignment",
    "experience_relevance": "Experience relevance",
    "keyword_coverage": "Keyword coverage",
    "completeness": "Resume completeness",
    "ats_readability": "ATS readability",
}
STATUS = {"demonstrated": "Shown in use", "listed": "Listed only", "learning": "Learning",
          "missing": "Not found", "not_needed": "Not needed"}
ADVICE = {
    "missing_required_skills": ("Required skills not found", "If you have used them, add each with a real "
                                "example. If not, do not claim them. A small project or course can close the gap."),
    "degree_not_detected": ("Required degree not found", "If you hold it, state it clearly under Education."),
    "contact_not_detected": ("Contact details not found", "Add your email and phone as normal text in the page."),
    "experience_length_not_stated": ("Length of experience unclear", "Add the month and year to each role."),
    "experience_below_requirement": ("Less experience than asked", "Wording cannot fix this. Put your most "
                                     "relevant work and projects first."),
    "listed_but_not_demonstrated": ("Listed but not shown in use", "Add a line showing where you used each one, "
                                    "if you did."),
    "missing_preferred_skills": ("Preferred skills not found", "Add them only if they are true for you."),
    "soft_skills_not_shown": ("Soft skills not shown", "Describe something you did that shows it."),
    "certifications_not_found": ("Certification not found", "List it only if you hold it."),
    "responsibilities_not_supported": ("Job duties your resume does not support", "Describe similar work you "
                                       "have really done, if any."),
    "sections_not_found": ("Sections not found", "Add each one under a standard heading."),
    "add_to_skills_section": ("Missing from your Skills list", "You already show these in your work, "
                              "so add them to Skills."),
    "degree_still_in_progress": ("Degree still in progress", "State the expected completion date."),
}
PROBLEMS = {
    "unsupported_type": "Upload a PDF, DOCX or TXT file. Older .doc files need to be saved as DOCX first.",
    "invalid_file": "That file could not be opened. It may be damaged or password-protected. "
                    "Save it again, or upload it in another format.",
    "no_text": "No text could be read from that file. Scanned or image-only resumes cannot be read. "
               "Upload a text PDF, a DOCX or a TXT file.",
    "file_too_large": "That file is too large. The limits are 5 MB, 15 pages and about 100,000 characters.",
    "too_many_pages": "That PDF has more than 15 pages. Upload a shorter version.",
    "pdf_reader_unavailable": "PDF reading is not set up on this server. Upload a DOCX or TXT file instead.",
    "empty_resume": "The resume contains no text.",
    "input_too_large": "The resume or the job description is too long. Shorten it and try again.",
}
SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
                               "font-src 'self'; connect-src 'self'; form-action 'self'; object-src 'none'; "
                               "frame-ancestors 'none'; base-uri 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "X-Frame-Options": "DENY",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}


class RateLimiter:
    """Fixed-window limit per client address, kept in memory. One process only."""

    def __init__(self, per_minute):
        self.per_minute = per_minute
        self.hits = defaultdict(deque)
        self.lock = threading.Lock()

    def allow(self, client, now=None):
        if not self.per_minute:
            return True
        now = time.monotonic() if now is None else now
        with self.lock:
            window = self.hits[client]
            while window and now - window[0] >= 60:
                window.popleft()
            if len(window) >= self.per_minute:
                return False
            window.append(now)
            if len(self.hits) > 10_000:  # forget clients that have gone quiet
                for key in [k for k, v in self.hits.items() if not v or now - v[-1] >= 60]:
                    del self.hits[key]
            return True


limiter = RateLimiter(RATE_LIMIT)


def from_script():
    return request.headers.get("X-Requested-With") == "fetch"


def problem(message, status):
    """Answer a failure as JSON for the page script, or as a page for plain form posts."""
    if from_script():
        return make_response(jsonify(error=message), status)
    if request.path == "/result" and status in (400, 413, 429):
        keep = status == 400  # give the typed text back, except when the form itself was refused
        page = render_template("index.html", scene="upload", error=message,
                               job=request.form.get("jobdesc", "") if keep else "",
                               extra=request.form.get("extra", "") if keep else "")
        return make_response(page, status)
    return make_response(render_template("error.html", scene="upload", status=status, message=message), status)


@app.after_request
def add_headers(response):
    response.headers.update(SECURITY_HEADERS)
    if request.is_secure:
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
    if request.endpoint != "static":
        response.headers["Cache-Control"] = "no-store"  # result pages quote the resume
    return response


@app.get("/")
def home():
    return render_template("index.html", scene="upload", error=None, job="", extra="")


@app.get("/how-scoring-works")
def how():
    return render_template("how.html", scene="upload", names=SCORE_NAMES, weights=score_resume.WEIGHTS)


@app.get("/healthz")
def health():
    return jsonify(status="ok", version=VERSION)


@app.route("/result", methods=["GET", "POST"])
def result():
    if request.method == "GET":
        return redirect(url_for("home"))
    if not limiter.allow(request.remote_addr or "unknown"):
        response = problem("Too many checks in a short time. Wait a minute and try again.", 429)
        response.headers["Retry-After"] = "60"
        return response

    upload = request.files.get("resume")
    if not upload or not upload.filename:
        return problem("Choose a resume file first.", 400)
    job = request.form.get("jobdesc", "").strip()
    if len(job) > MAX_JOB_CHARS:
        return problem(f"The job description is longer than {MAX_JOB_CHARS:,} characters. Shorten it.", 400)
    extra = [item.strip() for item in request.form.get("extra", "")[:500].split(",") if item.strip()]

    try:
        data = upload.read(MAX_UPLOAD_BYTES + 1)
        if len(data) > MAX_UPLOAD_BYTES:
            raise extract_text.InputError("file_too_large", "too large")
        text, layout = extract_text.extract(data, upload.filename)
        match = analyze_resume.analyze(text, job or NO_JOB, extra, layout)
        report = score_resume.score(match)
    except (extract_text.InputError, analyze_resume.InputError, score_resume.InputError) as error:
        return problem(PROBLEMS.get(error.code, "That file could not be read. Try another file."), 400)

    similarity = report.get("wording_similarity")
    if report["overall_score"] is not None:
        headline, label = report["overall_score"], report["rating"]
    elif job and similarity is not None:
        headline, label = round(similarity), "Wording similarity (no overall score for this job post)"
    else:
        headline, label = None, None
    context = dict(report=report, resume_only=not job, headline=headline, label=label,
                   names=SCORE_NAMES, status=STATUS, advice=ADVICE, scene="result",
                   shown=[s["skill"] for s in report["skills"] if s["status"] == "demonstrated"])
    return render_template("_report.html" if from_script() else "result.html", **context)


@app.errorhandler(RequestEntityTooLarge)
def too_large(_error):
    return problem("That upload is too large. Resumes are limited to 5 MB.", 413)


@app.errorhandler(HTTPException)
def http_problem(error):
    messages = {404: "That page does not exist.", 405: "That page does not accept this request."}
    return problem(messages.get(error.code, error.description or "The request could not be handled."),
                   error.code or 500)


@app.errorhandler(Exception)
def unexpected(error):
    # Log where it happened, never the message: error text can quote the resume.
    frames = traceback.extract_tb(error.__traceback__)
    where = f"{Path(frames[-1].filename).name}:{frames[-1].lineno}" if frames else "unknown"
    app.logger.error("Unhandled %s at %s", type(error).__name__, where)
    return problem("Something went wrong while checking that resume. Try another file or try again later.", 500)


def main():
    port = env_number("PORT", 5000, 1, 65535)
    if os.environ.get("FLASK_DEBUG") == "1":  # for development only; bound to this computer
        app.run(host="127.0.0.1", port=port, debug=True)
        return
    from waitress import serve

    host = os.environ.get("HOST", "127.0.0.1")
    print(f"ATS Resume Score Checker {VERSION} running at http://{host}:{port}  (Ctrl+C to stop)")
    serve(app, host=host, port=port, threads=4, max_request_body_size=MAX_UPLOAD_BYTES + 2 * 1024 * 1024,
          inbuf_overflow=MAX_UPLOAD_BYTES + 3 * 1024 * 1024)


if __name__ == "__main__":
    main()
