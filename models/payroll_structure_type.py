# -*- coding: utf-8 -*-

from odoo import fields, models


class PhPayrollStructureType(models.Model):
    _name = "ph.payroll.structure.type"
    _description = "PH Payroll Structure Type"
    _order = "name"

    active = fields.Boolean(default=True)

    name = fields.Char(required=True)
    code = fields.Char(required=True, index=True)

    company_id = fields.Many2one(
        "res.company",
        string="Company",
        default=lambda self: self.env.company,
        required=True,
        index=True,
    )

    _sql_constraints = [
        ("code_company_uniq", "unique(code, company_id)", "The code must be unique per company."),
    ]
