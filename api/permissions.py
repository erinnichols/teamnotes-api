from django.shortcuts import get_object_or_404
from ninja.errors import HttpError

from .models import Membership, Note


def get_membership(user, team_id):
    """The user's membership in a team. 404 if not a member, so team existence isn't leaked."""
    return get_object_or_404(Membership.objects.select_related('team'), user=user, team_id=team_id)


def require_team_admin(user, team_id):
    membership = get_membership(user, team_id)
    if membership.role != Membership.Role.ADMIN:
        raise HttpError(403, 'Team admin required.')
    return membership


def notes_for(user):
    """Every note query goes through here so access is always scoped to the user's teams."""
    return Note.objects.filter(team__memberships__user=user).select_related('author', 'updated_by')


def get_note(user, note_id):
    return get_object_or_404(notes_for(user), id=note_id)
