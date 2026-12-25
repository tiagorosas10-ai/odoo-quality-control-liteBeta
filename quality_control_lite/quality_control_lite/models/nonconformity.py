from odoo import api, fields, models
from odoo.exceptions import UserError


class NonConformity(models.Model):
    _name = "qc.nonconformity"
    _description = "Non-Conformity"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "id desc"

    name = fields.Char(default="New", readonly=True, copy=False)
    inspection_id = fields.Many2one("qc.inspection", readonly=True)
    product_id = fields.Many2one(related="inspection_id.product_id", store=True)
    description = fields.Text(required=True)
    severity = fields.Selection([("minor", "Minor"), ("major", "Major"), ("critical", "Critical")],
                                default="minor", required=True, tracking=True)
    root_cause = fields.Text()
    corrective_action = fields.Text()
    responsible_id = fields.Many2one("res.users", tracking=True)
    state = fields.Selection([("open", "Open"), ("analysis", "In analysis"), ("closed", "Closed")],
                             default="open", readonly=True, copy=False, tracking=True)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            vals["name"] = self.env["ir.sequence"].next_by_code("qc.nonconformity") or "New"
        return super().create(vals_list)

    def action_analyse(self):
        self.state = "analysis"

    def action_close(self):
        for rec in self:
            if not rec.root_cause or not rec.corrective_action:
                raise UserError(self.env._(
                    "Fill in the root cause and the corrective action before closing."))
        self.state = "closed"
