"""Sidebar destinations, selected parents and native logout remain intact."""
import pytest
from tests.test_app import app,client,_create_user,_login_as
from tests.html_helpers import parse_html


@pytest.mark.parametrize('role,path,expected',[
    ('volunteer','/profile?section=preferences','Profile'),
    ('volunteer','/workspace/registrations','My activities'),
    ('coordinator','/workspace/activities/1/documents','Activities'),
    ('coordinator','/workspaces/reports','Reports & Analytics'),
    ('director','/workspace/catalogue/skills/new','Director administration'),
    ('director','/workspace/imports','Director administration'),
    ('director','/help','How to use the Hub'),
])
def test_selected_parent_and_role_links(app,client,role,path,expected):
    _login_as(client,_create_user(app,role=role,campus_id=1))
    response=client.get(path,follow_redirects=True)
    assert response.status_code==200
    sidebar=parse_html(response.text).one('aside',id='roleSidebar')
    active=[node for node in sidebar.all('a') if node.attrs.get('aria-current')=='page']
    assert len(active)==1 and active[0].one('span',**{'class':'navlink__label'}).text==expected
    links={node.attrs['href'] for node in sidebar.all('a')}
    assert '/workspace/about' in links and '/help' in links and '/workspace/drafts' in links
    assert ('/profile' in links)==(role=='volunteer')
    assert ('/admin_dash' in links)==(role=='director')
    assert '/workspace/partners' not in links or role=='coordinator'


@pytest.mark.parametrize('role', ['director', 'coordinator', 'volunteer'])
def test_mobile_menu_has_named_open_and_close_controls(app, client, role):
    _login_as(client, _create_user(app, role=role, campus_id=1))
    page = parse_html(client.get('/help').text)
    sidebar = page.one('aside', id='roleSidebar')
    close = sidebar.one('button', **{'class': 'sidebar-close'})
    assert close.text == 'Close menu'
    assert close.attrs['type'] == 'button' and 'data-sidebar-close' in close.attrs
    toggles = page.all('button', **{'aria-controls': 'roleSidebar'})
    assert len(toggles) == 2
    assert all(button.attrs.get('aria-expanded') == 'false' and
               button.attrs.get('aria-label') for button in toggles)


@pytest.mark.parametrize('role',['director','coordinator','volunteer'])
def test_logout_csrf_is_preserved(app,client,role):
    _login_as(client,_create_user(app,role=role,campus_id=1))
    app.config['WTF_CSRF_ENABLED']=True
    sidebar=parse_html(client.get('/help').text).one('aside',id='roleSidebar')
    form=sidebar.one('form',action='/auth/logout')
    assert form.attrs['method']=='post'
    token=form.one('input',name='csrf_token').attrs['value']
    assert client.post('/auth/logout').status_code==400
    assert client.post('/auth/logout',data={'csrf_token':token}).status_code in (302,303)
