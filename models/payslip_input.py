# -*- coding: utf-8 -*-

from odoo import api, fields, models


class PhPayrollPayslipInput(models.Model):
    _name = "ph.payroll.payslip.input"
    _description = "PH Payroll Payslip Input"
    _order = "sequence, id"

    sequence = fields.Integer(default=10)

    payslip_id = fields.Many2one(
        "ph.payroll.payslip",
        string="Payslip",
        required=True,
        ondelete="cascade",
        index=True,
    )

    company_id = fields.Many2one(related="payslip_id.company_id", store=True, readonly=True)

    input_type_id = fields.Many2one(
        "ph.payroll.salary.input.type",
        string="Input Type",
        required=True,
        domain="[('company_id', '=', company_id)]",
        ondelete="restrict",
    )

    name = fields.Char(compute="_compute_name_code", store=True)
    code = fields.Char(compute="_compute_name_code", store=True, index=True)

    currency_id = fields.Many2one(related="payslip_id.currency_id", readonly=True)
    amount = fields.Monetary(string="Amount", currency_field="currency_id", default=0.0)

    @api.depends("input_type_id")
    def _compute_name_code(self):
        for rec in self:
            rec.name = rec.input_type_id.name or ""
            rec.code = rec.input_type_id.code or ""
