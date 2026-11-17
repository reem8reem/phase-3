import random
from datetime import timedelta
from urllib.parse import quote

from odoo import http, fields, _
from odoo.http import request
from odoo.exceptions import UserError
from odoo.addons.auth_signup.controllers.main import AuthSignupHome
from odoo.addons.web.controllers.home import Home


def _generate_and_save_otp(user, channel='email'):
    """Generates a 6-digit OTP, saves it in res.users, and prints it to the terminal."""
    code = f"{random.randint(0, 999999):06d}"
    expiry = fields.Datetime.now() + timedelta(minutes=10)
    user.sudo().write({
        'auth_code': code,
        'auth_code_expiry': expiry,
        'is_bromelia_verified': False,
    })
    target = user.phone if channel == 'sms' else user.login
    print("\n==========================================")
    print(f"[BROMELIA 2FA - {channel.upper()}] User: {target} | Code: {code}")
    print("==========================================\n")
    return code


class BromeliaLogin(http.Controller):

    @http.route('/bromelia/login', type='http', auth='public', website=False)
    def login_page(self, error=None, login='', role='guest', **kw):
        return request.render('bromelia.login_template', {
            'error': error,
            'login': login,
            'role': role,
        })

    @http.route('/bromelia/login/submit', type='http', auth='public',
                methods=['POST'], csrf=True)
    def login_submit(self, login=None, password=None, role='guest', **kw):
        login_input = (login or '').strip()
        safe_login = quote(login_input)
        safe_role = quote(role)

        if not login_input or not password:
            msg = quote("Enter username/phone and password")
            return request.redirect(f'/bromelia/login?error={msg}&login={safe_login}&role={safe_role}')

        Users = request.env['res.users'].sudo()
        user_record = Users.search([
            '|',
            ('login', '=ilike', login_input),
            ('phone', '=', login_input),
        ], limit=1)
        actual_login = user_record.login if user_record else login_input

        try:
            credential = {
                'login': actual_login,
                'password': password,
                'type': 'password',
            }
            request.session.authenticate(request.env, credential)
        except Exception as e:
            print(f"\n[BROMELIA LOGIN ERROR] {type(e).__name__}: {e}\n")
            msg = quote("Wrong username/phone or password")
            return request.redirect(f'/bromelia/login?error={msg}&login={safe_login}&role={safe_role}')

        logged_user = request.env.user.sudo()
        saved_role = logged_user.bromelia_role or 'guest'
        if logged_user.id != 2 and saved_role != role:
            request.session.logout(keep_db=True)
            msg = quote(f"This account is registered as {saved_role.capitalize()}, not {role.capitalize()}.")
            return request.redirect(f'/bromelia/login?error={msg}&login={safe_login}&role={safe_role}')

        _generate_and_save_otp(logged_user, channel='email')
        return request.redirect('/bromelia/authenticate')

    @http.route('/bromelia/authenticate', type='http', auth='user', website=False)
    def authenticate_page(self, error=None, message=None, channel='email', **kw):
        user = request.env.user.sudo()
        email = user.login or ''
        phone = user.phone or 'No phone saved'

        masked_email = (email[:2] + '***@' + email.split('@')[1]) if '@' in email else email
        masked_phone = ('***-***-' + phone[-4:]) if len(phone) >= 4 else phone

        return request.render('bromelia.authenticate_template', {
            'error': error,
            'message': message,
            'channel': channel if channel in ('email', 'sms') else 'email',
            'masked_email': masked_email,
            'masked_phone': masked_phone,
        })

    @http.route('/bromelia/authenticate/send-channel', type='http', auth='user',
                methods=['POST'], csrf=True)
    def authenticate_send_channel(self, channel='email', **kw):
        user = request.env.user.sudo()
        _generate_and_save_otp(user, channel=channel)
        return request.make_response('OK', headers=[('Content-Type', 'text/plain')])

    @http.route('/bromelia/authenticate/resend', type='http', auth='user',
                methods=['POST'], csrf=True)
    def authenticate_resend(self, channel='email', **kw):
        user = request.env.user.sudo()
        _generate_and_save_otp(user, channel=channel)
        msg = quote(f"A new 6-digit code was sent via {channel.upper()}.")
        safe_channel = quote(channel)
        return request.redirect(f'/bromelia/authenticate?message={msg}&channel={safe_channel}')

    @http.route('/bromelia/authenticate/verify', type='http', auth='user',
                methods=['POST'], csrf=True)
    def authenticate_verify(self, code=None, channel='email', **kw):
        user = request.env.user.sudo()
        entered_code = (code or '').strip()
        safe_channel = quote(channel)

        if not user.auth_code or entered_code != user.auth_code:
            msg = quote("Invalid verification code. Please try again.")
            return request.redirect(f'/bromelia/authenticate?error={msg}&channel={safe_channel}')

        if user.auth_code_expiry and fields.Datetime.now() > user.auth_code_expiry:
            msg = quote("Code has expired. Please click Resend.")
            return request.redirect(f'/bromelia/authenticate?error={msg}&channel={safe_channel}')

        user.write({
            'is_bromelia_verified': True,
            'auth_code': False,
            'auth_code_expiry': False,
        })

        return request.redirect('/bromelia/home')

    @http.route('/bromelia/home', type='http', auth='user', website=False)
    def bromelia_home(self, **kw):
        user = request.env.user.sudo()
        return request.render('bromelia.home_template', {
            'user_name': user.name or user.login,
            'user_role': (user.bromelia_role or 'guest').capitalize(),
        })


class BromeliaSignup(AuthSignupHome):

    def get_auth_signup_qcontext(self):
        qcontext = super().get_auth_signup_qcontext()
        qcontext['bromelia_role'] = request.params.get('bromelia_role', 'guest')
        qcontext['phone'] = request.params.get('phone', '')
        return qcontext

    def _prepare_signup_values(self, qcontext):
        values = super()._prepare_signup_values(qcontext)
        role = request.params.get('bromelia_role', 'guest')
        if role not in ('guest', 'staff', 'owner'):
            role = 'guest'
        values['bromelia_role'] = role

        phone = (request.params.get('phone') or '').strip()
        if not phone:
            raise UserError(_("Phone number is required."))

        existing_phone = request.env['res.users'].sudo().search([
            ('phone', '=', phone)
        ], limit=1)
        if existing_phone:
            raise UserError(_("An account with this phone number already exists."))

        values['phone'] = phone
        return values

    def _login_redirect(self, uid, redirect=None):
        user = request.env['res.users'].sudo().browse(uid)
        _generate_and_save_otp(user, channel='email')
        return '/bromelia/authenticate'


class BromeliaDefaultLogin(Home):

    @http.route('/', type='http', auth='public')
    def index(self, **kw):
        if not request.session.uid:
            return request.redirect('/bromelia/login')
        return request.redirect('/bromelia/home')

    @http.route('/web/login', type='http', auth='none', readonly=False)
    def web_login(self, redirect=None, **kw):
        if not request.session.uid and request.httprequest.method == 'GET':
            return request.redirect('/bromelia/login')
        return super().web_login(redirect=redirect, **kw)
