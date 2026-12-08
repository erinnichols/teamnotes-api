import pytest

from api.models import Membership

pytestmark = pytest.mark.django_db


def post(client, path, headers, **body):
    return client.post(path, body, content_type='application/json', headers=headers)


def test_create_team_makes_creator_admin(client, make_user):
    _, headers = make_user('erin')
    res = post(client, '/api/teams', headers, name='Platform')
    assert res.status_code == 201
    assert res.json()['role'] == 'admin'


def test_create_team_duplicate_name_conflicts(client, make_user):
    _, headers = make_user('erin')
    post(client, '/api/teams', headers, name='Platform')
    assert post(client, '/api/teams', headers, name='Platform').status_code == 409


def test_create_team_rejects_blank_name(client, make_user):
    _, headers = make_user('erin')
    assert post(client, '/api/teams', headers, name='   ').status_code == 422


def test_create_team_strips_name(client, make_user):
    _, headers = make_user('erin')
    assert post(client, '/api/teams', headers, name='  Platform ').json()['name'] == 'Platform'
    assert post(client, '/api/teams', headers, name='Platform').status_code == 409


def test_list_teams_only_shows_own(client, make_user):
    _, erin = make_user('erin')
    _, sam = make_user('sam')
    post(client, '/api/teams', erin, name='Platform')
    post(client, '/api/teams', sam, name='Data')
    names = [t['name'] for t in client.get('/api/teams', headers=erin).json()]
    assert names == ['Platform']


def test_admin_adds_member(client, make_user):
    _, erin = make_user('erin')
    sam, sam_headers = make_user('sam')
    team_id = post(client, '/api/teams', erin, name='Platform').json()['id']

    res = post(client, f'/api/teams/{team_id}/members', erin, username='sam')
    assert res.status_code == 201
    assert res.json() == {'username': 'sam', 'role': 'member'}
    assert Membership.objects.filter(user=sam, team_id=team_id).exists()
    assert client.get('/api/teams', headers=sam_headers).json()[0]['id'] == team_id


def test_add_member_twice_conflicts(client, make_user):
    _, erin = make_user('erin')
    make_user('sam')
    team_id = post(client, '/api/teams', erin, name='Platform').json()['id']
    post(client, f'/api/teams/{team_id}/members', erin, username='sam')
    res = post(client, f'/api/teams/{team_id}/members', erin, username='sam')
    assert res.status_code == 409


def test_add_unknown_user_is_404(client, make_user):
    _, erin = make_user('erin')
    team_id = post(client, '/api/teams', erin, name='Platform').json()['id']
    assert post(client, f'/api/teams/{team_id}/members', erin, username='ghost').status_code == 404


def test_plain_member_cannot_add_members(client, make_user):
    _, erin = make_user('erin')
    _, sam = make_user('sam')
    make_user('kim')
    team_id = post(client, '/api/teams', erin, name='Platform').json()['id']
    post(client, f'/api/teams/{team_id}/members', erin, username='sam')
    res = post(client, f'/api/teams/{team_id}/members', sam, username='kim')
    assert res.status_code == 403


def test_non_member_gets_404_not_403(client, make_user):
    _, erin = make_user('erin')
    _, outsider = make_user('outsider')
    make_user('kim')
    team_id = post(client, '/api/teams', erin, name='Platform').json()['id']
    res = post(client, f'/api/teams/{team_id}/members', outsider, username='kim')
    assert res.status_code == 404


def test_member_lists_team_members_with_roles(client, make_user):
    _, erin = make_user('erin')
    _, sam = make_user('sam')
    team_id = post(client, '/api/teams', erin, name='Platform').json()['id']
    post(client, f'/api/teams/{team_id}/members', erin, username='sam')

    res = client.get(f'/api/teams/{team_id}/members', headers=sam)
    assert res.status_code == 200
    assert res.json() == [
        {'username': 'erin', 'role': 'admin'},
        {'username': 'sam', 'role': 'member'},
    ]


def test_non_member_cannot_list_members(client, make_user):
    _, erin = make_user('erin')
    _, outsider = make_user('outsider')
    team_id = post(client, '/api/teams', erin, name='Platform').json()['id']
    assert client.get(f'/api/teams/{team_id}/members', headers=outsider).status_code == 404


def test_teams_require_auth(client):
    assert client.get('/api/teams').status_code == 401
