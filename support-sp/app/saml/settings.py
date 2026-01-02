import os
from pathlib import Path
from onelogin.saml2.idp_metadata_parser import OneLogin_Saml2_IdPMetadataParser

BASE_URL = os.getenv("SUPPORT_BASE_URL", "http://127.0.0.1:9003")
SAML_FOLDER = Path(__file__).parent
IDP_METADATA_PATH = SAML_FOLDER / "idp_metadata.xml"

def build_saml_settings() -> dict:
    if not IDP_METADATA_PATH.exists():
        raise RuntimeError(f"Missing IdP metadata file at: {IDP_METADATA_PATH}")

    idp_data = OneLogin_Saml2_IdPMetadataParser.parse(
        open(IDP_METADATA_PATH, "r", encoding="utf-8").read()
    )

    # idp_data already contains an "idp" key with SSO/SLO/certs.
    idp_block = idp_data.get("idp")
    if not idp_block:
        raise RuntimeError("IdP metadata parse did not produce an 'idp' section")

    return {
        "strict": True,
        "debug": True,

        "sp": {
            "entityId": "support-sp",
            "assertionConsumerService": {
                "url": f"{BASE_URL}/saml/acs",
                "binding": "urn:oasis:names:tc:SAML:2.0:bindings:HTTP-POST",
            },
            "singleLogoutService": {
                "url": f"{BASE_URL}/saml/sls",
                "binding": "urn:oasis:names:tc:SAML:2.0:bindings:HTTP-Redirect",
            },

            # Dev: no SP signing cert required.
            "x509cert": "",
            "privateKey": "",
        },

        "idp": idp_block,

        "security": {
            "authnRequestsSigned": False,
            "logoutRequestSigned": False,
            "logoutResponseSigned": False,

            # Start permissive to unblock.
            "wantAssertionsSigned": True,
            "wantMessagesSigned": True,

            "wantNameId": True,
        },
    }
