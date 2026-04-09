# NutriLens — Food Webapp

Upload a food photo, get an FDA-compliant nutrition label, then chat with an AI nutritionist about your meal.

## Tech Stack

| Layer    | Technology                          |
|----------|-------------------------------------|
| Frontend | React 19 + Vite + TailwindCSS v4    |
| Backend  | FastAPI (Python)                    |
| AI       | Google Gemini 2.0 Flash (GenAI SDK) |

## Prerequisites

- **Node.js** ≥ 18
- **Python** ≥ 3.11
- A **Google Gemini API key** — get one at https://aistudio.google.com/apikey

---

## Quick Start

### 1. Backend

```bash
cd backend
python -m venv venv

# Windows
venv\Scripts\activate
# macOS/Linux
source venv/bin/activate

pip install -r requirements.txt

uvicorn main:app --reload --port 8000
```

Backend runs on **http://localhost:8000**. Verify: `GET /health`.

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

Frontend runs on **http://localhost:5173** and proxies `/api/*` to the backend.

---

## API Endpoints

| Method | Path               | Description                            |
|--------|--------------------|----------------------------------------|
| POST   | `/api/analyze-food`| Upload an image → FDA nutrition label  |
| POST   | `/api/chat`        | Send a follow-up message in a session  |
| GET    | `/health`          | Health check                           |

---

## Project Structure

```
foodwebapp/
├── backend/
│   ├── main.py              # FastAPI server + Gemini integration
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api.js           # Fetch wrappers for backend endpoints
│   │   ├── App.jsx          # Root component + state management
│   │   ├── main.jsx         # Entry point
│   │   ├── index.css        # Tailwind import
│   │   └── components/
│   │       ├── ImageUpload.jsx  # Drag-and-drop image upload
│   │       └── ChatPanel.jsx    # Conversation UI with markdown
│   ├── vite.config.js
│   └── package.json
├── instructions.md
└── README.md
```
