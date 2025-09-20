from odoo import models, fields


class AccountPayment(models.Model):
    _inherit = 'account.payment'

    fixed_fund_allocation_id = fields.Many2one(
        'fixed.fund.allocation',
        string='Fund Allocation',
        readonly=True
    )