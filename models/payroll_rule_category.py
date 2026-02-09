# -*- coding: utf-8 -*-

from odoo import fields, models


class PhPayrollRuleCategory(models.Model):
    _name = "ph.payroll.rule.category"
    _description = "Philippine Payroll Rule Category"
    _order = "sequence, id"

    name = fields.Char(required=True, translate=True)
    code = fields.Char(required=True, help="Short code for use in formulas")
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)

    parent_id = fields.Many2one(
        "ph.payroll.rule.category",
        string="Parent Category",
        ondelete="cascade",
    )
    child_ids = fields.One2many(
        "ph.payroll.rule.category",
        "parent_id",
        string="Child Categories",
    )

    note = fields.Text(string="Description")

    _sql_constraints = [
        ("code_uniq", "unique(code)", "Category code must be unique."),
    ]
