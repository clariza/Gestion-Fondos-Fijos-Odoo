from odoo import models, fields, api, _

class HrExpense(models.Model):
    _inherit = "hr.expense"

    fund_id = fields.Many2one('fund.allocation', string="Fondos a Rendir", invisible=True)
    fixed_fund_id = fields.Many2one('fixed.fund.allocation', string="Fondos Fijos", invisible=True)

    combined_fund_id = fields.Many2one('combined.fund.allocation', string="Asignación de Fondos")

    @api.onchange('combined_fund_id')
    def _onchange_combined_fund_id(self):
        for expense in self:
            if expense.combined_fund_id:
                if expense.combined_fund_id.original_model == 'fund.allocation':
                    expense.fund_id = expense.combined_fund_id.original_id
                    expense.fixed_fund_id = False
                elif expense.combined_fund_id.original_model == 'fixed.fund.allocation':
                    expense.fixed_fund_id = expense.combined_fund_id.original_id
                    expense.fund_id = False
            else:
                expense.fund_id = False
                expense.fixed_fund_id = False
