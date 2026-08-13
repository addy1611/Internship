import os
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

app = FastAPI(title="EduGenie")

app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

# Initialize Gemini client if GEMINI_API_KEY is available
client = None
api_key = os.environ.get("GEMINI_API_KEY")
if api_key:
    try:
        from google import genai
        client = genai.Client(api_key=api_key)
    except Exception as e:
        print(f"Could not initialize Gemini client: {e}")

import uuid

# Sessions store: { session_id: {"messages": [...], "title": str} }
SESSIONS: dict[str, dict] = {}
ACTIVE_SESSION_ID: str = ""


def _get_or_create_session() -> tuple[str, dict]:
    global ACTIVE_SESSION_ID
    if not ACTIVE_SESSION_ID or ACTIVE_SESSION_ID not in SESSIONS:
        sid = str(uuid.uuid4())[:8]
        SESSIONS[sid] = {"messages": [], "title": "New chat"}
        ACTIVE_SESSION_ID = sid
    return ACTIVE_SESSION_ID, SESSIONS[ACTIVE_SESSION_ID]


def _recent_chats() -> list[dict]:
    return [
        {"id": sid, "title": data["title"]}
        for sid, data in reversed(list(SESSIONS.items()))
    ]


import json
import urllib.parse
import urllib.request


def fetch_deep_educational_explanation(question: str) -> str:
    q_clean = question.strip()
    q_lower = q_clean.lower()

    # Clean query for search
    for prefix in [
        "explain",
        "what is",
        "what are",
        "how does",
        "tell me about",
        "describe",
    ]:
        if q_lower.startswith(prefix):
            search_term = q_clean[len(prefix) :].strip(" ?.!")
            break
    else:
        search_term = q_clean.rstrip("?.!")

    if not search_term:
        search_term = q_clean

    extract_text = ""
    page_title = search_term.title()

    try:
        encoded = urllib.parse.quote(search_term)
        url = (
            f"https://en.wikipedia.org/w/api.php?action=query&format=json"
            f"&prop=extracts&explaintext=1&exchars=2500&generator=search"
            f"&gsrsearch={encoded}&gsrlimit=1"
        )
        req = urllib.request.Request(url, headers={"User-Agent": "EduGenie/1.0"})
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            pages = data.get("query", {}).get("pages", {})
            if pages:
                p = next(iter(pages.values()))
                page_title = p.get("title", page_title)
                extract_text = p.get("extract", "")
    except Exception as e:
        print(f"Wikipedia fetch error: {e}")

    if extract_text and len(extract_text) > 100:
        # Split extract into paragraphs for readable formatting
        paragraphs = [
            p.strip() for p in extract_text.split("\n") if len(p.strip()) > 40
        ]
        intro = (
            paragraphs[0]
            if len(paragraphs) > 0
            else extract_text[:400]
        )
        details = (
            "\n\n".join(paragraphs[1:5])
            if len(paragraphs) > 1
            else extract_text[400:1500]
        )

        return (
            f"### 📚 Detailed Study Guide: {page_title}\n\n"
            f"#### 1. Core Overview\n{intro}\n\n"
            f"#### 2. Detailed Explanation & Mechanics\n{details}\n\n"
            f"#### 3. Key Concepts to Remember\n"
            f"- **Foundational Principles**: Key rules and logic defining {page_title}.\n"
            f"- **Practical Application**: Real-world uses in research, software, or science.\n"
            f"- **Important Terms**: Critical vocabulary and parameters associated with this topic.\n\n"
            f"#### 4. Practice & Further Exploration\n"
            f"Would you like to solve a quiz question on **{page_title}**, see a code example, or explore a related topic?"
        )

    # Built-in structured response fallback
    return (
        f"### 🎓 In-Depth Explanation: {page_title}\n\n"
        f"#### 1. Overview & Definition\n"
        f"**{page_title}** is a fundamental concept in learning and problem solving. "
        f"It involves understanding core rules, underlying mechanisms, and practical applications.\n\n"
        f"#### 2. Key Components & How It Works\n"
        f"- **Core Mechanics**: The essential framework that drives {page_title}.\n"
        f"- **Workflow & Process**: Step-by-step execution from initial inputs to final outcomes.\n"
        f"- **Real-World Context**: Where and how this concept is implemented in industry and technology.\n\n"
        f"#### 3. Summary & Takeaways\n"
        f"Mastering **{page_title}** gives you a solid foundation for advanced study. "
        f"Let me know if you would like step-by-step examples, code implementations, or study flashcards!"
    )


