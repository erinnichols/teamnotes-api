from ninja.security import HttpBearer

from .models import Token


class TokenAuth(HttpBearer):
    """Authenticates `Authorization: Bearer <key>`; request.auth is the User."""

    def authenticate(self, request, token):
        try:
            return Token.objects.select_related('user').get(key=token, user__is_active=True).user
        except Token.DoesNotExist:
            return None
