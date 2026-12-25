from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestQuality(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        product = cls.env["product.product"].create({"name": "Part"})
        cls.plan = cls.env["qc.control.plan"].create({
            "name": "Plan", "product_id": product.id,
            "point_ids": [(0, 0, {"name": "D", "nominal": 10, "tol_minus": 0.1, "tol_plus": 0.1})],
        })

    def _inspect(self, value):
        inspection = self.env["qc.inspection"].create({"plan_id": self.plan.id})
        inspection.measurement_ids.write({"value": value, "is_measured": True})
        inspection.action_validate()
        return inspection

    def test_limit_value_passes(self):
        inspection = self._inspect(10.1)
        self.assertEqual(inspection.result, "pass")
        self.assertFalse(inspection.nonconformity_ids)

    def test_failure_opens_nonconformity(self):
        inspection = self._inspect(10.2)
        self.assertEqual(inspection.result, "fail")
        nc = inspection.nonconformity_ids
        self.assertEqual(len(nc), 1)
        with self.assertRaises(UserError):
            nc.action_close()

    def test_missing_measurement(self):
        inspection = self.env["qc.inspection"].create({"plan_id": self.plan.id})
        with self.assertRaises(UserError):
            inspection.action_validate()

    def test_validated_is_locked(self):
        inspection = self._inspect(10)
        with self.assertRaises(UserError):
            inspection.measurement_ids.write({"value": 11})

    def test_capability(self):
        for value in (9.98, 10.0, 10.02):
            self._inspect(value)
        point = self.plan.point_ids
        self.assertEqual(point.sample_count, 3)
        self.assertAlmostEqual(point.cp, 1.67, places=2)
        self.assertAlmostEqual(point.cpk, 1.67, places=2)

    def test_report(self):
        inspection = self._inspect(10.2)
        html = self.env["ir.actions.report"]._render_qweb_html(
            "quality_control_lite.report_inspection", inspection.ids)[0].decode()
        self.assertIn(inspection.name, html)
        self.assertIn(inspection.nonconformity_ids.name, html)
