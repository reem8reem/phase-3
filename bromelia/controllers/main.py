import random
import logging
from datetime import timedelta
from urllib.parse import quote

from odoo import http, fields, _
from odoo.http import request
from odoo.exceptions import UserError
from odoo.addons.auth_signup.controllers.main import AuthSignupHome


_logger = logging.getLogger(__name__)

print("========== BROMELIA MAIN.PY LOADED ==========", flush=True)
_logger.warning("BROMELIA MAIN.PY LOADED FROM: %s", __file__)


# =========================================================
# OTP GENERATION
# =========================================================

def _generate_and_save_otp(user, channel='email'):

    print("\n========== GENERATING NEW OTP ==========", flush=True)
    print("USER:", user.login, flush=True)
    print("USER ID:", user.id, flush=True)

    code = f"{random.randint(0, 999999):06d}"
    expiry = fields.Datetime.now() + timedelta(minutes=10)

    result = user.sudo().write({
        'auth_code': code,
        'auth_code_expiry': expiry,
        'is_bromelia_verified': False,
    })

    print("WRITE RESULT:", result, flush=True)

    user.invalidate_recordset([
        'auth_code',
        'auth_code_expiry',
        'is_bromelia_verified',
    ])

    print("SAVED OTP:", user.auth_code, flush=True)
    print("SAVED EXPIRY:", user.auth_code_expiry, flush=True)
    print("========================================\n", flush=True)

    target = user.phone if channel == 'sms' else user.login

    print("==========================================", flush=True)
    print(
        f"[BROMELIA 2FA - {channel.upper()}] "
        f"User: {target} | Code: {code}",
        flush=True
    )
    print("==========================================\n", flush=True)

    return code


# =========================================================
# BROMELIA CUSTOM LOGIN
# =========================================================

class BromeliaLogin(http.Controller):

    @http.route(
        '/bromelia/login',
        type='http',
        auth='public',
        website=False
    )
    def login_page(self, error=None, login='', role='guest', **kw):

        print("[BROMELIA] LOGIN PAGE OPENED", flush=True)

        return request.render('bromelia.login_template', {
            'error': error,
            'login': login,
            'role': role,
        })

    @http.route(
        '/bromelia/login/submit',
        type='http',
        auth='public',
        methods=['POST'],
        csrf=True
    )
    def login_submit(self, login=None, password=None, role='guest', **kw):

        print("\n========== LOGIN SUBMIT FUNCTION REACHED ==========", flush=True)
        print("LOGIN RECEIVED:", repr(login), flush=True)
        print("PASSWORD RECEIVED:", bool(password), flush=True)
        print("ROLE RECEIVED:", repr(role), flush=True)

        login_input = (login or '').strip()
        safe_login = quote(login_input)
        safe_role = quote(role)

        if not login_input or not password:
            print("[BROMELIA] LOGIN OR PASSWORD MISSING", flush=True)

            msg = quote("Enter username/phone and password")

            return request.redirect(
                f'/bromelia/login?error={msg}&login={safe_login}&role={safe_role}'
            )

        Users = request.env['res.users'].sudo()

        user_record = Users.search([
            '|',
            ('login', '=ilike', login_input),
            ('phone', '=', login_input),
        ], limit=1)

        actual_login = user_record.login if user_record else login_input

        print("USER RECORD FOUND:", bool(user_record), flush=True)
        print("LOGIN USED FOR AUTHENTICATION:", actual_login, flush=True)

        try:

            credential = {
                'login': actual_login,
                'password': password,
                'type': 'password',
            }

            print("[BROMELIA] STARTING AUTHENTICATION", flush=True)

            auth_info = request.session.authenticate(
                request.env,
                credential
            )

            request.update_env(user=auth_info['uid'])

            print("[BROMELIA] AUTHENTICATION SUCCESSFUL", flush=True)
            print("AUTHENTICATED USER:", request.env.user.login, flush=True)
            print("AUTHENTICATED USER ID:", request.env.user.id, flush=True)

        except Exception as e:

            print(
                f"[BROMELIA LOGIN ERROR] {type(e).__name__}: {e}",
                flush=True
            )

            msg = quote("Wrong username/phone or password")

            return request.redirect(
                f'/bromelia/login?error={msg}&login={safe_login}&role={safe_role}'
            )

        logged_user = request.env.user.sudo()
        saved_role = logged_user.bromelia_role or 'guest'

        print("LOGGED USER:", logged_user.login, flush=True)
        print("SAVED ROLE:", saved_role, flush=True)

        # Administrators bypass Bromelia OTP.
        if logged_user.has_group('base.group_system'):

            print("[BROMELIA] ADMINISTRATOR - OTP BYPASSED", flush=True)

            return request.redirect('/web')

        # Check selected role.
        if saved_role != role:

            print("[BROMELIA] ROLE DOES NOT MATCH", flush=True)

            request.session.logout(keep_db=True)

            msg = quote(
                f"This account is registered as {saved_role.capitalize()}, "
                f"not {role.capitalize()}."
            )

            return request.redirect(
                f'/bromelia/login?error={msg}&login={safe_login}&role={safe_role}'
            )

        print("[BROMELIA] GENERATING OTP NOW", flush=True)

        _generate_and_save_otp(logged_user, channel='email')

        print("[BROMELIA] REDIRECTING TO OTP PAGE", flush=True)

        return request.redirect('/bromelia/authenticate')


# =========================================================
# BROMELIA OTP AUTHENTICATION
# =========================================================

