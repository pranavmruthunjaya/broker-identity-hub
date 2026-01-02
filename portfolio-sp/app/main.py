from fastapi import FastAPI, Depends
from .db import engine, Base
from .scim_server import router as scim_router
from .auth_dependencies import require_authenticated_user, require_role

app = FastAPI(title="Portfolio SP", version="1.0")

# For a lab we auto-create tables on startup.
# In production, you would use migrations.
Base.metadata.create_all(bind=engine)

@app.get("/health")
def health():
    return {"status": "ok"}

app.include_router(scim_router)
@app.get("/api/me")
def me(data=Depends(require_authenticated_user)):
    claims, user = data
    return {
        "username": user.user_name,
        "active": user.active,
        "roles": (claims.get("realm_access") or {}).get("roles") or [],
    }

@app.get("/api/portfolio")
def portfolio_overview(data=Depends(require_role("client"))):
    claims, user = data
    return {
        "owner": user.user_name,
        "positions": [
            {"symbol": "EUNL", "qty": 12},
            {"symbol": "AAPL", "qty": 3}
        ]
    }

@app.get("/api/risk/report")
def risk_report(data=Depends(require_role("risk_admin"))):
    claims, user = data
    return {
        "viewer": user.user_name,
        "report": "Risk report sample output"
    }
