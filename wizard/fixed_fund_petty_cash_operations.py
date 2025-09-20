# -*- coding: utf-8 -*-
import logging

from odoo import models, fields, api
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class FixedFundPettyCashOperations(models.TransientModel):
    _name = "fixed.fund.petty.cash.operations"
    _description = "Fixed Fund Petty Cash Operations"

    def _get_operation_journal_domain(self):
        return [('type', 'in', ('bank', 'cash'))]

    # petty_request_id = fields.Many2one('petty.cash.request', 'Petty Cash Request', copy=False)
    fund_id = fields.Many2one('fixed.fund.allocation')
    fund_name = fields.Char(related='fund_id.name')
    # requester_partner_id = fields.Many2one('res.partner', related='petty_request_id.requester_partner_id')
    # operation_account_id = fields.Many2one('account.account', 'Operation Account', default=lambda self : self.env.company.account_journal_suspense_account_id)
    # operation_journal_id = fields.Many2one('account.journal', 'Operation Journal', domain=_get_operation_journal_domain)
    journal_origin = fields.Many2one('account.journal',string='Journal Origin', domain=_get_operation_journal_domain)
    journal_destination = fields.Many2one('account.journal',string='Journal Destination', domain=_get_operation_journal_domain)
    account_origin_id = fields.Many2one('account.account', string='Account Origin',
                                 index=True, ondelete='restrict', check_company=True,
                                 domain=[('deprecated', '=', False), ('account_type', '=', 'liability_payable')])
    branch_id = fields.Many2one('company.branches', string='Branch')
    date = fields.Date(string='Date', default=fields.Date.today())
    amount = fields.Float('Amount', required=True)
    gloss = fields.Text(string='Gloss')
    is_surplus = fields.Boolean(default=False)
    is_missing = fields.Boolean(default=False)

    def action_generate_moves(self):
        if self.amount <= 0:
            return

        if self.is_surplus:
            print("is_surplus:", self.is_surplus)
            payment = self.env['account.payment']
            vals = {
                'branch_id': self.branch_id.id if self.branch_id else False,
                'is_internal_transfer': True,
                'payment_type': 'outbound',
                'amount': self.amount,
                'date': self.date,
                'journal_id': self.journal_origin.id,
                'destination_journal_id': self.journal_destination.id,
                'narration': self.gloss,
                'ref': self.fund_name,
            }
            payment_id = payment.create(vals)
            if payment_id:
                payment_id.action_post()
                print("creado pago 1: " + str(payment_id.id))
                self.fund_id.entry_ids = [(4, payment_id.move_id.id)]
                print("creado pago 2: " + str(payment_id.paired_internal_transfer_payment_id.id))
                self.fund_id.entry_ids = [(4, payment_id.paired_internal_transfer_payment_id.move_id.id)]
                print("is_surplus:::", self.is_surplus)
                if self.is_surplus:
                    self.fund_id.surplus = self.fund_id.surplus + self.amount
                    self.fund_id.balance = self.fund_id.surplus - self.amount
                    self.fund_id.state = "closed"

                # if self.is_missing:
                #     self.fund_id.missing +=  self.amount
                #     self.fund_id.balance +=  self.amount
        # if self.is_missing:
            # move_line_vals = []
            # # for a in ABCD:
            # line_credit = (0, 0,
            #               {
            #                   'partner_id': self.fund_id.employee_id.address_home_id.id if self.fund_id.employee_id.address_home_id else False,
            #                   'name': self.gloss + ' - ' + self.fund_name,
            #                   'account_id': self.account_origin_id.id,
            #                   'balance': -self.amount,
            #                   # 'amount_currency': a.product_id.uom_id.id
            #                   # 'currency_id': a.product_id.uom_id.id
            #               })
            # line_debit = (0, 0,
            #         {
            #             'partner_id': self.fund_id.employee_id.address_home_id.id if self.fund_id.employee_id.address_home_id else False,
            #             'name': self.gloss + ' - ' + self.fund_name,
            #             'account_id': self.journal_destination.default_account_id.id,
            #             'balance': self.amount,
            #             # 'amount_currency': a.product_id.uom_id.id
            #             # 'currency_id': a.product_id.uom_id.id
            #         })
            #
            # move_line_vals.append(line_debit)
            # move_line_vals.append(line_credit)
            # # insert necessary values to this list move_line_vals
            # # here given fields inside the dictionary are sample
            # move_vals = {
            #     'branch_id': self.branch_id.id if self.branch_id else False,
            #     "date": self.date,
            #     "journal_id": self.journal_destination.id,
            #     "ref": self.fund_name,
            #     'narration': self.gloss,
            #     # "company_id": payment.company_id.id,
            #     # "name": str(payment.name),
            #     # "state": "posted",
            #     #'payment_id': payment_id.id,
            #     "line_ids": move_line_vals,
            # }
            # move_id = self.env['account.move'].create(move_vals)
            # move_id.action_post()
            # self.fund_id.entry_ids = [(4, move_id.id)]
            # payment = self.env['account.payment']
            # vals = {
            #     'branch_id': self.branch_id.id if self.branch_id else False,
            #     'is_internal_transfer': True,
            #     'payment_type': 'outbound',
            #     'amount': self.amount,
            #     'date': self.date,
            #     'journal_id': self.journal_origin.id,
            #     'destination_journal_id': self.journal_destination.id,
            #     'narration': self.gloss,
            #     'ref': self.fund_name,
            #     # 'move_id': move_id.id,
            # }
            # payment_id = payment.create(vals)
            # if payment_id:
            #     payment_id.action_post()
            #     print("creado pago 1: " + str(payment_id.id))
            #     self.fund_id.entry_ids = [(4, payment_id.move_id.id)]
            #     print("creado pago 2: " + str(payment_id.paired_internal_transfer_payment_id.id))
            #     self.fund_id.entry_ids = [(4, payment_id.paired_internal_transfer_payment_id.move_id.id)]
            # payment_id.write({
            #     'move_id': [(5, 0, 0)],
            # })
            # payment_id.write({
            #     'move_id': [(4, move_id.id)]
            # })
            # if self.is_missing:
            #     self.fund_id.missing += self.amount
            #     self.fund_id.balance += self.amount
            # print("creado pago 3: " + str(move_vals))


