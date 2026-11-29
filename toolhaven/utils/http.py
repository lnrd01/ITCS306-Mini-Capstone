import json


def read_json(request):
    """Return the request body as a dict, or None if it is not valid JSON."""
    try:
        data = json.loads(request.body or b"{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None
    return data if isinstance(data, dict) else None
