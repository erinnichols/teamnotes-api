import pytest
from django.contrib.auth import get_user_model

from api.models import Token

PASSWORD = 'correct-horse-battery'


@pytest.fixture
def make_user(db):
    """Creates a user and returns (user, auth headers)."""

    def _make(username):
        user = get_user_model().objects.create_user(username, password=PASSWORD)
        token = Token.objects.create(user=user)
        return user, {'Authorization': f'Bearer {token.key}'}

    return _make
