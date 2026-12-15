#!/usr/bin/env python3
"""Step 1 of 2 (Resume ATS Score Checker 2.0.0): match a resume to a job.
Standard library only, no network.
  analyze_resume.py --resume resume.txt --job job.txt [--extra-skills "a, b"] > match.json
--resume: plain text, or JSON from extract_text.py.
"""
import sys

sys.path[:] = [p for p in sys.path if p not in ("", ".")]  # no imports from cwd

import argparse
import json
import math
import os
import re
from collections import Counter

VERSION = "2.0.0"
MAX_BYTES = 600_000
MAX_CHARS = 100_000

# Name|alias,alias;  capitals = case-sensitive (or ALL CAPS), "~" = only as a list item
TECH = """Python;Java;JavaScript|javascript,ES6;TypeScript;C|~C,c programming,c language;C++|c++,cpp;
C#|c#,c sharp;R|~R,r programming;Go|golang,~Go;PHP;Ruby;Kotlin;Swift|Swift;Rust|Rust;Scala|scala;Dart|Dart;
MATLAB;HTML|html,html5;CSS|css,css3;React|React,react.js,reactjs;React Native;Angular|angular,angularjs;
Vue.js|Vue,vue.js,vuejs;Next.js|next.js,nextjs;Node.js|node.js,nodejs,node js;
Express.js|express.js,expressjs,~Express;Django;Flask|Flask;FastAPI;
Spring|spring boot,spring framework,spring mvc;.NET|.net,asp.net,dotnet;Bootstrap|Bootstrap;
Tailwind CSS|tailwind;jQuery;REST APIs|REST,restful,rest api,rest apis;GraphQL;
Microservices|microservices,microservice;SQL;MySQL;PostgreSQL|postgresql,postgres;SQLite;
SQL Server|sql server,mssql;Oracle Database|Oracle;MongoDB;Redis;Firebase;AWS|aws,amazon web services;
Azure;Google Cloud|gcp,google cloud;Docker;Kubernetes|kubernetes,k8s;Jenkins;Terraform;
CI/CD|ci/cd,ci cd,cicd,continuous integration,continuous delivery,continuous deployment;Git;GitHub;GitLab;
Linux;Bash|Bash,shell scripting;Machine Learning|machine learning,ML;Deep Learning;
Artificial Intelligence|artificial intelligence,AI;NLP|nlp,natural language processing;
Computer Vision|computer vision,opencv;Generative AI|generative ai,genai,llm,llms,large language models;
scikit-learn|scikit learn,sklearn;TensorFlow;PyTorch;Keras;pandas;NumPy;
Data Analysis|data analysis,data analytics;
Data Visualization|data visualization,data visualisation,matplotlib,seaborn;
Statistics|statistics,statistical analysis;Excel|Excel;Power BI|power bi,powerbi;Tableau;
Apache Spark|apache spark,pyspark,Spark;Hadoop;Data Structures;Algorithms;
Object-Oriented Programming|object oriented,OOP,OOPs;Unit Testing|unit testing,unit tests,pytest,junit,jest;
Selenium;Test Automation|test automation,automation testing,automated testing;Agile|Agile,agile methodology;
Scrum;Jira;Figma;UI/UX Design|ui/ux,ux design,ui design;Android;iOS|iOS;Flutter|Flutter;
Cybersecurity|cybersecurity,cyber security,information security;
Networking|computer networks,network administration,tcp/ip;Tally|Tally,tally prime;GST|GST;
SEO|SEO,search engine optimization;Digital Marketing;Salesforce;AutoCAD;SAP|SAP;Project Management"""
SOFT = """Communication|communication,communicate,communicating;Teamwork|teamwork,team work,team player;
Leadership|leadership,led a team,team lead;Collaboration|collaboration,collaborate,collaborated,collaborative;
Problem Solving|problem solving,problem solver;Critical Thinking;Analytical Thinking|analytical;
Time Management;Adaptability|adaptability,adaptable;Attention to Detail|attention to detail,detail oriented;
Creativity|creativity,creative thinking;Mentoring|mentoring,mentored;
Presentation Skills|presentation skills,presentations"""
IMPLIES = {"MySQL": "SQL", "PostgreSQL": "SQL", "SQLite": "SQL", "SQL Server": "SQL",
           "GitHub": "Git", "GitLab": "Git"}
