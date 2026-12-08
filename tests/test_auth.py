import pytest

pytestmark = pytest.mark.django_db

PASSWORD = 'correct-horse-battery'


def post(client, path, **body):
    return client.post(path, body, content_type='application/json')


def test_register_returns_token_usable_on_me(client):
    res = post(client, '/api/register', username='erin', password=PASSWORD)
    assert res.status_code == 201
    token = res.json()['token']

    res = client.get('/api/me', headers={'Authorization': f'Bearer {token}'})
    assert res.status_code == 200
    assert res.json()['username'] == 'erin'


def test_register_duplicate_username_conflicts(client):
    post(client, '/api/register', username='erin', password=PASSWORD)
    res = post(client, '/api/register', username='erin', password=PASSWORD)
    assert res.status_code == 409


def test_register_rejects_weak_password(client):
    res = post(client, '/api/register', username='erin', password='123')
    assert res.status_code == 400


@pytest.mark.parametrize('username', ['', 'x' * 151, 'has space', 'semi;colon'])
def test_register_rejects_invalid_username(client, username):
    res = post(client, '/api/register', username=username, password=PASSWORD)
    assert res.status_code == 400


def test_login_returns_same_token_as_register(client):
    registered = post(client, '/api/register', username='erin', password=PASSWORD).json()
    res = post(client, '/api/login', username='erin', password=PASSWORD)
    assert res.status_code == 200
    assert res.json() == registered


def test_login_wrong_password_is_unauthorized(client):
    post(client, '/api/register', username='erin', password=PASSWORD)
    res = post(client, '/api/login', username='erin', password='nope')
    assert res.status_code == 401


@pytest.mark.parametrize('headers', [{}, {'Authorization': 'Bearer bogus'}])
def test_me_requires_valid_token(client, headers):
    assert client.get('/api/me', headers=headers).status_code == 401
