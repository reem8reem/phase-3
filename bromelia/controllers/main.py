from odoo import http
from odoo.http import request
from odoo.addons.auth_signup.controllers.main import AuthSignupHome


class BromeliaLogin(http.Controller):

    @http.route('/bromelia/login', type='http', auth='public', website=False)
    def login_page(self, error=None, **kw):
        return request.render('bromelia.login_template', {'error': error})

    @http.route('/bromelia/login/submit', type='http', auth='public',
                methods=['POST'], csrf=True)
    def login_submit(self, login=None, password=None, **kw):
        if not login or not password:
            return request.redirect(
                '/bromelia/login?error=Enter username and password'
            )

        try:
            credential = {
                'login': login,
                'password': password,
                'type': 'password'
            }
            request.session.authenticate(request.db, credential)

        except Exception:
            return request.redirect(
                '/bromelia/login?error=Wrong username or password'
            )

        return request.redirect('/odoo')


class BromeliaSignup(AuthSignupHome):

    def _prepare_signup_values(self, qcontext):
        values = super()._prepare_signup_values(qcontext)

        # Get the selected role from the signup form
        role = request.params.get('bromelia_role', 'guest')

        # Only accept the three available roles
        if role not in ('guest', 'staff', 'owner'):
            role = 'guest'

        values['bromelia_role'] = role

        return values