HEADINGS = {
    "summary": r"(?:professional |career )?(?:summary|objective|profile)|about me",
    "skills": r"(?:(?:technical|key|core|professional) )?(?:skills(?: (?:and|&) \w+)?|competencies)|technologies|tools",
    "experience": r"(?:(?:work|professional|relevant|internship) )?experience|(?:employment|work|career) history|employment|internships?",
    "projects": r"(?:(?:academic|personal|key|selected) )?projects?",
    "education": r"education(?:al (?:background|qualifications?))?|academics?(?: (?:background|qualifications?))?|qualifications",
    "certifications": r"(?:licen[cs]es (?:and|&) )?certifications?(?: (?:and|&) (?:courses|training))?|certificates|courses|training",
    "other": r"achievements|awards|languages|interests|hobbies|publications|volunteering|volunteer experience|activities|references|declaration|personal (?:details|information)|strengths|extracurricular activities",
}
JOB_HEADING = re.compile(
    r"(?:(?:required|preferred|desired|key|technical|minimum|basic|additional|job|your) )?"
    r"(?:requirements?|qualifications?|skills?|responsibilities|duties|must[\s-]haves?|nice[\s-]to[\s-]haves?|"
    r"good[\s-]to[\s-]haves?|bonus(?: points)?|preferred|desirable|optional|required|role|"
    r"what (?:you(?:'ll| will) do|we offer)|about (?:the )?(?:role|you|us|company)|benefits)(?: skills)?", re.I)
OPTIONAL = re.compile(r"nice[\s-]to[\s-]have|good[\s-]to[\s-]have|\bpreferred\b|\bbonus\b|"
                      r"\bdesirable\b|\b(?:a|an) (?:plus|advantage)\b|\boptional\b", re.I)
DUTY_HEADING = re.compile(r"responsibilit|duties|you(?:'ll| will) do|\brole$", re.I)
ACTION = re.compile(r"(?:build|develop|design|maintain|creat|manag|analy[sz]|writ|test|deploy|support|"
                    r"collaborat|lead|prepar|ensur|monitor|implement|optimi[sz]|document|assist|coordinat|"
                    r"handl|review|deliver|plan|conduct|provid|improv|automat|research)\w*\b", re.I)
DID = re.compile(r"\b(?:built|developed|designed|created|implemented|managed|led|deployed|wrote|tested|"
                 r"analy[sz]ed|automated|maintained|improved|reduced|increased|delivered|used|integrated|"
                 r"optimi[sz]ed|launched|trained|prepared|handled|configured|migrated|collaborated|"
                 r"coordinated|mentored|researched)\b", re.I)
NEGATED = re.compile(r"\b(?:no|not(?! only)|never|without|lacks?|lacking)\b[^.,;:|]{0,30}$", re.I)
LEARNING = re.compile(r"\b(?:currently learning|(?:want|keen|hope|plan)\w* to learn|"
                      r"interested in(?: learning)?|exploring)\b[^.;|]*$", re.I)
VERB_USE = re.compile(  # "Excel at ...", "React to ..." are verbs, not tools
    r"(?m)(^\W*|[.!?]\s+|\b(?:to|will|and) )(?:Excel(?=\s+(?:at|in)\b)|React(?=\s+(?:to|quickly)\b)|"
    r"Spark(?=\s+(?:innovation|creativity|interest|joy|new|ideas)\b))")
