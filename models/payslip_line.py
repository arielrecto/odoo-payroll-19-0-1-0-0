# -*- coding: utf-8 -*-

from odoo import api, fields, models


class PhPayrollPayslipLine(models.Model):
    _name = "ph.payroll.payslip.line"
    _description = "PH Payroll Payslip Line"
    _order = "sequence, id"

    payslip_id = fields.Many2one(
        "ph.payroll.payslip",
        string="Payslip",
        required=True,
        index=True,
        ondelete="cascade",
    )

    rule_id = fields.Many2one("ph.payroll.rule", string="Salary Rule", ondelete="set null")
    sequence = fields.Integer(related="rule_id.sequence", store=True, readonly=True)

    name = fields.Char(string="Description", required=True)
    code = fields.Char(string="Code", index=True)
    category_id = fields.Many2one("ph.payroll.rule.category", string="Category", ondelete="set null")

    currency_id = fields.Many2one(related="payslip_id.currency_id", readonly=True)

    amount = fields.Monetary(string="Amount", currency_field="currency_id", required=True, default=0.0)
    quantity = fields.Float(string="Quantity", default=1.0)
    rate = fields.Float(string="Rate (%)", default=100.0)

    total = fields.Monetary(string="Total", currency_field="currency_id", compute="_compute_total", store=True)

    @api.depends("amount", "quantity", "rate")
    def _compute_total(self):
        for line in self:
            line.total = (line.amount or 0.0) * (line.quantity or 0.0) * (line.rate or 0.0) / 100.0
