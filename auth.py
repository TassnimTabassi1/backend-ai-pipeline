"""Auth: everything that talks to Supabase Auth lives here."""
import os

from dotenv import load_dotenv
from supabase import Client, create_client

load_dotenv()
SUPABASE_URL = os.environ["SUPABASE_URL"]
SUPABASE_KEY = os.environ["SUPABASE_KEY"]  # the anon key, never the service_role key


def get_supabase() -> Client:
    # A fresh client per request, so one user's session is never shared with another user.
    return create_client(SUPABASE_URL, SUPABASE_KEY)


# ---------------- The guard (a FastAPI dependency) ----------------
from typing import Optional

from fastapi import Header, HTTPException


def get_current_user(authorization: Optional[str] = Header(default=None)):
    """Runs BEFORE every protected route. Returns the user, or stops the request with 401."""
    # 1. extract the token from "Authorization: Bearer <token>"
    if not authorization or not authorization.startswith("Bearer ") or not authorization[7:].strip():
        raise HTTPException(status_code=401, detail="Access token required")
    token = authorization[7:].strip()

    # 2. ask Supabase if the token is real (not expired, not tampered with)
    try:
        res = get_supabase().auth.get_user(token)
    except Exception:
        res = None
    if not res or not res.user:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    return {"user": res.user, "token": token}
