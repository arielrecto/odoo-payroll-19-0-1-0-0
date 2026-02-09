# -*- coding: utf-8 -*-

from datetime import datetime, time, timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError


class PhPayrollWorkEntryGenerateWizard(models.TransientModel):
    _name = "ph.payroll.work.entry.generate.wizard"
    _description = "Generate PH Payroll Work Entries"

    company_id = fields.Many2one("res.company", required=True, default=lambda self: self.env.company)
    date_from = fields.Date(required=True, default=fields.Date.context_today)
    date_to = fields.Date(required=True, default=fields.Date.context_today)

    employee_ids = fields.Many2many(
        "hr.employee",
        string="Employees",
        domain="[('company_id', '=', company_id)]",
        help="If empty, generates for all employees in the company.",
    )

    attendance_type_id = fields.Many2one(
        "ph.payroll.work.entry.type",
        string="Attendance Type",
        required=True,
        domain="[('company_id', '=', company_id), ('kind', '=', 'attendance')]",
    )

    replace_draft = fields.Boolean(
        string="Replace Draft Entries",
        default=True,
        help="If enabled, deletes draft work entries in the period for the selected employees before generating.",
    )

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        company = self.env.company
        if "company_id" in fields_list:
            res["company_id"] = company.id
        if "attendance_type_id" in fields_list:
            t = self.env["ph.payroll.work.entry.type"].search(
                [("company_id", "=", company.id), ("kind", "=", "attendance")],
                order="sequence, id",
                limit=1,
            )
            if t:
                res["attendance_type_id"] = t.id
        return res

    def _iter_days(self, date_from, date_to):
        day = date_from
        while day <= date_to:
            yield day
            day += timedelta(days=1)

    def _get_day_intervals(self, calendar, day):
        """Return a list of (hour_from, hour_to) intervals for the day based on calendar attendances."""
        if not calendar:
            return []

        dow = str(day.weekday())  # Monday=0
        attendances = calendar.attendance_ids.filtered(lambda a: a.dayofweek == dow)
        if not attendances:
            return []

        intervals = []
        for att in attendances:
            if getattr(att, "day_period", False) == "break":
                continue
            if att.hour_from is None or att.hour_to is None:
                continue
            if float(att.hour_from) >= float(att.hour_to):
                continue
            intervals.append((float(att.hour_from), float(att.hour_to)))

        intervals.sort(key=lambda x: x[0])
        return intervals

    def _get_employee_calendar(self, employee):
        return getattr(employee, "resource_calendar_id", False)

    def action_generate(self):
        self.ensure_one()
        if self.date_to < self.date_from:
            raise UserError("End date must be after start date.")

        Employee = self.env["hr.employee"].sudo()
        WorkEntry = self.env["ph.payroll.work.entry"].sudo()

        employees = self.employee_ids
        if not employees:
            employees = Employee.search([("company_id", "=", self.company_id.id)])
        if not employees:
            return {"type": "ir.actions.act_window_close"}

        missing_schedule_emps = employees.filtered(lambda e: not getattr(e, "resource_calendar_id", False))
        if missing_schedule_emps:
            sample = ", ".join(missing_schedule_emps[:20].mapped("name"))
            more = "" if len(missing_schedule_emps) <= 20 else f" (+{len(missing_schedule_emps) - 20} more)"
            raise UserError(
                "Cannot generate Work Entries because some employees have no Working Hours set in the Payroll tab. "
                "Open Employee → Payroll tab → Schedule → Working Hours.\n\n"
                f"Employees: {sample}{more}"
            )

        if self.replace_draft:
            WorkEntry.search(
                [
                    ("employee_id", "in", employees.ids),
                    ("state", "=", "draft"),
                    ("date_start", "<", datetime.combine(self.date_to, time.max)),
                    ("date_stop", ">", datetime.combine(self.date_from, time.min)),
                ]
            ).unlink()

        created = 0
        WorkEntryModel = self.env["ph.payroll.work.entry"].sudo()
        for emp in employees:
            for day in self._iter_days(self.date_from, self.date_to):
                calendar = self._get_employee_calendar(emp)
                for start_hour, end_hour in self._get_day_intervals(calendar, day):
                    start_local = datetime.combine(day, time.min) + timedelta(hours=start_hour)
                    stop_local = datetime.combine(day, time.min) + timedelta(hours=end_hour)

                    start_dt = WorkEntryModel._calendar_local_to_utc_naive(calendar, start_local)
                    stop_dt = WorkEntryModel._calendar_local_to_utc_naive(calendar, stop_local)

                    # Avoid duplicates
                    existing = WorkEntry.search_count(
                        [
                            ("employee_id", "=", emp.id),
                            ("type_id", "=", self.attendance_type_id.id),
                            ("date_start", "=", start_dt),
                            ("date_stop", "=", stop_dt),
                        ]
                    )
                    if existing:
                        continue

                    WorkEntry.create(
                        {
                            "employee_id": emp.id,
                            "date_start": start_dt,
                            "date_stop": stop_dt,
                            "type_id": self.attendance_type_id.id,
                            "state": "draft",
                        }
                    )
                    created += 1

        return {"type": "ir.actions.act_window_close"}


