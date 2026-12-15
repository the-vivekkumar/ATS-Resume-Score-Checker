"""Real-browser checks. Skipped when Playwright or its Chromium is not installed:
    pip install -r requirements-dev.txt && python -m playwright install chromium
"""
import pytest

pytest.importorskip("playwright.sync_api")
from playwright.sync_api import sync_playwright  # noqa: E402

import test_engine as e  # noqa: E402
from test_server import Running, environment, free_port  # noqa: E402

import sys  # noqa: E402

SUBMIT = "document.getElementById('submit').scrollIntoView({block:'center', behavior:'instant'})"


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("tmp")
    port = free_port()
    server = Running([sys.executable, "-m", "waitress", "--host=127.0.0.1", f"--port={port}", "app:app"],
                     environment(tmp, port), port, tmp)
    yield f"http://127.0.0.1:{port}/"
    server.stop()


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        try:
            chromium = p.chromium.launch()
        except Exception as error:  # the browser itself is not installed
            pytest.skip(f"Chromium is not available: {str(error).splitlines()[0]}")
        yield chromium
        chromium.close()


@pytest.fixture
def files(tmp_path):
    resume = tmp_path / "resume.docx"
    resume.write_bytes(e.make_docx(e.SAMPLE_RESUME.splitlines()))
    return resume


def check_resume(page, resume):
    page.set_input_files("#resume-upload", str(resume))
    page.fill("#jobdesc", e.SAMPLE_JOB)
    page.evaluate(SUBMIT)
    page.click("#submit")
    page.wait_for_selector("#score-number")


def test_whole_flow_with_real_results_and_no_outside_requests(browser, site, files):
    page = browser.new_page(viewport={"width": 1280, "height": 800})
    seen, problems = [], []
    page.on("request", lambda r: seen.append(r.url))
    page.on("console", lambda m: problems.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda err: problems.append(str(err)))
    page.goto(site)
    assert page.evaluate("document.body.dataset.scene") == "upload"
    check_resume(page, files)
    for _ in range(50):  # the number counts up for about 1.3 seconds before it settles on the real score
        if page.inner_text("#score-number").strip() == "75":
            break
        page.wait_for_timeout(100)
    assert page.inner_text("#score-number").strip() == "75"
    assert page.evaluate("document.body.dataset.scene") == "result"
    assert page.evaluate("document.fonts.check('16px Poppins')")
    page.go_back()  # the form comes back with what was typed
    assert e.SAMPLE_JOB.split("\n")[0] in page.input_value("#jobdesc")
    assert page.evaluate("document.body.dataset.scene") == "upload"
    assert all(url.startswith(site) for url in seen), [u for u in seen if not u.startswith(site)]
    assert {"static/resume-ats-bg-v2.jpg", "static/resume-ats-result-bg-v2.jpg"} <= {u[len(site):] for u in seen}  # both replacement images are used
    assert not problems, problems
    page.close()


def test_bad_file_is_explained_without_sending_it(browser, site, tmp_path):
    page = browser.new_page()
    bad = tmp_path / "resume.exe"
    bad.write_bytes(b"MZ")
    sent = []
    page.on("request", lambda r: sent.append(r.url) if r.method == "POST" else None)
    page.goto(site)
    page.set_input_files("#resume-upload", str(bad))
    page.evaluate(SUBMIT)
    page.click("#submit")
    assert "PDF, DOCX or TXT" in page.inner_text("#error") and not sent
    page.close()


def test_reduced_motion_shows_the_final_score_at_once(browser, site, files):
    context = browser.new_context(reduced_motion="reduce")
    page = context.new_page()
    page.goto(site)
    check_resume(page, files)
    assert page.inner_text("#score-number").strip() == "75"
    context.close()


@pytest.mark.parametrize("width", [320, 390, 768, 1024, 1920])
def test_no_sideways_scroll_on_any_screen_width(browser, site, files, width):
    page = browser.new_page(viewport={"width": width, "height": 900})
    page.goto(site)
    assert not page.evaluate("document.documentElement.scrollWidth > innerWidth")
    check_resume(page, files)
    page.wait_for_timeout(300)
    assert not page.evaluate("document.documentElement.scrollWidth > innerWidth")
    page.close()


def test_page_works_without_javascript(browser, site, files):
    context = browser.new_context(java_script_enabled=False)
    page = context.new_page()
    page.goto(site)
    page.wait_for_timeout(800)  # let the 0.6 s entrance animation finish
    page.set_input_files("#resume-upload", str(files))
    page.fill("#jobdesc", e.SAMPLE_JOB)
    page.evaluate(SUBMIT)
    # force=True skips only Playwright's "is it still moving" wait, which never settles with scripts off
    # and smooth scrolling on in this test tool; the click itself is a real mouse click on the button.
    page.click("#submit", force=True)
    page.wait_for_selector("#score-number")
    assert page.inner_text("#score-number").strip() == "75"
    context.close()
