from odoo import models, fields


class EstateGuestCount(models.Model):
    _name = 'estate.guest.count'
    _description = 'Guest Count Option'
    _order = 'value asc'

    name = fields.Char(required=True)
    value = fields.Integer(required=True)