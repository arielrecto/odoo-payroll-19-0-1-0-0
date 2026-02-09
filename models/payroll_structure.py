# -*- coding: utf-8 -*-

from odoo import fields, models


class PhPayrollStructure(models.Model):
    _name = "ph.payroll.structure"
    _description = "PH Payroll Salary Structure"
    _order = "sequence, name"

    active = fields.Boolean(default=True)

    name = fields.Char(required=True)
    code = fields.Char(required=True, index=True)
    sequence = fields.Integer(default=10)

    structure_type_id = fields.Many2one(
        "ph.payroll.structure.type",
        string="Structure Type",
        required=True,
        ondelete="restrict",
    )

    company_id = fields.Many2one(
        "res.company",
        string="Company",
        default=lambda self: self.env.company,
        required=True,
        index=True,
    )

    rule_ids = fields.Many2many(
        "ph.payroll.rule",
        "ph_payroll_structure_rule_rel",
        "structure_id",
        "rule_id",
        string="Salary Rules",
    )

    input_type_ids = fields.Many2many(
        "ph.payroll.salary.input.type",
        "ph_payroll_structure_input_type_rel",
        "structure_id",
        "input_type_id",
        string="Other Input",
        domain="[('company_id', '=', company_id)]",
    )

    note = fields.Text(string="Description")

    _sql_constraints = [
        ("code_company_uniq", "unique(code, company_id)", "The code must be unique per company."),
    ]