CONTACT = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+|\+?\d[\d ()-]{8,}\d")
WORD = re.compile(r"(?<!\w)\.?[A-Za-z][A-Za-z0-9+#]*(?:[.\-/][A-Za-z0-9+#]+)*")
STOP = set("""about after again all also and any are been being both but can could did does
during each etc few for from further had has have having her here him his how into its just may
might more most must nor not now off once one only other our out over own per same shall she should
some such than that the their them then there these they this those through too under until use used uses
using very was we were what when where which while who whom why will with within without would you your ability able
applicant candidate company degree description desirable excellent experience experienced good great including job
join knowledge looking nice plus preferred required requirements responsibilities role skill skills strong team teams
understanding work working works year years new well need needs like bachelor master developer engineer""".split())


class InputError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def compile_alias(alias):
    if alias.startswith("~"):
        before = r"(?:^|(?<=[,:/|\u2022(])|(?<=[,:/|\u2022(] )|(?<=\band )|(?<=\bor )|(?<=\bin ))"
        after = r"(?=[ \t]*(?:[,/|\u2022)]|\.(?:\s|$)|$| programming| language| and\b| or\b))"
        return re.compile(before + re.escape(alias[1:]) + after, re.M)
    body = re.escape(alias).replace(r"\ ", r"[\s\-]+")
    case_sensitive = alias != alias.lower()
    if case_sensitive:
        body = f"(?:{body}|{re.escape(alias.upper())})"
    return re.compile(rf"(?<![A-Za-z0-9+#]){body}(?![A-Za-z0-9+#])", 0 if case_sensitive else re.I)


def load_skills():
    skills = []
    for kind, table in (("technical", TECH), ("soft", SOFT)):
        for item in table.replace("\n", "").split(";"):
            name, _, aliases = item.partition("|")
            skills.append((name, kind, [compile_alias(a) for a in (aliases or name.lower()).split(",")]))
    return skills


SKILLS = load_skills()


def found(patterns, text):
    return any(p.search(text) for p in patterns)


def mention(patterns, line):
    """"yes" for a claim, "learning" for an aspiration, None if absent or negated."""
    result = None
    for pattern in patterns:
        for match in pattern.finditer(line):
            before = line[:match.start()]
            if NEGATED.search(before):
                continue
            if not LEARNING.search(before):
                return "yes"
            result = "learning"
    return result


def words(text):
    return [w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w
            for w in WORD.findall(text.lower())]


def terms(text):
    return {w for w in words(text) if w not in STOP and len(w) > 2}


def quote(line):
    line = CONTACT.sub(lambda m: m[0] if "@" not in m[0] and len(re.sub(r"\D", "", m[0])) < 10
                       else "[contact removed]", line)
    return line if len(line) <= 160 else line[:157] + "..."


def split_resume(text):
    current, lines, headings = "header", [], set()
    for raw in text.splitlines():
        line = raw.lstrip(" \t*\u2022\u25cf\u25aa\u2023->#|_=").rstrip(" \t*_|=")
        if not line:
            continue
        head, _, rest = line.partition(":")
        name = next((k for k, p in HEADINGS.items() if re.fullmatch(p, head.strip(" *-"), re.I)), None)
        if name:
            headings.add(name)
            if not rest.strip():
                current = name
                continue
        lines.append((name or current, rest.strip() if name else line))
    return lines, headings


def parse_job(job):
    required, preferred, doing, duties = [], [], [], []
    optional = in_duties = ignored = False
    for line in job.splitlines():
        line = line.lstrip(" \t*\u2022\u25cf-#").rstrip(" \t*")
        head = line.split(":", 1)[0].strip(" *")
        if JOB_HEADING.fullmatch(head):
            optional = bool(OPTIONAL.search(head))
            in_duties = bool(DUTY_HEADING.search(head))
            ignored = bool(re.search(r"offer|benefit|about (?:us|company)", head, re.I))
            line = line.partition(":")[2].strip()
        if not line or ignored:
            continue
        for sentence in re.split(r"(?<=[.;!?])\s+", line):
            (preferred if optional or OPTIONAL.search(sentence) else doing if in_duties else required).append(sentence)
        if len(line.split()) >= 4 and (in_duties or ACTION.match(line)):
            duties.append(line)
    return "\n".join(required), "\n".join(preferred), "\n".join(doing), duties[:12]


