from odoo import http
from odoo.http import request


class BromeliaLogin(http.Controller):

    @http.route('/bromelia/login', type='http', auth='public', website=False)
    def login_page(self, error=None, **kw):
        return request.render('bromelia.login_template', {'error': error})

    @http.route('/bromelia/login/submit', type='http', auth='public',
                methods=['POST'], csrf=True)
    def login_submit(self, login=None, password=None, **kw):
        if not login or not password:
            return request.redirect('/bromelia/login?error=Enter username and password')
        try:
            credential = {'login': login, 'password': password, 'type': 'password'}
            request.session.authenticate(request.db, credential)
        except Exception:
            return request.redirect('/bromelia/login?error=Wrong username or password')
        # login succeeded -> "access account"
        return request.redirect('/odoo')