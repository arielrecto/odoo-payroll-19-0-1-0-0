# -*- coding: utf-8 -*-

from datetime import date, datetime, time, timedelta

import pytz

from odoo import api, fields, models
import logging

_logger = logging.getLogger(__name__)
from odoo.exceptions import UserError, ValidationError


class PhPayrollWorkEntry(models.Model):
    _name = "ph.payroll.work.entry"
    _description = "PH Payroll Work Entry"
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

    date_start = fields.Datetime(string="Start", required=True, index=True)
    date_stop = fields.Datetime(string="End", required=True, index=True)

    type_id = fields.Many2one(
        "ph.payroll.work.entry.type",
        string="Work Entry Type",
        index=True,
        ondelete="restrict",
        domain="[('company_id', '=', company_id)]",
        default=lambda self: self.env["ph.payroll.work.entry.type"].search(
            [("company_id", "=", self.env.company.id)], order="sequence, id", limit=1
        ),
    )

    kind = fields.Selection(
        related="type_id.kind",
        store=True,
        index=True,
    )

    duration_hours = fields.Float(string="Duration (Hours)", compute="_compute_duration", store=True)
    note = fields.Char(string="Note")

    state = fields.Selection(
        [("draft", "Draft"), ("validated", "Validated"), ("cancelled", "Cancelled")],
        string="Status",
        default="draft",
        required=True,
        index=True,
    )

    name = fields.Char(string="Description", compute="_compute_name", store=True)

    # Optional links (no hard dependency on Time Off / Timesheets apps)
    source_ref = fields.Reference(
        selection=[
            ("hr.leave", "Time Off"),
            ("account.analytic.line", "Timesheet"),
        ],
        string="Source Document",
        copy=False,
        readonly=True,
    )

    @api.depends("employee_id", "date_start", "date_stop", "type_id")
    def _compute_name(self):
        for rec in self:
            # Keep the label short to mimic Payroll's work entry grid (e.g., "A", "PTO").
            if rec.type_id and rec.type_id.code:
                rec.name = rec.type_id.code
            elif rec.type_id and rec.type_id.name:
                rec.name = rec.type_id.name
            else:
                rec.name = ""

    @api.depends("date_start", "date_stop")
    def _compute_duration(self):
        for rec in self:
            if not rec.date_start or not rec.date_stop:
                rec.duration_hours = 0.0
                continue
            start = rec.date_start
            stop = rec.date_stop
            if isinstance(start, str) or isinstance(stop, str):
                rec.duration_hours = 0.0
                continue
            delta = stop - start
            rec.duration_hours = max(0.0, delta.total_seconds() / 3600.0)

    @api.constrains("date_start", "date_stop")
    def _check_dates(self):
        for rec in self:
            if rec.date_start and rec.date_stop and rec.date_stop < rec.date_start:
                raise ValidationError("End date must be after start date.")

    def action_validate(self):
        self.write({"state": "validated"})

    def action_reset_to_draft(self):
        self.write({"state": "draft"})

    def action_cancel(self):
        self.write({"state": "cancelled"})

    # -------------------------------------------------------------------------
    # Default Payroll-like behavior helpers
    # -------------------------------------------------------------------------
    @api.model
    def _get_attendance_type(self, company):
        return (
            self.env["ph.payroll.work.entry.type"]
            .sudo()
            .search([("company_id", "=", company.id), ("kind", "=", "attendance")], order="sequence, id", limit=1)
        )

    @api.model
    def _get_leave_type(self, company):
        return (
            self.env["ph.payroll.work.entry.type"]
            .sudo()
            .search([("company_id", "=", company.id), ("kind", "=", "leave")], order="sequence, id", limit=1)
        )

    @api.model
    def _iter_days(self, date_from, date_to):
        day = date_from
        while day <= date_to:
            yield day
            day += timedelta(days=1)

    @api.model
    def _get_day_intervals(self, calendar, day):
        if not calendar:
            return []
        dow = str(day.weekday())
        attendances = calendar.attendance_ids.filtered(lambda a: a.dayofweek == dow)
        intervals = []
        for att in attendances:
            # Ignore break periods; work entries should reflect working time.
            if getattr(att, "day_period", False) == "break":
                continue
            if att.hour_from is None or att.hour_to is None:
                continue
            if float(att.hour_from) >= float(att.hour_to):
                continue
            intervals.append((float(att.hour_from), float(att.hour_to)))
        intervals.sort(key=lambda x: x[0])
        return intervals

    @api.model
    def _calendar_tz(self, calendar):
        tzname = getattr(calendar, "tz", False) or "UTC"
        try:
            return pytz.timezone(tzname)
        except Exception:
            return pytz.UTC

    @api.model
    def _calendar_local_to_utc_naive(self, calendar, local_dt):
        """Convert a *local* naive datetime in the calendar's timezone into UTC naive.

        Odoo stores datetimes as naive UTC in the database.
        """
        if not local_dt:
            return local_dt
        tz = self._calendar_tz(calendar)
        if local_dt.tzinfo is None:
            local_dt = tz.localize(local_dt)
        return local_dt.astimezone(pytz.UTC).replace(tzinfo=None)

    @api.model
    def _generate_attendance_entries(self, company, employees, date_from, date_to, attendance_type):
        if not attendance_type or not employees:
            return 0
        created = 0
        WorkEntry = self.sudo()
        for emp in employees:
            calendar = getattr(emp, "resource_calendar_id", False)
            if not calendar:
                continue
            for day in self._iter_days(date_from, date_to):
                for start_hour, end_hour in self._get_day_intervals(calendar, day):
                    start_local = datetime.combine(day, time.min) + timedelta(hours=start_hour)
                    stop_local = datetime.combine(day, time.min) + timedelta(hours=end_hour)

                    start_dt = self._calendar_local_to_utc_naive(calendar, start_local)
                    stop_dt = self._calendar_local_to_utc_naive(calendar, stop_local)

                    if WorkEntry.search_count(
                        [
                            ("employee_id", "=", emp.id),
                            ("type_id", "=", attendance_type.id),
                            ("date_start", "=", start_dt),
                            ("date_stop", "=", stop_dt),
                        ]
                    ):
                        continue

                    WorkEntry.create(
                        {
                            "employee_id": emp.id,
                            "date_start": start_dt,
                            "date_stop": stop_dt,
                            "type_id": attendance_type.id,
                            "state": "draft",
                        }
                    )
                    created += 1
        return created

    @api.model
    def _generate_time_off_entries(self, company, employees, date_from, date_to, leave_type):
        """If Time Off app is installed, mirror approved leaves as validated work entries."""
        if not leave_type or not employees:
            return 0
        if "hr.leave" not in self.env.registry.models:
            return 0

        Leave = self.env["hr.leave"].sudo()
        WorkEntry = self.sudo()

        # Use UTC boundaries for searches (datetimes are stored as UTC naive).
        dt_from = datetime.combine(date_from, time.min)
        dt_to = datetime.combine(date_to, time.max)

        leaves = Leave.search(
            [
                ("employee_id", "in", employees.ids),
                ("state", "in", ("validate", "validate1")),
                ("date_from", "<", dt_to),
                ("date_to", ">", dt_from),
            ]
        )
        if not leaves:
            return 0

        created = 0
        for leave in leaves:
            emp = leave.employee_id
            calendar = getattr(emp, "resource_calendar_id", False)
            if not calendar:
                continue

            # Clamp to requested range
            leave_start = max(leave.date_from, dt_from)
            leave_stop = min(leave.date_to, dt_to)
            day_from = leave_start.date()
            day_to = leave_stop.date()

            for day in self._iter_days(day_from, day_to):
                for start_hour, end_hour in self._get_day_intervals(calendar, day):
                    start_local = datetime.combine(day, time.min) + timedelta(hours=start_hour)
                    stop_local = datetime.combine(day, time.min) + timedelta(hours=end_hour)

                    start_dt = self._calendar_local_to_utc_naive(calendar, start_local)
                    stop_dt = self._calendar_local_to_utc_naive(calendar, stop_local)

                    # Only keep intervals overlapping the leave
                    if stop_dt <= leave_start or start_dt >= leave_stop:
                        continue

                    start_dt = max(start_dt, leave_start)
                    stop_dt = min(stop_dt, leave_stop)

                    if WorkEntry.search_count(
                        [
                            ("employee_id", "=", emp.id),
                            ("type_id", "=", leave_type.id),
                            ("date_start", "=", start_dt),
                            ("date_stop", "=", stop_dt),
                            ("source_ref", "=", f"hr.leave,{leave.id}"),
                        ]
                    ):
                        continue

                    WorkEntry.create(
                        {
                            "employee_id": emp.id,
                            "date_start": start_dt,
                            "date_stop": stop_dt,
                            "type_id": leave_type.id,
                            "state": "validated",
                            "note": leave.name or "Time Off",
                            "source_ref": f"hr.leave,{leave.id}",
                        }
                    )
                    created += 1
        return created

    @api.model
    def cron_generate_work_entries(self):
        """Auto-generate draft attendance work entries (and time off when available).

        This mimics the default Payroll app behavior where the grid is populated per employee.
        """
        Company = self.env["res.company"].sudo()
        Employee = self.env["hr.employee"].sudo()

        today = fields.Date.context_today(self)
        date_from = today - timedelta(days=15)
        date_to = today + timedelta(days=45)

        for company in Company.search([]):
            employees = Employee.search([("company_id", "=", company.id)])
            attendance_type = self._get_attendance_type(company)
            leave_type = self._get_leave_type(company)
            self._generate_attendance_entries(company, employees, date_from, date_to, attendance_type)
            self._generate_time_off_entries(company, employees, date_from, date_to, leave_type)
        return True

    @api.model
    def fields_view_get(self, view_id=None, view_type='form', toolbar=False, submenu=False):
        """Ensure work entries are generated when the Work Entries view is opened.

        This is a defensive server-side hook that triggers generation when the
        action sets `ph_payroll_auto_generate` in the context. It's more
        reliable than relying on client-side JS or domain parsing.
        """
        res = super().fields_view_get(view_id=view_id, view_type=view_type, toolbar=toolbar, submenu=submenu)
        try:
            if self.env.context.get('ph_payroll_auto_generate') and view_type in ('gantt', 'list', 'calendar'):
                # Call the existing generator which uses a sensible default window
                # (today -15 .. today +45) and respects employee calendars.
                self.sudo().cron_generate_work_entries()
        except Exception:
            _logger.exception('Failed to autogenerate work entries on view load')
        return res

    # ---------------------------------------------------------------------
    # Auto-generation on view load (to mimic default Payroll UX)
    # ---------------------------------------------------------------------
    @api.model
    def _ph_iter_domain_terms(self, domain):
        for token in domain or []:
            if isinstance(token, (list, tuple)):
                if len(token) == 3 and isinstance(token[0], str):
                    yield token
                else:
                    yield from self._ph_iter_domain_terms(token)

    @api.model
    def _ph_extract_requested_dates(self, domain):
        start_dt = None
        end_dt = None
        for field_name, operator, value in self._ph_iter_domain_terms(domain):
            if field_name not in ("date_start", "date_stop"):
                continue
            if operator not in (">=", ">", "<=", "<"):
                continue
            dt = fields.Datetime.to_datetime(value) if value else None
            if not dt:
                continue

            if operator in (">=", ">"):
                if start_dt is None or dt > start_dt:
                    start_dt = dt
            else:
                if end_dt is None or dt < end_dt:
                    end_dt = dt

        if not start_dt or not end_dt:
            today = fields.Date.context_today(self)
            return today - timedelta(days=15), today + timedelta(days=45)

        date_from = start_dt.date()
        date_to = end_dt.date()
        if date_to < date_from:
            date_from, date_to = date_to, date_from
        return date_from, date_to

    @api.model
    def _ph_extract_employee_ids(self, domain):
        emp_ids = set()
        for field_name, operator, value in self._ph_iter_domain_terms(domain):
            if field_name != "employee_id":
                continue
            if operator == "=":
                if value:
                    emp_ids.add(int(value))
            elif operator == "in" and value:
                emp_ids.update(int(v) for v in value)
        return list(emp_ids)

    @api.model
    def _ph_autogenerate_for_domain(self, domain):
        if not self.env.context.get("ph_payroll_auto_generate"):
            return
        if self.env.context.get("ph_payroll_auto_generate_skip"):
            return

        company_ids = self.env.context.get("allowed_company_ids") or [self.env.company.id]
        date_from, date_to = self._ph_extract_requested_dates(domain)

        Employee = self.env["hr.employee"].sudo()
        emp_ids = self._ph_extract_employee_ids(domain)
        if emp_ids:
            employees = Employee.browse(emp_ids).filtered(lambda e: e.company_id.id in company_ids)
        else:
            employees = Employee.search([("company_id", "in", company_ids)])

        if not employees:
            return

        for company in self.env["res.company"].sudo().browse(company_ids):
            company_emps = employees.filtered(lambda e: e.company_id.id == company.id)
            if not company_emps:
                continue
            attendance_type = self._get_attendance_type(company)
            leave_type = self._get_leave_type(company)
            gen_self = self.sudo().with_context(ph_payroll_auto_generate_skip=True)
            gen_self._generate_attendance_entries(company, company_emps, date_from, date_to, attendance_type)
            gen_self._generate_time_off_entries(company, company_emps, date_from, date_to, leave_type)

    @api.model
    def search_read(self, domain=None, fields=None, offset=0, limit=None, order=None):
        self._ph_autogenerate_for_domain(domain or [])
        return super().search_read(domain=domain, fields=fields, offset=offset, limit=limit, order=order)

    @api.model
    def read_group(self, domain, fields, groupby, offset=0, limit=None, orderby=False, lazy=True):
        self._ph_autogenerate_for_domain(domain or [])
        return super().read_group(domain, fields, groupby, offset=offset, limit=limit, orderby=orderby, lazy=lazy)

    def action_open_time_offs(self):
        if "hr.leave" not in self.env.registry.models:
            raise ValidationError("Time Off app is not installed.")
        self.ensure_one()
        date_from = self.date_start.date() if self.date_start else False
        date_to = self.date_stop.date() if self.date_stop else False
        domain = [("employee_id", "=", self.employee_id.id)]
        if date_from and date_to:
            domain += [("date_from", "<=", datetime.combine(date_to, time.max)), ("date_to", ">=", datetime.combine(date_from, time.min))]
        return {
            "type": "ir.actions.act_window",
            "name": "Time Off",
            "res_model": "hr.leave",
            "view_mode": "list,form,calendar",
            "target": "current",
            "domain": domain,
        }

    def action_open_timesheets(self):
        if "account.analytic.line" not in self.env.registry.models:
            raise ValidationError("Timesheets are not available.")
        self.ensure_one()
        date_from = self.date_start.date() if self.date_start else False
        date_to = self.date_stop.date() if self.date_stop else False
        domain = [("employee_id", "=", self.employee_id.id)]
        if date_from and date_to:
            domain += [("date", ">=", date_from), ("date", "<=", date_to)]
        return {
            "type": "ir.actions.act_window",
            "name": "Timesheets",
            "res_model": "account.analytic.line",
            "view_mode": "list,form",
            "target": "current",
            "domain": domain,
        }

    @api.model
    def action_open_time_offs_menu(self):
        """Menu action for Work Entries > Time Offs (no hard dependency)."""
        if "hr.leave" not in self.env.registry.models:
            raise UserError("Time Off app is not installed.")
        return {
            "type": "ir.actions.act_window",
            "name": "Time Offs",
            "res_model": "hr.leave",
            "view_mode": "list,form,calendar",
            "target": "current",
        }