class BromeliaAuthentication(http.Controller):

    @http.route(
        '/bromelia/authenticate',
        type='http',
        auth='user',
        website=False
    )
    def authenticate_page(self, error=None, message=None, channel='email', **kw):

        print("[BROMELIA] OTP PAGE OPENED", flush=True)

        user = request.env.user.sudo()

        email = user.login or ''
        phone = user.phone or 'No phone saved'

        masked_email = (
            email[:2] + '***@' + email.split('@')[1]
            if '@' in email else email
        )

        masked_phone = (
            '***-***-' + phone[-4:]
            if len(phone) >= 4 else phone
        )

        return request.render('bromelia.authenticate_template', {
            'error': error,
            'message': message,
            'channel': channel if channel in ('email', 'sms') else 'email',
            'masked_email': masked_email,
            'masked_phone': masked_phone,
        })

    @http.route(
        '/bromelia/authenticate/send-channel',
        type='http',
        auth='user',
        methods=['POST'],
        csrf=True
    )
    def authenticate_send_channel(self, channel='email', **kw):

        print("[BROMELIA] SEND CHANNEL REQUESTED:", channel, flush=True)

        if channel not in ('email', 'sms'):
            channel = 'email'

        user = request.env.user.sudo()

        _generate_and_save_otp(user, channel=channel)

        return request.make_response(
            'OK',
            headers=[('Content-Type', 'text/plain')]
        )

    @http.route(
        '/bromelia/authenticate/resend',
        type='http',
        auth='user',
        methods=['POST'],
        csrf=True
    )
    def authenticate_resend(self, channel='email', **kw):

        print("[BROMELIA] RESEND REQUESTED:", channel, flush=True)

        if channel not in ('email', 'sms'):
            channel = 'email'

        user = request.env.user.sudo()

        _generate_and_save_otp(user, channel=channel)

        msg = quote(f"A new 6-digit code was sent via {channel.upper()}.")
        safe_channel = quote(channel)

        return request.redirect(
            f'/bromelia/authenticate?message={msg}&channel={safe_channel}'
        )

    @http.route(
        '/bromelia/authenticate/verify',
        type='http',
        auth='user',
        methods=['POST'],
        csrf=True
    )
    def authenticate_verify(self, code=None, channel='email', **kw):

        print("[BROMELIA] OTP VERIFICATION STARTED", flush=True)

        user = request.env.user.sudo()

        entered_code = (code or '').strip()
        safe_channel = quote(channel)

        if not user.auth_code or entered_code != user.auth_code:

            print("[BROMELIA] INVALID OTP", flush=True)

            msg = quote("Invalid verification code. Please try again.")

            return request.redirect(
                f'/bromelia/authenticate?error={msg}&channel={safe_channel}'
            )

        if user.auth_code_expiry and fields.Datetime.now() > user.auth_code_expiry:

            print("[BROMELIA] OTP EXPIRED", flush=True)

            msg = quote("Code has expired. Please click Resend.")

            return request.redirect(
                f'/bromelia/authenticate?error={msg}&channel={safe_channel}'
            )

        user.write({
            'is_bromelia_verified': True,
            'auth_code': False,
            'auth_code_expiry': False,
        })

        print("[BROMELIA] OTP VERIFIED SUCCESSFULLY", flush=True)

        return request.redirect('/bromelia/home')


# =========================================================
# BROMELIA HOME PAGE
# =========================================================

class BromeliaHome(http.Controller):

    @http.route(
        '/bromelia/home',
        type='http',
        auth='user',
        website=False
    )
    def bromelia_home(self, **kw):

        print("[BROMELIA] HOME PAGE OPENED", flush=True)

        user = request.env.user.sudo()

        return request.render('bromelia.home_template', {
            'user_name': user.name or user.login,
            'user_role': (user.bromelia_role or 'guest').capitalize(),
        })


# =========================================================
# BROMELIA SIGNUP
# =========================================================

#function responsible for preparing the information and making it available
#for the XML template so that the webpage can display or use that information
class BromeliaSignup(AuthSignupHome):

    def get_auth_signup_qcontext(self):

        #calling odoos original get_auth_signup_qcontext to get information 
        #that the webpage needs to display or use
        qcontext = super().get_auth_signup_qcontext()

        #adding role and phone number
        qcontext['bromelia_role'] = request.params.get('bromelia_role', 'guest')
        qcontext['phone'] = request.params.get('phone', '')

        return qcontext

    def _prepare_signup_values(self, qcontext):

        #prepares information for creating the user's account in the database
        values = super()._prepare_signup_values(qcontext)

        role = request.params.get('bromelia_role', 'guest')

        #added as a precaution incase the user somehow accidently adds a value 
        #other than the ones allowed
        if role not in ('guest', 'staff', 'owner'):
            role = 'guest'

        #adds the role to the values dictionary
        values['bromelia_role'] = role

        phone = (request.params.get('phone') or '').strip()

        #raises error if phone number is not entered
        if not phone:
            raise UserError(_("Phone number is required."))

        #to search for the phone no in the database
        existing_phone = request.env['res.users'].sudo().search([('phone', '=', phone)], limit=1)

        #raises an error if phone number exists in the system
        if existing_phone:
            raise UserError(_("An account with this phone number already exists."))

        values['phone'] = phone

        return values

    # Preserve Odoo's standard login route.
    @http.route()
    def web_login(self, *args, **kw):

        return super().web_login(*args, **kw)


# =========================================================
# BROMELIA WELCOME & ROOT ROUTE
# =========================================================

class BromeliaRoot(http.Controller):

    @http.route('/', type='http', auth='public')
    def index(self, **kw):

        print("[BROMELIA] ROOT ROUTE OPENED", flush=True)

        if not request.session.uid:
            return request.redirect('/bromelia/welcome')

        return request.redirect('/bromelia/home')

    @http.route('/bromelia/welcome', type='http', auth='public', website=False)
    def welcome_page(self, **kw):

        print("[BROMELIA] WELCOME PAGE OPENED", flush=True)

        return request.render('bromelia.welcome_template')
