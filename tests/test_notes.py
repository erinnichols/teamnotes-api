import pytest

pytestmark = pytest.mark.django_db


def post(client, path, headers, **body):
    return client.post(path, body, content_type='application/json', headers=headers)


def put(client, path, headers, **body):
    return client.put(path, body, content_type='application/json', headers=headers)


@pytest.fixture
def team(client, make_user):
    """A team with an admin (erin) and a plain member (sam)."""
    _, erin = make_user('erin')
    _, sam = make_user('sam')
    team_id = post(client, '/api/teams', erin, name='Platform').json()['id']
    post(client, f'/api/teams/{team_id}/members', erin, username='sam')
    return {'id': team_id, 'erin': erin, 'sam': sam}


def make_note(client, team, who='erin', **fields):
    fields.setdefault('title', 'Standup')
    res = post(client, f"/api/teams/{team['id']}/notes", team[who], **fields)
    assert res.status_code == 201
    return res.json()


def test_create_and_get_note(client, team):
    note = make_note(client, team, title='Standup', body='ship it', tags=['meeting'])
    assert note['version'] == 1
    assert note['author'] == 'erin'
    res = client.get(f"/api/notes/{note['id']}", headers=team['sam'])
    assert res.status_code == 200
    assert res.json()['tags'] == ['meeting']


def test_outsider_cannot_see_or_create_notes(client, team, make_user):
    _, outsider = make_user('outsider')
    note = make_note(client, team)
    assert client.get(f"/api/notes/{note['id']}", headers=outsider).status_code == 404
    assert put(client, f"/api/notes/{note['id']}", outsider, title='x', version=1).status_code == 404
    assert client.delete(f"/api/notes/{note['id']}", headers=outsider).status_code == 404
    assert client.get(f"/api/teams/{team['id']}/notes", headers=outsider).status_code == 404
    assert post(client, f"/api/teams/{team['id']}/notes", outsider, title='x').status_code == 404


def test_list_is_scoped_to_team(client, team, make_user):
    _, kim = make_user('kim')
    other_id = post(client, '/api/teams', kim, name='Data').json()['id']
    make_note(client, team, title='ours')
    post(client, f'/api/teams/{other_id}/notes', kim, title='theirs')

    res = client.get(f"/api/teams/{team['id']}/notes", headers=team['erin'])
    assert [n['title'] for n in res.json()['items']] == ['ours']


def test_list_filters_by_tag(client, team):
    make_note(client, team, title='a', tags=['meeting', 'weekly'])
    make_note(client, team, title='b', tags=['idea'])
    res = client.get(f"/api/teams/{team['id']}/notes?tag=idea", headers=team['erin'])
    assert [n['title'] for n in res.json()['items']] == ['b']


def test_list_search_matches_title_and_body(client, team):
    make_note(client, team, title='Deploy plan', body='rollout on friday')
    make_note(client, team, title='Lunch', body='tacos')
    url = f"/api/teams/{team['id']}/notes"
    by_title = client.get(f'{url}?q=deploy', headers=team['erin']).json()['items']
    by_body = client.get(f'{url}?q=rollout', headers=team['erin']).json()['items']
    assert [n['title'] for n in by_title] == ['Deploy plan']
    assert [n['title'] for n in by_body] == ['Deploy plan']


def test_list_paginates(client, team):
    for i in range(3):
        make_note(client, team, title=f'n{i}')
    res = client.get(f"/api/teams/{team['id']}/notes?limit=2", headers=team['erin']).json()
    assert res['count'] == 3
    assert len(res['items']) == 2


def test_blank_title_is_rejected_on_create_and_update(client, team):
    assert post(client, f"/api/teams/{team['id']}/notes", team['erin'], title='   ').status_code == 422
    note = make_note(client, team)
    assert put(client, f"/api/notes/{note['id']}", team['erin'], title='\t\n', version=1).status_code == 422


def test_tags_are_stripped_and_blank_tags_rejected(client, team):
    url = f"/api/teams/{team['id']}/notes"
    assert post(client, url, team['erin'], title='t', tags=['ok', '  ']).status_code == 422
    note = make_note(client, team, tags=[' meeting '])
    assert note['tags'] == ['meeting']
    res = client.get(f'{url}?tag=meeting', headers=team['erin'])
    assert [n['id'] for n in res.json()['items']] == [note['id']]


