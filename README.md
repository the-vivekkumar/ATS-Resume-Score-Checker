# ⚡ ATS Resume Score Checker 2.0.0

<div align="center">

<img src="https://readme-typing-svg.demolab.com?font=Inter&weight=600&size=25&pause=1200&color=00D9FF&center=true&vCenter=true&width=750&lines=Analyze+your+resume+with+confidence.;Understand+your+ATS+compatibility.;Discover+missing+skills+and+keywords.;Build+a+stronger+resume." alt="ATS Resume Score Checker animated introduction" />

### A smarter way to understand, analyze and improve your resume.

<br/>

![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.1%2B-000000?style=for-the-badge&logo=flask)
![Version](https://img.shields.io/badge/Version-2.0.0-00C3FF?style=for-the-badge)
![License](https://img.shields.io/badge/License-MIT-yellow.svg?style=for-the-badge)
![Status](https://img.shields.io/badge/Status-Official%20Release-16A36A?style=for-the-badge)

<br/>

**Understand your resume. Identify opportunities. Improve your next application.**

</div>

---

## ✨ About the Project

**ATS Resume Score Checker** is a web-based resume analysis application designed to help job seekers understand how effectively their resumes align with job requirements.

Upload your resume, optionally provide a job description, and receive a structured analysis of your resume's relevance, skills, keywords, experience, education, completeness and ATS readability.

The application transforms resume information into an understandable report with actionable suggestions, helping users identify areas that may need improvement before applying for a job.

**Version 2.0.0** is the official release, featuring an improved analysis engine, refined user experience and an enhanced visual interface.

## 🚀 Key Features

| Feature | Description |
|---|---|
| 📄 Resume Upload | Upload PDF, DOCX and TXT resumes. |
| 🎯 ATS Score Estimation | Receive a weighted resume assessment. |
| 💼 Job Description Matching | Compare your resume against a specific job description. |
| 🧠 Skills Analysis | Identify demonstrated, listed, learning and missing skills. |
| 🔎 Keyword Analysis | Discover relevant keywords that may be missing. |
| 💻 Experience Analysis | Examine experience relevance and stated requirements. |
| 🎓 Education Analysis | Review education and degree requirements. |
| 📊 Detailed Results | View individual scores and an organized analysis report. |
| 💡 Improvement Suggestions | Receive prioritized recommendations for improvement. |
| 📱 Responsive Interface | Use the application across desktop, tablet and mobile devices. |

## 🎨 Design & User Experience

The application combines resume analysis functionality with a modern, visually engaging interface.

- Anime-inspired background artwork.
- Animated visual elements and transitions.
- Glass-style interface components.
- Modern Poppins typography.
- Interactive score counters and progress indicators.
- Clear visual hierarchy and readable reports.
- Responsive layouts for different screen sizes.
- Keyboard accessibility and reduced-motion support.

## 🧠 ATS Scoring Methodology

The application evaluates resumes using six weighted analysis components.

| Analysis Component | Weight |
|---|---:|
| Job Description Match | 25% |
| Skills Alignment | 25% |
| Experience Relevance | 20% |
| Keyword Coverage | 15% |
| Resume Completeness | 10% |
| ATS Readability | 5% |
| **Total** | **100%** |

Each component contributes to the overall weighted assessment.

### How the analysis works

1. The application extracts readable text from the uploaded resume.
2. It analyzes the resume's content and structure.
3. When a job description is provided, it compares relevant requirements with the resume.
4. It evaluates skills, experience, keywords, education and readability.
5. It generates an overall assessment and improvement suggestions when sufficient matching information is available.

**Resume-only analysis:** When no job description is provided, the application performs a resume-focused readability and completeness review.

**Insufficient matching information:** When a job description contains fewer than three skills recognized by the analysis engine, the application avoids presenting a misleading overall score and displays wording similarity separately.

> The scoring system is a heuristic assessment tool. It is not an official ATS algorithm and does not reproduce the internal scoring systems of employers or recruitment platforms.

## 🛠️ Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core application logic |
| Flask | Backend web framework |
| HTML5 | Page structure |
| CSS3 | Styling, animations and responsive design |
| JavaScript | Interactive functionality |
| PDFPlumber | PDF text extraction |
| Waitress | Production WSGI server |
| Pytest | Automated testing |
| Playwright | Browser-based testing |

### Architecture

The application follows a lightweight Python and Flask architecture.

- Backend processing is handled by Python.
- Resume analysis is organized into separate engine modules.
- Flask manages application routes and requests.
- HTML templates render the interface and analysis reports.
- JavaScript provides interactive frontend functionality.
- Static assets contain stylesheets, scripts, fonts and background artwork.

No database, external AI API or frontend build system is required.

## 📂 Project Structure

```text
ATS-Resume-Score-Checker/
│
├── app.py
├── conftest.py
│
├── engine/
│   ├── __init__.py
│   ├── analyze_resume.py
│   ├── extract_text.py
│   └── score_resume.py
│
├── static/
│   ├── fonts/
│   │   ├── poppins-latin-400-normal.woff2
│   │   ├── poppins-latin-600-normal.woff2
│   │   ├── poppins-latin-700-normal.woff2
│   │   └── OFL.txt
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
│   ├── fixtures/
│   │   ├── sample_job_description.txt
│   │   └── sample_resume.txt
│   ├── test_browser.py
│   ├── test_engine.py
│   ├── test_server.py
│   └── test_web.py
│
├── requirements.txt
├── requirements-dev.txt
├── Procfile
├── .env.example
├── .gitignore
├── LICENSE
└── README.md
```

## ⚙️ Installation & Setup

Follow these steps to run the project locally.

### Prerequisites

- Python 3.9 or newer.
- Git.
- VS Code or another code editor.

### 1. Clone the repository

```bash
git clone https://github.com/the-vivekkumar/ATS-Resume-Score-Checker.git
```

### 2. Navigate to the project directory

```bash
cd ATS-Resume-Score-Checker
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

### 4. Activate the virtual environment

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

### 6. Start the application

```bash
python app.py
```

### 7. Open the application

Visit the following address in your browser:

```text
http://127.0.0.1:5000/
```

🎉 Your ATS Resume Score Checker is now running locally!

## 🧪 Running Tests

The project includes automated tests for application functionality and resume analysis.

### 1. Install development dependencies

```bash
python -m pip install -r requirements-dev.txt
```

### 2. Run the test suite

```bash
python -m pytest -q tests
```

### 3. Install Chromium for browser tests

```bash
python -m playwright install chromium
```

Browser-based tests may be skipped when Chromium is unavailable.

## 🔐 Privacy & Security

Resume documents may contain sensitive personal information. The application uses privacy-conscious processing practices.

### Privacy considerations

- Uploaded resume contents are processed in application memory.
- Uploaded files are not intentionally saved to persistent storage.
- Resume analysis does not require an external AI API.
- No user account or database is required.
- The application does not depend on an external resume analysis service.

### Security measures

- File type and upload size validation.
- In-memory rate limiting.
- Content Security Policy and security-related HTTP headers.
- Error handling designed to avoid exposing resume contents.
- Production debug mode is disabled by default.

**Important deployment consideration:** When the application is hosted online, uploaded resumes are transmitted to the hosting server for processing. Hosting infrastructure, network transport, server logs and provider policies are separate considerations. Review the hosting provider's data-handling practices before uploading confidential documents.

## 🚀 Deployment

The project includes a `Procfile` configured to run the Flask application using Waitress.

### Production start command

```bash
waitress-serve --host=0.0.0.0 --port=$PORT --threads=4 --max-request-body-size=7340032 --inbuf-overflow=8388608 app:app
```

Configure the hosting platform to use the project's Python dependencies and production start command.

### Environment Configuration

The application supports optional environment variables.

| Variable | Default | Description |
|---|---|---|
| `PORT` | `5000` | Application listening port. |
| `HOST` | `127.0.0.1` | Application binding address. |
| `MAX_UPLOAD_MB` | `5` | Maximum resume upload size, between 1 and 5 MB. |
| `RATE_LIMIT_PER_MINUTE` | `30` | Resume checks allowed per visitor per minute. |
| `TRUST_PROXY` | Disabled | Enables trusted proxy header handling when set to `1`. |
| `FLASK_DEBUG` | Disabled | Enables development debugging when set to `1`; never use in production. |

See `.env.example` for configuration details.

**Note:** The application reads environment variables from its runtime environment. It does not automatically load a `.env` file.

### Health Check

The application provides a health-check endpoint:

```text
/healthz
```

It returns the application status and version.

## ⚠️ Limitations & Disclaimer

Please consider the following limitations before using the application:

- Maximum resume upload size: 5 MB.
- Maximum PDF length: 15 pages.
- Approximately 100,000 characters can be processed.
- Scanned and image-only PDFs are not supported because OCR is not implemented.
- Older `.doc` files must be converted to DOCX.
- The scoring methodology is heuristic-based.
- Results may differ from actual employer ATS systems.

**Important:** This application is an independent resume analysis tool. It is not affiliated with any employer, recruitment platform or ATS provider.

The scores are estimates and do not guarantee interview selection, job offers or employment.

Always ensure that the information in your resume is accurate and truthful.

## 📌 Release Information

| Detail | Information |
|---|---|
| Project | ATS Resume Score Checker |
| Version | 2.0.0 |
| Release | Official Final Version |
| Category | Web Application |
| Backend | Python / Flask |
| Frontend | HTML, CSS and JavaScript |
| License | MIT License |
| Status | Official Release |

Version 2.0.0 represents the official release of this project and supersedes earlier development versions.

## 📄 License

This project is licensed under the **MIT License**.

Copyright (c) 2026 Vivek T K.

You are free to use, copy, modify and distribute this software, subject to the terms and conditions of the MIT License.

See the [LICENSE](LICENSE) file for the complete license text.

**Third-party assets:** The MIT License for this project does not automatically apply to third-party fonts, images or other assets. Their respective licenses and usage terms remain applicable.

## 👨‍💻 Author

<div align="center">

### Vivek T K

**Developer | MCA Student | Technology Enthusiast**

[![GitHub](https://img.shields.io/badge/GitHub-the--vivekkumar-181717?style=for-the-badge&logo=github)](https://github.com/the-vivekkumar)

[![Portfolio](https://img.shields.io/badge/Portfolio-Visit%20Website-00C3FF?style=for-the-badge&logo=googlechrome&logoColor=white)](https://the-vivekkumar.github.io/V-Portfolio/)

</div>

---

<div align="center">

<img src="https://readme-typing-svg.demolab.com?font=Inter&weight=600&size=20&pause=1500&color=00D9FF&center=true&vCenter=true&width=650&lines=Built+with+Python+and+creativity.;Designed+for+better+resume+insights.;ATS+Resume+Score+Checker+2.0.0" alt="Project closing animation" />

### Thank you for visiting ATS Resume Score Checker!

**If you find this project useful, consider giving it a ⭐ on GitHub.**

<sub>ATS Resume Score Checker · Version 2.0.0 · MIT License</sub>

</div>