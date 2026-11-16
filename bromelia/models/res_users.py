from odoo import fields, models


class ResUsers(models.Model):
    _inherit = 'res.users'

    bromelia_role = fields.Selection(
        [
            ('guest', 'Guest'),
            ('staff', 'Staff'),
            ('owner', 'Owner'),
        ],
        string='Bromelia Role',
        default='guest',
        required=True
    )