class PhPayrollWorkEntryResetWizard(models.TransientModel):
    _name = "ph.payroll.work.entry.reset.wizard"
    _description = "Reset PH Payroll Work Entries"

    company_id = fields.Many2one("res.company", required=True, default=lambda self: self.env.company)
    date_from = fields.Date(required=True, default=fields.Date.context_today)
    date_to = fields.Date(required=True, default=fields.Date.context_today)
    employee_ids = fields.Many2many(
        "hr.employee",
        string="Employees",
        domain="[('company_id', '=', company_id)]",
        help="If empty, resets for all employees in the company.",
    )

    def action_reset(self):
        self.ensure_one()
        if self.date_to < self.date_from:
            raise UserError("End date must be after start date.")

        Employee = self.env["hr.employee"].sudo()
        WorkEntry = self.env["ph.payroll.work.entry"].sudo()

        employees = self.employee_ids
        if not employees:
            employees = Employee.search([("company_id", "=", self.company_id.id)])

        WorkEntry.search(
            [
                ("employee_id", "in", employees.ids),
                ("state", "!=", "cancelled"),
                ("date_start", "<", datetime.combine(self.date_to, time.max)),
                ("date_stop", ">", datetime.combine(self.date_from, time.min)),
            ]
        ).unlink()

        return {"type": "ir.actions.act_window_close"}


class PhPayrollGeneratePayRunWizard(models.TransientModel):
    _name = "ph.payroll.generate.pay.run.wizard"
    _description = "Generate PH Payroll Pay Run"

    company_id = fields.Many2one("res.company", required=True, default=lambda self: self.env.company)
    date_from = fields.Date(required=True, default=fields.Date.context_today)
    date_to = fields.Date(required=True, default=fields.Date.context_today)

    structure_id = fields.Many2one(
        "ph.payroll.structure",
        string="Salary Structure",
        domain="[('company_id', '=', company_id)]",
        default=lambda self: self.env.company.ph_payroll_default_structure_id,
    )

    compute_after_create = fields.Boolean(string="Compute Payslips", default=True)

    def action_generate(self):
        self.ensure_one()
        if self.date_to < self.date_from:
            raise UserError("End date must be after start date.")

        run = (
            self.env["ph.payroll.payslip.run"]
            .sudo()
            .create(
                {
                    "name": f"Pay Run {self.date_from} - {self.date_to}",
                    "company_id": self.company_id.id,
                    "date_from": self.date_from,
                    "date_to": self.date_to,
                    "structure_id": self.structure_id.id if self.structure_id else False,
                }
            )
        )
        run.action_generate_payslips()
        if self.compute_after_create:
            run.action_compute_payslips()

        return {
            "type": "ir.actions.act_window",
            "name": "Payslip Batch",
            "res_model": "ph.payroll.payslip.run",
            "view_mode": "form",
            "res_id": run.id,
            "target": "current",
        }
