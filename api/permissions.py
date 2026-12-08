from django.shortcuts import get_object_or_404
from ninja.errors import HttpError

from .models import Membership


def get_membership(user, team_id):
    """The user's membership in a team. 404 if not a member, so team existence isn't leaked."""
    return get_object_or_404(Membership.objects.select_related('team'), user=user, team_id=team_id)


def require_team_admin(user, team_id):
    membership = get_membership(user, team_id)
    if membership.role != Membership.Role.ADMIN:
        raise HttpError(403, 'Team admin required.')
    return membership
