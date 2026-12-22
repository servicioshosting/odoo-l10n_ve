from odoo.tests import tagged
from odoo import Command
from .common import AccountRetentionTestCommon
from odoo.tools import float_compare
from odoo.exceptions import UserError


@tagged("post_install", "-at_install", "islr_retention", "base_vef_retention")
class TestIslrRetentionBs(AccountRetentionTestCommon):
    """
    Test that the retention islr line data is computed correctly for a given invoice with base.VEF

    Requires:
        partner: partner with payment_conecept_id
    """

    def test_islr_account_line_compute_vef_base(self):
        """
        """
        invoice = self.env["account.move"].create(
            {
                "move_type": "in_invoice",
                "partner_id": self.partner_a.id,
                "journal_id": self.journal_sale.id,
                "foreign_currency_id": self.company_data["company"].currency_foreign_id.id,
                "foreign_rate": 20,
                "foreign_inverse_rate": 0.05,
                "invoice_line_ids": [
                    Command.create(
                        {
                            "product_id": self.product_a.id,
                            "quantity": 1,
                            "price_unit": 100,
                            "tax_ids": [Command.link(self.tax_purchase_a.id)],
                        }
                    ),
                ],
                "retention_islr_line_ids": [
                    Command.create(
                        {
                            "name": "Retencion ISLR",
                            "payment_concept_id": self.env.ref("l10n_ve_withholding.payment_concept_one_binaural_payment_extension").id,
                            
                        }
                    ),
                ],
            }
        )
        for ret_line in invoice.retention_islr_line_ids:
            # Check that the retention line data is computed correctly.
            self.assertEqual(ret_line.related_percentage_tax_base, 100)
            self.assertEqual(ret_line.related_percentage_fees, 5)
            
        invoice.action_post()
        self.assertEqual(invoice.state, "posted")
    

    def test_create_islr_retention(self):
        """
        """
        retention = self.env["account.retention"].create(
            {   
                "type_retention": "islr",
                "type": "in_invoice",
                "company_id": self.company_data["company"].id,
                "partner_id": self.partner_b.id,
                "retention_line_ids": [
                    Command.create(
                        {
                            # "name": "Retencion ISLR",
                            "move_id": self.account_move.id,
                            "payment_concept_id": self.env.ref("l10n_ve_withholding.payment_concept_one_binaural_payment_extension").id,
                        }
                    ),
                ],
            }
        )
        for ret_line in retention.retention_line_ids:
            # Check that the retention line data is computed correctly.
            self.assertEqual(ret_line.related_percentage_tax_base, 100)
            self.assertEqual(ret_line.related_percentage_fees, 5)

        retention.action_post()
        self.assertEqual(retention.state, "emitted")


    def _create_posted_customer_invoice(self, partner, amount=1000.0):
        invoice = self.env["account.move"].create(
            {
                "move_type": "out_invoice",
                "partner_id": partner.id,
                "journal_id": self.company_data["default_journal_sale"].id,
                "foreign_currency_id": self.company_data["company"].currency_foreign_id.id,
                "foreign_rate": 20,
                "foreign_inverse_rate": 0.05,
                "invoice_line_ids": [
                    Command.create(
                        {
                            "product_id": self.product_a.id,
                            "quantity": 1,
                            "price_unit": amount,
                            "tax_ids": [Command.link(self.tax_sale_a.id)],
                        }
                    ),
                ],
            }
        )
        invoice.action_post()
        return invoice

    def test_create_missing_islr_customer_payments(self):
        """Create missing ISLR payments for customer retention and reconcile them."""
        concept = self.env.ref(
            "l10n_ve_withholding.payment_concept_one_binaural_payment_extension"
        )
        self.env.company.islr_customer_retention_journal_id = self.journal_retentions.id

        invoice_a = self._create_posted_customer_invoice(self.partner_a, amount=1000.0)
        invoice_b = self._create_posted_customer_invoice(self.partner_a, amount=2000.0)

        retention = self.env["account.retention"].create(
            {
                "type_retention": "islr",
                "type": "out_invoice",
                "number": "12345",
                "company_id": self.company_data["company"].id,
                "partner_id": self.partner_a.id,
                "retention_line_ids": [
                    Command.create(
                        {
                            "move_id": invoice_a.id,
                            "payment_concept_id": concept.id,
                        }
                    ),
                    Command.create(
                        {
                            "move_id": invoice_b.id,
                            "payment_concept_id": concept.id,
                        }
                    ),
                ],
            }
        )
        retention.action_post()
        self.assertEqual(retention.state, "emitted")
        self.assertEqual(len(retention.payment_ids), 2)
        self.assertTrue(all(retention.retention_line_ids.mapped("payment_id")))
        self.assertFalse(retention.has_missing_payments)

        missing_line = retention.retention_line_ids[0]
        payment_to_remove = missing_line.payment_id
        payment_to_remove.move_id.line_ids.remove_move_reconcile()
        payment_to_remove.action_cancel()
        payment_to_remove.unlink()

        self.assertFalse(missing_line.payment_id)
        self.assertTrue(retention.has_missing_payments)
        self.assertEqual(len(retention.payment_ids), 1)

        wizard = self.env["account.retention.create.missing.payments.wizard"].create(
            {"retention_id": retention.id}
        )
        self.assertEqual(wizard.missing_line_ids, missing_line)
        wizard.action_confirm()

        self.assertTrue(missing_line.payment_id)
        self.assertIn(missing_line.payment_id.state, ("in_process", "paid"))
        self.assertFalse(retention.has_missing_payments)
        self.assertEqual(len(retention.payment_ids), 2)

        receivable_lines = missing_line.move_id.line_ids.filtered(
            lambda line: line.account_id.account_type == "asset_receivable"
        )
        self.assertTrue(receivable_lines.matched_credit_ids)
