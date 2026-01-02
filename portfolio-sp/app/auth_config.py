import os

KEYCLOAK_BASE_URL = os.getenv("KEYCLOAK_BASE_URL", "http://localhost:8080")
KEYCLOAK_REALM = os.getenv("KEYCLOAK_REALM", "broker-hub")

# This must match the Keycloak client id you created for the API.
OIDC_AUDIENCE = os.getenv("OIDC_AUDIENCE", "portfolio-api")

# Small cache so we do not fetch JWKS for every request.
JWKS_CACHE_SECONDS = int(os.getenv("JWKS_CACHE_SECONDS", "300"))
