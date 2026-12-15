
#!/usr/bin/env python3
"""Step 2 of 2 (Resume ATS Score Checker 2.0.0): score the output of analyze_resume.py.

Standard library only, no network, writes no files.
  score_resume.py --match match.json > report.json

Scoring uses weighted heuristic estimates based on job matching,
skills alignment, experience relevance, keyword coverage,
resume completeness, and ATS readability.

Scores are heuristic estimates, not the output of any real applicant tracking system.
"""
import sys

sys.path[:] = [p for p in sys.path if p not in ("", ".")]  # never import from the working folder

import argparse
import datetime
import json
import math
import os
import re
from collections import Counter

VERSION = "2.0.0"
MAX_BYTES = 2_000_000
WEIGHTS = {"job_match": 25, "skills_alignment": 25, "experience_relevance": 20,
           "keyword_coverage": 15, "completeness": 10, "ats_readability": 5}
DISCLAIMER = ("Heuristic assessment, not an official ATS score. It does not predict interviews or "
              "hiring, and no tool can reproduce how a particular applicant tracking system works.")
# "not_needed" earns nothing itself: the alternative that was met carries the choice
PRESENT = ("demonstrated", "listed")

DEGREES = [  # lowest to highest
    ("Diploma", r"(?i:\bdiploma\b)"),
    ("Bachelor's", r"(?i:\bbachelor)|\bB\.?Tech\b|\bBCA\b|\bB\.?Sc\b|\bB\.E\b|\bB\.?Com\b|"
                   r"\bBBA\b|\bBE(?= in\b| \()"),
    ("Master's", r"(?i:\bmaster(?:'s|\u2019s|s)\b|\bmaster of\b|\bmaster degree\b)|\bM\.?Tech\b|"
                 r"\bMCA\b|\bM\.?Sc\b|\bMBA\b|\bM\.E\.|\bM\.S\."),
    ("Doctorate", r"(?i:\bph\.?\s?d\b|\bdoctorate\b)"),
]
CERT = re.compile(r"(?i:certif)|\b(?:PMP|CCNA|CCNP|CISSP|CEH|ITIL|CFA|CPA|OCJP|AZ-\d{3}|PL-300|CompTIA|Six Sigma)\b")
WORD = re.compile(r"(?<!\w)\.?[A-Za-z][A-Za-z0-9+#]*(?:[.\-/][A-Za-z0-9+#]+)*")
STOP = set("""a an and any are as at be been but by can for from has have if in into is it its of on one or our so such
that the their then there these they this to up us was we were will with would you your good great like plus nice
preferred required advantage bonus desirable relevant similar equivalent professional degree bachelor master""".split())
NUMBERS = dict(zip("one two three four five six seven eight nine ten".split(), range(1, 11)))
MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
MONTH = r"(?:(" + "|".join(MONTHS) + r")[a-z]*\.?,? +|(\d{1,2})/)?((?:19|20)\d\d)"
DATE_RANGE = re.compile(rf"{MONTH} *(?:-|\u2013|\u2014|to) *(?:{MONTH}|(present|current|now|till date))", re.I)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE = re.compile(r"\+?\d[\d ()-]{8,}\d")


class InputError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def words(text):
    return [w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w
            for w in WORD.findall(text.lower())]


def quote(line):
    line = EMAIL.sub("[contact removed]", line)
    line = PHONE.sub(lambda m: "[contact removed]" if len(re.sub(r"\D", "", m[0])) >= 10 else m[0], line)
    return line if len(line) <= 160 else line[:157] + "..."


def percent(credit, total):
    return int(100 * credit / total + 0.5) if total else None


def degrees(text):
    return [i for i, (_, pattern) in enumerate(DEGREES) if re.search(pattern, text)]


def education(job, lines):
    wanted, have = degrees(job), degrees("\n".join(line for _, line in lines))
    pursuing = False
    if have:
        for _, line in lines:
            if re.search(DEGREES[max(have)][1], line):
                years = [int(y) for y in re.findall(r"(?<!\d)20\d\d(?!\d)", line)]
                pursuing = bool(re.search(r"pursuing|expected|ongoing|in progress|present", line, re.I)
                                or (years and max(years) > datetime.date.today().year))
    return {"required": DEGREES[min(wanted)][0] if wanted else None,
            "found": DEGREES[max(have)][0] if have else None, "in_progress": pursuing,
            "meets": max(have, default=-1) >= min(wanted) if wanted else None}


