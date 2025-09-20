# -*- coding: utf-8 -*-
import logging
from odoo import models, fields, api
from odoo.exceptions import UserError

class PettyCashOperationsFixed(models.TransientModel):
    _name = "petty.cash.operations.fixed"
    _description = "Petty Cash Operations"

    def _get_operation_journal_domain(self):
        return [('type', 'in', ('bank', 'cash'))]

    fixed_fund_id = fields.Many2one(
        'fixed.fund.allocation',
        string='Fondo Fijo',
        required=True
    )
    fund_name = fields.Char(
        related='fixed_fund_id.name',
        string='Código de Fondo',
        readonly=True
    )
    journal_origin = fields.Many2one(
        'account.journal',
        string='Diario Origen',
        domain=_get_operation_journal_domain,
        required=True
    )
    journal_destination = fields.Many2one(
        'account.journal',
        string='Diario Destino',
        domain=_get_operation_journal_domain,
        required=True
    )
    account_origin_id = fields.Many2one(
        'account.account',
        string='Cuenta Origen',
        index=True,
        ondelete='restrict',
        check_company=True,
        domain=[('deprecated', '=', False), ('account_type', '=', 'liability_payable')]
    )
    branch_id = fields.Many2one(
        'company.branches',
        string='Sucursal'
    )
    date = fields.Date(
        string='Fecha',
        default=fields.Date.today(),
        required=True
    )
    amount = fields.Float(
        string='Monto',
        required=True
    )
    gloss = fields.Text(string='Glosa')
    is_surplus = fields.Boolean(string='Es Sobrante')
    is_missing = fields.Boolean(string='Es Faltante')

    @api.model
    def default_get(self, fields):
        res = super(PettyCashOperationsFixed, self).default_get(fields)
        context = self._context

        if context.get('default_fixed_fund_id'):
            fund = self.env['fixed.fund.allocation'].browse(context['default_fixed_fund_id'])
            res.update({
                'fixed_fund_id': fund.id,
                'fund_name': fund.name,
                'branch_id': fund.branch_id.id,
                'gloss': fund.gloss,
                'amount': abs(fund.balance),
            })

        return res

    def action_generate_moves_fixed(self):
        self.ensure_one()
        if self.amount <= 0:
            raise UserError("El monto debe ser mayor que cero")
        if not self.fixed_fund_id:
            raise UserError("No se ha especificado un fondo fijo válido")

        # Crear el pago de transferencia interna
        payment_vals = {
            'branch_id': self.branch_id.id if self.branch_id else False,
            'is_internal_transfer': True,
            'payment_type': 'outbound',
            'amount': self.amount,
            'date': self.date,
            'journal_id': self.journal_origin.id,
            'destination_journal_id': self.journal_destination.id,
            'narration': self.gloss or '',
            'ref': f"{self.fund_name} - {'SOBRANTE' if self.is_surplus else 'FALTANTE'}",
        }

        try:
            payment = self.env['account.payment'].create(payment_vals)
            payment.action_post()

            if not payment.move_id or not payment.paired_internal_transfer_payment_id:
                raise UserError("No se generaron correctamente ambos asientos contables")

            move_origin = payment.move_id
            move_destination = payment.paired_internal_transfer_payment_id.move_id

            # Registrar ambos asientos
            self.fixed_fund_id.write({
                'entry_ids': [(4, move_origin.id), (4, move_destination.id)],
                'account_payment_ids': [(4, payment.id)]
            })

            # Calcular nuevos valores
            new_resigned = self.fixed_fund_id.resigned + self.amount
            new_balance = self.fixed_fund_id.amount_allocated - new_resigned

            update_vals = {
                'resigned': new_resigned,
                'balance': new_balance,
                'state': 'closed'  # Cambiar directamente a estado cerrado
            }

            # Actualizar el fondo fijo
            self.fixed_fund_id.write(update_vals)

            return {
                'type': 'ir.actions.act_window',
                'res_model': 'fixed.fund.allocation',
                'view_mode': 'form',
                'res_id': self.fixed_fund_id.id,
                'target': 'current',
                'views': [[False, 'form']],
                'context': {'create': False}
            }

        except Exception as e:
            if 'payment' in locals() and payment.exists():
                if payment.state != 'draft':
                    payment.action_draft()
                payment.unlink()
            #raise UserError(_("Error al generar los asientos contables: %s") % str(e))