def test_tags_are_lowercased_and_deduped(client, team):
    note = make_note(client, team, tags=['Work', 'work', ' WORK ', 'Home'])
    assert note['tags'] == ['work', 'home']
    res = client.get(f"/api/teams/{team['id']}/notes?tag=Work", headers=team['erin'])
    assert [n['id'] for n in res.json()['items']] == [note['id']]


def test_list_rejects_limit_over_max(client, team):
    res = client.get(f"/api/teams/{team['id']}/notes?limit=101", headers=team['erin'])
    assert res.status_code == 422


def test_create_rejects_too_many_tags(client, team):
    url = f"/api/teams/{team['id']}/notes"
    assert post(client, url, team['erin'], title='t', tags=[f't{i}' for i in range(20)]).status_code == 201
    assert post(client, url, team['erin'], title='t', tags=[f't{i}' for i in range(21)]).status_code == 422


def test_update_bumps_version_and_records_editor(client, team):
    note = make_note(client, team, title='old')
    res = put(client, f"/api/notes/{note['id']}", team['sam'], title='new', body='b', tags=['x'], version=1)
    assert res.status_code == 200
    body = res.json()
    assert (body['title'], body['version'], body['updated_by'], body['author']) == ('new', 2, 'sam', 'erin')


def test_stale_update_conflicts_and_returns_current_note(client, team):
    note = make_note(client, team, title='old')
    put(client, f"/api/notes/{note['id']}", team['erin'], title="erin's edit", version=1)

    res = put(client, f"/api/notes/{note['id']}", team['sam'], title="sam's edit", version=1)
    assert res.status_code == 409
    assert res.json()['title'] == "erin's edit"
    assert res.json()['version'] == 2
    current = client.get(f"/api/notes/{note['id']}", headers=team['erin']).json()
    assert current['title'] == "erin's edit"


def test_delete_by_author(client, team):
    note = make_note(client, team, who='sam')
    assert client.delete(f"/api/notes/{note['id']}", headers=team['sam']).status_code == 204
    assert client.get(f"/api/notes/{note['id']}", headers=team['sam']).status_code == 404


def test_delete_by_team_admin(client, team):
    note = make_note(client, team, who='sam')
    assert client.delete(f"/api/notes/{note['id']}", headers=team['erin']).status_code == 204


def test_delete_by_other_member_is_forbidden(client, team):
    note = make_note(client, team, who='erin')
    assert client.delete(f"/api/notes/{note['id']}", headers=team['sam']).status_code == 403


def test_user_in_two_teams_sees_each_teams_notes_separately(client, team, make_user):
    _, kim = make_user('kim')
    data_id = post(client, '/api/teams', kim, name='Data').json()['id']
    post(client, f'/api/teams/{data_id}/members', kim, username='erin')  # erin: admin of Platform, member of Data
    platform_note = make_note(client, team, title='platform note')
    data_note = post(client, f'/api/teams/{data_id}/notes', team['erin'], title='data note').json()

    roles = {t['name']: t['role'] for t in client.get('/api/teams', headers=team['erin']).json()}
    assert roles == {'Platform': 'admin', 'Data': 'member'}

    def titles(team_id):
        res = client.get(f'/api/teams/{team_id}/notes', headers=team['erin'])
        return [n['title'] for n in res.json()['items']]

    assert titles(team['id']) == ['platform note']
    assert titles(data_id) == ['data note']
    assert client.get(f"/api/notes/{platform_note['id']}", headers=team['erin']).status_code == 200
    assert client.get(f"/api/notes/{data_note['id']}", headers=team['erin']).status_code == 200

    # Roles are per team: erin is a plain member of Data, so they can't delete kim's note there,
    # even though they're an admin of Platform and could delete sam's note there.
    kims_note = post(client, f'/api/teams/{data_id}/notes', kim, title='kim note').json()
    sams_note = make_note(client, team, who='sam', title='sam note')
    assert client.delete(f"/api/notes/{kims_note['id']}", headers=team['erin']).status_code == 403
    assert client.delete(f"/api/notes/{sams_note['id']}", headers=team['erin']).status_code == 204


@pytest.mark.parametrize('version', [0, -1])
def test_update_rejects_non_positive_version(client, team, version):
    note = make_note(client, team)
    res = put(client, f"/api/notes/{note['id']}", team['erin'], title='x', version=version)
    assert res.status_code == 422
