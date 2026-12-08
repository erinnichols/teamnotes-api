from typing import Literal

from ninja import Field, Schema


class Credentials(Schema):
    username: str
    password: str


class TokenOut(Schema):
    token: str


class UserOut(Schema):
    id: int
    username: str


class TeamIn(Schema):
    name: str = Field(min_length=1, max_length=100)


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
