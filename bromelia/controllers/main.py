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

        return request.redirect('/properties')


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

    @http.route('/web/signup', type='http', auth='public', website=True, sitemap=False)
    def web_auth_signup(self, *args, **kw):
        response = super().web_auth_signup(*args, **kw)
        if request.httprequest.method == 'POST' and request.session.uid:
            new_user = request.env['res.users'].sudo().browse(request.session.uid)
            if new_user.exists() and not new_user._is_public():
                new_user.write({'is_bromelia_verified': False})
                _generate_and_save_otp(new_user, channel='email')
                return request.redirect('/bromelia/authenticate')
        return response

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

        return request.redirect('/properties')

    @http.route('/bromelia/welcome', type='http', auth='public', website=False)
    def welcome_page(self, **kw):

        print("[BROMELIA] WELCOME PAGE OPENED", flush=True)

        return request.render('bromelia.welcome_template')


# =========================================================
# BOOKING & MEMBERSHIP CONTROLLERS
# =========================================================

import json
from datetime import timedelta
from werkzeug.exceptions import NotFound
from odoo import fields, http
from odoo.http import request
from odoo.addons.portal.controllers.portal import CustomerPortal

PAY_METHODS = ('card', 'debit', 'bank', 'cash', 'wallet')
MEMBERSHIP_PLANS = (
    "Bromelia's Weekly plan",
    "Bromelia's Monthly Plan",
)
MEMBER_DISCOUNT = 0.25


def _to_int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _get_user_membership(user):
    if not user or user._is_public() or not user.partner_id:
        return None
    if 'sale.order.line' not in request.env:
        return None
    try:
        line = request.env['sale.order.line'].sudo().search([
            ('order_id.partner_id', '=', user.partner_id.id),
            ('order_id.state', 'in', ['sale', 'done']),
            ('product_template_id.name', 'in', list(MEMBERSHIP_PLANS)),
        ], order='id desc', limit=1)
    except KeyError:
        return None
    if not line:
        return None
    plan_name = line.product_template_id.name or ''
    is_monthly = 'monthly' in plan_name.lower()
    duration_days = 30 if is_monthly else 7
    order_dt = line.order_id.date_order or line.create_date
    start_date = fields.Date.to_date(order_dt) or fields.Date.today()
    end_date = start_date + timedelta(days=duration_days)
    days_left = (end_date - fields.Date.today()).days
    if days_left <= 0:
        return None
    return {
        'is_member': True,
        'plan': 'Monthly' if is_monthly else 'Weekly',
        'plan_name': plan_name,
        'days_left': days_left,
        'end_date': end_date.isoformat(),
    }


class BromeliaPortal(CustomerPortal):

    def _prepare_portal_layout_values(self):
        values = super()._prepare_portal_layout_values()
        values['membership'] = _get_user_membership(request.env.user)
        return values