def stated_years(text):
    """Largest "N years" in a sentence about experience, ignoring a company's own history."""
    years = []
    for sentence in re.split(r"\n|(?<=[.;!?])\s+", text):
        sentence = re.sub(rf"\b({'|'.join(NUMBERS)})\b(?= *\+? *(?:years?|yrs?)\b)",
                          lambda m: str(NUMBERS[m[1].lower()]), sentence, flags=re.I)
        if re.search(r"experience", sentence, re.I) and not re.search(
                r"\b(?:our|we (?:have|bring)|company has|for over|founded)\b", sentence, re.I):
            years += [float(n) for n in re.findall(
                r"(?<![\d.])(\d{1,2}(?:\.\d)?) *\+? *(?:(?:-|\u2013|to) *\d{1,2} *)?(?:years?|yrs?)\b",
                sentence, re.I)]
    return max(years) if years else None


def dated_years(lines):
    """Years covered by date ranges in the experience section, overlaps counted once."""
    today = datetime.date.today()
    now = today.year * 12 + today.month - 1
    spans = []
    for section, line in lines:
        if section != "experience":
            continue
        for m in DATE_RANGE.finditer(line):
            def month(name, number):
                return MONTHS.index(name.lower()) if name else int(number) - 1 if number else None
            first, last = month(m[1], m[2]), month(m[4], m[5])
            start = int(m[3]) * 12 + (first or 0)
            end = now if m[7] else int(m[6]) * 12 + (last + 1 if last is not None else 0)
            if start < end <= now + 1:
                spans.append((start, end))
    total, reached = 0, 0
    for start, end in sorted(spans):
        total += max(0, end - max(start, reached))
        reached = max(reached, end)
    return round(total / 12, 1) if spans else None


def certifications(required, preferred, lines):
    held = [line for section, line in lines if section == "certifications" or CERT.search(line)]

    def key(text):
        return {w for w in words(text) if w not in STOP and len(w) > 1 and not w.startswith(("certif", "licen"))}

    asked = []
    for priority, text in (("required", required), ("preferred", preferred)):
        for line in text.splitlines():
            if not CERT.search(line):
                continue
            want = key(line)
            if not held:
                status = "not found"
            elif not want:
                status = "check manually"
            else:
                status = "found" if max(len(want & key(h)) / len(want) for h in held) >= 0.5 else "not found"
            asked.append({"requirement": line, "priority": priority, "status": status})
    return {"asked": asked, "found": [quote(h) for h in held][:8]}


def similarity(first, second):
    """Cosine similarity of sub-linear term frequencies, 0 to 100. Shown, never scored."""
    a, b = ({w: 1 + math.log(n) for w, n in Counter(x for x in words(t) if x not in STOP).items()}
            for t in (first, second))
    norm = math.sqrt(sum(v * v for v in a.values()) * sum(v * v for v in b.values()))
    return round(100 * sum(v * b.get(w, 0) for w, v in a.items()) / norm, 1) if norm else None


def readability(text, headings, contact, layout):
    issues = []

    def issue(points, message):
        issues.append({"points": points, "issue": message})

    count, rows = len(text.split()), text.splitlines()
    if len(set(headings) - {"other"}) < 2:
        issue(25, "Fewer than two standard section headings were recognised.")
    if not contact["email"]:
        issue(15, "No email address was found in the text.")
    if count < 150:
        issue(15, "Very short: under 150 words.")
    elif count > 1200:
        issue(10, "Very long: over 1200 words.")
    if len(re.findall("[\ufffd\ue000-\uf8ff]", text)) > 2:
        issue(15, "Unreadable symbols, often from icon fonts.")
    if any(len(row) > 400 for row in rows):
        issue(10, "Very long paragraphs; short bullet points read better.")
    if sum(row.count("|") >= 3 or "\t\t" in row for row in rows) >= 3:
        issue(10, "Column-like lines that may be read out of order.")
    for name, points, label in (("tables", 10, "Tables"), ("text_boxes", 15, "Text boxes"),
                                ("images", 5, "Images or graphics")):
        if layout.get(name):
            issue(points, f"{label} found; some systems skip or scramble them.")
    if layout.get("columns", 1) > 1:
        issue(15, "Multiple columns may be read out of order.")
    if layout.get("contact_only_in_header"):
        issue(10, "Contact details are only in the page header or footer, which some systems ignore.")
    return {"score": max(0, 100 - sum(i["points"] for i in issues)), "issues": issues,
            "layout_checked": layout.get("format") == "docx", "word_count": count}


