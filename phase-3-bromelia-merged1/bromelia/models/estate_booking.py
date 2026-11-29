from datetime import timedelta

from odoo import models, fields, api
from odoo.exceptions import ValidationError

MEMBERSHIP_PLANS = (
    "Bromelia's Weekly plan",
    "Bromelia's Monthly Plan",
)
MEMBER_DISCOUNT = 0.25


class EstateBooking(models.Model):
    _name = 'estate.booking'
    _description = 'Estate Booking'

    guest_id = fields.Many2one('res.users', string='Guest', default=lambda self: self.env.user, required=True)
    property_id = fields.Many2one('estate.property', string='Property', required=True)

    # Read-only "City, Country"
    location = fields.Char(string='Where to?', compute='_compute_location', store=True, readonly=True)

    price_per_night = fields.Float(string='Price / Night (AED)', related='property_id.expected_price', store=True, readonly=True)
    property_city = fields.Char(string='City', related='property_id.city', readonly=True)
    property_bedrooms = fields.Integer(string='Bedrooms', related='property_id.bedrooms', readonly=True)
    property_max_guests = fields.Integer(string='Max Guests', related='property_id.max_guests', readonly=True)
    property_amenities = fields.Text(string='Highlights', related='property_id.amenities', readonly=True)
    property_pets_allowed = fields.Boolean(related='property_id.pets_allowed', readonly=True)
    property_image = fields.Image(related='property_id.image_1920', readonly=True)

    check_in_date = fields.Date(string='Check In Date', required=True, default=fields.Date.today)
    check_in_time = fields.Float(string='Check-in Time', default=15.0)
    check_out_date = fields.Date(
        string='Check Out Date', required=True,
        default=lambda self: fields.Date.today() + timedelta(days=1))
    check_out_time = fields.Float(string='Check-out Time', default=11.0)

    def _default_count(self, value):
        return self.env['estate.guest.count'].search([('value', '=', value)], limit=1)

    adults_id = fields.Many2one('estate.guest.count', string='Adults', required=True,
                                default=lambda self: self._default_count(1))
    children_id = fields.Many2one('estate.guest.count', string='Children', required=True,
                                  default=lambda self: self._default_count(0))
    adults_value = fields.Integer(string='Adults count', related='adults_id.value')
    children_value = fields.Integer(string='Children count', related='children_id.value')

    SMALL_SELECTION = [(str(i), str(i)) for i in range(6)]
    infants = fields.Selection(SMALL_SELECTION, string='Infants', default='0', required=True)
    pets = fields.Selection(SMALL_SELECTION, string='Pets', default='0', required=True)

    nights = fields.Integer(string='Nights', compute='_compute_nights', store=True)
    total_amount = fields.Float(string='Total (AED)', compute='_compute_total_amount', store=True)

    state = fields.Selection([
        ('draft', 'Draft'),
        ('paid', 'Paid'),
        ('cancelled', 'Cancelled')
    ], string='Status', default='draft')

    payment_method = fields.Selection([
        ('card', 'Credit / Debit Card'),
        ('bank', 'Bank Transfer'),
        ('cash', 'Pay at Property (Cash)')
    ], string='Payment Method', readonly=True)

    @api.depends('property_id.city', 'property_id.country_name', 'property_id.name')
    def _compute_location(self):
        for record in self:
            parts = [record.property_id.city, record.property_id.country_name]
            record.location = ', '.join(p for p in parts if p) or record.property_id.name or ''

    @api.depends('property_id.name', 'check_in_date')
    def _compute_display_name(self):
        for record in self:
            name = record.property_id.name or 'New Booking'
            if record.check_in_date:
                name = f"{name} ({record.check_in_date})"
            record.display_name = name

    @api.onchange('property_id')
    def _onchange_property_id(self):
        self.adults_id = self._default_count(1)
        self.children_id = self._default_count(0)
        self.pets = '0'

    @api.onchange('adults_id')
    def _onchange_adults_id(self):
        if self.property_max_guests and self.adults_value + self.children_value > self.property_max_guests:
            self.children_id = self._default_count(0)

    # Instant popup the moment the dates are wrong
    @api.onchange('check_in_date', 'check_out_date')
    def _onchange_dates_warning(self):
        if self.check_in_date and self.check_out_date and self.check_out_date <= self.check_in_date:
            return {
                'warning': {
                    'title': "Oops! 😬",
                    'message': "Check-out date can't be before (or the same as) the check-in date. "
                               "Please pick a check-out date after your check-in.",
                }
            }

    @api.depends('check_in_date', 'check_out_date')
    def _compute_nights(self):
        for record in self:
            if record.check_in_date and record.check_out_date:
                delta = record.check_out_date - record.check_in_date
                record.nights = max(delta.days, 0)
            else:
                record.nights = 0

    def _has_active_membership(self, user):
        if not user or user._is_public() or not user.partner_id:
            return False
        if 'sale.order.line' not in self.env:
            return False
        try:
            line = self.env['sale.order.line'].sudo().search([
                ('order_id.partner_id', '=', user.partner_id.id),
                ('order_id.state', 'in', ['sale', 'done']),
                ('product_template_id.name', 'in', list(MEMBERSHIP_PLANS)),
            ], order='id desc', limit=1)
        except KeyError:
            return False
        if not line:
            return False
        is_monthly = 'monthly' in (line.product_template_id.name or '').lower()
        duration_days = 30 if is_monthly else 7
        order_dt = line.order_id.date_order or line.create_date
        start_date = fields.Date.to_date(order_dt) or fields.Date.today()
        end_date = start_date + timedelta(days=duration_days)
        return (end_date - fields.Date.today()).days > 0

    @api.depends('nights', 'price_per_night', 'guest_id')
    def _compute_total_amount(self):
        for record in self:
            amount = record.nights * record.price_per_night
            if self._has_active_membership(record.guest_id):
                amount = amount * (1.0 - MEMBER_DISCOUNT)
            record.total_amount = round(amount, 2)

    @api.constrains('check_in_date', 'check_out_date')
    def _check_dates(self):
        for record in self:
            if record.check_in_date and record.check_out_date:
                if record.check_out_date <= record.check_in_date:
                    raise ValidationError(
                        "Oops! Check-out date can't be before (or the same as) the check-in date.")

    @api.constrains('adults_id', 'children_id', 'property_id', 'pets')
    def _check_guests(self):
        for record in self:
            prop = record.property_id
            if not prop:
                continue
            total = record.adults_value + record.children_value
            if prop.max_guests and total > prop.max_guests:
                raise ValidationError(
                    f"{prop.name} allows a maximum of {prop.max_guests} guests (you selected {total}).")
            if int(record.pets) > 0 and not prop.pets_allowed:
                raise ValidationError("This property does not allow pets.")

    def action_pay(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Complete Payment',
            'res_model': 'estate.booking.pay',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_booking_id': self.id}
        }

    def action_cancel(self):
        for record in self:
            record.state = 'cancelled'


class EstateBookingPay(models.TransientModel):
    _name = 'estate.booking.pay'
    _description = 'Booking Payment Wizard'

    booking_id = fields.Many2one('estate.booking', string='Booking', required=True)
    property_id = fields.Many2one(related='booking_id.property_id', readonly=True)
    check_in_date = fields.Date(related='booking_id.check_in_date', readonly=True)
    check_out_date = fields.Date(related='booking_id.check_out_date', readonly=True)
    nights = fields.Integer(related='booking_id.nights', readonly=True)
    total_amount = fields.Float(related='booking_id.total_amount', readonly=True)

    payment_method = fields.Selection([
        ('card', 'Credit / Debit Card'),
        ('bank', 'Bank Transfer'),
        ('cash', 'Pay at Property (Cash)')
    ], string='Payment Method', default='card', required=True)

    def action_confirm(self):
        self.ensure_one()
        self.booking_id.write({
            'state': 'paid',
            'payment_method': self.payment_method,
        })
        return {'type': 'ir.actions.act_window_close'}