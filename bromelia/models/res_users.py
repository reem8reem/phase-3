from odoo import fields, models


class ResUsers(models.Model):
    _inherit = 'res.users'

    #defines a new fields (role) in the Odoo model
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

    # New database fields for 2FA Authentication
    auth_code = fields.Char(string='Verification Code', copy=False)
    auth_code_expiry = fields.Datetime(string='Code Expiry', copy=False)
    is_bromelia_verified = fields.Boolean(string='Is Verified', default=False)