def units(skills, credit):
    """Weighted (earned, possible, count); a choice such as "Flask or Django" counts once."""
    grouped = {}
    for s in skills:
        weight = (1.0 if s["priority"] == "required" else 0.5) * (1.0 if s["kind"] == "technical" else 0.5)
        key = s["skill"] if s["choice"] is None else s["choice"]
        best, got = grouped.get(key, (0.0, 0.0))
        grouped[key] = (max(best, weight), max(got, credit(s)))
    return sum(w * c for w, c in grouped.values()), sum(w for w, _ in grouped.values()), len(grouped)


def weak_lines(lines):
    result = []
    for section, line in lines:
        if section not in ("experience", "projects") or len(line.split()) < 5:
            continue
        if re.match(r"(?:responsible for|worked on|helped|assisted|involved in|participated|duties|handled)\b",
                    line, re.I):
            result.append({"line": quote(line), "reason": "weak opening"})
        elif not re.search(r"\d", line):
            result.append({"line": quote(line), "reason": "no measurable result or scale"})
    return result[:6]


def find_gaps(report):
    """Ranked list of what to fix. The wording of the advice is left to the caller."""
    gaps = []

    def add(priority, kind, items):
        if items:
            gaps.append({"priority": priority, "type": kind, "items": items})

    def names(status, priority=None, kind=None):
        return [s["skill"] for s in report["skills"] if s["status"] in status
                and priority in (None, s["priority"]) and kind in (None, s["kind"])]

    study, years = report["education"], report["experience_years"]
    add("high", "missing_required_skills", names(("missing", "learning"), "required", "technical"))
    add("high", "degree_not_detected", [study["required"]] if study["meets"] is False else [])
    add("high", "contact_not_detected", [k for k in ("email", "phone") if not report["contact"][k]])
    if years["required"] is not None:
        if years["found"] is None:
            add("medium", "experience_length_not_stated", [f"job asks {years['required']:g} years"])
        elif years["found"] < years["required"]:
            add("high", "experience_below_requirement",
                [f"found {years['found']:g} years, job asks {years['required']:g}"])
    add("medium", "listed_but_not_demonstrated", names(("listed",), "required", "technical"))
    add("medium", "missing_preferred_skills", names(("missing", "learning"), "preferred", "technical"))
    add("medium", "soft_skills_not_shown", names(("missing", "learning"), None, "soft"))
    add("medium", "certifications_not_found",
        [c["requirement"] for c in report["certifications"]["asked"] if c["status"] == "not found"])
    add("medium", "responsibilities_not_supported",
        [d["responsibility"] for d in report["responsibilities"] if not d["supported"]])
    present = report["sections"]
    missing = [n for n in ("Summary", "Skills", "Education") if not present[n]]
    if not (present["Experience"] or present["Projects"]):
        missing.append("Experience or Projects")
    add("medium", "sections_not_found", missing)
    add("low", "add_to_skills_section", [s["skill"] for s in report["skills"] if s["status"] == "demonstrated"
                                         and "skills" not in s["sections"] and s["kind"] == "technical"])
    add("low", "degree_still_in_progress", [study["found"]] if study["in_progress"] and study["meets"] else [])
    order = {"high": 0, "medium": 1, "low": 2}
    return sorted(gaps, key=lambda g: order[g["priority"]])


