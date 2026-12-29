from rest_framework.authentication import SessionAuthentication as DRFSessionAuthentication


class SessionAuthentication(DRFSessionAuthentication):
    """DRF session auth that produces 401 instead of 403 for anonymous requests."""

    def authenticate_header(self, request: object) -> str:
        return "Session"
