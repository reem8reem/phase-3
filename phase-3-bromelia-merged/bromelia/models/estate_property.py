import base64
import logging

from odoo import api, models, fields
from odoo.tools import file_open

_logger = logging.getLogger(__name__)


class EstateProperty(models.Model):
    _name = "estate.property"
    _description = "Real Estate Properties"

    name = fields.Char(required=True)
    description = fields.Text()
    bedrooms = fields.Integer(default=1)
    living_area = fields.Integer()
    has_garden = fields.Boolean(string="Garden")
    garden_area = fields.Integer()
    expected_price = fields.Float(string="Price / Night (AED)")
    selling_price = fields.Float(readonly=True)
    total_area = fields.Integer(compute="_compute_total_area")
    property_type_id = fields.Many2one("estate.property.type")
    buyer_id = fields.Many2one("res.partner")
    salesperson_id = fields.Many2one("res.users", string="Host")
    tag_ids = fields.Many2many("estate.property.tag")

    # Website & Booking fields
    city = fields.Char(string="City", default="Dubai")
    country_name = fields.Char(string="Country", default="United Arab Emirates")
    max_guests = fields.Integer(string="Max Guests", default=4)
    pets_allowed = fields.Boolean(string="Pets Allowed", default=True)
    washing_machine = fields.Boolean(string="Washing Machine", default=True)
    amenities = fields.Text(string="Highlights & Amenities")
    host_bio = fields.Text(string="About the Host", default="Verified Bromelia by Vanda property host.")

    favorite_user_ids = fields.Many2many("res.users", string="Favorited By")
    is_favorite = fields.Boolean(compute="_compute_is_favorite")

    image_1920 = fields.Image("Primary Photo")
    image_secondary = fields.Image("Secondary Photo")
    image_tertiary = fields.Image("Tertiary Photo")

    @api.depends("living_area", "garden_area")
    def _compute_total_area(self):
        for record in self:
            record.total_area = record.living_area + record.garden_area

    @api.depends("favorite_user_ids")
    @api.depends_context("uid")
    def _compute_is_favorite(self):
        for record in self:
            record.is_favorite = self.env.user in record.favorite_user_ids

    def action_toggle_favorite(self):
        for record in self:
            if self.env.user in record.favorite_user_ids:
                record.favorite_user_ids = [(3, self.env.uid)]
            else:
                record.favorite_user_ids = [(4, self.env.uid)]
        return True

    def action_toggle_favorite_for(self, user_id):
        for record in self:
            if user_id in record.favorite_user_ids.ids:
                record.favorite_user_ids = [(3, user_id)]
            else:
                record.favorite_user_ids = [(4, user_id)]
        return True

    @api.model
    def _load_demo_images(self):
        mapping = {
            'property_azure_horizon_villa': 'azure',
            'property_aspen_mountain_lodge': 'lodge',
            'property_miami_beach_condo': 'condo',
            'property_chicago_loft': 'loft',
            'property_sharjah_apartment': 'corniche',
        }
        fields_map = (('image_1920', 1), ('image_secondary', 2), ('image_tertiary', 3))
        for xmlid, prefix in mapping.items():
            record = self.env.ref('bromelia.' + xmlid, raise_if_not_found=False)
            if not record:
                _logger.warning("Bromelia: property %s not found", xmlid)
                continue
            vals = {}
            for field_name, number in fields_map:
                path = f'bromelia/static/src/img/{prefix}_{number}.jpg'
                try:
                    with file_open(path, 'rb') as f:
                        vals[field_name] = base64.b64encode(f.read())
                except (FileNotFoundError, OSError):
                    _logger.warning("Bromelia: image file NOT FOUND: %s", path)
            if vals:
                record.write(vals)

    def action_create_booking(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Book Property',
            'res_model': 'estate.booking',
            'view_mode': 'form',
            'target': 'current',
            'context': {'default_property_id': self.id},
        }