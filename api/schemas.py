from datetime import datetime
from typing import Annotated, Literal

from ninja import Field, Schema
from pydantic import StringConstraints, field_validator


class Credentials(Schema):
    username: str
    password: str


class TokenOut(Schema):
    token: str


class UserOut(Schema):
    id: int
    username: str


class TeamIn(Schema):
    # Stripped first, so whitespace-only names fail min_length and ' Platform' can't duplicate 'Platform'.
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class TeamOut(Schema):
    id: int
    name: str
    role: str


class MemberIn(Schema):
    username: str
    role: Literal['member', 'admin'] = 'member'


class MemberOut(Schema):
    username: str
    role: str


class NoteIn(Schema):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    body: str = ''
    tags: list[Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, min_length=1, max_length=50)]] = Field(
        default=[], max_length=20
    )

    @field_validator('tags')
    @classmethod
    def dedupe_tags(cls, tags):
        # dict keeps first-seen order, so ['Work', 'work'] becomes ['work'].
        return list(dict.fromkeys(tags))


class NoteUpdate(NoteIn):
    # The version the client last read; a mismatch means someone else edited first.
    version: int = Field(ge=1)


class NoteOut(Schema):
    id: int
    team_id: int
    author: str = Field(alias='author.username')
    updated_by: str = Field(alias='updated_by.username')
    title: str
    body: str
    tags: list[str]
    version: int
    created_at: datetime
    updated_at: datetime
