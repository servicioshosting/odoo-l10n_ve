from odoo import _, api, fields, models
from odoo.exceptions import UserError


class AccountRetentionCreateMissingPaymentsWizard(models.TransientModel):
    _name = "account.retention.create.missing.payments.wizard"
    _description = "Create Missing Retention Payments"

    retention_id = fields.Many2one(
        "account.retention",
        required=True,
        readonly=True,
        ondelete="cascade",
    )
    type_retention = fields.Selection(
        related="retention_id.type_retention",
        readonly=True,
    )
    missing_line_ids = fields.Many2many(
        "account.retention.line",
        string="Lines without payment",
        compute="_compute_missing_line_ids",
        readonly=True,
    )

    @api.depends("retention_id", "retention_id.retention_line_ids.payment_id")
    def _compute_missing_line_ids(self):
        for wizard in self:
            wizard.missing_line_ids = wizard.retention_id.retention_line_ids.filtered(
                lambda line: not line.payment_id
            )

    def action_confirm(self):
        self.ensure_one()
        if not self.missing_line_ids:
            raise UserError(_("All retention lines already have a payment."))
        self.retention_id.create_missing_payments()
        return {"type": "ir.actions.act_window_close"}
