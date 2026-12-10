from typing import Optional

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from fastapi.requests import Request
import os
from pydantic import BaseModel

import repository as repo  # every database line lives in repository.py
import auth                # every Supabase Auth line lives in auth.py
from llm.enrich import EnrichFailed, enrich_book
from llm.client import LLMError
from llm.schema import FALLBACK, STUB, EnrichInput, Enrichment

app = FastAPI(title="Task API", description="A small CRUD API for managing a to-do list.")


@app.on_event("startup")
def startup():
    repo.init_db()  # create table if missing + seed 3 tasks only if empty
    auth.get_supabase()  # fails here if SUPABASE_URL / SUPABASE_KEY are wrong
    print("Server running and connected to Supabase", flush=True)


class Credentials(BaseModel):
    email: str = ""
    password: str = ""


class TaskCreate(BaseModel):
    title: str = ""


class TaskUpdate(BaseModel):
    title: Optional[str] = None
    done: Optional[bool] = None


@app.exception_handler(RequestValidationError)
def validation_error_handler(request: Request, exc: RequestValidationError):
    """Bad input -> 400 naming the field (instead of FastAPI's default 422)."""
    first = exc.errors()[0]
    field = ".".join(str(part) for part in first["loc"] if part != "body") or "body"
    return JSONResponse(status_code=400, content={"error": f"{field}: {first['msg']}", "field": field})


@app.exception_handler(HTTPException)
def custom_http_exception_handler(request: Request, exc: HTTPException):
    return JSONResponse(status_code=exc.status_code, content={"error": exc.detail})


@app.get("/", summary="API info")
def read_root():
    """Describes this API and lists its main resource."""
    return {"name": "Task API", "version": "1.0", "endpoints": ["/tasks"]}


@app.get("/health", summary="Health check")
def health_check():
    """Confirms the server is running."""
    return {"status": "ok"}


@app.get("/tasks", summary="List all tasks")
def get_tasks():
    """Returns every task currently stored in the database."""
    return repo.list_tasks()


@app.get("/tasks/{task_id}", summary="Get one task")
def get_task(task_id: int):
    """Returns a single task by id, or 404 if it doesn't exist."""
    task = repo.get_task(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


@app.post("/tasks", status_code=201, summary="Create a task")
def create_task(task: TaskCreate):
    """Creates a new task. Title is required and cannot be empty."""
    if not task.title or not task.title.strip():
        raise HTTPException(status_code=400, detail="Title is required")
    return repo.create_task(task.title)


@app.put("/tasks/{task_id}", summary="Update a task")
def update_task(task_id: int, update: TaskUpdate):
    """Changes a task's title and/or done. 404 if not found, 400 if body is empty or title is empty."""
    if update.title is None and update.done is None:
        raise HTTPException(status_code=400, detail="Send a title and/or done")
    if update.title is not None and not update.title.strip():
        raise HTTPException(status_code=400, detail="Title cannot be empty")

    existing = repo.get_task(task_id)
    if existing is None:
        raise HTTPException(status_code=404, detail="Task not found")

    # keep the old value for any field the client did not send
    title = update.title if update.title is not None else existing["title"]
    done = update.done if update.done is not None else existing["done"]
    return repo.update_task(task_id, title, done)


@app.delete("/tasks/{task_id}", status_code=204, summary="Delete a task")
def delete_task(task_id: int):
    """Removes a task by id. 404 if it doesn't exist."""
    if not repo.delete_task(task_id):
        raise HTTPException(status_code=404, detail="Task not found")


# ---------------- Auth ----------------

@app.post("/auth/signup", status_code=201, summary="Create a user account", tags=["auth"])
def signup(creds: Credentials):
    """Registers a new user in Supabase. 400 if email or password is missing."""
    if not creds.email.strip() or not creds.password:
        raise HTTPException(status_code=400, detail="Email and password are required")
    try:
        res = auth.get_supabase().auth.sign_up({"email": creds.email, "password": creds.password})
    except Exception as e:  # e.g. password too short, email already used
        raise HTTPException(status_code=400, detail=str(e))
    return res.user.model_dump(mode="json")


@app.post("/auth/login", summary="Log in and get a JWT", tags=["auth"])
def login(creds: Credentials):
    """Returns the access token (JWT) and refresh token. 401 if the credentials are wrong."""
    if not creds.email.strip() or not creds.password:
        raise HTTPException(status_code=400, detail="Email and password are required")
    try:
        res = auth.get_supabase().auth.sign_in_with_password(
            {"email": creds.email, "password": creds.password}
        )
    except Exception:
        raise HTTPException(status_code=401, detail="Invalid login credentials")
    return {
        "access_token": res.session.access_token,
        "refresh_token": res.session.refresh_token,
        "token_type": "bearer",
        "expires_in": res.session.expires_in,
    }


# ---------------- Public & protected ----------------

@app.get("/public/info", summary="Public info (no auth)", tags=["public"])
def public_info():
    return {"message": "Welcome stranger! This info is public."}


@app.get("/protected/profile", summary="My profile (needs a token)", tags=["protected"])
def profile(current=Depends(auth.get_current_user)):
    """Returns the logged-in user's id, email and creation date."""
    user = current["user"]
    return {"id": user.id, "email": user.email, "created_at": str(user.created_at)}


@app.get("/protected/dashboard", summary="My dashboard (needs a token)", tags=["protected"])
def dashboard(current=Depends(auth.get_current_user)):
    """Second protected route: same guard, no new auth code."""
    return {"message": f"Welcome to your dashboard, {current['user'].email}!"}


@app.post("/auth/logout", status_code=204, summary="Log out (needs a token)", tags=["auth"])
def logout(current=Depends(auth.get_current_user)):
    """Ends the user's session in Supabase. Returns 204 with no body."""
    auth.get_supabase().auth.admin.sign_out(current["token"])


# ---------------- A17: LLM endpoint ----------------

@app.post("/enrich", response_model=Enrichment, summary="Categorize a book with an LLM", tags=["llm"])
def enrich(book: EnrichInput):
    """Input is validated first (bad input -> 400, no model call). Returns JSON matching the Enrichment schema."""
    if os.environ.get("LLM_ENABLED", "true").lower() == "false":  # kill switch: no model call
        print('{"event": "llm_disabled"}', flush=True)
        return FALLBACK
    if os.environ.get("LLM_STUB") == "1":  # stub mode: no model call
        return STUB
    try:
        return enrich_book(book.title, book.description)  # never raw model text
    except EnrichFailed as e:
        raise HTTPException(status_code=422, detail=str(e))
    except LLMError as e:  # timeout -> 504, provider refused -> 502, rate limit -> 503
        raise HTTPException(status_code=e.status_code, detail=str(e))
