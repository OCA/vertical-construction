# Copyright 2026 Binhex <https://www.binhex.cloud>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.exceptions import AccessError
from odoo.fields import Command
from odoo.tests import new_test_user, tagged

from odoo.addons.sale.tests.common import SaleCommon


@tagged("post_install", "-at_install")
class TestCertificationSecurity(SaleCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user_internal = new_test_user(
            cls.env, login="cert_internal", groups="base.group_user"
        )
        cls.user_salesman = new_test_user(
            cls.env, login="cert_salesman", groups="sales_team.group_sale_salesman"
        )
        cls.user_manager = new_test_user(
            cls.env, login="cert_manager", groups="sales_team.group_sale_manager"
        )
        cls.user_other_salesman = new_test_user(
            cls.env,
            login="cert_other_salesman",
            groups="sales_team.group_sale_salesman",
        )
        cls.user_all_leads = new_test_user(
            cls.env,
            login="cert_all_leads",
            groups="sales_team.group_sale_salesman_all_leads",
        )
        cls.sale_order.write({"is_certifiable": True, "user_id": cls.user_salesman.id})
        cls.sale_order.action_confirm()
        cls.env["certification.wizard"].create(
            {"sale_order_ids": [Command.set(cls.sale_order.ids)]}
        ).create_certifications()
        cls.certification = cls.sale_order.certification_ids
        cls.menu_root = cls.env.ref("sale_certification.order_certification_menu_root")

    def test_internal_user_has_no_access(self):
        for model in (
            "order.certification",
            "certification.line",
            "certification.wizard",
            "certification.invoice.wizard",
        ):
            with self.assertRaises(AccessError):
                self.env[model].with_user(self.user_internal).check_access_rights(
                    "read"
                )
        menus = self.env["ir.ui.menu"].with_user(self.user_internal)._visible_menu_ids()
        self.assertNotIn(self.menu_root.id, menus)

    def test_salesman_cannot_delete_certifications(self):
        certification = self.certification.with_user(self.user_salesman)
        certification.button_confirm()
        self.assertEqual(certification.state, "confirmed")
        with self.assertRaises(AccessError):
            certification.unlink()
        menus = self.env["ir.ui.menu"].with_user(self.user_salesman)._visible_menu_ids()
        self.assertIn(self.menu_root.id, menus)

    def test_manager_can_delete_certifications(self):
        self.certification.with_user(self.user_manager).unlink()
        self.assertFalse(self.certification.exists())

    def test_salesman_only_sees_own_certifications(self):
        lines = self.certification.certification_line_ids
        certification_domain = [("id", "=", self.certification.id)]
        line_domain = [("id", "in", lines.ids)]
        for user in (self.user_salesman, self.user_all_leads):
            Certification = self.env["order.certification"].with_user(user)
            CertificationLine = self.env["certification.line"].with_user(user)
            self.assertEqual(
                Certification.search(certification_domain), self.certification
            )
            self.assertEqual(CertificationLine.search(line_domain), lines)
        Certification = self.env["order.certification"].with_user(
            self.user_other_salesman
        )
        CertificationLine = self.env["certification.line"].with_user(
            self.user_other_salesman
        )
        self.assertFalse(Certification.search(certification_domain))
        self.assertFalse(CertificationLine.search(line_domain))
        with self.assertRaises(AccessError):
            self.certification.with_user(self.user_other_salesman).button_confirm()

    def test_accounting_users_open_certification_invoices(self):
        self.certification.button_confirm()
        self.env["certification.invoice.wizard"].create(
            {"order_certification_ids": [Command.set(self.certification.ids)]}
        ).create_invoices()
        invoice = self.certification.invoice_ids
        for group in (
            "account.group_account_invoice",
            "account.group_account_readonly",
        ):
            user = new_test_user(
                self.env, login=f"cert_{group.split('.')[1]}", groups=group
            )
            self.env.invalidate_all()
            user_invoice = invoice.with_user(user)
            self.assertEqual(user_invoice.certification_count, 1)
            action = user_invoice.action_view_source_certifications()
            self.assertEqual(action["res_id"], self.certification.id)
            certification = self.certification.with_user(user)
            self.assertEqual(certification.invoice_ids, invoice)
            with self.assertRaises(AccessError):
                certification.button_confirm()