def alternatives(job, candidates):
    """Skills the job offers as a choice: "Flask or Django", "one of AWS, Azure"."""
    groups = []
    for line in re.split(r"\n|(?<=[.;!?])\s+", job):
        spans = sorted((m.start(), m.end(), c[0]) for c in candidates for p in c[2] for m in p.finditer(line))
        any_of = re.search(r"\b(?:one|any) of\b", line, re.I)
        for (begin, end, first), (start, _, second) in zip(spans, spans[1:]):
            listed = any_of and begin >= any_of.end()
            link = r"\s*,?\s*(?:(?:and/)?or)?\s*" if listed else r"\s*,?\s*(?:and/)?or\s+"
            if first != second and end <= start and re.fullmatch(link, line[end:start], re.I):
                joined = {first, second}
                for group in [g for g in groups if g & joined]:
                    joined |= group
                    groups.remove(group)
                groups.append(joined)
    return groups


def add_extra_skills(candidates, extra, job):
    # extra skills count only if the job text has them
    ignored, seen = [], set()
    for raw in extra[:40]:
        name = " ".join(raw.split())
        plain = re.sub(r"^(?:ms|microsoft|apache|advanced|basic) +", "", name, flags=re.I)
        if not 2 <= len(name) <= 50 or name.lower() in seen:
            continue
        seen.add(name.lower())
        if any(plain.lower() == n.lower() or any(p.fullmatch(plain) for p in pats) for n, _, pats in SKILLS):
            continue
        pattern = compile_alias(name.lower())
        if pattern.search(job):
            candidates.append((name, "technical", [pattern]))
        else:
            ignored.append(name)
    return ignored


def match_skills(lines, candidates):
    evidence = {}
    for name, _, patterns in candidates:
        sections, proof, learning = [], None, False
        for section, line in lines:
            kind = mention(patterns, line)
            if kind == "learning":
                learning = True
            elif kind:
                sections.append(section)
                if not proof and (section in ("experience", "projects") or
                                  (section not in ("skills", "education", "certifications") and DID.search(line))):
                    proof = line
        if sections or learning:
            status = "demonstrated" if proof else "listed" if sections else "learning"
            evidence[name] = {"status": status, "evidence": quote(proof) if proof else None,
                              "sections": sorted(set(sections)), "via": None}
    for specific, general in IMPLIES.items():
        have, current = evidence.get(specific), evidence.get(general)
        if have and have["status"] != "learning":
            if not current or (current["status"] != "demonstrated" and have["status"] == "demonstrated"):
                evidence[general] = dict(have, via=specific)
    return evidence


