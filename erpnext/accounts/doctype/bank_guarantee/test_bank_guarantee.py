# Copyright (c) 2026, Frappe Technologies Pvt. Ltd. and Contributors
# See license.txt

import frappe
from frappe.utils import flt

from erpnext.accounts.doctype.bank_guarantee.bank_guarantee import get_voucher_details
from erpnext.selling.doctype.sales_order.test_sales_order import make_sales_order
from erpnext.tests.utils import ERPNextTestSuite

BANK = "_Test BG Bank"


class TestBankGuarantee(ERPNextTestSuite):
	"""Bank Guarantee records a guarantee issued/received against a customer or
	supplier. validate() needs a party; on_submit() needs the bank details filled in."""

	def setUp(self):
		frappe.set_user("Administrator")
		if not frappe.db.exists("Bank", BANK):
			frappe.get_doc({"doctype": "Bank", "bank_name": BANK}).insert()

	def make_bg(self, **args):
		args = frappe._dict(args)
		doc = frappe.new_doc("Bank Guarantee")
		doc.bg_type = args.bg_type or "Receiving"
		doc.amount = args.amount if args.amount is not None else 1000
		doc.start_date = args.start_date or "2026-06-01"
		if args.end_date:
			doc.end_date = args.end_date
		doc.customer = args.get("customer", "_Test Customer")
		doc.supplier = args.get("supplier")
		# fields on_submit requires — present by default, cleared per-test to assert the guard
		doc.bank_guarantee_number = args.get("bank_guarantee_number", "BG-001")
		doc.name_of_beneficiary = args.get("name_of_beneficiary", "Test Beneficiary")
		doc.bank = args.get("bank", BANK)
		return doc

	def test_validate_requires_customer_or_supplier(self):
		doc = self.make_bg(customer=None)
		self.assertRaises(frappe.ValidationError, doc.insert)

	def test_submit_requires_guarantee_number(self):
		doc = self.make_bg(bank_guarantee_number="")
		doc.insert()
		self.assertRaises(frappe.ValidationError, doc.submit)

	def test_submit_requires_beneficiary_name(self):
		doc = self.make_bg(name_of_beneficiary="")
		doc.insert()
		self.assertRaises(frappe.ValidationError, doc.submit)

	def test_submit_requires_bank(self):
		doc = self.make_bg(bank="")
		doc.insert()
		self.assertRaises(frappe.ValidationError, doc.submit)

	def test_valid_guarantee_submits(self):
		doc = self.make_bg()
		doc.insert()
		doc.submit()
		self.assertEqual(frappe.db.get_value("Bank Guarantee", doc.name, "docstatus"), 1)

	def test_get_voucher_details_for_receiving(self):
		so = make_sales_order()
		details = get_voucher_details("Receiving", so.name)
		self.assertEqual(details.customer, so.customer)
		self.assertEqual(flt(details.grand_total), flt(so.grand_total))

	def assert_amount_rejected(self, amount):
		with self.subTest(amount=amount):
			doc = self.make_bg(amount=amount)
			with self.assertRaisesRegex(frappe.ValidationError, "Amount must be greater than zero"):
				doc.insert()

	def test_zero_amount_is_rejected(self):
		self.assert_amount_rejected(0)

	def test_negative_amount_is_rejected(self):
		for amount in (-0.01, -1000):
			self.assert_amount_rejected(amount)

	def test_amount_rounding_to_zero_is_rejected(self):
		self.assert_amount_rejected(0.001)

	def test_positive_amount_is_saved(self):
		# bank_guarantee_number is unique, so each amount gets its own number
		for idx, amount in enumerate((0.01, 1000)):
			with self.subTest(amount=amount):
				doc = self.make_bg(amount=amount, bank_guarantee_number=f"BG-AMT-{idx}")
				doc.insert()
				self.assertTrue(frappe.db.exists("Bank Guarantee", doc.name))

	def test_end_date_before_start_date_is_rejected(self):
		doc = self.make_bg(start_date="2026-06-30", end_date="2026-06-01")
		self.assertRaises(frappe.ValidationError, doc.insert)

	def test_end_date_on_or_after_start_date_is_saved(self):
		same_day = self.make_bg(start_date="2026-06-01", end_date="2026-06-01")
		same_day.insert()
		self.assertTrue(frappe.db.exists("Bank Guarantee", same_day.name))

		# bank_guarantee_number is unique, so the second record needs its own number
		later = self.make_bg(start_date="2026-06-01", end_date="2026-06-30", bank_guarantee_number="BG-002")
		later.insert()
		self.assertTrue(frappe.db.exists("Bank Guarantee", later.name))
