import os

# Keycloak
KEYCLOAK_BASE_URL = os.getenv("KEYCLOAK_BASE_URL", "http://localhost:8080")
KEYCLOAK_REALM = os.getenv("KEYCLOAK_REALM", "broker-hub")

# Admin login (dev only)
KEYCLOAK_ADMIN_REALM = os.getenv("KEYCLOAK_ADMIN_REALM", "master")
KEYCLOAK_ADMIN_CLIENT_ID = os.getenv("KEYCLOAK_ADMIN_CLIENT_ID", "admin-cli")
KEYCLOAK_ADMIN_USERNAME = os.getenv("KEYCLOAK_ADMIN_USERNAME", "admin")
KEYCLOAK_ADMIN_PASSWORD = os.getenv("KEYCLOAK_ADMIN_PASSWORD", "admin")

# SCIM targets (SPs)
PORTFOLIO_SCIM_BASE_URL = os.getenv("PORTFOLIO_SCIM_BASE_URL", "http://localhost:9000")
SUPPORT_SCIM_BASE_URL = os.getenv("SUPPORT_SCIM_BASE_URL", "http://localhost:9003")

PORTFOLIO_SCIM_TOKEN = os.getenv("PORTFOLIO_SCIM_TOKEN", "portfolio_scim_token")
SUPPORT_SCIM_TOKEN = os.getenv("SUPPORT_SCIM_TOKEN", "support-scim-token")

# State file location (keeps mappings and last snapshot)
STATE_PATH = os.getenv("PROVISIONING_STATE_PATH", "state.json")

# Only these Keycloak groups are managed and provisioned
MANAGED_GROUPS = {"clients", "support", "risk", "ops"}