def score(match):
    """Turn the matching facts into the final report."""
    lines, text, job, skills = match["lines"], match["resume_text"], match["job_text"], match["skills"]
    study = education(job, lines)
    certs = certifications(match["required_text"], match["preferred_text"], lines)
    years = {"required": stated_years(job), "found": stated_years(text), "source": "stated"}
    if years["found"] is None:
        years.update(found=dated_years(lines), source="estimated from dates")
    if years["found"] is None:
        years["source"] = None
    enough_years = min(1.0, (years["found"] or 0) / years["required"]) if years["required"] else None

    contact = {"email": bool(EMAIL.search(text)),
               "phone": any(len(re.sub(r"\D", "", p)) >= 10 for p in PHONE.findall(text)),
               "profile_link": bool(re.search(r"linkedin\.com|github\.com|portfolio", text, re.I))}
    present = {name.title(): name in match["headings"] for name in
               ("summary", "skills", "experience", "projects", "education", "certifications")}

    scores = {}
    got, total, count = units(skills, lambda s: 1.0 if s["status"] in PRESENT else 0.0)
    if study["required"]:
        got, total = got + study["meets"], total + 1
    if enough_years is not None:
        got, total = got + enough_years, total + 1
    for cert in certs["asked"]:
        weight = 1.0 if cert["priority"] == "required" else 0.5
        if cert["status"] != "check manually":
            got, total = got + weight * (cert["status"] == "found"), total + weight
    scores["job_match"] = (percent(got, total), "Skills, degree, years and certifications the resume states")

    got, total, _ = units(skills, lambda s: {"demonstrated": 1.0, "listed": 0.6}.get(s["status"], 0.0))
    scores["skills_alignment"] = (percent(got, total), "Job skills by evidence: shown in use 100%, only listed 60%")

    got, total, _ = units([s for s in skills if s["kind"] == "technical"],
                          lambda s: 1.0 if s["status"] == "demonstrated" else 0.0)
    parts = [(60, got / total)] if total else []
    duties = match["responsibilities"]
    if duties:
        parts.append((25, sum(d["supported"] for d in duties) / len(duties)))
    if enough_years is not None:
        parts.append((15, enough_years))
    scores["experience_relevance"] = (
        percent(sum(w * v for w, v in parts), sum(w for w, _ in parts)),
        "Skills shown in use (60), responsibilities covered (25), years (15)")

    n_found = len(match["keywords"]["found"])
    scores["keyword_coverage"] = (percent(n_found, n_found + len(match["keywords"]["missing"])),
                                  "Job skills and repeated job terms present anywhere")
    points = (10 * contact["email"] + 10 * contact["phone"] + 15 * present["Summary"] + 20 * present["Skills"]
              + 20 * present["Education"] + 25 * (present["Experience"] or present["Projects"]))
    scores["completeness"] = (points, "Contact details and core sections present")
    read = readability(text, match["headings"], contact, match["layout"])
    scores["ats_readability"] = (read["score"], "100 minus the listed readability penalties")

    scores = {k: {"score": v, "weight": WEIGHTS[k], "basis": basis} for k, (v, basis) in scores.items()}
    used = [s for s in scores.values() if s["score"] is not None]
    overall = percent(sum(s["score"] * s["weight"] for s in used) / 100,
                      sum(s["weight"] for s in used)) if count >= 3 else None
    warnings = []
    if overall is None:
        warnings.append("Fewer than 3 recognised skill requirements, so there is no overall score. "
                        "Pass the job's skills with --extra-skills.")
    if match.get("ignored_extra_skills"):
        warnings.append("Ignored, not in the job description: " + ", ".join(match["ignored_extra_skills"]))

    report = {
        "ok": True, "stage": "report", "version": VERSION, "overall_score": overall,
        "rating": None if overall is None else
        "Strong match" if overall >= 75 else "Moderate match" if overall >= 50 else
        "Partial match" if overall >= 25 else "Low match",
        "scores": scores, "wording_similarity": similarity(text, job), "skills": skills,
        "other_resume_skills": match["other_resume_skills"], "keywords": match["keywords"],
        "responsibilities": duties, "relevant_work": match["relevant_work"],
        "relevant_projects": match["relevant_projects"], "experience_years": years, "education": study,
        "certifications": certs, "sections": present, "contact": contact, "readability": read,
    }
    report.update(gaps=find_gaps(report), lines_to_improve=weak_lines(lines), warnings=warnings,
                  disclaimer=DISCLAIMER)
    return report


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise InputError("bad_arguments", message)


def load(path):
    if not os.path.isfile(path):
        raise InputError("file_not_found", f"No file at: {path}")
    with open(path, "rb") as handle:
        data = handle.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise InputError("input_too_large", "The match file is too large.")
    encoding = "utf-16" if data.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
    try:
        match = json.loads(data.decode(encoding))
    except ValueError:
        raise InputError("invalid_input", "The match file is not valid JSON.")
    if isinstance(match, dict) and match.get("ok") is False:
        raise InputError("invalid_input", "Step 1 failed; fix its error and run it again.")
    if not isinstance(match, dict) or match.get("stage") != "match" or match.get("version") != VERSION:
        raise InputError("invalid_input", "Give the JSON printed by analyze_resume.py 2.0.0.")
    return match


def main(argv=None):
    try:
        parser = Parser(prog="score_resume.py", description="Score the output of analyze_resume.py.")
        parser.add_argument("--match", required=True, help="JSON printed by analyze_resume.py")
        print(json.dumps(score(load(parser.parse_args(argv).match)), indent=1))
        return 0
    except InputError as error:
        failure, status = {"code": error.code, "message": str(error)}, 2
    except (KeyError, TypeError):
        failure, status = {"code": "invalid_input", "message": "The match JSON is incomplete."}, 2
    except Exception as error:  # report the type only, never document contents
        failure, status = {"code": "internal_error", "message": type(error).__name__}, 1
    print(json.dumps({"ok": False, "error": failure}))
    return status


if __name__ == "__main__":
    sys.exit(main())
