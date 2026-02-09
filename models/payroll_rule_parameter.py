# -*- coding: utf-8 -*-

from odoo import api, fields, models


class PhPayrollRuleParameter(models.Model):
    _name = "ph.payroll.rule.parameter"
    _description = "PH Payroll Rule Parameter"
    _order = "company_id, date_from desc, name"

    name = fields.Char(required=True)
    code = fields.Char(required=True, index=True)

    company_id = fields.Many2one(
        "res.company",
        string="Company",
        default=lambda self: self.env.company,
        required=True,
        index=True,
    )

    date_from = fields.Date(string="Effective From", required=True, default=fields.Date.context_today, index=True)
    date_to = fields.Date(string="Effective To")

    value_type = fields.Selection(
        [("float", "Number"), ("char", "Text")],
        string="Type",
        default="float",
        required=True,
    )
    value_float = fields.Float(string="Number")
    value_char = fields.Char(string="Text")

    active = fields.Boolean(default=True)

    _sql_constraints = [
        ("code_company_date_uniq", "unique(code, company_id, date_from)", "Duplicate parameter code for the same effective date."),
    ]

    @api.model
    def get_parameter(self, code, company_id=None, date=None, default=0.0):
        company = self.env["res.company"].browse(company_id) if company_id else self.env.company
        date = date or fields.Date.context_today(self)

        param = self.search(
            [
                ("active", "=", True),
                ("company_id", "=", company.id),
                ("code", "=", code),
                ("date_from", "<=", date),
                "|",
                ("date_to", "=", False),
                ("date_to", ">=", date),
            ],
            order="date_from desc, id desc",
            limit=1,
        )
        if not param:
            return default

        if param.value_type == "char":
            return param.value_char or ""
        return float(param.value_float or 0.0)
