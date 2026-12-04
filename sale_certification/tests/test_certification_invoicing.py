# Copyright 2026 Binhex <https://www.binhex.cloud>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.exceptions import UserError
from odoo.fields import Command
from odoo.tests import new_test_user, tagged

from odoo.addons.sale.tests.common import SaleCommon


@tagged("post_install", "-at_install")
class TestCertificationInvoicing(SaleCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user_salesman = new_test_user(
            cls.env,
            login="cert_salesman",
            groups="sales_team.group_sale_salesman,account.group_account_invoice",
        )
        cls.user_sales_only = new_test_user(
            cls.env,
            login="cert_sales_only",
            groups="sales_team.group_sale_salesman",
        )
        cls.eur = cls.env.ref("base.EUR")
        cls.eur.active = True
        cls.eur.rate_ids.unlink()
        cls.env["res.currency.rate"].create(
            {
                "name": "2000-01-01",
                "rate": 2.0,
                "currency_id": cls.eur.id,
                "company_id": cls.env.company.id,
            }
        )
        cls.eur_pricelist = cls.env["product.pricelist"].create(
            {"name": "EUR pricelist", "currency_id": cls.eur.id}
        )

    def _create_order(self, pricelist=None, user=None):
        user = user or self.user_salesman
        values = {
            "partner_id": self.partner.id,
            "user_id": user.id,
            "is_certifiable": True,
            "order_line": [
                Command.create(
                    {
                        "product_id": self.consumable_product.id,
                        "product_uom_qty": 10.0,
                        "price_unit": 100.0,
                    }
                ),
            ],
        }
        if pricelist:
            values["pricelist_id"] = pricelist.id
        order = self.env["sale.order"].create(values)
        order.action_confirm()
        return order.with_user(user)

    def _certify(self, order):
        previous = order.certification_ids
        self.env["certification.wizard"].with_user(order.env.user).create(
            {"sale_order_ids": [Command.set(order.ids)]}
        ).create_certifications()
        certification = order.certification_ids - previous
        certification.button_confirm()
        return certification

    def _certify_quantity(self, order, quantity):
        certification = self._certify(order)
        certification.button_back2draft()
        certification.certification_line_ids.quantity = quantity
        certification.button_confirm()
        return certification

    def _invoice(self, certification, retention_percentage=0.0):
        values = {"order_certification_ids": [Command.set(certification.ids)]}
        if retention_percentage:
            values.update(
                {
                    "retention_monies": True,
                    "retention_type": "percentage",
                    "retention_percentage": retention_percentage,
                }
            )
        self.env["certification.invoice.wizard"].with_user(
            certification.env.user
        ).create(values).create_invoices()
        return certification.invoice_ids

    def test_invoiced_certification_cannot_be_reset_or_cancelled(self):
        order = self._create_order()
        certification = self._certify(order)
        self._invoice(certification).action_post()
        with self.assertRaises(UserError):
            certification.button_back2draft()
        with self.assertRaises(UserError):
            certification.button_cancel()
        self.assertEqual(certification.state, "confirmed")
        self.assertEqual(order.order_line.qty_to_certify, 0.0)

    def test_certification_with_cancelled_invoice_can_be_cancelled(self):
        order = self._create_order()
        certification = self._certify(order)
        self._invoice(certification).button_cancel()
        certification.button_back2draft()
        certification.button_cancel()
        self.assertEqual(certification.state, "cancel")
        self.assertEqual(order.order_line.qty_to_certify, 10.0)

    def test_retention_in_invoice_currency(self):
        order = self._create_order(pricelist=self.eur_pricelist)
        self.assertEqual(order.currency_id, self.eur)
        certification = self._certify(order)
        invoice = self._invoice(certification, retention_percentage=0.1)
        self.assertEqual(invoice.currency_id, self.eur)
        retention_line = invoice.invoice_line_ids.filtered("retention_invoice_line")
        product_lines = invoice.invoice_line_ids - retention_line
        self.assertAlmostEqual(
            retention_line.price_unit,
            -0.1 * sum(product_lines.mapped("price_subtotal")),
        )
        retention_invoice = order._get_retention_invoices()
        self.assertEqual(retention_invoice.currency_id, self.eur)
        self.assertAlmostEqual(
            retention_invoice.amount_untaxed, -retention_line.price_subtotal
        )
        self.assertAlmostEqual(
            retention_invoice.amount_untaxed_signed, retention_line.balance
        )

    def test_retention_without_invoicing_rights(self):
        order = self._create_order(user=self.user_sales_only)
        certification = self._certify(order)
        invoice = self._invoice(certification, retention_percentage=0.1)
        retention_line = invoice.invoice_line_ids.filtered("retention_invoice_line")
        self.assertAlmostEqual(retention_line.price_unit, -100.0)
        self.assertEqual(len(order._get_retention_invoices()), 1)

    def test_retention_invoice_in_order_company(self):
        other_company = self.env["res.company"].create({"name": "Other company"})
        self.env["account.chart.template"].try_loading(
            "generic_coa", company=other_company, install_demo=False
        )
        self.user_salesman.company_ids |= other_company
        order = self._create_order()
        certification = self._certify(order)
        self.env["certification.invoice.wizard"].with_user(
            self.user_salesman
        ).with_context(
            allowed_company_ids=[other_company.id, order.company_id.id]
        ).create(
            {
                "order_certification_ids": [Command.set(certification.ids)],
                "retention_monies": True,
                "retention_type": "percentage",
                "retention_percentage": 0.1,
            }
        ).create_invoices()
        retention_invoice = order._get_retention_invoices()
        self.assertEqual(retention_invoice.company_id, order.company_id)
        self.assertEqual(retention_invoice.journal_id.company_id, order.company_id)

    def test_cancelled_invoice_drops_its_retention(self):
        order = self._create_order()
        first = self._certify_quantity(order, 4.0)
        first_invoice = self._invoice(first, retention_percentage=0.1)
        second = self._certify_quantity(order, 6.0)
        self._invoice(second, retention_percentage=0.1)
        retention_invoice = order._get_retention_invoices()
        self.assertAlmostEqual(retention_invoice.amount_untaxed, 100.0)
        first_invoice.button_cancel()
        self.assertAlmostEqual(retention_invoice.amount_untaxed, 60.0)
        second.invoice_ids.button_cancel()
        self.assertEqual(retention_invoice.state, "cancel")
        self.assertFalse(order._get_retention_invoices())

    def test_posted_retention_blocks_invoice_cancellation(self):
        order = self._create_order()
        certification = self._certify(order)
        invoice = self._invoice(certification, retention_percentage=0.1)
        invoice.action_post()
        retention_invoice = order._get_retention_invoices()
        retention_invoice.action_post()
        with self.assertRaises(UserError):
            invoice.button_cancel()
        self.assertEqual(invoice.state, "posted")
        retention_invoice.button_draft()
        invoice.button_cancel()
        self.assertEqual(invoice.state, "cancel")
        self.assertEqual(retention_invoice.state, "cancel")

    def test_deleted_invoice_drops_its_retention(self):
        order = self._create_order()
        first = self._certify_quantity(order, 4.0)
        first_invoice = self._invoice(first, retention_percentage=0.1)
        second = self._certify_quantity(order, 6.0)
        self._invoice(second, retention_percentage=0.1)
        retention_invoice = order._get_retention_invoices()
        first_invoice.unlink()
        self.assertAlmostEqual(retention_invoice.amount_untaxed, 60.0)
        self.assertAlmostEqual(
            retention_invoice.amount_residual, retention_invoice.amount_total
        )
        self._invoice(first, retention_percentage=0.1)
        self.assertEqual(order._get_retention_invoices(), retention_invoice)
        self.assertAlmostEqual(retention_invoice.amount_untaxed, 100.0)

    def test_retention_line_cannot_be_removed_alone(self):
        order = self._create_order()
        certification = self._certify(order)
        invoice = self._invoice(certification, retention_percentage=0.1)
        retention_invoice = order._get_retention_invoices()
        retention_line = invoice.invoice_line_ids.filtered("retention_invoice_line")
        with self.assertRaises(UserError):
            invoice.write({"invoice_line_ids": [Command.delete(retention_line.id)]})
        self.assertTrue(retention_line.exists())
        self.assertAlmostEqual(retention_invoice.amount_untaxed, 100.0)

    def test_posted_retention_blocks_invoice_deletion(self):
        order = self._create_order()
        certification = self._certify(order)
        invoice = self._invoice(certification, retention_percentage=0.1)
        retention_invoice = order._get_retention_invoices()
        retention_invoice.action_post()
        with self.assertRaises(UserError):
            invoice.unlink()
        self.assertTrue(invoice.exists())
        self.assertEqual(retention_invoice.state, "posted")

    def test_credit_note_reopens_certification(self):
        order = self._create_order()
        certification = self._certify(order)
        invoice = self._invoice(certification)
        invoice.action_post()
        self.assertEqual(certification.invoice_status, "invoiced")
        credit_note = invoice._reverse_moves()
        credit_note.action_post()
        self.assertEqual(
            credit_note.invoice_line_ids.certification_line_ids,
            certification.certification_line_ids,
        )
        self.assertEqual(certification.certification_line_ids.qty_invoiced, 0.0)
        self.assertEqual(certification.invoice_status, "to invoice")
        new_invoice = self._invoice(certification) - invoice - credit_note
        self.assertEqual(new_invoice.invoice_line_ids.quantity, 10.0)
        self.assertEqual(certification.invoice_status, "invoiced")

    def test_credit_note_drops_its_retention(self):
        order = self._create_order()
        first = self._certify_quantity(order, 4.0)
        first_invoice = self._invoice(first, retention_percentage=0.1)
        second = self._certify_quantity(order, 6.0)
        second_invoice = self._invoice(second, retention_percentage=0.1)
        retention_invoice = order._get_retention_invoices()
        (first_invoice | second_invoice).action_post()
        first_invoice._reverse_moves()
        self.assertAlmostEqual(retention_invoice.amount_untaxed, 60.0)
        second_invoice._reverse_moves(cancel=True)
        self.assertEqual(retention_invoice.state, "cancel")

    def test_posted_retention_blocks_credit_note(self):
        order = self._create_order()
        certification = self._certify(order)
        invoice = self._invoice(certification, retention_percentage=0.1)
        invoice.action_post()
        retention_invoice = order._get_retention_invoices()
        retention_invoice.action_post()
        with self.assertRaises(UserError):
            invoice._reverse_moves()
        self.assertFalse(invoice.reversal_move_id)
        self.assertAlmostEqual(retention_invoice.amount_untaxed, 100.0)

    def test_invoice_with_retention_cannot_be_modified(self):
        order = self._create_order()
        certification = self._certify(order)
        invoice = self._invoice(certification, retention_percentage=0.1)
        invoice.action_post()
        retention_invoice = order._get_retention_invoices()
        reversal = (
            self.env["account.move.reversal"]
            .with_context(active_model="account.move", active_ids=invoice.ids)
            .create({"journal_id": invoice.journal_id.id})
        )
        with self.assertRaises(UserError):
            reversal.reverse_moves(is_modify=True)
        self.assertFalse(invoice.reversal_move_id)
        self.assertAlmostEqual(retention_invoice.amount_untaxed, 100.0)
        reversal.reverse_moves()
        self.assertEqual(retention_invoice.state, "cancel")

    def _sale_invoice_wizard(self, orders, method):
        return (
            self.env["sale.advance.payment.inv"]
            .with_context(active_model="sale.order", active_ids=orders.ids)
            .create({"advance_payment_method": method, "amount": 10.0})
        )

    def test_certifiable_order_not_invoiced_from_sale_wizard(self):
        order = self._create_order()
        for method in ("delivered", "percentage"):
            wizard = self._sale_invoice_wizard(order, method)
            with self.assertRaisesRegex(UserError, order.name):
                wizard.create_invoices()
        self.assertFalse(order.invoice_ids)
        self.assertFalse(order.order_line.filtered("is_downpayment"))

    def test_sale_wizard_skips_certifiable_orders(self):
        certifiable = self._create_order()
        regular = self._create_order()
        regular.is_certifiable = False
        self._sale_invoice_wizard(certifiable | regular, "delivered").create_invoices()
        self.assertFalse(certifiable.invoice_ids)
        self.assertTrue(regular.invoice_ids)

    def test_report_ignores_later_certifications(self):
        report = "sale_certification.report_certification"
        Report = self.env["ir.actions.report"]
        order = self._create_order()
        first = self._certify_quantity(order, 4.0)
        first_html = Report._render_qweb_html(report, first.ids)[0]
        second = self._certify_quantity(order, 6.0)
        self.assertEqual(Report._render_qweb_html(report, first.ids)[0], first_html)
        self.assertNotIn(second.name, first_html.decode())
        self.assertIn(
            first.name, Report._render_qweb_html(report, second.ids)[0].decode()
        )

    def test_certification_report_amounts(self):
        order = self._create_order()
        first = self._certify_quantity(order, 4.0)
        second = self._certify_quantity(order, 6.0)
        sale_line = order.order_line
        amounts = first._get_report_amounts()
        self.assertAlmostEqual(amounts["untaxed"], 400.0)
        self.assertAlmostEqual(amounts["taxes"], sale_line.price_tax * 0.4)
        self.assertAlmostEqual(amounts["total"], 400.0 + sale_line.price_tax * 0.4)
        self.assertEqual(second._get_previous_certifications(), first)
        self.assertFalse(first._get_previous_certifications())
        amounts = (first | second)._get_report_amounts()
        self.assertAlmostEqual(amounts["untaxed"], 1000.0)
        self.assertAlmostEqual(amounts["taxes"], sale_line.price_tax)
