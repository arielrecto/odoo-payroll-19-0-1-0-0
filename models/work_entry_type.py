# -*- coding: utf-8 -*-

from odoo import fields, models


class PhPayrollWorkEntryType(models.Model):
    _name = "ph.payroll.work.entry.type"
    _description = "PH Payroll Work Entry Type"
    _order = "sequence, name"

    active = fields.Boolean(default=True)
    sequence = fields.Integer(default=10)

    name = fields.Char(required=True, translate=True)
    code = fields.Char(required=True, index=True)

    kind = fields.Selection(
        [
            ("attendance", "Attendance"),
            ("leave", "Leave"),
            ("holiday", "Holiday"),
            ("overtime", "Overtime"),
            ("other", "Other"),
        ],
        string="Kind",
        default="attendance",
        required=True,
        index=True,
    )

    is_paid = fields.Boolean(string="Paid", default=True)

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
