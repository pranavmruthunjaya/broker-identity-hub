from fastapi import Header, HTTPException, Security, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import os

SCIM_BEARER_TOKEN = os.getenv("PORTFOLIO_SCIM_TOKEN", "portfolio_scim_token")
security = HTTPBearer()

def require_scim_auth(credentials: HTTPAuthorizationCredentials = Security(security)):
    """
    Validates the Bearer token provided in the Authorization header.
    """
    # HTTPBearer (Security(security)) automatically ensures the header is present
    # and splits it for us. We just check the value.
    if credentials.credentials != SCIM_BEARER_TOKEN:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing SCIM Bearer Token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    # If the token matches, the function simply returns (implicitly returns True/None)
    return True



