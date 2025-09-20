from odoo import models, fields, api
from odoo import exceptions
from odoo.exceptions import UserError, ValidationError
from odoo.tools import html_sanitize

class FixedFundAllocation(models.Model):
    _name = 'fixed.fund.allocation'
    _description = 'Asignación de Fondos Fijos'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = "id desc"

    READONLY_STATES = {
        'allocated': [('readonly', True)],
        'closed': [('readonly', True)],
    }

    name = fields.Char(string='Allocation Code', copy=False, default='New', tracking=True)  # Se quitó _()
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company,
                                 states=READONLY_STATES)
    branch_id = fields.Many2one('company.branches', string='Branch', states=READONLY_STATES)
    employee_id = fields.Many2one('hr.employee', string='Empleado', tracking=True, states=READONLY_STATES)
    employee_code = fields.Char(related='employee_id.identification_id', string='Code')
    project_id = fields.Many2one('project.project', string='Proyecto')
    allocation_date = fields.Date(string='Fecha de Asignación', default=fields.Date.today(), tracking=True,
                                  states=READONLY_STATES)
    amount_allocated = fields.Float(string='Monto Asignado', required=True, tracking=True, states=READONLY_STATES)

    state = fields.Selection([
        ('draft', 'Borrador'),
        ('allocated', 'Asignado'),
        ('closed', 'Cerrado/Bloqueado'),
    ], string='Estado', default='draft', tracking=True)
    gloss = fields.Text(string='Gloss', states=READONLY_STATES)
    comments = fields.Text(string='Comments')
    journal_out = fields.Many2one(
        'account.journal',
        string='Journal Out',
        domain="[('type', 'in', ('bank', 'cash'))]",
        states=READONLY_STATES
    )
    btc_payment_method_id = fields.Many2one('account.payment.method.line', string='Payment Method',
                                            domain='[("journal_id","=",journal_out),("payment_type","=","outbound")]',
                                            states=READONLY_STATES, required=True)
    journal_fxr = fields.Many2one(
        'account.journal',
        string='Journal FxR',
        domain="[('type', 'in', ('bank', 'cash'))]",
        states=READONLY_STATES
    )
    show_surplus = fields.Boolean(compute="_compute_show_options")
    show_missing = fields.Boolean(compute="_compute_show_options")

    account_payment_ids = fields.One2many(
        comodel_name='account.payment',
        inverse_name='fixed_fund_allocation_id',
        string='Pagos',
        copy=False,
        domain=[('state', '=', 'posted')]
    )

    balance = fields.Float(string='Balance', compute='_compute_balance', store=True)
    resigned = fields.Float(string='Rendido', compute='_compute_balance', store=True)

    expense_ids = fields.One2many('hr.expense', 'fixed_fund_id', string='Gastos', domain=[('state', '=', 'done')])
    entry_ids = fields.Many2many(
        'account.move',
        'fund_allocation_move_rel',
        'fund_allocation_id',
        'move_id',
        string='Asientos Contables',
        copy=False,
        domain=[('state', '=', 'posted')],
        index=True
    )
    account_document_number_id = fields.Many2one(
        'account.document.number',
        string='Document Number'
    )

    @api.depends('balance')
    def _compute_show_options(self):
        for rec in self:
            rec.show_surplus = False
            rec.show_missing = False
            if rec.balance > 0:
                rec.show_surplus = True
            elif rec.balance < 0:
                rec.show_missing = True

    @api.depends('balance', 'resigned', 'expense_ids', 'account_payment_ids')
    def _compute_balance(self):
        for rec in self:
            exp_ids = rec.expense_ids.filtered(lambda expense: expense.state in ('done', 'approved'))
            resigned = sum(exp_ids.mapped('total_amount_company'))
            resigned += sum(rec.account_payment_ids.mapped('amount'))
            rec.resigned = resigned if resigned else 0
            rec.balance = rec.amount_allocated - resigned

    def unlink(self):
        for record in self:
            if record.state == 'closed':
                raise exceptions.UserError("No puedes eliminar un registro con estado 'Cerrado'.")
            if len(record.entry_ids) > 0:
                raise exceptions.UserError("No puedes eliminar un registro con asientos publicados.")
        return super(FixedFundAllocation, self).unlink()

    def action_reset_draft(self):
        self.write({'state': 'draft'})

    def action_reject(self):
        self.write({'state': 'rejected'})

    def action_sent_allocated(self):
        self.write({
            'state': 'allocated',
            'balance': self.amount_allocated - self.resigned
        })
        return True

    def action_approve(self):
        self.write({'state': 'allocated'})

    # def action_closed(self):
    #     self.write({'state': 'closed'})
    def action_closed(self):
        """Método para cerrar y bloquear el fondo"""
        for record in self:
            if abs(record.balance) < 0.01:
                record.write({'state': 'closed'})
            else:
                raise UserError("No se puede cerrar el fondo con balance diferente de cero")

    @api.model_create_multi
    def create(self, vals_list):
        default_name = 'New'
        for vals in vals_list:
            if vals.get('name', default_name) == default_name:
                vals['name'] = self.env['ir.sequence'].next_by_code('fixed.fund.allocation') or default_name
        return super(FixedFundAllocation, self).create(vals_list)

    def action_submit(self):
        for rec in self:
            if not rec.journal_out or not rec.journal_fxr:
                raise ValidationError("Journal Out or Destination journal not found!")
            if rec.amount_allocated <= 0:
                raise ValidationError("The amount must be greater than 0!")

            partner = self.employee_id.address_home_id

            payment = self.env['account.payment']
            vals = {
                'branch_id': rec.branch_id.id,
                'is_internal_transfer': True,
                'payment_type': 'outbound',
                'amount': rec.amount_allocated,
                'date': rec.allocation_date,
                'journal_id': rec.journal_out.id,
                'payment_method_line_id': rec.btc_payment_method_id.id,
                'destination_journal_id': rec.journal_fxr.id,
                'narration': rec.gloss,
                'ref': rec.name,
            }
            # Solo agrega partner_id si hay contacto
            if partner:
                vals['partner_id'] = partner.id

            payment_id = payment.create(vals)
            if payment_id:
                payment_id.action_post()
                payment_id.move_id.account_document_number_id = rec.account_document_number_id.id
                payment_id.move_id.onchange_account_document_number_id()
                rec.entry_ids = [(4, payment_id.move_id.id)]

                # Agregamos el valor al campo glosa.
                narration = html_sanitize(rec.gloss, sanitize_tags=True, sanitize_attributes=True, sanitize_style=True,
                                          strip_classes=True)
                payment_id.paired_internal_transfer_payment_id.narration = narration
                payment_id.paired_internal_transfer_payment_id.account_document_number_id = rec.account_document_number_id.id
                payment_id.paired_internal_transfer_payment_id.move_id.onchange_account_document_number_id()

                rec.entry_ids = [(4, payment_id.paired_internal_transfer_payment_id.move_id.id)]
                rec.state = 'allocated'
                rec.balance = rec.amount_allocated

    def action_sobrante_fixed(self):
        self.ensure_one()

        context = {
            'default_fixed_fund_id': self.id,
            'default_amount': abs(self.balance),
            'default_gloss': self.gloss or '',
            'default_branch_id': self.branch_id.id,
            'default_is_surplus': self._context.get('surplus', False),
            'default_is_missing': self._context.get('missing', False),
        }

        if self._context.get('surplus'):
            context.update({
                'default_journal_origin': self.journal_fxr.id,
                'default_journal_destination': self.journal_out.id,
                'title': "Registrar Sobrante",
            })
        elif self._context.get('missing'):
            context.update({
                'default_journal_origin': self.journal_out.id,
                'default_journal_destination': self.journal_fxr.id,
                'title': "Registrar Faltante",
            })

        view_id = self.env.ref('fund_management_copelme.view_petty_cash_operation_fixed_form').id
        return {
            'name': context.get('title', 'Operación de Fondo Fijo'),
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'view_id': view_id,
            'res_model': 'petty.cash.operations.fixed',
            'target': 'new',
            'context': context,
        }

    def action_open_reassign_wizard(self):
        return {
            'name': 'Reasignar Fondo',
            'type': 'ir.actions.act_window',
            'res_model': 'reassign.fund.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_amount': self.balance,
                'active_model': self._name,
                'active_id': self.id,
            }
        }

    def action_unlock(self):
        """Método para desbloquear el fondo """
        self.ensure_one()
        if self.env.user.has_group('your_module.group_fund_manager'):
            self.write({'state': 'allocated'})
        else:
            raise UserError("No tienes permisos para desbloquear fondos")