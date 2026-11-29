from datetime import timedelta
from werkzeug.exceptions import NotFound
from odoo import fields, http
from odoo.http import request

PAY_METHODS = ('card', 'debit', 'bank', 'cash')


def _to_int(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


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

    def _render_detail(self, prop, error=None, form=None):
        today = fields.Date.today()
        max_g = prop.max_guests or 4
        return request.render('bromelia.property_detail_page', {
            'prop': prop,
            'amenities': [a.strip() for a in (prop.amenities or '').split('\n') if a.strip()],
            'error': error,
            'form': form or {},
            'today': today.isoformat(),
            'tomorrow': (today + timedelta(days=1)).isoformat(),
            'adult_options': list(range(1, max_g + 1)),
            'child_options': list(range(0, max_g)),
            'small_options': list(range(0, 6)),
            'is_public': self._is_public(),
            'is_fav': prop.id in self._fav_ids(),
        })

    @http.route('/membership', type='http', auth='public', website=True)
    def membership_page(self, **kw):
        Product = request.env['product.template'].sudo()
        weekly = Product.search([
            ('name', '=ilike', "Bromelia's Weekly plan"),
        ], limit=1)
        monthly = Product.search([
            ('name', '=ilike', "Bromelia's Monthly Plan"),
        ], limit=1)
        return request.render('bromelia.membership_plans_page', {
            'weekly_url': '/shop/%s' % weekly.id if weekly else '/shop',
            'monthly_url': '/shop/%s' % monthly.id if monthly else '/shop',
        })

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
        return request.render('bromelia.properties_page', {
            'props': props,
            'fav_ids': self._fav_ids(),
            'q': q, 'guests': guests, 'pets': pets, 'favs': favs,
            'is_public': self._is_public(),
        })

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

        nights = max((check_out - check_in).days, 1)
        rate = float(prop.expected_price or 0.0)
        total_amount = round(nights * rate, 2)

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
        if 'total_amount' in booking_fields and booking_fields['total_amount'].compute and not booking_fields['total_amount'].store:
            pass
        return request.redirect('/bookings/%s' % booking.id)

    @http.route('/bookings', type='http', auth='user', website=True)
    def my_bookings(self, **kw):
        bookings = request.env['estate.booking'].sudo().search(
            [('guest_id', '=', request.env.uid)], order='id desc')
        return request.render('bromelia.bookings_page', {'bookings': bookings})

    @http.route('/bookings/<int:booking_id>', type='http', auth='user', website=True)
    def booking_page(self, booking_id, confirmed='', **kw):
        return request.render('bromelia.booking_page', {
            'booking': self._get_booking(booking_id),
            'confirmed': bool(confirmed),
        })

    @http.route('/bookings/<int:booking_id>/pay', type='http', auth='user',
                website=True, methods=['POST'])
    def booking_pay(self, booking_id, payment_method='card', **kw):
        booking = self._get_booking(booking_id)
        method = payment_method if payment_method in PAY_METHODS else 'card'
        if booking.state == 'draft':
            try:
                booking.write({'state': 'paid', 'payment_method': method})
            except Exception:
                booking.sudo().write({'state': 'paid'})
        return request.redirect('/bookings/%s?confirmed=1' % booking.id)

    @http.route('/bookings/<int:booking_id>/cancel', type='http', auth='user',
                website=True, methods=['POST'])
    def booking_cancel(self, booking_id, **kw):
        booking = self._get_booking(booking_id)
        if booking.state == 'draft':
            booking.action_cancel()
        return request.redirect('/bookings')