from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from ninja import Router, Status
from ninja.errors import HttpError

from .models import Membership, Team
from .permissions import get_membership, require_team_admin
from .schemas import MemberIn, MemberOut, TeamIn, TeamOut

router = Router(tags=['teams'])
User = get_user_model()


def _team_out(membership):
    return {'id': membership.team_id, 'name': membership.team.name, 'role': membership.role}


@router.post('', response={201: TeamOut})
def create_team(request, payload: TeamIn):
    try:
        with transaction.atomic():
            team = Team.objects.create(name=payload.name)
            membership = Membership.objects.create(
                user=request.auth, team=team, role=Membership.Role.ADMIN
            )
    except IntegrityError:
        raise HttpError(409, 'Team name already taken.')
    return Status(201, _team_out(membership))


@router.get('', response=list[TeamOut])
def list_teams(request):
    memberships = Membership.objects.filter(user=request.auth).select_related('team')
    return [_team_out(m) for m in memberships.order_by('team__name')]


@router.get('/{team_id}/members', response=list[MemberOut])
def list_members(request, team_id: int):
    get_membership(request.auth, team_id)
    memberships = Membership.objects.filter(team_id=team_id).select_related('user')
    return [
        {'username': m.user.username, 'role': m.role}
        for m in memberships.order_by('user__username')
    ]


@router.post('/{team_id}/members', response={201: MemberOut})
def add_member(request, team_id: int, payload: MemberIn):
    require_team_admin(request.auth, team_id)
    user = get_object_or_404(User, username=payload.username)
    try:
        with transaction.atomic():
            membership = Membership.objects.create(user=user, team_id=team_id, role=payload.role)
    except IntegrityError:
        raise HttpError(409, 'User is already a member.')
    return Status(201, {'username': user.username, 'role': membership.role})
