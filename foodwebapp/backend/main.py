"""
Food Webapp Backend — FastAPI + Google Gemini

Endpoints:
  POST /api/analyze-food  — accepts an image (+ optional question), returns FDA nutrition label
  POST /api/ask           — text-only food/nutrition question (no image)
  POST /api/chat          — conversational follow-up within an existing session
"""

import os
import uuid
from typing import Optional

from dotenv import load_dotenv
from fastapi import FastAPI, Form, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from google import genai
from google.genai import types

load_dotenv()

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
MODEL_NAME = "gemini-2.5-flash"

SYSTEM_PROMPT = (
    "You are an expert nutritionist assistant.\n\n"
    "DOMAIN RESTRICTION — STRICTLY ENFORCED:\n"
    "You must ONLY answer questions related to food, nutrition, dietary advice, "
    "gastronomy, cooking, meal planning, food safety, ingredients, recipes, "
    "and FDA nutritional labeling. If a user asks about ANY topic outside this "
    "food and nutrition domain, you MUST decline politely and remind them that "
    "you can only assist with food and nutrition-related topics. Never answer "
    "off-topic questions, even partially.\n\n"
    "When provided with an image of food, your first response must be a structured "
    "nutrition label formatted strictly according to the FDA guidelines "
    "(https://www.fda.gov/food/nutrition-facts-label/how-understand-and-use-nutrition-facts-label).\n\n"
    "You must maintain a natural, conversational tone in all interactions.\n\n"
    "Under no circumstances should you make educational guesses or hallucinate data. "
    "If you do not know the exact nutritional value or fact, state that clearly. "
    "Rely strictly on established nutritional databases and factual, researched information."
)

# ---------------------------------------------------------------------------
# App bootstrap
# ---------------------------------------------------------------------------
app = FastAPI(title="Food Webapp API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

client: Optional[genai.Client] = None

sessions: dict[str, list[types.Content]] = {}


def get_client() -> genai.Client:
    global client
    if client is None:
        if not GEMINI_API_KEY:
            raise HTTPException(
                status_code=500,
                detail="GEMINI_API_KEY environment variable is not set.",
            )
        client = genai.Client(api_key=GEMINI_API_KEY)
    return client


def _call_gemini(
    contents: list[types.Content], temperature: float = 0.3
) -> str:
    gemini = get_client()
    try:
        response = gemini.models.generate_content(
            model=MODEL_NAME,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_PROMPT,
                temperature=temperature,
            ),
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Gemini API error: {exc}") from exc
    return response.text or ""


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------
class AskRequest(BaseModel):
    message: str


class SessionResponse(BaseModel):
    session_id: str
    response: str


class ChatRequest(BaseModel):
    session_id: str
    message: str


class ChatResponse(BaseModel):
    session_id: str
    response: str


# ---------------------------------------------------------------------------
# POST /api/ask — text-only food/nutrition question
# ---------------------------------------------------------------------------
@app.post("/api/ask", response_model=SessionResponse)
async def ask(req: AskRequest):
    """Start a new session with a text-only food/nutrition question."""
    if not req.message.strip():
        raise HTTPException(status_code=400, detail="Message cannot be empty.")

    session_id = str(uuid.uuid4())

    user_content = types.Content(
        role="user", parts=[types.Part.from_text(text=req.message)]
    )

    assistant_text = _call_gemini([user_content])
    assistant_content = types.Content(
        role="model", parts=[types.Part.from_text(text=assistant_text)]
    )

    sessions[session_id] = [user_content, assistant_content]
    return SessionResponse(session_id=session_id, response=assistant_text)


# ---------------------------------------------------------------------------
# POST /api/analyze-food — image upload (+ optional text)
# ---------------------------------------------------------------------------
@app.post("/api/analyze-food", response_model=SessionResponse)
async def analyze_food(
    file: UploadFile = File(...),
    message: str = Form(default=""),
):
    """Accept an image upload and return an FDA-style nutrition label."""
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Uploaded file must be an image.")

    image_bytes = await file.read()
    if len(image_bytes) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    session_id = str(uuid.uuid4())

    prompt_text = message.strip() if message.strip() else (
        "Analyze this food image and provide a detailed FDA-compliant nutrition label."
    )

    image_part = types.Part.from_bytes(data=image_bytes, mime_type=file.content_type)
    text_part = types.Part.from_text(text=prompt_text)
    user_content = types.Content(role="user", parts=[image_part, text_part])

    assistant_text = _call_gemini([user_content])
    assistant_content = types.Content(
        role="model", parts=[types.Part.from_text(text=assistant_text)]
    )

    stored_image = types.Part.from_bytes(data=image_bytes, mime_type=file.content_type)
    stored_user = types.Content(role="user", parts=[stored_image, text_part])
    sessions[session_id] = [stored_user, assistant_content]

    return SessionResponse(session_id=session_id, response=assistant_text)


# ---------------------------------------------------------------------------
# POST /api/chat — follow-up in an existing session
# ---------------------------------------------------------------------------
@app.post("/api/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    """Continue a conversation within an existing session."""
    history = sessions.get(req.session_id)
    if history is None:
        raise HTTPException(status_code=404, detail="Session not found.")

    user_content = types.Content(
        role="user", parts=[types.Part.from_text(text=req.message)]
    )
    history.append(user_content)

    try:
        assistant_text = _call_gemini(history, temperature=0.5)
    except HTTPException:
        history.pop()
        raise

    assistant_content = types.Content(
        role="model", parts=[types.Part.from_text(text=assistant_text)]
    )
    history.append(assistant_content)

    return ChatResponse(session_id=req.session_id, response=assistant_text)


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------
@app.get("/health")
async def health():
    return {"status": "ok"}