def analyze(resume, job, extra_skills=(), layout=None):
    resume, job = resume.strip(), job.strip()
    if not resume:
        raise InputError("empty_resume", "The resume text is empty.")
    if not job:
        raise InputError("empty_job", "The job description is empty.")
    if len(resume) > MAX_CHARS or len(job) > MAX_CHARS:
        raise InputError("input_too_large", "Each text must be under 100,000 characters.")
    original = resume
    resume, job = VERB_USE.sub(r"\1-", resume), VERB_USE.sub(r"\1-", job)

    candidates = list(SKILLS)
    ignored = add_extra_skills(candidates, list(extra_skills), job)
    lines, headings = split_resume(resume)
    required, preferred, doing, duty_lines = parse_job(job)
    evidence = match_skills(lines, candidates)
    groups = alternatives(job, candidates)
    absent = {"status": "missing", "evidence": None, "sections": [], "via": None}
    skills = []
    for name, kind, patterns in candidates:
        wished = found(patterns, preferred)  # nice-to-have beats duties
        is_required = found(patterns, required) or not wished and found(patterns, doing)
        if is_required or wished:
            skills.append(dict(evidence.get(name, absent), skill=name, kind=kind,
                               priority="required" if is_required else "preferred",
                               choice=next((i for i, g in enumerate(groups) if name in g), None)))
    met = {s["choice"] for s in skills if s["choice"] is not None and s["status"] in ("demonstrated", "listed")}
    for s in skills:  # a met choice is not a gap
        if s["choice"] in met and s["status"] not in ("demonstrated", "listed"):
            s["status"] = "not_needed"
    skills.sort(key=lambda s: (s["priority"] != "required", s["kind"] != "technical"))
    asked = {s["skill"] for s in skills}

    work_terms = terms("\n".join(line for section, line in lines if section in ("experience", "projects")))
    duties = []
    for duty in duty_lines:
        wanted = terms(duty)
        shared = sorted(wanted & work_terms)
        shown = any(found(p, duty) and evidence.get(n, {}).get("status") == "demonstrated"
                    for n, _, p in candidates)
        duties.append({"responsibility": duty, "matched_terms": shared,
                       "supported": bool(shown or len(shared) >= max(2, math.ceil(0.3 * len(wanted))))})

    def relevant(wanted_section):
        return [quote(line) for section, line in lines if section == wanted_section
                and any(found(p, line) for n, _, p in candidates if n in asked)][:6]

    resume_words = set(words(resume))
    keywords = {"found": [], "missing": []}
    for s in skills:
        if s["status"] != "not_needed":
            keywords["missing" if s["status"] == "missing" else "found"].append(s["skill"])
    named = set(words(" ".join(asked)))  # "api" is already covered by "REST APIs"
    counts = Counter(w for w in words(job) if w not in STOP | named and len(w) > 2 and not ACTION.match(w))
    for term, n in sorted(counts.items(), key=lambda t: (-t[1], t[0])):
        if n >= 2 and len(keywords["found"]) + len(keywords["missing"]) < 30 \
                and not any(found(p, term) for _, _, p in candidates):
            keywords["found" if term in resume_words else "missing"].append(term)

    return {
        "ok": True, "stage": "match", "version": VERSION, "skills": skills,
        "other_resume_skills": [n for n, e in evidence.items() if n not in asked and e["status"] != "learning"],
        "keywords": keywords, "responsibilities": duties,
        "relevant_work": relevant("experience"), "relevant_projects": relevant("projects"),
        "ignored_extra_skills": ignored,
        "headings": sorted(headings), "lines": lines, "required_text": f"{required}\n{doing}",
        "preferred_text": preferred, "resume_text": original, "job_text": job, "layout": layout or {},
    }


def read_text(path):
    if not os.path.isfile(path):
        raise InputError("file_not_found", f"No file at: {path}")
    with open(path, "rb") as handle:
        data = handle.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise InputError("input_too_large", f"{os.path.basename(path)} is too large.")
    if data.startswith((b"%PDF", b"PK\x03\x04", b"\xd0\xcf\x11\xe0")):
        raise InputError("unsupported_type", "This is a document file. Extract its text first.")
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):  # Windows PowerShell redirects write UTF-16
        return data.decode("utf-16", errors="replace")
    return data.decode("utf-8-sig", errors="replace")


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise InputError("bad_arguments", message)


def main(argv=None):
    try:
        parser = Parser(prog="analyze_resume.py", description="Compare a resume with a job description.")
        parser.add_argument("--resume", required=True)
        parser.add_argument("--job", required=True)
        parser.add_argument("--extra-skills", default="")
        args = parser.parse_args(argv)
        resume, layout = read_text(args.resume), None
        if resume.lstrip().startswith("{"):
            try:
                document = json.loads(resume)
                resume, layout = document["text"], document.get("layout") or {}
                if not isinstance(resume, str) or not isinstance(layout, dict):
                    raise ValueError
            except (ValueError, KeyError, TypeError):
                raise InputError("invalid_input", "The resume JSON needs a string field named text.")
        report = analyze(resume, read_text(args.job), args.extra_skills.split(","), layout)
        print(json.dumps(report))
        return 0
    except InputError as error:
        failure, status = {"code": error.code, "message": str(error)}, 2
    except Exception as error:  # type only, never contents
        failure, status = {"code": "internal_error", "message": type(error).__name__}, 1
    print(json.dumps({"ok": False, "error": failure}))
    return status


if __name__ == "__main__":
    sys.exit(main())
