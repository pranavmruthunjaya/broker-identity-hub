def scim_user_response(base_url: str, user):
    return {
        "schemas": ["urn:ietf:params:scim:schemas:core:2.0:User"],
        "id": user.id,
        "externalId": user.external_id,
        "userName": user.user_name,
        "displayName": user.display_name,
        "active": user.active,
        "emails": [{"value": user.email}] if user.email else [],
        "meta": {
            "resourceType": "User",
            "location": f"{base_url}/scim/v2/Users/{user.id}"
        }
    }

def scim_group_response(base_url: str, group, member_ids: list[str]):
    return {
        "schemas": ["urn:ietf:params:scim:schemas:core:2.0:Group"],
        "id": group.id,
        "displayName": group.display_name,
        "members": [{"value": mid} for mid in member_ids],
        "meta": {
            "resourceType": "Group",
            "location": f"{base_url}/scim/v2/Groups/{group.id}"
        }
    }

def scim_list_response(resources: list[dict]):
    return {
        "schemas": ["urn:ietf:params:scim:api:messages:2.0:ListResponse"],
        "totalResults": len(resources),
        "startIndex": 1,
        "itemsPerPage": len(resources),
        "Resources": resources
    }
