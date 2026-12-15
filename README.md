# ⚡ Resume ATS Score Checker 2.0.0

<div align="center">

<img src="https://readme-typing-svg.demolab.com?font=Inter&weight=600&size=25&pause=1200&color=00D9FF&center=true&vCenter=true&width=750&lines=Analyze+your+resume+with+confidence.;Understand+your+ATS+compatibility.;Discover+missing+skills+and+keywords.;Build+a+stronger+resume." alt="Resume ATS Score Checker animated introduction" />

### A smarter way to understand, analyze and improve your resume.

<br/>

![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.1%2B-000000?style=for-the-badge&logo=flask)
![Version](https://img.shields.io/badge/Version-2.0.0-00C3FF?style=for-the-badge)
![Status](https://img.shields.io/badge/Status-Active-16A36A?style=for-the-badge)

</div>

---

## ✨ About the Project

**Resume ATS Score Checker** is a web-based resume analysis application designed to help job seekers understand how effectively their resumes align with job requirements.

Upload your resume, optionally provide a job description, and receive a structured report covering job relevance, skills alignment, keyword coverage, experience relevance, resume completeness and ATS readability.

Version 2.0.0 represents the official final version of this project, bringing together an improved analysis engine, a refined user experience and the original animated visual identity.

## 🚀 Key Features

| Feature | Description |
|---|---|
| Resume Upload | Supports PDF, DOCX and TXT files. |
| ATS Score Estimation | Calculates a weighted resume assessment. |
| Job Matching | Compares resume content with a job description. |
| Skills Analysis | Identifies demonstrated, listed, learning and missing skills. |
| Keyword Analysis | Highlights relevant missing keywords. |
| Experience Analysis | Examines experience relevance and stated requirements. |
| Education Analysis | Checks education and degree requirements. |
| Improvement Suggestions | Provides prioritized recommendations. |
| Interactive Results | Displays scores, analysis and detailed reports. |
| Responsive Interface | Designed for desktop, tablet and mobile devices. |

## 🎨 Design & User Experience

The project retains its original visual identity while improving the overall interface and interaction experience.

- Animated background visuals.
- Original anime-inspired background artwork.
- Glass-style interface elements.
- Modern typography and visual hierarchy.
- Smooth transitions and interactive animations.
- Animated score counters and progress indicators.
- Responsive layouts.
- Keyboard accessibility and reduced-motion support.

## 🧠 ATS Scoring Methodology

The overall score is calculated using six weighted components.

| Analysis Component | Weight |
|---|---:|
| Job Description Match | 25% |
| Skills Alignment | 25% |
| Experience Relevance | 20% |
| Keyword Coverage | 15% |
| Resume Completeness | 10% |
| ATS Readability | 5% |
| **Total** | **100%** |

Each component contributes to the final weighted assessment.

When a job description is not provided, the application performs a resume-only readability and completeness review.

If a job description contains fewer than three skills recognized by the analysis engine, the application does not present a misleading overall score. It displays wording similarity separately.

## 🛠️ Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core application logic |
| Flask | Backend web framework |
| HTML5 | Page structure |
| CSS3 | Styling and animations |
| JavaScript | Interactive functionality |
| PDFPlumber | PDF text extraction |
| Waitress | Production WSGI server |
| Pytest | Automated testing |
| Playwright | Browser testing |

The application uses a lightweight Python architecture without requiring a database, external AI API or frontend build system.

## 📂 Project Structure

```text
Resume-ATS-Score-Checker/
│
├── app.py
│
├── engine/
│   ├── __init__.py
│   ├── analyze_resume.py
│   ├── extract_text.py
│   └── score_resume.py
│
├── static/
│   ├── fonts/
│   ├── resume-ats-bg-v2.jpg
│   ├── resume-ats-result-bg-v2.jpg
│   ├── favicon.svg
│   ├── app.js
│   └── style.css
│
├── templates/
│   ├── base.html
│   ├── index.html
│   ├── result.html
│   ├── _report.html
│   ├── how.html
│   └── error.html
│
├── tests/
│   └── fixtures/
│
├── requirements.txt
├── requirements-dev.txt
├── Procfile
├── .env.example
├── .gitignore
└── README.md
```

## ⚙️ Installation & Setup

### Prerequisites

- Python 3.9 or newer.
- Git.
- VS Code or another code editor.

### 1. Clone the repository

```bash
git clone https://github.com/the-vivekkumar/Resume-ATS-Score-Checker.git
```

### 2. Navigate to the project

```bash
cd Resume-ATS-Score-Checker
```

### 3. Create a virtual environment

**Windows PowerShell:**

```powershell
py -m venv .venv
```

**macOS / Linux:**

```bash
python3 -m venv .venv
```

### 4. Activate the environment

**Windows PowerShell:**

```powershell
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux:**

```bash
source .venv/bin/activate
```

### 5. Install dependencies

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### 6. Run the application

```bash
python app.py
```

### 7. Open in your browser

```text
http://127.0.0.1:5000/
```

Your Resume ATS Score Checker is now running locally.

## 🧪 Running Tests

Install development dependencies:

```bash
python -m pip install -r requirements-dev.txt
```

Run the automated test suite:

```bash
python -m pytest -q tests
```

For browser-based tests, install Chromium:

```bash
python -m playwright install chromium
```

Browser tests may be skipped when Chromium is unavailable.

## 🔐 Privacy & Security

Resume documents can contain sensitive personal information. This application is designed with privacy-conscious processing.

- Uploaded resume contents are processed in application memory.
- Uploaded files are not intentionally saved to persistent storage.
- No external AI API or third-party resume analysis service is required.
- File type and upload size validation are implemented.
- Rate limiting is included.
- Security headers and Content Security Policy are configured.
- Error responses avoid exposing resume contents.
- Production debug mode is disabled by default.

**Deployment consideration:** When hosted online, resumes are transmitted to the server for processing. Hosting infrastructure, network transport, server logs and provider policies are separate considerations. Review the hosting provider's data-handling practices before uploading confidential documents.

## 🚀 Deployment

The project includes a `Procfile` configured for Waitress.

Production start command:

```bash
waitress-serve --host=0.0.0.0 --port=$PORT --threads=4 --max-request-body-size=7340032 --inbuf-overflow=8388608 app:app
```

### Environment Configuration

The application supports optional environment variables.

| Variable | Default | Description |
|---|---|---|
| `PORT` | `5000` | Application listening port. |
| `HOST` | `127.0.0.1` | Application binding address. |
| `MAX_UPLOAD_MB` | `5` | Maximum resume upload size. |
| `RATE_LIMIT_PER_MINUTE` | `30` | Resume checks per visitor per minute. |
| `TRUST_PROXY` | Disabled | Enable only behind a trusted proxy. |
| `FLASK_DEBUG` | Disabled | Development debugging only. |

See `.env.example` for configuration details.

**Production note:** Set the appropriate host binding and port in your hosting environment. Never enable Flask debug mode in production.

The health-check endpoint is:

```text
/healthz
```

It returns the application status and version.

## ⚠️ Limitations & Disclaimer

- The maximum resume upload size is 5 MB.
- PDF documents are limited to 15 pages.
- Approximately 100,000 characters can be processed.
- Scanned and image-only PDFs are not supported because OCR is not implemented.
- Older `.doc` files must be converted to DOCX.
- The analysis uses a heuristic scoring methodology.
- Results are estimates and may differ from actual employer ATS systems.

This application is an independent resume analysis tool. It is not affiliated with any employer, recruitment platform or ATS provider.

Its scores do not guarantee interview selection or employment.

Always ensure that the information in your resume is accurate and truthful.

## 📌 Release Information

| Detail | Information |
|---|---|
| Project | Resume ATS Score Checker |
| Version | 2.0.0 |
| Release | Official Final Version |
| Category | Web Application |
| Backend | Python / Flask |
| Interface | HTML, CSS and JavaScript |
| Status | Active |

Version 2.0.0 is the official release of this project and supersedes my earlier development versions.

## 👨‍💻 Author

**Vivek T K**

- GitHub: [@the-vivekkumar](https://github.com/the-vivekkumar)
- Portfolio: [V Portfolio](https://the-vivekkumar.github.io/V-Portfolio/)

---

<div align="center">

<img src="https://readme-typing-svg.demolab.com?font=Inter&weight=600&size=19&pause=1500&color=00D9FF&center=true&vCenter=true&width=600&lines=Built+with+Python+and+creativity.;Designed+for+better+resume+insights.;Resume+ATS+Score+Checker+2.0.0" alt="Project closing animation" />

**Thank you for visiting this project!**

<sub>Resume ATS Score Checker · Version 2.0.0</sub>

</div>