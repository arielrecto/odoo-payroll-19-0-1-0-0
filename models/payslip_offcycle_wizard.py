# -*- coding: utf-8 -*-

from odoo import api, fields, models
from odoo.exceptions import UserError


class PhPayrollOffCyclePayslipWizard(models.TransientModel):
    _name = "ph.payroll.offcycle.payslip.wizard"
    _description = "Create Off-Cycle Payslip"

    company_id = fields.Many2one("res.company", required=True, default=lambda self: self.env.company)
    employee_id = fields.Many2one(
        "hr.employee",
        string="Employee",
        required=True,
        domain="[('company_id', '=', company_id)]",
    )
    date_from = fields.Date(required=True, default=fields.Date.context_today)
    date_to = fields.Date(required=True, default=fields.Date.context_today)

    structure_id = fields.Many2one(
        "ph.payroll.structure",
        string="Salary Structure",
        domain="[('company_id', '=', company_id)]",
        default=lambda self: self.env.company.ph_payroll_default_structure_id,
    )

    compute_after_create = fields.Boolean(string="Compute Sheet", default=True)

    @api.constrains("date_from", "date_to")
    def _check_dates(self):
        for w in self:
            if w.date_from and w.date_to and w.date_to < w.date_from:
                raise UserError("End date must be after start date.")

    def action_create_payslip(self):
        self.ensure_one()

        slip = (
            self.env["ph.payroll.payslip"]
            .sudo()
            .create(
                {
                    "employee_id": self.employee_id.id,
                    "date_from": self.date_from,
                    "date_to": self.date_to,
                    "structure_id": self.structure_id.id if self.structure_id else False,
                }
            )
        )

        if self.compute_after_create:
            slip.action_compute_sheet()

        return {
            "type": "ir.actions.act_window",
            "name": "Employee Payslip",
            "res_model": "ph.payroll.payslip",
            "view_mode": "form",
            "res_id": slip.id,
            "target": "current",
        }
