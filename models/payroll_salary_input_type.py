# -*- coding: utf-8 -*-

from odoo import fields, models


class PhPayrollSalaryInputType(models.Model):
    _name = "ph.payroll.salary.input.type"
    _description = "PH Payroll Salary Input Type"
    _order = "name"

    active = fields.Boolean(default=True)

    name = fields.Char(string="Description", required=True)
    code = fields.Char(required=True, index=True)

    company_id = fields.Many2one(
        "res.company",
        string="Company",
        default=lambda self: self.env.company,
        required=True,
        index=True,
    )

    description = fields.Text()

    structure_ids = fields.Many2many(
        "ph.payroll.structure",
        "ph_payroll_structure_input_type_rel",
        "input_type_id",
        "structure_id",
        string="Availability in Structure",
        domain="[('company_id', '=', company_id)]",
        help="If set, this input type is intended to be used only for these salary structures.",
    )

    _sql_constraints = [
        ("code_company_uniq", "unique(code, company_id)", "The code must be unique per company."),
    ]
