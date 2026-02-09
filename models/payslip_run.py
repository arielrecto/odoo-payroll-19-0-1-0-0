# -*- coding: utf-8 -*-

from odoo import api, fields, models
from odoo.exceptions import UserError


class PhPayrollPayslipRun(models.Model):
    _name = "ph.payroll.payslip.run"
    _description = "PH Payroll Payslip Batch"
    _order = "date_to desc, id desc"

    name = fields.Char(string="Batch Name", required=True)
    date_from = fields.Date(string="Period Start", required=True)
    date_to = fields.Date(string="Period End", required=True)
    company_id = fields.Many2one("res.company", string="Company", default=lambda self: self.env.company, required=True)

    structure_id = fields.Many2one(
        "ph.payroll.structure",
        string="Salary Structure",
        domain="[('company_id', '=', company_id)]",
        default=lambda self: self.env.company.ph_payroll_default_structure_id,
    )

    payslip_ids = fields.One2many("ph.payroll.payslip", "run_id", string="Payslips")

    state = fields.Selection(
        [("draft", "Draft"), ("done", "Done"), ("cancelled", "Cancelled")],
        string="Status",
        default="draft",
        required=True,
        index=True,
    )

    _sql_constraints = [
        ("date_check", "CHECK(date_to >= date_from)", "End date must be after start date."),
    ]

    def action_generate_payslips(self):
        for run in self:
            if run.state != "draft":
                raise UserError("You can only generate payslips in Draft batches.")

            employees = self.env["hr.employee"].search([("company_id", "=", run.company_id.id)])
            if not employees:
                raise UserError("No employees found for this company.")

            existing = self.env["ph.payroll.payslip"].search(
                [("run_id", "=", run.id)],
            )
            if existing:
                return

            slips = []
            for emp in employees:
                slips.append(
                    {
                        "employee_id": emp.id,
                        "date_from": run.date_from,
                        "date_to": run.date_to,
                        "run_id": run.id,
                        "structure_id": run.structure_id.id if run.structure_id else False,
                    }
                )

            self.env["ph.payroll.payslip"].create(slips)

    def action_compute_payslips(self):
        for run in self:
            run.payslip_ids.action_compute_sheet()

    def action_confirm(self):
        for run in self:
            run.state = "done"

    def action_mark_paid(self):
        for run in self:
            run.payslip_ids.action_mark_paid()

    def action_cancel(self):
        for run in self:
            run.payslip_ids.action_cancel()
            run.state = "cancelled"
