# Copyright 2025 Binhex <https://www.binhex.cloud>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo import _, models
from odoo.exceptions import UserError


class SaleAdvancePaymentInv(models.TransientModel):
    _inherit = "sale.advance.payment.inv"

    def _create_invoices(self, sale_orders):
        # Down payments are created from self.sale_order_ids, so filtering
        # sale_orders is not enough to keep certifiable orders out of them.
        certifiable = sale_orders.filtered("is_certifiable")
        if certifiable and (
            self.advance_payment_method != "delivered" or certifiable == sale_orders
        ):
            raise UserError(
                _(
                    "Certifiable orders are invoiced from their certifications: "
                    "%(names)s",
                    names=", ".join(certifiable.mapped("name")),
                )
            )
        return super()._create_invoices(sale_orders - certifiable)
