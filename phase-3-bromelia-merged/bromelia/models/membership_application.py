from odoo import models, fields


class MembershipApplication(models.Model):
    _name = "bromelia.membership.application"
    _description = "Membership Application"

    applicant_name = fields.Char(string="Applicant Name", required=True)

    email = fields.Char(string="Email", required=True)

    phone = fields.Char(string="Phone Number")

    address = fields.Char(string="Address", required=True)

    plan_type = fields.Selection(
        [
            ("weekly", "Weekly Plan"),
            ("monthly", "Monthly Plan"),
        ],
        string="Membership Plan",
        required=True,
        default="weekly"
    )

    application_date = fields.Date(
        string="Application Date",
        default=fields.Date.today
    )

    state = fields.Selection(
        [
            ("pending", "Pending"),
            ("approved", "Approved"),
            ("rejected", "Rejected"),
        ],
        string="Status",
        default="pending",
        required=True
    )

