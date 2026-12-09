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
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

# HTTPBearer reads "Authorization: Bearer <token>" for us AND adds the
# "Authorize" padlock in Swagger. auto_error=False -> we send our own 401 message.
bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(creds: HTTPAuthorizationCredentials = Depends(bearer_scheme)):
    """Runs BEFORE every protected route. Returns the user, or stops the request with 401."""
    # 1. a token must be present (HTTPBearer gives None if the header is missing or malformed)
    if creds is None or not creds.credentials:
        raise HTTPException(status_code=401, detail="Access token required")
    token = creds.credentials

    # 2. ask Supabase if the token is real (not expired, not tampered with)
    try:
        res = get_supabase().auth.get_user(token)
    except Exception:
        res = None
    if not res or not res.user:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    return {"user": res.user, "token": token}
