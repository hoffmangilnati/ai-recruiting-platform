import os


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret")
    ALLOWED_ORIGINS = os.environ.get("ALLOWED_ORIGINS", "*").split(",")
    SUPABASE_URL = os.environ.get("SUPABASE_URL", "")
    SUPABASE_ANON_KEY = os.environ.get("SUPABASE_ANON_KEY", "")
    SUPABASE_SERVICE_KEY = os.environ.get("SUPABASE_SERVICE_KEY", "")
    # Supabase Postgres connection string. Unset => in-memory repositories.
    DATABASE_URL = os.environ.get("DATABASE_URL", "")
    STORAGE_BUCKET = os.environ.get("STORAGE_BUCKET", "resumes")
    LLM_API_KEY = os.environ.get("LLM_API_KEY", "")
    LLM_MODEL = os.environ.get("LLM_MODEL", "")
