# Broker Identity Hub

A hands-on Identity and Access Management (IAM) project that demonstrates how modern enterprises implement **identity lifecycle management, authentication, and authorization** across heterogeneous applications.

This project is intentionally **end-to-end and protocol-correct**, focusing on how IAM actually works in production systems rather than simplified demos.

---

## What This Project Demonstrates

- **SCIM 2.0 provisioning** from an Identity Provider (IdP) to multiple Service Providers (SPs)
- **HR-driven identity lifecycle** (Joiner, Mover, Leaver)
- **OAuth 2.0 / OpenID Connect (OIDC)** authentication for API-based services
- **SAML 2.0 Single Sign-On (SSO)** for legacy web applications
- **Role-Based Access Control (RBAC)** enforced locally inside applications
- Clear separation between:
  - provisioning (SCIM)
  - authentication (OIDC / SAML)
  - authorization (RBAC based on local state)

---

## High-Level Architecture

HR System (CSV)
|
v
+----------------+
| Keycloak (IdP) |
+----------------+
|
| SCIM (IdP → SP)
v
+---------------------+ +---------------------+
| Portfolio SP (API) | | Support SP (UI) |
| OIDC + JWT | | SAML + Session |
| SCIM Server | | SCIM Server |
+---------------------+ +---------------------+
| |
| RBAC (local) | RBAC (local)
v v
Protected APIs Protected Web UI


---

## Design Principles

- **SCIM is for provisioning, not authentication**
- **Authentication is centralized, authorization is local**
- **Service Providers do not trust IdP claims blindly**
- **Identity lifecycle changes propagate automatically**
- **Provisioning jobs are idempotent and replay-safe**

This mirrors how IAM is implemented in banks, brokers, and large enterprises.

---

## Components

### 1. Keycloak (Identity Provider)
- Central IdP
- Holds authoritative identity state
- Supports:
  - SCIM client behavior
  - OIDC (JWT issuance)
  - SAML 2.0 (SSO)

---

### 2. HR Import (CSV → IdP)
- Simple CSV-based HR system
- Acts as the **source of truth**
- Supports:
  - Joiner (new employee)
  - Mover (department change)
  - Leaver (termination)

HR changes are imported into Keycloak.

---

### 3. Provisioning Orchestrator (IdP → SP)
- Custom Python service
- Reads users and groups from Keycloak
- Pushes state to SPs via SCIM:
  - Create users
  - Update profiles
  - Activate / deactivate accounts
  - Manage group memberships
- Idempotent and safe to re-run

---

### 4. Portfolio Service Provider (API-based)
- Implements a **SCIM 2.0 server**
- Uses **OIDC + JWT** for authentication
- Enforces RBAC using:
  - local SCIM-provisioned users
  - local group membership
  - active / inactive state

This represents a modern backend or microservice.

---

### 5. Support Service Provider (Web-based)
- Implements a **SCIM 2.0 server**
- Uses **SAML 2.0 SSO** for authentication
- Uses browser sessions (legacy style)
- Enforces RBAC locally using SCIM state

This represents legacy or internal enterprise applications.

---

## Authentication vs Provisioning (Important Distinction)

| Concern           | Protocol Used | Purpose |
|-------------------|---------------|--------|
| User lifecycle    | SCIM          | Create, update, deactivate accounts |
| Authentication    | OIDC / SAML   | Prove identity at login time |
| Authorization     | Local RBAC    | Decide what the user can access |

This separation is a core design goal of the project.

---

## Implemented Checkpoints

### Checkpoint 1: Keycloak IdP Setup
- Realm configuration
- Users and groups
- OIDC and SAML support enabled

### Checkpoint 2: Portfolio SP as SCIM Server
- SCIM 2.0 endpoints:
  - `/Users`
  - `/Groups`
- Persistent storage
- Idempotent behavior

### Checkpoint 3: Support SP as SCIM Server
- Independent SCIM implementation
- Separate data store
- Group and membership management

### Checkpoint 4: HR CSV Import
- CSV-driven HR feed
- Syncs joiner, mover, leaver into Keycloak

### Checkpoint 5: Provisioning Orchestrator
- Reads IdP state
- Pushes SCIM changes to all SPs
- Handles conflicts and retries safely

### Checkpoint 6: OIDC Authentication (Portfolio SP)
- JWT validation
- Role-based access control
- SCIM `active=false` blocks access even with valid token

### Checkpoint 7: SAML SSO (Support SP)
- SAML AuthnRequest and ACS handling
- Signed SAML responses
- Session-based access
- RBAC enforced via SCIM groups

---

## How to Test (End-to-End)

### 1. HR Joiner
- Add user to HR CSV
- Import into Keycloak
- Run provisioning orchestrator
- User appears in SPs

### 2. Authentication
- Portfolio SP: call API with OIDC token
- Support SP: login via SAML in browser

### 3. Authorization
- User in correct group → access allowed
- User not in group → 403 Forbidden

### 4. Leaver
- Terminate user in HR CSV
- Import + orchestrator
- Access blocked even after successful login

---

## Why This Project Matters

This project demonstrates:
- Realistic IAM architecture
- Protocol correctness (SCIM, OIDC, SAML)
- Security-first design
- Production-style failure handling
- Clear separation of responsibilities

It goes far beyond toy demos and reflects how IAM is implemented in financial and enterprise environments.

---

## Technologies Used

- Python
- Flask
- SQLAlchemy
- Keycloak
- SCIM 2.0
- OAuth 2.0 / OpenID Connect
- SAML 2.0

---

## Status

All core IAM flows are implemented and working end to end.

flowchart LR
  HR[HR System\nCSV File] -->|Import job| IMP[HR Import Script\n(Python)]
  IMP -->|Create/Update/Disable| KC[Keycloak IdP\nRealm: broker-hub]

  KC -->|Read users, groups, status| ORCH[Provisioning Orchestrator\n(Python)]
  ORCH -->|SCIM 2.0 Users/Groups| P_SCIM[Portfolio SP\nSCIM Server]
  ORCH -->|SCIM 2.0 Users/Groups| S_SCIM[Support SP\nSCIM Server]

  subgraph Runtime Access
    USER[User Browser / API Client]
    USER -->|OIDC Auth Code + PKCE| KC
    KC -->|ID Token / Access Token (JWT)| USER
    USER -->|Bearer JWT| P_API[Portfolio APIs]
    P_API -->|RBAC check using local SCIM state| P_SCIM

    USER -->|SAML Redirect (AuthnRequest)| KC
    KC -->|SAML Response (Signed)| S_ACS[Support SP ACS\n/saml/acs]
    S_ACS -->|Session Cookie| USER
    USER -->|GET /support| S_UI[Support UI]
    S_UI -->|RBAC check using local SCIM state| S_SCIM
  end
