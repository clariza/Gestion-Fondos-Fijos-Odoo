from odoo import models, fields, api, tools

class CombinedFundAllocation(models.Model):
    _name = 'combined.fund.allocation'
    _description = 'Fondos Combinados'
    _auto = False

    name = fields.Char(string='Descripción')
    employee_id = fields.Many2one('hr.employee', string='Empleado')
    original_model = fields.Selection([
        ('fund.allocation', 'Fondos a Rendir'),
        ('fixed.fund.allocation', 'Fondos Fijos')
    ], string='Tipo de Fondo')
    original_id = fields.Integer(string='ID Original')

    def init(self):
        tools.drop_view_if_exists(self.env.cr, 'combined_fund_allocation')
        self.env.cr.execute("""
            CREATE OR REPLACE VIEW combined_fund_allocation AS (
                SELECT
                    fa.id as id,
                    fa.name as name,
                    fa.employee_id as employee_id,
                    'fund.allocation' as original_model,
                    fa.id as original_id
                FROM fund_allocation fa
                WHERE fa.state = 'allocated'
                UNION ALL
                SELECT
                    ffa.id + 1000000 as id,
                    ffa.name as name,
                    ffa.employee_id as employee_id,
                    'fixed.fund.allocation' as original_model,
                    ffa.id as original_id
                FROM fixed_fund_allocation ffa
                WHERE ffa.state = 'allocated'
            )
        """)
