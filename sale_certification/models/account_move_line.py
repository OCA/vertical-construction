# Copyright 2025 Binhex <https://www.binhex.cloud>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.fields import Command


class AccountMoveLine(models.Model):
    _inherit = "account.move.line"

    certification_line_ids = fields.Many2many(
        "certification.line",
        "certification_line_invoice_rel",
        "invoice_line_id",
        "certification_line_id",
        string="Certification Lines",
        readonly=True,
        copy=False,
    )
    retention_invoice_line = fields.Many2one(
        comodel_name="account.move.line",
        help="The retention invoice line related to this line.",
        copy=False,
        ondelete="restrict",
    )

    def _copy_data_extend_business_fields(self, values):
        res = super()._copy_data_extend_business_fields(values)
        values["certification_line_ids"] = [
            Command.set(self.certification_line_ids.ids)
        ]
        return res

    def _get_retention_source_lines(self):
        return self.filtered(
            lambda line: line.retention_invoice_line
            and not line.move_id.retention_invoice
        )

    @api.ondelete(at_uninstall=False)
    def _unlink_except_retention_source(self):
        if self._get_retention_source_lines():
            raise UserError(
                _(
                    "To remove a retention, cancel the invoice and invoice "
                    "the certification again without it."
                )
            )

    def _unlink_retention_lines(self):
        """Remove the retention lines that mirror these source lines.

        Retention invoices left without lines are cancelled. A posted
        retention invoice has to be reset to draft first.
        """
        source_lines = self._get_retention_source_lines()
        retention_lines = source_lines.retention_invoice_line
        retention_invoices = retention_lines.move_id
        posted = retention_invoices.filtered(lambda move: move.state == "posted")
        if posted:
            raise UserError(
                _(
                    "Reset these retention invoices to draft first: %(names)s",
                    names=", ".join(posted.mapped("name")),
                )
            )
        source_lines.retention_invoice_line = False
        retention_lines.unlink()
        empty_retention_invoices = retention_invoices.filtered(
            lambda move: move.state == "draft" and not move.invoice_line_ids
        )
        if empty_retention_invoices:
            empty_retention_invoices.button_cancel()

    def find_retention_invoice(self, certification):
        retention_invoice = certification.mapped(
            "order_id.invoice_ids.invoice_line_ids.retention_invoice_line.move_id"
        ).filtered(lambda move: move.state == "draft" and move.retention_invoice)
        if retention_invoice:
            return retention_invoice[0]
        return False

    def create_retention_invoice_line(self, certification):
        self.ensure_one()
        move_id = self.find_retention_invoice(certification)
        if not move_id:
            move_id = self.env["account.move"].create(
                {
                    "move_type": "out_invoice",
                    "company_id": self.move_id.company_id.id,
                    "partner_id": self.move_id.partner_id.id,
                    "currency_id": self.move_id.currency_id.id,
                    "date": fields.Date.context_today(self),
                    "retention_invoice": True,
                }
            )
        retention_vals = {
            "display_type": "product",
            "name": self.name,
            "quantity": 1.0,
            "move_id": move_id.id,
            "price_unit": -1 * self.price_subtotal,
            "retention_invoice_line": self.id,
            "currency_id": move_id.currency_id.id,
        }
        self.retention_invoice_line = self.env["account.move.line"].create(
            retention_vals
        )
        return move_id
