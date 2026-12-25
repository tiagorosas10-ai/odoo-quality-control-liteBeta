from statistics import mean, stdev

from odoo import api, fields, models


class ControlPlan(models.Model):
    _name = "qc.control.plan"
    _description = "Control Plan"
    _inherit = ["mail.thread"]

    name = fields.Char(required=True, tracking=True)
    product_id = fields.Many2one("product.product", required=True, tracking=True)
    active = fields.Boolean(default=True)
    point_ids = fields.One2many("qc.control.point", "plan_id", string="Control Points", copy=True)


class ControlPoint(models.Model):
    _name = "qc.control.point"
    _description = "Control Point"
    _order = "sequence, id"

    plan_id = fields.Many2one("qc.control.plan", required=True, ondelete="cascade")
    sequence = fields.Integer(default=10)
    name = fields.Char(string="Characteristic", required=True)
    nominal = fields.Float(digits=(16, 4))
    tol_minus = fields.Float(string="Tolerance -", digits=(16, 4))
    tol_plus = fields.Float(string="Tolerance +", digits=(16, 4))
    unit = fields.Char(default="mm")
    instrument = fields.Selection(
        [("cmm", "CMM"), ("arm", "FARO Arm"), ("projector", "Profile projector"),
         ("caliper", "Caliper"), ("testing", "Testing machine")],
        default="caliper",
    )
    measurement_ids = fields.One2many("qc.measurement", "point_id")
    sample_count = fields.Integer(compute="_compute_capability")
    cp = fields.Float(compute="_compute_capability", digits=(16, 2))
    cpk = fields.Float(compute="_compute_capability", digits=(16, 2))

    _check_tolerances = models.Constraint(
        "CHECK(tol_minus >= 0 AND tol_plus >= 0)",
        "Tolerances must be positive values.",
    )

    @api.depends("measurement_ids.value", "measurement_ids.inspection_id.state",
                 "nominal", "tol_minus", "tol_plus")
    def _compute_capability(self):
        """Cp/Cpk using the overall sample standard deviation of validated values."""
        for point in self:
            values = point.measurement_ids.filtered(
                lambda m: m.inspection_id.state == "done"
            ).mapped("value")
            point.sample_count = len(values)
            sigma = stdev(values) if len(values) > 1 else 0.0
            if not sigma:
                point.cp = point.cpk = 0.0
                continue
            usl = point.nominal + point.tol_plus
            lsl = point.nominal - point.tol_minus
            avg = mean(values)
            point.cp = (usl - lsl) / (6 * sigma)
            point.cpk = min(usl - avg, avg - lsl) / (3 * sigma)
