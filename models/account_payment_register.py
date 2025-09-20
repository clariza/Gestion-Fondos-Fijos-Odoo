from odoo import api, models, fields
from odoo.exceptions import ValidationError

class AccountPaymentRegister(models.TransientModel):
    _inherit = 'account.payment.register'

    # fund_allocation_id = fields.Many2one(
    #     'fund.allocation',
    #     string='Fund Allocation',
    #     invisible=True
    # )
    fixed_fund_allocation_id = fields.Many2one(
        'fixed.fund.allocation',
        string='Fixed Fund Allocation',
        domain=[]
    )
    combined_fund_id = fields.Many2one(
        'combined.fund.allocation',
        string='Gestion de fondos',
        options="{'no_create': True, 'no_open': True}"
    )
    employee_id = fields.Many2one(
        'hr.employee',
        string='Employee',
        compute='_compute_employee_id',
        store=False
    )

    # @api.onchange('fixed_fund_allocation_id')
    # def _onchange_fixed_fund_allocation(self):
    #     user = self.env.user
    #     employee = self.env['hr.employee'].search([('user_id', '=', user.id)], limit=1)
    #     if employee:
    #         return {
    #             'domain': {
    #                 'fixed_fund_allocation_id': [('employee_id', '=', employee.id), ('state', '=', 'allocated')]
    #             }
    #         }
    #     else:
    #         return {
    #             'domain': {
    #                 'fixed_fund_allocation_id': [('id', '=', False)]
    #             }
    #         }

    def _create_payments(self):
        payments = super()._create_payments()
        # if self.combined_fund_id:
        # Determinar si es un fondo fijo o a rendir basado en el original_model
        # if self.combined_fund_id.original_model == 'fixed.fund.allocation':
        if self.fixed_fund_allocation_id:
            payments.write({
                'fixed_fund_allocation_id': self.fixed_fund_allocation_id.id
            })
            # Actualizar el balance del fondo fijo
            fixed_fund = self.env['fixed.fund.allocation'].browse(self.fixed_fund_allocation_id.id)
            fixed_fund.write({
                'balance': fixed_fund.balance - self.amount
            })
            # elif self.combined_fund_id.original_model == 'fund.allocation':
            #     payments.write({
            #         'fund_allocation_id': self.combined_fund_id.original_id
            #     })
        return payments

    # def _create_payments(self):
    #     payments = super()._create_payments()
    #     if self.combined_fund_id:
    #         # Determinar si es un fondo fijo o a rendir basado en el original_model
    #         if self.combined_fund_id.original_model == 'fixed.fund.allocation':
    #             payments.write({
    #                 'fixed_fund_allocation_id': self.combined_fund_id.original_id
    #             })
    #             # Actualizar el balance del fondo fijo
    #             fixed_fund = self.env['fixed.fund.allocation'].browse(self.combined_fund_id.original_id)
    #             fixed_fund.write({
    #                 'balance': fixed_fund.balance - self.amount
    #             })
    #         elif self.combined_fund_id.original_model == 'fund.allocation':
    #             payments.write({
    #                 'fund_allocation_id': self.combined_fund_id.original_id
    #             })
    #     return payments

    @api.depends('partner_id')
    def _compute_employee_id(self):
        for record in self:
            if record.partner_id:
                employee = self.env['hr.employee'].search(
                    [('address_home_id', '=', record.partner_id.id)], limit=1)
                record.employee_id = employee.id if employee else False
            else:
                record.employee_id = False