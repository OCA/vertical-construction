# Copyright 2026 Binhex <https://www.binhex.cloud>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import _, models
from odoo.exceptions import UserError


class AccountMoveReversal(models.TransientModel):
    _inherit = "account.move.reversal"

    def reverse_moves(self, is_modify=False):
        # The new invoice would copy the retention line, while reversing
        # removes it from the retention invoice.
        if is_modify and self.move_ids.invoice_line_ids._get_retention_source_lines():
            raise UserError(
                _(
                    "Invoices with a retention cannot be modified. Reverse "
                    "them and invoice the certification again."
                )
            )
        return super().reverse_moves(is_modify=is_modify)