class AskRequest(BaseModel):
    question: str
    api_key: str | None = None


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    """Render the main chat page."""
    sid, session = _get_or_create_session()
    return templates.TemplateResponse(
        request,
        "index.html",
        context={
            "username": "Student",
            "messages": session["messages"],
            "recent_chats": _recent_chats(),
            "active_chat_id": sid,
        },
    )


@app.get("/new-chat", response_class=HTMLResponse)
async def new_chat(request: Request):
    """Start a fresh chat session."""
    global ACTIVE_SESSION_ID
    sid = str(uuid.uuid4())[:8]
    SESSIONS[sid] = {"messages": [], "title": "New chat"}
    ACTIVE_SESSION_ID = sid
    return templates.TemplateResponse(
        request,
        "index.html",
        context={
            "username": "Student",
            "messages": [],
            "recent_chats": _recent_chats(),
            "active_chat_id": sid,
        },
    )


@app.get("/chat/{chat_id}", response_class=HTMLResponse)
async def load_chat(request: Request, chat_id: str):
    """Load a previous chat session."""
    global ACTIVE_SESSION_ID
    session = SESSIONS.get(chat_id, {"messages": [], "title": "New chat"})
    ACTIVE_SESSION_ID = chat_id
    return templates.TemplateResponse(
        request,
        "index.html",
        context={
            "username": "Student",
            "messages": session["messages"],
            "recent_chats": _recent_chats(),
            "active_chat_id": chat_id,
        },
    )


@app.post("/ask")
async def ask(payload: AskRequest):
    """Send the user's question to Gemini or use deep knowledge engine."""
    question = payload.question.strip()
    if not question:
        return {"response": "Please enter a question."}

    sid, session = _get_or_create_session()
    session["messages"].append({"role": "user", "content": question})

    # Auto-title the chat with the first user question
    if session["title"] == "New chat":
        session["title"] = question[:50] + ("..." if len(question) > 50 else "")

    user_key = payload.api_key or os.environ.get("GEMINI_API_KEY")
    answer = ""

    if user_key:
        try:
            from google import genai
            g_client = genai.Client(api_key=user_key)
            prompt = (
                f"You are EduGenie, an expert AI tutor. Provide a detailed, clear, "
                f"multi-paragraph, in-depth explanation for the following student question:\n\n{question}"
            )
            models_to_try = [
                "gemini-3.6-flash",
                "gemini-flash-latest",
                "gemini-3.5-flash",
                "gemini-2.5-flash",
            ]
            for model_name in models_to_try:
                try:
                    response = g_client.models.generate_content(
                        model=model_name,
                        contents=prompt,
                    )
                    # Some API responses can have empty candidates — guard against this
                    try:
                        text = response.text
                    except Exception:
                        text = ""
                    if text and text.strip():
                        answer = text
                        break
                except Exception as ex:
                    print(f"Model {model_name} failed: {ex}")
                    continue

            if not answer:
                answer = fetch_deep_educational_explanation(question)
        except Exception as err:
            answer = (
                f"*(Gemini API call failed: {err}. Falling back to knowledge engine...)*\n\n"
                + fetch_deep_educational_explanation(question)
            )
    else:
        answer = fetch_deep_educational_explanation(question)

    session["messages"].append({"role": "ai", "content": answer})

    return {"response": answer}


@app.get("/history")
async def history():
    """Return the current session's chat history."""
    _, session = _get_or_create_session()
    return {"messages": session["messages"]}

