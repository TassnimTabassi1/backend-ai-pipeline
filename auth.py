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
