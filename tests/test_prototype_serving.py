"""The compact prototype is served from the Flask origin with an API handshake."""
from app import create_app


def test_prototype_and_session_are_same_origin():
    app = create_app('testing')
    client = app.test_client()

    page = client.get('/prototype/')
    assert page.status_code == 200
    assert b'assets/app.js' in page.data
    assert b'<div id="app"' in page.data

    session = client.get('/prototype/session')
    assert session.status_code == 200
    assert session.json['backend'] is True
    assert session.json['identity'] is None
    assert session.json['csrf_token']
    assert session.json['sign_in_url'] == '/auth/login'


def test_legacy_page_routes_redirect_to_compact_prototype():
    app = create_app('testing')
    app.config['COMPACT_UI_ENABLED'] = True
    client = app.test_client()
    checks = {
        '/': '/prototype/#/home',
        '/dashboard': '/prototype/#/home',
        '/workspaces/annual?tab=call': '/prototype/#/proposals?tab=call',
        '/workspaces/activities': '/prototype/#/activities',
    }
    for path, expected in checks.items():
        response = client.get(path)
        assert response.status_code == 302
        assert response.headers['Location'] == expected
    # APIs, auth and mutations must remain reachable.
    assert client.get('/prototype/').status_code == 200
    assert client.get('/auth/login').status_code == 200


def test_prototype_assets_are_served():
    app = create_app('testing')
    client = app.test_client()
    from tests.html_helpers import parse_html
    page = parse_html(client.get('/prototype/').text)
    paths = [tag.attrs['src'] for tag in page.all('script') if 'src' in tag.attrs]
    paths.extend(tag.attrs['href'] for tag in page.all('link', rel='stylesheet'))
    assert {'assets/app.js', 'assets/app.css', 'assets/views/home.js'} <= {path.split('?')[0] for path in paths}
    for path in paths:
        assert path.startswith('assets/')
        assert client.get('/prototype/' + path).status_code == 200
