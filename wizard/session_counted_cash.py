# -*- coding: utf-8 -*-
from odoo import _, api, fields, models


class SessionCountedCash(models.TransientModel):
    """Counted cash typed wrong at closing (forgotten, left at 0, or a typo): set the real amount."""
    _name = 'ecc.session.counted.cash'
    _description = 'Correct Counted Cash'

    session_id = fields.Many2one('pos.session', string='Session', required=True, readonly=True)
    company_id = fields.Many2one(related='session_id.company_id')
    currency_id = fields.Many2one(related='session_id.currency_id')
    expected = fields.Monetary(related='session_id.cash_register_balance_end', string='Expected Cash')
    counted_before = fields.Monetary('Counted at Closing', compute='_compute_preview', currency_field='currency_id')
    difference_before = fields.Monetary('Difference Now', compute='_compute_preview', currency_field='currency_id')
    counted = fields.Monetary('Real Counted Cash', required=True, currency_field='currency_id',
                              help='The cash that was really in the drawer when the session closed.')
    difference_after = fields.Monetary('Difference After', compute='_compute_preview', currency_field='currency_id')
    name = fields.Char('Reason', required=True, help='e.g. "The cashier forgot to type the counted cash".')
    next_session_warning = fields.Char(compute='_compute_preview')

    @api.model
    def default_get(self, fields_list):
        values = super().default_get(fields_list)
        session = self.env['pos.session'].browse(values.get('session_id'))
        if session and 'counted' in fields_list and 'counted' not in values:
            values['counted'] = session.cash_register_balance_end   # the usual case: the drawer was right
        if session and 'name' in fields_list and not values.get('name') \
                and session.currency_id.is_zero(session.cash_register_balance_end_real):
            values['name'] = _('The cashier forgot to type the counted cash')
        return values

    @api.depends('session_id', 'counted')
    def _compute_preview(self):
        for wizard in self:
            session = wizard.session_id
            wizard.counted_before = session.cash_register_balance_end_real
            wizard.difference_before = session.cash_register_difference
            wizard.difference_after = (wizard.counted or 0.0) - session.cash_register_balance_end
            following = session._ecc_next_session() if session else session
            wizard.next_session_warning = _(
                'The next session %(name)s opened with %(cash)s: its opening is not changed. Check its opening '
                'difference after this correction.',
                name=following.name, cash=session.currency_id.format(following.cash_register_balance_start),
            ) if following else False

    def action_confirm(self):
        self.ensure_one()
        self.session_id._ecc_correct_counted_cash(self.counted, self.name)
        return {'type': 'ir.actions.client', 'tag': 'soft_reload'}
