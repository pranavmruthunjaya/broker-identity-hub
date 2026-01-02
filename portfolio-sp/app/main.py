from fastapi import FastAPI
from .db import engine, Base
from .scim_server import router as scim_router

app = FastAPI(title="Portfolio SP", version="1.0")

# For a lab we auto-create tables on startup.
# In production, you would use migrations.
Base.metadata.create_all(bind=engine)

@app.get("/health")
def health():
    return {"status": "ok"}

app.include_router(scim_router)
