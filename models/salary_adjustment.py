# -*- coding: utf-8 -*-

from odoo import api, fields, models


class PhPayrollSalaryAdjustment(models.Model):
    _name = "ph.payroll.salary.adjustment"
    _description = "PH Payroll Salary Adjustment"
    _order = "date_start desc, id desc"

    employee_id = fields.Many2one(
        "hr.employee",
        string="Employee",
        required=True,
        index=True,
        ondelete="cascade",
    )
    company_id = fields.Many2one(
        "res.company",
        string="Company",
        related="employee_id.company_id",
        store=True,
        index=True,
        readonly=True,
    )

    date_start = fields.Date(string="Start Date", required=True, index=True)
    date_end = fields.Date(string="End Date")

    adjustment_type = fields.Selection(
        [
            ("allowance", "Allowance"),
            ("deduction", "Deduction"),
            ("bonus", "Bonus"),
            ("other", "Other"),
        ],
        string="Type",
        default="allowance",
        required=True,
        index=True,
    )

    currency_id = fields.Many2one(
        "res.currency",
        string="Currency",
        related="company_id.currency_id",
        readonly=True,
    )
    amount = fields.Monetary(string="Amount", currency_field="currency_id", required=True, default=0.0)

    note = fields.Char(string="Note")

    state = fields.Selection(
        [("draft", "Draft"), ("approved", "Approved"), ("cancelled", "Cancelled")],
        string="Status",
        default="draft",
        required=True,
        index=True,
    )

    name = fields.Char(string="Description", compute="_compute_name", store=True)

    @api.depends("employee_id", "adjustment_type", "date_start", "amount")
    def _compute_name(self):
        type_label = dict(self._fields["adjustment_type"].selection)
        for rec in self:
            emp = rec.employee_id.name or ""
            typ = type_label.get(rec.adjustment_type, rec.adjustment_type)
            rec.name = f"{emp} - {typ} ({rec.date_start})"

    def action_approve(self):
        self.write({"state": "approved"})

    def action_reset_to_draft(self):
        self.write({"state": "draft"})

    def action_cancel(self):
        self.write({"state": "cancelled"})