class BromeliaWebsite(http.Controller):

    def _props(self):
        return request.env['estate.property'].sudo()

    def _is_public(self):
        return request.env.user._is_public()

    def _fav_ids(self):
        if self._is_public():
            return set()
        return set(self._props().search(
            [('favorite_user_ids', 'in', [request.env.uid])]).ids)

    def _get_booking(self, booking_id):
        booking = request.env['estate.booking'].sudo().browse(booking_id).exists()
        if not booking or booking.guest_id.id != request.env.uid:
            raise NotFound()
        return booking

    # ---------- WALLET HELPERS (per user, zero schema changes) ----------
    def _wallet_key(self):
        return 'bromelia.wallet.%s' % request.env.uid

    def _get_wallet(self):
        if self._is_public():
            return {'balance': 0.0, 'note': ''}
        raw = request.env['ir.config_parameter'].sudo().get_param(self._wallet_key())
        if not raw:
            return {'balance': 0.0, 'note': ''}
        try:
            data = json.loads(raw)
            return {
                'balance': round(float(data.get('balance', 0.0)), 2),
                'note': data.get('note', ''),
            }
        except Exception:
            return {'balance': 0.0, 'note': ''}

    def _set_wallet(self, balance, note=''):
        if self._is_public():
            return
        payload = json.dumps({
            'balance': round(max(float(balance), 0.0), 2),
            'note': note,
        })
        request.env['ir.config_parameter'].sudo().set_param(self._wallet_key(), payload)

    # ---------- MEMBERSHIP HELPERS ----------
    def _get_membership_status(self):
        return _get_user_membership(request.env.user)

    def _calc_total(self, nights, rate, membership):
        total = max(nights, 1) * float(rate or 0.0)
        if membership:
            total = total * (1.0 - MEMBER_DISCOUNT)
        return round(total, 2)

    def _base_ctx(self, extra=None):
        ctx = {
            'membership': self._get_membership_status(),
            'wallet': self._get_wallet(),
            'is_public': self._is_public(),
        }
        if extra:
            ctx.update(extra)
        return ctx

    def _booking_amount(self, booking):
        if getattr(booking, 'total_amount', 0):
            return round(float(booking.total_amount), 2)
        if booking.check_in_date and booking.check_out_date and booking.property_id:
            nights = max((booking.check_out_date - booking.check_in_date).days, 1)
            return self._calc_total(nights, booking.property_id.expected_price, self._get_membership_status())
        return 0.0

    def _render_detail(self, prop, error=None, form=None):
        today = fields.Date.today()
        max_g = prop.max_guests or 4
        return request.render('bromelia.property_detail_page', self._base_ctx({
            'prop': prop,
            'amenities': [a.strip() for a in (prop.amenities or '').split('\n') if a.strip()],
            'error': error,
            'form': form or {},
            'today': today.isoformat(),
            'tomorrow': (today + timedelta(days=1)).isoformat(),
            'adult_options': list(range(1, max_g + 1)),
            'child_options': list(range(0, max_g)),
            'small_options': list(range(0, 6)),
            'is_fav': prop.id in self._fav_ids(),
        }))

    # ---------- MEMBERSHIP + WALLET USE ----------
    @http.route('/membership', type='http', auth='public', website=True)
    def membership_page(self, msg='', **kw):
        weekly_url = '/shop'
        monthly_url = '/shop'
        if 'product.template' in request.env:
            try:
                Product = request.env['product.template'].sudo()
                weekly = Product.search([('name', '=ilike', "Bromelia's Weekly plan")], limit=1)
                monthly = Product.search([('name', '=ilike', "Bromelia's Monthly Plan")], limit=1)
                if weekly:
                    weekly_url = '/shop/%s' % weekly.id
                if monthly:
                    monthly_url = '/shop/%s' % monthly.id
            except KeyError:
                pass
        return request.render('bromelia.membership_plans_page', self._base_ctx({
            'weekly_url': weekly_url,
            'monthly_url': monthly_url,
            'msg': msg,
        }))

    @http.route('/membership/buy-with-wallet', type='http', auth='user',
                website=True, methods=['POST'])
    def membership_buy_with_wallet(self, plan='weekly', **kw):
        if 'product.template' not in request.env or 'sale.order' not in request.env:
            return request.redirect('/membership')
        target_name = "Bromelia's Monthly Plan" if plan == 'monthly' else "Bromelia's Weekly plan"
        tmpl = request.env['product.template'].sudo().search(
            [('name', '=ilike', target_name)], limit=1)
        if not tmpl or not tmpl.product_variant_id:
            return request.redirect('/membership')

        price = float(tmpl.list_price or 0.0)
        wallet = self._get_wallet()
        if wallet['balance'] < price:
            return request.redirect('/membership?msg=not_enough_wallet')

        order = request.env['sale.order'].sudo().create({
            'partner_id': request.env.user.partner_id.id,
            'order_line': [(0, 0, {
                'product_id': tmpl.product_variant_id.id,
                'product_uom_qty': 1,
                'price_unit': price,
            })],
        })
        order.action_confirm()
        new_bal = round(wallet['balance'] - price, 2)
        self._set_wallet(new_bal, wallet['note'] if new_bal > 0 else '')
        return request.redirect('/membership?msg=wallet_paid')

    # ---------- PROPERTIES ----------
    @http.route('/properties', type='http', auth='public', website=True)
    def properties(self, q='', guests='', pets='', favs='', **kw):
        domain = []
        if q:
            domain += ['|', '|', ('name', 'ilike', q),
                       ('city', 'ilike', q), ('country_name', 'ilike', q)]
        if guests.isdigit():
            domain.append(('max_guests', '>=', int(guests)))
        if pets:
            domain.append(('pets_allowed', '=', True))
        if favs and not self._is_public():
            domain.append(('favorite_user_ids', 'in', [request.env.uid]))
        props = self._props().search(domain)
        return request.render('bromelia.properties_page', self._base_ctx({
            'props': props,
            'fav_ids': self._fav_ids(),
            'q': q, 'guests': guests, 'pets': pets, 'favs': favs,
        }))

    @http.route('/properties/<int:prop_id>', type='http', auth='public', website=True)
    def property_detail(self, prop_id, **kw):
        prop = self._props().browse(prop_id).exists()
        if not prop:
            raise NotFound()
        return self._render_detail(prop)

    @http.route('/properties/<int:prop_id>/favorite', type='http', auth='user',
                website=True, methods=['POST'])
    def toggle_favorite(self, prop_id, redirect='/properties', **kw):
        prop = self._props().browse(prop_id).exists()
        if prop:
            prop.action_toggle_favorite_for(request.env.uid)
        if not redirect.startswith('/') or redirect.startswith('//'):
            redirect = '/properties'
        return request.redirect(redirect)

    # ---------- BOOKING CREATE / PAY / EDIT DATES / CANCEL ----------
    @http.route('/properties/<int:prop_id>/book', type='http', auth='user',
                website=True, methods=['POST'])
    def book(self, prop_id, **post):
        prop = self._props().browse(prop_id).exists()
        if not prop:
            raise NotFound()

        def fail(msg):
            return self._render_detail(prop, error=msg, form=post)

        try:
            check_in = fields.Date.from_string(post.get('check_in'))
            check_out = fields.Date.from_string(post.get('check_out'))
        except Exception:
            check_in = check_out = None
        if not check_in or not check_out:
            return fail("Oops! Please choose both a check-in and a check-out date.")
        if check_out <= check_in:
            return fail("Oops! Check-out date can't be before (or the same as) the check-in date.")
        if check_in < fields.Date.today():
            return fail("Oops! Check-in date can't be in the past.")

        adults = _to_int(post.get('adults'), 1)
        children = _to_int(post.get('children'), 0)
        infants = min(max(_to_int(post.get('infants'), 0), 0), 5)
        pets = min(max(_to_int(post.get('pets'), 0), 0), 5)
        max_g = prop.max_guests or 4
        if adults < 1 or children < 0 or adults + children > max_g:
            return fail("Oops! %s allows up to %s guests total (adults + children)." % (prop.name, max_g))
        if pets and not prop.pets_allowed:
            return fail("Oops! This property does not allow pets.")

        membership = self._get_membership_status()
        nights = max((check_out - check_in).days, 1)
        total_amount = self._calc_total(nights, prop.expected_price, membership)

        counts = request.env['estate.guest.count'].sudo()
        adults_rec = counts.search([('value', '=', adults)], limit=1)
        children_rec = counts.search([('value', '=', children)], limit=1)

        vals = {
            'guest_id': request.env.uid,
            'property_id': prop.id,
            'location': prop.city or prop.name,
            'check_in_date': check_in,
            'check_out_date': check_out,
            'adults_id': adults_rec.id if adults_rec else False,
            'children_id': children_rec.id if children_rec else False,
            'infants': str(infants),
            'pets': str(pets),
        }
        booking_fields = request.env['estate.booking']._fields
        if 'nights' in booking_fields and not booking_fields['nights'].compute:
            vals['nights'] = nights
        if 'total_amount' in booking_fields and not booking_fields['total_amount'].compute:
            vals['total_amount'] = total_amount

        booking = request.env['estate.booking'].sudo().create(vals)
        return request.redirect('/bookings/%s' % booking.id)

    @http.route('/bookings', type='http', auth='user', website=True)
    def my_bookings(self, msg='', **kw):
        bookings = request.env['estate.booking'].sudo().search(
            [('guest_id', '=', request.env.uid)], order='id desc')
        return request.render('bromelia.bookings_page', self._base_ctx({
            'bookings': bookings,
            'msg': msg,
        }))

    @http.route('/bookings/<int:booking_id>', type='http', auth='user', website=True)
    def booking_page(self, booking_id, confirmed='', msg='', **kw):
        return request.render('bromelia.booking_page', self._base_ctx({
            'booking': self._get_booking(booking_id),
            'confirmed': bool(confirmed),
            'msg': msg,
            'today': fields.Date.today().isoformat(),
        }))

    @http.route('/bookings/<int:booking_id>/pay', type='http', auth='user',
                website=True, methods=['POST'])
    def booking_pay(self, booking_id, payment_method='card', use_wallet='', **kw):
        booking = self._get_booking(booking_id)
        if booking.state != 'draft':
            return request.redirect('/bookings/%s' % booking.id)

        amount = self._booking_amount(booking)
        wallet = self._get_wallet()

        if use_wallet or payment_method == 'wallet':
            if wallet['balance'] <= 0:
                return request.redirect('/bookings/%s?msg=no_wallet' % booking.id)
            used = min(wallet['balance'], amount)
            new_bal = round(wallet['balance'] - used, 2)
            self._set_wallet(new_bal, wallet['note'] if new_bal > 0 else '')
            payment_method = 'wallet' if used >= amount else payment_method

        method = payment_method if payment_method in PAY_METHODS else 'card'
        try:
            booking.write({'state': 'paid', 'payment_method': method})
        except Exception:
            booking.sudo().write({'state': 'paid'})
        return request.redirect('/bookings/%s?confirmed=1' % booking.id)

    @http.route('/bookings/<int:booking_id>/edit-dates', type='http', auth='user',
                website=True, methods=['POST'])
    def booking_edit_dates(self, booking_id, check_in='', check_out='', **kw):
        booking = self._get_booking(booking_id)
        if booking.state == 'cancelled':
            return request.redirect('/bookings/%s' % booking.id)

        try:
            new_in = fields.Date.from_string(check_in)
            new_out = fields.Date.from_string(check_out)
        except Exception:
            new_in = new_out = None

        if not new_in or not new_out or new_out <= new_in or new_in < fields.Date.today():
            return request.redirect('/bookings/%s?msg=bad_dates' % booking.id)

        membership = self._get_membership_status()
        nights = max((new_out - new_in).days, 1)
        vals = {
            'check_in_date': new_in,
            'check_out_date': new_out,
        }
        booking_fields = request.env['estate.booking']._fields
        if 'nights' in booking_fields and not booking_fields['nights'].compute:
            vals['nights'] = nights
        if 'total_amount' in booking_fields and not booking_fields['total_amount'].compute:
            vals['total_amount'] = self._calc_total(nights, booking.property_id.expected_price, membership)

        booking.sudo().write(vals)
        return request.redirect('/bookings/%s?msg=dates_updated' % booking.id)

    @http.route('/bookings/<int:booking_id>/cancel', type='http', auth='user',
                website=True, methods=['POST'])
    def booking_cancel(self, booking_id, **kw):
        booking = self._get_booking(booking_id)
        if booking.state == 'cancelled':
            return request.redirect('/bookings')

        was_paid = (booking.state == 'paid')
        amount = self._booking_amount(booking)

        if hasattr(booking, 'action_cancel'):
            try:
                booking.action_cancel()
            except Exception:
                booking.sudo().write({'state': 'cancelled'})
        else:
            booking.sudo().write({'state': 'cancelled'})

        if was_paid and amount > 0:
            refund = round(amount * 0.5, 2)
            wallet = self._get_wallet()
            prop_name = booking.property_id.name or ('Booking #%s' % booking.id)
            note = "You got %.2f from cancelling %s (50%% refund) — use on a membership or another booking!" % (
                refund, prop_name
            )
            self._set_wallet(wallet['balance'] + refund, note)
            return request.redirect('/bookings?msg=refunded')

        return request.redirect('/bookings?msg=cancelled')

# =========================================================
