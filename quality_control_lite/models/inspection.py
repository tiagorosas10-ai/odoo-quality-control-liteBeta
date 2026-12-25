from odoo import Command, api, fields, models
from odoo.exceptions import UserError
from odoo.tools import float_compare


class Inspection(models.Model):
    _name = "qc.inspection"
    _description = "Inspection"
    _inherit = ["mail.thread"]
    _order = "date desc, id desc"

    name = fields.Char(default="New", readonly=True, copy=False)
    plan_id = fields.Many2one("qc.control.plan", required=True)
    product_id = fields.Many2one(related="plan_id.product_id", store=True)
    lot = fields.Char(string="Lot / Sample")
    date = fields.Datetime(default=fields.Datetime.now, required=True)
    inspector_id = fields.Many2one("res.users", default=lambda self: self.env.user)
    state = fields.Selection([("draft", "Draft"), ("done", "Validated")],
                             default="draft", readonly=True, copy=False, tracking=True)
    measurement_ids = fields.One2many("qc.measurement", "inspection_id")
    result = fields.Selection([("pending", "Pending"), ("pass", "Pass"), ("fail", "Fail")],
                              compute="_compute_result", store=True)
    nonconformity_ids = fields.One2many("qc.nonconformity", "inspection_id")

    @api.depends("measurement_ids.result")
    def _compute_result(self):
        for rec in self:
            results = rec.measurement_ids.mapped("result")
            if "fail" in results:
                rec.result = "fail"
            elif results and "pending" not in results:
                rec.result = "pass"
            else:
                rec.result = "pending"

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            vals["name"] = self.env["ir.sequence"].next_by_code("qc.inspection") or "New"
        records = super().create(vals_list)
        for rec in records.filtered(lambda r: not r.measurement_ids):
            rec._load_points()
        return records

    def write(self, vals):
        if "plan_id" in vals and any(r.plan_id.id != vals["plan_id"] for r in self):
            raise UserError(self.env._("Create a new inspection to use another plan."))
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_only_draft(self):
        if any(r.state == "done" for r in self):
            raise UserError(self.env._("A validated inspection cannot be deleted."))

    def _load_points(self):
        """Copy the limits, so later plan changes do not rewrite history."""
        self.ensure_one()
        self.measurement_ids = [Command.create({
            "point_id": p.id,
            "characteristic": p.name,
            "lower_limit": p.nominal - p.tol_minus,
            "upper_limit": p.nominal + p.tol_plus,
            "unit": p.unit,
        }) for p in self.plan_id.point_ids]

    def action_validate(self):
        for rec in self.filtered(lambda r: r.state == "draft"):
            if not rec.measurement_ids or not all(rec.measurement_ids.mapped("is_measured")):
                raise UserError(self.env._("Record all measurements before validating."))
            rec.state = "done"
            failed = rec.measurement_ids.filtered(lambda m: m.result == "fail")
            if failed:
                self.env["qc.nonconformity"].create({
                    "inspection_id": rec.id,
                    "description": "\n".join(
                        "%s: %.4f %s (limits %.4f to %.4f)" % (
                            m.characteristic, m.value, m.unit or "",
                            m.lower_limit, m.upper_limit)
                        for m in failed),
                })


class Measurement(models.Model):
    _name = "qc.measurement"
    _description = "Measurement"

    inspection_id = fields.Many2one("qc.inspection", required=True, ondelete="cascade")
    point_id = fields.Many2one("qc.control.point", ondelete="restrict")
    characteristic = fields.Char(readonly=True)
    lower_limit = fields.Float(digits=(16, 4), readonly=True)
    upper_limit = fields.Float(digits=(16, 4), readonly=True)
    unit = fields.Char(readonly=True)
    value = fields.Float(digits=(16, 4))
    is_measured = fields.Boolean(string="Measured")
    result = fields.Selection([("pending", "Pending"), ("pass", "Pass"), ("fail", "Fail")],
                              compute="_compute_result", store=True)

    @api.depends("value", "is_measured", "lower_limit", "upper_limit")
    def _compute_result(self):
        for m in self:
            if not m.is_measured:
                m.result = "pending"
            elif (float_compare(m.value, m.lower_limit, precision_digits=4) >= 0
                  and float_compare(m.value, m.upper_limit, precision_digits=4) <= 0):
                m.result = "pass"
            else:
                m.result = "fail"

    @api.onchange("value")
    def _onchange_value(self):
        if self.value:
            self.is_measured = True

    def _check_editable(self):
        if any(m.inspection_id.state == "done" for m in self):
            raise UserError(self.env._("A validated inspection cannot be changed."))

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records._check_editable()
        return records

    def write(self, vals):
        self._check_editable()
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _unlink_only_draft(self):
        self._check_editable()
