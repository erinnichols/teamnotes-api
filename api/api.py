from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from ninja import NinjaAPI, Status
from ninja.errors import HttpError

from .auth import TokenAuth
from .models import Token
from .schemas import Credentials, TokenOut, UserOut
from .notes import router as notes_router
from .teams import router as teams_router

token_auth = TokenAuth()
api = NinjaAPI(title='Team Notes API', auth=token_auth)
User = get_user_model()


@api.post('/register', response={201: TokenOut}, auth=None, tags=['auth'])
def register(request, payload: Credentials):
    user = User(username=User.normalize_username(payload.username))
    try:
        # The model field's own checks: not blank, max length, allowed characters.
        User._meta.get_field('username').clean(user.username, user)
        validate_password(payload.password, user)
    except ValidationError as e:
        raise HttpError(400, ' '.join(e.messages))
    user.set_password(payload.password)
    try:
        with transaction.atomic():
            user.save()
    except IntegrityError:
        raise HttpError(409, 'Username already taken.')
    token = Token.objects.create(user=user)
    return Status(201, {'token': token.key})


@api.post('/login', response=TokenOut, auth=None, tags=['auth'])
def login(request, payload: Credentials):
    user = authenticate(username=payload.username, password=payload.password)
    if user is None:
        raise HttpError(401, 'Invalid credentials.')
    token, _ = Token.objects.get_or_create(user=user)
    return {'token': token.key}


@api.get('/me', response=UserOut, tags=['auth'])
def me(request):
    return request.auth


api.add_router('/teams', teams_router)
api.add_router('', notes_router)
