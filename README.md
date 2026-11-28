# GapFinder AI

### An AI-powered diagnostic study assistant

GapFinder AI is a learning assistant designed to help students understand where they need to improve in their studies.

Instead of simply providing study materials or quizzes, the application helps students analyze their learning gaps, identify weaker topics, and get a clearer picture of their preparation.

The idea behind this project is simple: **help students spend more time improving the topics they struggle with rather than studying everything equally.**

## What does it do?

- **Student Authentication:** Provides a login system for students.
- **Study Material Upload:** Allows students to upload PDF and TXT documents.
- **Document Understanding:** Extracts and processes content from uploaded study materials.
- **AI-Powered Search:** Uses semantic search to retrieve relevant information from uploaded documents.
- **Topic Mapping:** Identifies and organizes topics from study materials.
- **Diagnostic Quizzes:** Generates quizzes to assess a student's understanding.
- **Performance Analysis:** Evaluates quiz responses and identifies learning gaps.
- **Learning Recommendations:** Provides suggestions based on identified weaknesses.
- **Progress Tracking:** Displays quiz history and performance analytics.

## Technology Stack

| Component | Technologies |
|---|---|
| Frontend | React, Vite, CSS |
| Backend | Python, FastAPI |
| Database | SQLite, SQLAlchemy |
| Vector Database | ChromaDB |
| AI Integration | Google Gemini API |
| Document Processing | PyMuPDF |
| API Communication | Axios |
| Data Visualization | Recharts |

## How the Application Works

1. A student logs into the application.
2. The student uploads study materials such as PDFs or text files.
3. The backend extracts the document content and divides it into smaller chunks.
4. Gemini generates embeddings, which are stored in ChromaDB.
5. The application uses the stored content to support topic mapping and semantic search.
6. Diagnostic quizzes assess the student's understanding.
7. Quiz results are analyzed to identify weaker topics.
8. The dashboard presents performance insights and learning recommendations.

## Project Structure

```text
gapfinder-ai/
│
├── backend/
│   ├── tests/
│   ├── auth.py
│   ├── database.py
│   ├── dependencies.py
│   ├── diagnostic_engine.py
│   ├── documents.py
│   ├── embedding_engine.py
│   ├── ingestion.py
│   ├── llm_engine.py
│   ├── main.py
│   ├── models.py
│   ├── quiz.py
│   ├── rag_engine.py
│   ├── topic_mapper.py
│   ├── topics.py
│   └── requirements.txt
│
├── frontend/
│   ├── public/
│   ├── src/
│   ├── package.json
│   └── vite.config.js
│
├── storage/
│   ├── uploads/
│   ├── chroma_db/
│   └── study_app.db
│
└── README.md
```

The `storage/` directory is created locally by the backend when required. It contains application data and should not be committed to GitHub.

## Running the Project Locally

### Prerequisites

- Python
- Node.js and npm
- Google Gemini API key

### 1. Clone the repository

```bash
git clone https://github.com/vishnu25832/gapfinder-ai
cd gapfinder-ai
```

### 2. Set up the backend

```bash
cd backend

python -m venv venv
source venv/bin/activate

pip install -r requirements.txt
```

Create a `.env` file inside the `backend/` directory:

```env
GEMINI_API_KEY=your_gemini_api_key
```

Start the backend:

```bash
uvicorn main:app --reload
```

The backend will run at:

`http://127.0.0.1:8000`

API documentation is available at:

`http://127.0.0.1:8000/docs`

### 3. Set up the frontend

Open another terminal:

```bash
cd frontend

npm install
```

Create a `.env` file inside the `frontend/` directory:

```env
VITE_API_URL=http://127.0.0.1:8000
```

Start the frontend:

```bash
npm run dev
```

The application will be available at:

`http://localhost:5173`

## Environment Variables

| Variable | Location | Purpose |
|---|---|---|
| `GEMINI_API_KEY` | Backend | Connects to the Google Gemini API |
| `FRONTEND_URL` | Backend | Allows requests from the deployed frontend |
| `VITE_API_URL` | Frontend | Specifies the backend API URL |

Keep API keys and other secrets in environment files. Do not commit them to GitHub.

## Testing

The backend includes automated tests for its main application components.

Run the test suite from the backend directory:

```bash
python -m pytest -q
```

The current test suite contains **230 passing tests**.

## Deployment

The project is being prepared for deployment using:

- **Frontend:** Vercel
- **Backend:** Render

The current free Render deployment uses ephemeral storage. Consequently, locally stored SQLite data, ChromaDB vectors, and uploaded documents may not persist across restarts or redeployments.

## Project Goal

GapFinder AI was built to explore how artificial intelligence, document processing, semantic search, and performance analysis can work together to make studying more focused.

The goal is not just to test students, but to help them understand what they know, identify what they need to improve, and make better decisions about their preparation.

---

**Project:** GapFinder AI  
**Version:** 1.0.0