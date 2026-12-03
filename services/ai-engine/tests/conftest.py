import os

os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("SUPABASE_URL", "https://test-project.supabase.co")
os.environ.setdefault("SUPABASE_SERVICE_ROLE_KEY", "test-service-role-key")
os.environ.setdefault("LLM_PROVIDER", "gemini")
os.environ.setdefault("CORS_ALLOWED_ORIGINS", '["http://localhost:3000"]')
