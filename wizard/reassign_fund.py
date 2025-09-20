import re
from odoo import models, fields, api
from odoo.exceptions import ValidationError


class ReassignFundWizard(models.TransientModel):
    _name = 'reassign.fund.wizard'
    _description = 'Wizard para reasignación de fondos'

    current_balance = fields.Float(string='Saldo Actual', readonly=True)
    amount = fields.Float(string='Monto Adicional', required=True, default=0.0)
    new_balance = fields.Float(string='Nuevo Saldo', compute='_compute_new_balance', readonly=True, store=False)
    comments = fields.Text(string='Motivo de Reasignación')
    journal_id = fields.Many2one('account.journal', string='Journal',required=True)
    btc_payment_method_id = fields.Many2one('account.payment.method.line', string='Payment Method',
                                            domain='[("journal_id","=",journal_id),("payment_type","=","outbound")]', required=True)

    @api.depends('current_balance', 'amount')
    def _compute_new_balance(self):
        for record in self:
            record.new_balance = record.current_balance + record.amount

    @api.model
    def default_get(self, fields):
        res = super(ReassignFundWizard, self).default_get(fields)
        active_model = self.env.context.get('active_model')
        active_id = self.env.context.get('active_id')

        if active_model == 'fixed.fund.allocation' and active_id:
            fund = self.env['fixed.fund.allocation'].browse(active_id)
            res['current_balance'] = fund.balance
        return res

    def action_reassign_fund(self):
        self.ensure_one()
        active_model = self.env.context.get('active_model')
        active_id = self.env.context.get('active_id')

        if active_model == 'fixed.fund.allocation' and active_id:
            fund = self.env['fixed.fund.allocation'].browse(active_id)
            print('intss')
            if self.amount < 0:
                raise ValidationError("El monto adicional debe ser mayor que cero")

            # Calcular el total acumulado de reasignaciones
            total_reasignado = 0.0
            if fund.comments:
                # Buscar el total existente si hay
                match = re.search(r'Total Reasignado: (\d+\.?\d*)', fund.comments)
                if match:
                    total_reasignado = float(match.group(1))

                # Sumar la nueva reasignación
            total_reasignado += self.amount

            # Actualizar el fondo
            new_amount = fund.amount_allocated + self.amount
            fund.write({
                'amount_allocated': new_amount,
                'balance': fund.balance + self.amount,
                'comments': '\n'.join([
                    line for line in (fund.comments or '').split('\n')
                    if not line.startswith('Total Reasignado:')
                ]) + f'\nTotal Reasignado: {total_reasignado}'
            })

            if not fund.journal_out or not fund.journal_fxr:
                raise ValidationError("Journal Out o Journal FxR no encontrado!")

            if new_amount <= 0:
                raise ValidationError("El monto total debe ser mayor que 0!")

            # Crear el pago de reasignación
            payment = self.env['account.payment']
            vals = {
                'branch_id': fund.branch_id.id,
                'is_internal_transfer': True,
                'payment_type': 'outbound',
                'amount': self.amount,
                'date': fields.Date.today(),
                'journal_id': self.journal_id.id,
                'payment_method_line_id':self.btc_payment_method_id.id,
                'destination_journal_id': fund.journal_fxr.id,
                'narration': fund.gloss + " - Reasignación: " + (self.comments or ''),
                'ref': fund.name + "/REA",
            }
            payment_id = payment.create(vals)

            if payment_id:
                payment_id.action_post()
                fund.entry_ids = [(4, payment_id.move_id.id)]
                fund.entry_ids = [(4, payment_id.paired_internal_transfer_payment_id.move_id.id)]
                fund.state = 'allocated'

        return {'type': 'ir.actions.act_window_close'}