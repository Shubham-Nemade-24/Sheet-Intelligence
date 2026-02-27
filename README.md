# Sheet Intelligence

An AI-powered document extraction and Google Sheets integration platform. Upload any document (PDF, DOCX, images, text files), the AI extracts structured data, you review and approve it, and the data is inserted into your Google Sheet — all through a modern web interface.

---

## Table of Contents

- [Overview](#overview)
- [Architecture](#architecture)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Features](#features)
- [Setup & Installation](#setup--installation)
- [Environment Variables](#environment-variables)
- [Running the Project](#running-the-project)
- [API Reference](#api-reference)
- [Database Schema](#database-schema)
- [AI & ML Pipeline](#ai--ml-pipeline)
- [Google Sheets Integration](#google-sheets-integration)
- [Frontend Pages](#frontend-pages)

---

## Overview

Sheet Intelligence solves a common problem: you have unstructured documents (invoices, certificates, reports, forms, images) and you need the data inside them organized into a Google Sheet. Instead of manual data entry, this system:

1. You define a **sheet schema** (column names like "Name", "Email", "Amount", etc.)
2. You **upload documents** — PDFs, Word files, images, or plain text
3. The AI **extracts data** into your schema using an LLM (Groq / Llama 3.3 70B)
4. You **review the extraction** in a preview table — edit values, see confidence scores, catch duplicates
5. You **approve** and the data is inserted into your Google Sheet
6. You can then **analyze** the data with AI-generated charts, reports, and natural language Q&A

The system is multi-user: each user registers, manages their own sheets, and sees only their own data.

---

## Architecture

```
Browser (React + Vite)
    |
    | HTTP (API calls proxied via Vite dev server)
    |
FastAPI Backend (Python)
    |
    |--- SQLAlchemy ORM ---> SQLite (data.db)
    |--- Google Sheets API ---> Google Sheets (read/write)
    |--- Groq API ---> Llama 3.3 70B (LLM for extraction & analytics)
    |--- FAISS ---> Local vector store (per-user, per-sheet)
    |--- Sentence Transformers ---> Embeddings (all-MiniLM-L6-v2)
    |--- Tesseract OCR ---> Image text extraction
```

The frontend and backend run as separate processes. The Vite dev server proxies all `/api/*` requests to the FastAPI backend at port 8000.

---

## Tech Stack

### Backend (Python)

| Component | Technology | Purpose |
|-----------|-----------|---------|
| Web framework | FastAPI | REST API with async support |
| Server | Uvicorn | ASGI server with hot reload |
| Database | SQLite + SQLAlchemy 2.0 | User data, sheet schemas, logs, reports |
| Authentication | JWT (python-jose) + bcrypt | Token-based auth with password hashing |
| LLM | Groq API + Llama 3.3 70B | Data extraction, analytics, chart generation |
| Google Sheets | gspread + google-auth | Read/write to Google Sheets via service account |
| PDF processing | pypdf | Extract text from PDF files |
| Word processing | python-docx | Extract text from DOCX files |
| Image OCR | Pillow + pytesseract | Extract text from images (PNG, JPG, TIFF, etc.) |
| Vector search | FAISS (faiss-cpu) | Per-user semantic search over sheet data |
| Embeddings | sentence-transformers | all-MiniLM-L6-v2 model for text embeddings |
| PDF generation | ReportLab + matplotlib | Generate downloadable PDF reports |
| Excel export | openpyxl | Export data as Excel files |

### Frontend (JavaScript)

| Component | Technology | Purpose |
|-----------|-----------|---------|
| Framework | React 19 | Component-based UI |
| Build tool | Vite | Fast dev server with HMR |
| Routing | react-router-dom | Client-side page navigation |
| HTTP client | Axios | API calls with JWT interceptor |
| Charts | Chart.js + react-chartjs-2 | Bar, line, pie, doughnut charts |
| File upload | react-dropzone | Drag-and-drop file uploads |
| Notifications | react-hot-toast | Toast messages for success/error feedback |

---

## Project Structure

```
Sheet Intelligence/
├── backend/
│   ├── app/
│   │   ├── main.py                 # FastAPI app entry point
│   │   ├── config/
│   │   │   └── settings.py         # Pydantic settings from .env
│   │   ├── auth/
│   │   │   ├── router.py           # /api/auth/* endpoints
│   │   │   ├── models.py           # User model
│   │   │   ├── schemas.py          # Request/response schemas
│   │   │   └── dependencies.py     # JWT creation & validation
│   │   ├── sheets/
│   │   │   ├── router.py           # /api/sheets/* CRUD
│   │   │   ├── models.py           # SheetRegistry, SheetColumn models
│   │   │   └── schemas.py
│   │   ├── documents/
│   │   │   ├── router.py           # /api/documents/* upload & logs
│   │   │   ├── models.py           # IngestionLog model
│   │   │   └── schemas.py
│   │   ├── core/
│   │   │   ├── router.py           # /api/core/* (preview, rules, export, etc.)
│   │   │   └── models.py           # ActivityLog, ValidationRule, ExtractionPreview
│   │   ├── rag/
│   │   │   ├── router.py           # /api/rag/* chat & index
│   │   │   ├── vector_store.py     # FAISS index management
│   │   │   └── retriever.py        # Retrieve + LLM answer
│   │   ├── visualization/
│   │   │   ├── router.py           # /api/visualization/* analytics & reports
│   │   │   └── models.py           # GeneratedReport model
│   │   ├── ai/
│   │   │   ├── prompt_engine.py    # LLM prompt templates
│   │   │   └── extractor.py        # Parse LLM responses + validate
│   │   ├── services/
│   │   │   ├── llm.py              # Groq API wrapper
│   │   │   ├── google_sheets.py    # gspread wrapper (read/write/validate)
│   │   │   └── text_extractor.py   # PDF/DOCX/image text extraction
│   │   └── utils/
│   │       └── database.py         # SQLAlchemy engine & session
│   ├── requirements.txt
│   ├── .env                        # Environment variables (secrets)
│   ├── .env.example                # Template for .env
│   ├── gs-credentials.json         # Google service account credentials
│   ├── data.db                     # SQLite database (auto-created)
│   ├── faiss_indices/              # FAISS vector indices (auto-created)
│   └── venv/                       # Python virtual environment
│
├── frontend/
│   ├── src/
│   │   ├── main.jsx                # React entry point
│   │   ├── App.jsx                 # Router with all routes
│   │   ├── api/
│   │   │   └── client.js           # Axios instance with JWT interceptor
│   │   ├── context/
│   │   │   └── AuthContext.jsx     # Global auth state (token, user)
│   │   ├── components/
│   │   │   ├── Layout.jsx          # Header + navigation bar
│   │   │   ├── Layout.css
│   │   │   └── ProtectedRoute.jsx  # Auth guard (redirects to /login)
│   │   ├── pages/
│   │   │   ├── Login.jsx
│   │   │   ├── Register.jsx
│   │   │   ├── Sheets.jsx          # Sheet CRUD + validation rules
│   │   │   ├── Upload.jsx          # File upload + extraction preview
│   │   │   ├── Dashboard.jsx       # Analytics, charts, reports, export
│   │   │   ├── Chat.jsx            # RAG Q&A + NL-to-chart
│   │   │   ├── Quality.jsx         # Data quality analysis
│   │   │   ├── Activity.jsx        # Activity timeline
│   │   │   └── Health.jsx          # System health monitoring
│   │   └── styles/
│   │       └── global.css          # Complete design system
│   ├── vite.config.js              # Vite config with API proxy
│   ├── index.html
│   └── package.json
│
├── README.md
└── Run This Project.txt
```

---

## Features

### 1. Multi-User Authentication
- User registration with username, email, and password
- JWT-based authentication (tokens stored in localStorage)
- Password hashing with bcrypt
- Role-based access: regular users see only their own data, admins see all
- Per-user data isolation across all features

### 2. Sheet Schema Management
- Create sheets by providing a Google Sheet ID and defining columns
- Each column has: name, description (used by AI for context), required flag, order
- Auto-validates Google Sheet access on creation (checks sharing permissions)
- Auto-sets up column headers in the Google Sheet
- Full CRUD: create, read, update, delete
- Update columns at any time (headers in Google Sheet update automatically)

### 3. Document Upload & AI Extraction
- **Supported formats**: PDF, DOCX, TXT, PNG, JPG, JPEG, WEBP, BMP, TIFF
- **Text extraction pipeline**:
  - PDF: pypdf library
  - DOCX: python-docx library
  - Images: Pillow + Tesseract OCR
  - TXT: direct read
- **AI extraction**: The LLM (Llama 3.3 70B via Groq) receives the extracted text plus your column schema and returns structured JSON records
- **Multi-file upload**: Upload multiple documents in a single batch
- **Deduplication**: Fuzzy matching prevents duplicate rows from being inserted

### 4. Human-in-the-Loop Preview (Core Feature)
This is the main workflow users interact with:

1. User uploads files and selects a target sheet
2. Backend extracts text and sends it to the LLM with the column schema
3. LLM returns structured records
4. Backend computes **confidence scores** per field (how confident the AI is)
5. Backend runs **validation rules** (regex, range, enum, length, type checks)
6. Backend performs **fuzzy duplicate detection** against existing sheet data
7. All of this is returned as a **preview** — nothing is inserted yet
8. User sees an editable table with:
   - Each field value in an editable input
   - Color-coded confidence percentages (green >=80%, amber 50-79%, red <50%)
   - Validation error/warning indicators
   - Duplicate match indicators with similarity percentages
9. User can edit any value, then click **Approve** to insert or **Reject** to discard
10. If user made corrections, the system tracks what was changed (for accuracy metrics)

### 5. Validation Rules
- Per-column rules that run during extraction preview
- **Rule types**:
  - **Regex**: Match a pattern (e.g., email format, phone number)
  - **Range**: Numeric min/max bounds
  - **Enum**: Restrict to a list of allowed values
  - **Length**: String length min/max
  - **Type**: Expect number, email, phone, or date format
- **Severity levels**: "error" (blocks insert visually) or "warning" (advisory)
- Full CRUD: create, update (toggle active/inactive), delete

### 6. Analytics Dashboard
- Select a sheet and get a full **AI-generated analytics report** containing:
  - **Executive summary**: Natural language overview of the data
  - **Key metrics**: Important statistics with trend indicators
  - **Charts**: Bar, line, pie, doughnut charts with data, labels, and insights
  - **Top findings**: Notable patterns or anomalies
  - **Data quality assessment**: Completeness percentage, issues, suggestions
  - **Recommendations**: Prioritized actions (high/medium/low)
- **Custom reports**: Describe any analysis in plain English and get a tailored report
- **Save reports**: Persist reports to the database for later viewing
- **PDF download**: Any report can be downloaded as a formatted PDF (ReportLab)
- **Report history**: View and re-download previously generated reports

### 7. Data Export
- Export any sheet's data as:
  - **CSV**: Comma-separated values
  - **JSON**: Raw JSON array
  - **Excel**: .xlsx file via openpyxl

### 8. Predictive Forecasting
- Select a numeric column and specify how many periods to forecast
- The AI analyzes the trend and predicts future values
- Returns: trend direction, predicted values, summary

### 9. Cross-Sheet Comparison
- Compare two sheets side by side using AI analysis
- Returns: structural differences, data overlaps, insights

### 10. RAG Chat (Retrieval-Augmented Generation)
- **Build index**: Reads all data from a Google Sheet, creates embeddings with sentence-transformers (all-MiniLM-L6-v2), stores in a FAISS index
- **Indices are per-user, per-sheet** (stored in `faiss_indices/` directory)
- **Ask questions**: Natural language queries like "What is the average package?" or "Who has the highest grade?"
- The system retrieves relevant rows via semantic search, then sends them as context to the LLM for a grounded answer
- **Sources**: Each answer includes the source rows and relevance scores

### 11. Natural Language to Chart
- In the chat interface, ask for charts using natural language
- Example: "Show a bar chart of the top 5 values" or "Create a pie chart of the distribution"
- The AI generates chart data (type, labels, values, title, insight) which renders as an interactive Chart.js chart inline in the chat

### 12. Activity Timeline
- Every significant action is logged: uploads, approvals, rejections, report generation, exports, logins
- Timeline view with:
  - Action type and description
  - Timestamp
  - Status (success/failed/warning)
  - Category filter (document, analytics, system, auth)
- Stats: total activities, this week count, uploads count, reports count

### 13. System Health Dashboard
- **Upload success rate**: Ring chart showing success vs. failure percentage
- **AI extraction accuracy**: Percentage of extractions that didn't need corrections
- **Weekly uploads**: Count of uploads this week
- **File types processed**: Breakdown by file extension with percentages
- **Daily upload trend**: Bar chart of uploads over recent days

### 14. Data Quality Analysis
- Per-sheet quality report:
  - **Overall completeness**: Percentage of non-empty cells
  - **Per-column breakdown**: Completeness percentage, fill count, empty count, unique count, unique percentage
  - **Issues detected**: Low completeness warnings, high duplication alerts
  - Color-coded: green (>=80%), amber (50-79%), red (<50%)

### 15. Email Reports
- Send any saved report as a PDF attachment via email (SMTP)
- Configurable subject line and recipient

---

## Setup & Installation

### Prerequisites

- **Python 3.10+** (Python 3.13/3.14 tested)
- **Node.js 18+** and npm
- **Tesseract OCR** (for image text extraction):
  ```bash
  # macOS
  brew install tesseract

  # Ubuntu/Debian
  sudo apt-get install tesseract-ocr
  ```
- A **Groq API key** (free at https://console.groq.com)
- A **Google Cloud service account** with Google Sheets API enabled

### Step 1: Backend Setup

```bash
cd backend

# Create virtual environment
python3 -m venv venv

# Install dependencies
venv/bin/pip install -r requirements.txt
```

### Step 2: Configure Environment

Copy the example env file and fill in your values:

```bash
cp .env.example .env
```

Edit `backend/.env` — see [Environment Variables](#environment-variables) below.

### Step 3: Google Sheets Credentials

1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. Create a project (or use existing)
3. Enable the **Google Sheets API**
4. Create a **Service Account** and download the JSON key file
5. Save it as `backend/gs-credentials.json`
6. When creating a sheet in the app, share the Google Sheet with the service account email (it will be displayed in the app)

### Step 4: Frontend Setup

```bash
cd frontend
npm install
```

---

## Environment Variables

All environment variables are in `backend/.env`:

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `ADMIN_USERNAME` | No | `admin` | Default admin username |
| `ADMIN_PASSWORD` | No | `admin123` | Default admin password |
| `JWT_SECRET_KEY` | Yes | — | Secret key for signing JWT tokens. Use a long random string |
| `GROQ_API_KEY` | Yes | — | Your Groq API key for LLM access |
| `GROQ_MODEL` | No | `llama-3.3-70b-versatile` | Which Groq model to use |
| `GOOGLE_CREDENTIALS_FILE` | Yes | `gs-credentials.json` | Path to Google service account credentials |

---

## Running the Project

You need **two terminal windows**.

### Terminal 1 — Backend

```bash
cd backend
venv/bin/python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Terminal 2 — Frontend

```bash
cd frontend
npm run dev
```

Open **http://localhost:5173** in your browser.

The frontend proxies all `/api/*` requests to the backend at `http://localhost:8000` automatically (configured in `vite.config.js`).

---

## API Reference

All endpoints require JWT authentication (Bearer token) unless noted.

### Auth — `/api/auth`

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| POST | `/api/auth/register` | No | Register new user. Body: `{username, email, password}`. Returns JWT token + user |
| POST | `/api/auth/login` | No | Login. Body: `{username, password}`. Returns JWT token + user + stats |
| GET | `/api/auth/me` | Yes | Get current user profile with sheet/upload counts |

### Sheets — `/api/sheets`

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/sheets/` | List all sheets owned by current user |
| POST | `/api/sheets/` | Create new sheet. Body: `{name, description, google_sheet_id, tab_name, columns: [{name, description, order, is_required}]}` |
| GET | `/api/sheets/{id}` | Get sheet details with columns |
| PUT | `/api/sheets/{id}` | Update sheet name, description, columns |
| DELETE | `/api/sheets/{id}` | Delete sheet and all associated data |

### Documents — `/api/documents`

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/documents/upload` | Upload files + extract + insert directly (bypasses preview). Form data: `files`, `sheet_id` |
| GET | `/api/documents/logs` | Get ingestion logs. Query params: `sheet_id` |

### Core — `/api/core`

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/core/preview-extract` | Upload files and get extraction preview (not inserted yet). Returns records, confidence scores, validation results, duplicates |
| POST | `/api/core/preview-approve` | Approve preview and insert into Google Sheet. Body: `{preview_id, corrected_records}` |
| POST | `/api/core/preview-reject/{id}` | Reject a preview (discard) |
| GET | `/api/core/extraction-history/{sheet_id}` | Get extraction history with corrections for a sheet |
| GET | `/api/core/extraction-accuracy` | Get overall extraction accuracy metrics |
| GET | `/api/core/validation-rules/{sheet_id}` | List validation rules for a sheet |
| POST | `/api/core/validation-rules/{sheet_id}` | Create validation rule. Body: `{column_id, rule_type, rule_config, error_message, severity}` |
| PUT | `/api/core/validation-rules/{id}` | Update a rule (toggle active, change config) |
| DELETE | `/api/core/validation-rules/{id}` | Delete a rule |
| GET | `/api/core/activity` | Get activity timeline. Query: `limit`, `category` |
| GET | `/api/core/activity/stats` | Get activity statistics |
| GET | `/api/core/health` | Get system health metrics |
| GET | `/api/core/export/{sheet_id}/{format}` | Export data as csv, json, or excel |
| POST | `/api/core/compare` | Compare two sheets. Body: `{sheet_id_a, sheet_id_b}` |
| POST | `/api/core/forecast/{sheet_id}` | Forecast values. Body: `{column_name, periods}` |
| GET | `/api/core/data-quality/{sheet_id}` | Get data quality analysis |
| POST | `/api/core/nl-chart/{sheet_id}` | Generate chart from natural language. Body: `{question}` |
| POST | `/api/core/email-report` | Email a report as PDF. Body: `{report_id, email, subject}` |

### RAG — `/api/rag`

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/rag/chat` | Ask a question about sheet data. Body: `{sheet_id, question}`. Returns answer + sources |
| POST | `/api/rag/build-index/{sheet_id}` | Build/rebuild FAISS index for a sheet |
| DELETE | `/api/rag/index/{sheet_id}` | Clear the FAISS index for a sheet |

### Visualization — `/api/visualization`

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/visualization/data/{sheet_id}` | Get raw data from Google Sheet |
| GET | `/api/visualization/analytics/{sheet_id}` | Get AI-generated analytics (charts, metrics, findings) |
| POST | `/api/visualization/custom-report/{sheet_id}` | Generate custom report. Body: `{requirement}` |
| POST | `/api/visualization/report/{sheet_id}/save` | Save a report. Body: `{report_type, title, report_data}` |
| GET | `/api/visualization/reports/{sheet_id}` | Get report history for a sheet |
| GET | `/api/visualization/report/{id}` | Get a specific saved report |
| GET | `/api/visualization/report/{id}/pdf` | Download report as PDF |
| POST | `/api/visualization/report/{sheet_id}/pdf` | Generate PDF from data without saving |

### Config

| Method | Endpoint | Auth | Description |
|--------|----------|------|-------------|
| GET | `/api/config/service-account` | No | Get the Google service account email (for sharing sheets) |

---

## Database Schema

SQLite database (`backend/data.db`), managed by SQLAlchemy ORM.

### Users
| Column | Type | Description |
|--------|------|-------------|
| id | Integer (PK) | Auto-increment |
| username | String (unique) | Login username |
| email | String (unique) | User email |
| password_hash | String | bcrypt hash |
| role | String | "user" or "admin" |
| created_at | DateTime | Registration timestamp |

### SheetRegistry
| Column | Type | Description |
|--------|------|-------------|
| id | Integer (PK) | Auto-increment |
| name | String | Display name |
| description | String | Sheet description |
| google_sheet_id | String | Google Sheet document ID |
| tab_name | String | Tab/worksheet name (default: "Sheet1") |
| owner_id | Integer (FK) | References Users.id |
| created_at | DateTime | Creation timestamp |

### SheetColumn
| Column | Type | Description |
|--------|------|-------------|
| id | Integer (PK) | Auto-increment |
| sheet_id | Integer (FK) | References SheetRegistry.id |
| name | String | Column header name |
| description | String | Description for AI context |
| order | Integer | Column display order |
| is_required | Boolean | Whether field is required |

### IngestionLog
| Column | Type | Description |
|--------|------|-------------|
| id | Integer (PK) | Auto-increment |
| user_id | Integer (FK) | References Users.id |
| sheet_id | Integer (FK) | References SheetRegistry.id |
| original_filename | String | Uploaded file name |
| file_type | String | File extension |
| extracted_text | Text | Raw text from document (up to 5000 chars) |
| generated_prompt | Text | LLM prompt sent |
| llm_response | Text | Raw LLM response |
| records_extracted | Integer | How many records the AI found |
| records_inserted | Integer | How many were successfully inserted |
| validation_errors | JSON | List of errors encountered |
| status | String | "success", "partial", or "failed" |
| created_at | DateTime | Upload timestamp |

### ExtractionPreview
| Column | Type | Description |
|--------|------|-------------|
| id | Integer (PK) | Auto-increment |
| user_id | Integer (FK) | Who created the preview |
| sheet_id | Integer (FK) | Target sheet |
| records | JSON | Extracted records array |
| confidence_scores | JSON | Per-field confidence scores |
| validation_results | JSON | Per-field validation results |
| fuzzy_duplicates | JSON | Duplicate detection results |
| column_names | JSON | Column name list |
| status | String | "pending", "approved", or "rejected" |
| corrected_records | JSON | User-edited records (after approval) |
| corrections_made | JSON | Diff between original and corrected |
| created_at | DateTime | Preview creation time |

### ValidationRule
| Column | Type | Description |
|--------|------|-------------|
| id | Integer (PK) | Auto-increment |
| sheet_id | Integer (FK) | References SheetRegistry.id |
| column_id | Integer (FK) | References SheetColumn.id |
| rule_type | String | "regex", "range", "enum", "length", "type" |
| rule_config | JSON | Rule parameters (pattern, min, max, values, etc.) |
| error_message | String | Message shown when validation fails |
| severity | String | "error" or "warning" |
| is_active | Boolean | Whether rule is currently enforced |

### ActivityLog
| Column | Type | Description |
|--------|------|-------------|
| id | Integer (PK) | Auto-increment |
| user_id | Integer (FK) | References Users.id |
| action | String | Action type (upload, approve_extract, report, etc.) |
| category | String | "document", "analytics", "system", "auth" |
| description | String | Human-readable description |
| resource_name | String | Related resource name |
| status | String | "success", "failed", "warning" |
| created_at | DateTime | Timestamp |

### GeneratedReport
| Column | Type | Description |
|--------|------|-------------|
| id | Integer (PK) | Auto-increment |
| user_id | Integer (FK) | References Users.id |
| sheet_id | Integer (FK) | References SheetRegistry.id |
| report_type | String | "full" or "custom" |
| title | String | Report title |
| requirement | String | Custom report prompt (if custom) |
| report_data | JSON | Full report content (metrics, charts, findings, etc.) |
| created_at | DateTime | Generation timestamp |

---

## AI & ML Pipeline

### Document Text Extraction

The system determines how to extract text based on file extension:

1. **PDF** (`.pdf`): Uses `pypdf` to extract text from all pages
2. **DOCX** (`.docx`): Uses `python-docx` to extract paragraph text
3. **Images** (`.png`, `.jpg`, `.jpeg`, `.webp`, `.bmp`, `.tiff`, `.tif`): Uses Pillow to open the image, then Tesseract OCR to extract text
4. **Plain text** (`.txt`): Direct file read

### LLM Extraction

1. A prompt is generated combining:
   - The column schema (names + descriptions + required flags)
   - The extracted document text
   - Instructions to return a JSON array of records

2. The prompt is sent to **Groq API** using the `llama-3.3-70b-versatile` model

3. The LLM response is parsed as JSON. The system handles edge cases:
   - Strips markdown code fences if present
   - Finds JSON array within the response
   - Validates each record has the expected columns

4. **Confidence scores** are computed per field based on whether the extracted value looks reasonable for that column

5. **Validation rules** are applied per field (if any rules exist for that column)

6. **Fuzzy duplicate detection** compares extracted records against existing Google Sheet data using string similarity

### RAG (Retrieval-Augmented Generation)

1. **Index building**: Reads all rows from the Google Sheet, converts each row to a text representation, generates embeddings using `all-MiniLM-L6-v2` (sentence-transformers), stores in a FAISS index
2. **Querying**: User's question is embedded, top-k similar rows are retrieved, the question + retrieved context are sent to the LLM for a grounded answer
3. **Isolation**: Each user/sheet combination has its own FAISS index stored in `faiss_indices/`

### Analytics & Chart Generation

1. The system reads all data from Google Sheet
2. Sends the data + an analytics prompt to the LLM
3. The LLM returns structured JSON with: executive_summary, key_metrics, charts (with type, labels, data, title, insight), top_findings, data_quality, recommendations
4. Charts are rendered client-side using Chart.js

### NL-to-Chart

1. User asks for a chart in natural language in the chat interface
2. System detects chart-related keywords (chart, graph, plot, pie, bar, line, etc.)
3. Sends the sheet data + user's request to the LLM
4. LLM returns chart specification (type, labels, data, title, insight)
5. Frontend renders it inline as an interactive Chart.js chart

---

## Google Sheets Integration

### Service Account Setup

The system uses a Google service account (not OAuth) to read/write Google Sheets. This means:

- No user login to Google required
- The service account must be granted Editor access on each Google Sheet
- The service account email is displayed in the app so users know who to share with

### Operations

| Operation | When |
|-----------|------|
| **validate_sheet_access** | When creating a new sheet — checks the service account can read the sheet |
| **ensure_headers** | After creating/updating a sheet — writes column headers to row 1 |
| **read_all_data** | When building RAG index, running analytics, or exporting data |
| **append_row** | When approving an extraction preview — inserts data rows |
| **Deduplication** | During append — checks for existing rows with similar values to prevent duplicates |

### Finding Your Google Sheet ID

Open your Google Sheet. The URL looks like:
```
https://docs.google.com/spreadsheets/d/1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs74OgVE2upms/edit
```
The Sheet ID is the long string between `/d/` and `/edit`:
```
1BxiMVs0XRA5nFMdKvBdBZjgmUUqptlbs74OgVE2upms
```

---

## Frontend Pages

### Login (`/login`)
Simple sign-in form. Stores JWT token and user data in localStorage upon success.

### Register (`/register`)
Account creation form with username, email, password, and confirm password. Validates password match client-side.

### Sheets (`/sheets`)
Main management page. Cards display each sheet with name, description, column count, and creation date. Actions:
- **New Sheet** button opens a creation modal with: name, description, Google Sheet ID, tab name, and a dynamic column editor
- **View** shows sheet details and column definitions in a table
- **Rules** opens the validation rules manager (create, toggle, delete rules)
- **Delete** removes the sheet and all associated data

### Upload (`/upload`)
The core workflow page:
- Select a target sheet from a dropdown
- Drag-and-drop zone (powered by react-dropzone) for file selection
- File list with names, sizes, and remove buttons
- "Extract & Preview" button triggers AI extraction
- Preview panel shows an editable data table with confidence scores, validation flags, and duplicate warnings
- "Approve & Insert" commits to Google Sheet; "Reject" discards

### Dashboard (`/dashboard`)
Full analytics page:
- Sheet selector triggers AI analysis
- Executive summary card with record count, chart count, finding count
- Key metric cards with values and labels
- Tabbed view: Charts, Findings, Quality, Recommendations, Raw Data
- Custom report generator with free-text prompt
- Action buttons: Save Report, Download PDF, Export CSV/JSON/Excel
- Forecast section with column name and period inputs
- Report history with view and download options

### Chat (`/chat`)
Split-panel layout:
- Left sidebar: sheet selector, "Build Index" button, quick question buttons, chart prompt buttons
- Right panel: chat message stream with user/assistant/system messages
- Inline chart rendering for chart-related responses
- Source citations for RAG answers

### Quality (`/quality`)
Data quality analysis page:
- Sheet selector triggers analysis
- Overall completeness ring chart with score label (Good/Needs Attention/Poor)
- Per-column cards with completeness bar, fill/empty counts, unique counts
- Issues list with details per column

### Activity (`/activity`)
Activity timeline page:
- Four stat cards: total activities, this week, uploads, reports
- Category filter dropdown (All, Document, Analytics, System, Auth)
- Timeline list with colored dots, action names, descriptions, timestamps, status badges

### Health (`/health`)
System monitoring page:
- Four stat cards: total sheets, uploads, records inserted, reports generated
- Upload success rate ring chart
- AI extraction accuracy ring chart
- This week upload count
- File types processed bar breakdown
- Daily upload trend bar chart (spanning full width)
