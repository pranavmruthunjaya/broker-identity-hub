from pydantic import BaseModel, Field
from typing import Any

class ScimMeta(BaseModel):
    resourceType: str             # Tells the client if this is a "User" or "Group".
    location: str | None = None   # The API URL where this resource can be found (e.g., /Users/123).

class ScimUser(BaseModel):
    # This identifies the JSON as a SCIM User. 
    # Field(default_factory=...) ensures every User object starts with this specific URI.
    schemas: list[str] = Field(default_factory=lambda: ["urn:ietf:params:scim:schemas:core:2.0:User"])
    
    id: str                       # Your database's unique ID for the user.
    externalId: str | None = None # The ID assigned by the IdP (Keycloak).
    userName: str                 # The unique login handle (e.g., alice.client).
    displayName: str | None = None # A human-readable name (e.g., Alice Smith).
    
    # Defaults to True; used for "soft-deleting" or disabling users during JML flows.
    active: bool = True           
    
    # A list of complex objects for emails (e.g., [{"value": "a@b.com", "primary": True}]).
    emails: list[dict[str, Any]] = Field(default_factory=list)
    
    meta: ScimMeta                # Nested metadata defined above.

class ScimGroup(BaseModel):
    # Identifies the JSON specifically as a SCIM Group.
    schemas: list[str] = Field(default_factory=lambda: ["urn:ietf:params:scim:schemas:core:2.0:Group"])
    
    id: str                       # Your database's unique ID for the group.
    displayName: str              # The group name (e.g., "Admins").
    
    # A list of members, usually containing references like {"value": "user-id-123"}.
    members: list[dict[str, str]] = Field(default_factory=list)
    
    meta: ScimMeta

class ScimListResponse(BaseModel):
    # Identifies this JSON as a list/search result.
    schemas: list[str] = Field(default_factory=lambda: ["urn:ietf:params:scim:api:messages:2.0:ListResponse"])
    
    totalResults: int             # Total count of items matching the query in the database.
    startIndex: int = 1           # The index of the first result in this page (1-based index).
    itemsPerPage: int             # How many items are being sent in this specific response.
    
    # The actual list of User or Group objects.
    Resources: list[Any]          
