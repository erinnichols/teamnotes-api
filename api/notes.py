from django.contrib.postgres.search import SearchQuery, SearchVector
from django.db.models import F
from django.utils import timezone
from ninja import Query, Router, Status
from ninja.errors import HttpError
from ninja.pagination import paginate

from .models import Membership, Note
from .permissions import get_membership, get_note, notes_for
from .schemas import NoteIn, NoteOut, NoteUpdate

router = Router(tags=['notes'])


@router.post('/teams/{team_id}/notes', response={201: NoteOut})
def create_note(request, team_id: int, payload: NoteIn):
    get_membership(request.auth, team_id)
    note = Note.objects.create(
        team_id=team_id,
        author=request.auth,
        updated_by=request.auth,
        **payload.dict(),
    )
    return Status(201, get_note(request.auth, note.id))


@router.get('/teams/{team_id}/notes', response=list[NoteOut])
@paginate
def list_notes(request, team_id: int, tag: str | None = Query(None), q: str | None = Query(None)):
    get_membership(request.auth, team_id)
    notes = notes_for(request.auth).filter(team_id=team_id)
    if tag:
        notes = notes.filter(tags__contains=[tag])
    if q:
        notes = notes.annotate(search=SearchVector('title', 'body')).filter(
            search=SearchQuery(q, search_type='websearch')
        )
    return notes


@router.get('/notes/{note_id}', response=NoteOut)
def get_note_detail(request, note_id: int):
    return get_note(request.auth, note_id)


@router.put('/notes/{note_id}', response={200: NoteOut, 409: NoteOut})
def update_note(request, note_id: int, payload: NoteUpdate):
    note = get_note(request.auth, note_id)
    # Compare-and-set: the UPDATE only matches if nobody has bumped the version since the client read it.
    updated = Note.objects.filter(pk=note.pk, version=payload.version).update(
        title=payload.title,
        body=payload.body,
        tags=payload.tags,
        updated_by=request.auth,
        updated_at=timezone.now(),
        version=F('version') + 1,
    )
    current = get_note(request.auth, note_id)
    if not updated:
        return Status(409, current)
    return current


@router.delete('/notes/{note_id}', response={204: None})
def delete_note(request, note_id: int):
    note = get_note(request.auth, note_id)
    is_admin = Membership.objects.filter(
        user=request.auth, team_id=note.team_id, role=Membership.Role.ADMIN
    ).exists()
    if note.author_id != request.auth.id and not is_admin:
        raise HttpError(403, 'Only the author or a team admin can delete a note.')
    note.delete()
    return Status(204, None)
