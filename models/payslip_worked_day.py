# -*- coding: utf-8 -*-

from odoo import fields, models


class PhPayrollPayslipWorkedDay(models.Model):
    _name = "ph.payroll.payslip.worked.day"
    _description = "PH Payroll Payslip Worked Days"
    _order = "sequence, id"

    sequence = fields.Integer(default=10)

    payslip_id = fields.Many2one(
        "ph.payroll.payslip",
        string="Payslip",
        required=True,
        ondelete="cascade",
        index=True,
    )

    type_id = fields.Many2one(
        "ph.payroll.work.entry.type",
        string="Work Entry Type",
        ondelete="restrict",
        index=True,
    )

    name = fields.Char(required=True)
    code = fields.Char(index=True)

    number_of_days = fields.Float(string="Days", default=0.0)
    number_of_hours = fields.Float(string="Hours", default=0.0)

    currency_id = fields.Many2one(related="payslip_id.currency_id", readonly=True)
    amount = fields.Monetary(string="Amount", currency_field="currency_id", default=0.0)
