from flask import Request

def build_saml_request_data(req: Request) -> dict:
    """
    python3-saml expects get_data/post_data values to be strings, not lists.
    Flask can represent values as multi-dicts, so we flatten them.
    """
    return {
        "https": "off",
        "http_host": req.host,  # e.g. 127.0.0.1:9003
        "server_port": req.environ.get("SERVER_PORT", "9003"),
        "script_name": req.path,

        # IMPORTANT: flat=True returns a plain dict[str, str]
        "get_data": req.args.to_dict(flat=True),
        "post_data": req.form.to_dict(flat=True),

        "query_string": req.query_string.decode("utf-8"),
    }
