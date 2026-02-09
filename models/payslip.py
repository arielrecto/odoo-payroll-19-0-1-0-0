# -*- coding: utf-8 -*-

from datetime import timedelta
from types import SimpleNamespace

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError


class PhPayrollPayslip(models.Model):
    _name = "ph.payroll.payslip"
    _description = "PH Payroll Payslip"
    _order = "date_to desc, id desc"

    name = fields.Char(string="Payslip Reference", required=True, default="New", copy=False)

    employee_id = fields.Many2one(
        "hr.employee",
        string="Employee",
        required=True,
        index=True,
        ondelete="restrict",
    )
    company_id = fields.Many2one(
        "res.company",
        string="Company",
        related="employee_id.company_id",
        store=True,
        readonly=True,
        index=True,
    )
    currency_id = fields.Many2one(
        "res.currency",
        related="company_id.currency_id",
        string="Currency",
        readonly=True,
    )

    date_from = fields.Date(string="Period Start", required=True, index=True)
    date_to = fields.Date(string="Period End", required=True, index=True)

    structure_id = fields.Many2one(
        "ph.payroll.structure",
        string="Salary Structure",
        domain="[('company_id', '=', company_id)]",
        help="Salary structure that defines which salary rules are applied.",
    )

    run_id = fields.Many2one("ph.payroll.payslip.run", string="Batch", ondelete="set null")

    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("computed", "Computed"),
            ("done", "Validated"),
            ("paid", "Paid"),
            ("cancelled", "Cancelled"),
        ],
        string="Status",
        default="draft",
        required=True,
        index=True,
    )

    period_display = fields.Char(string="Period", compute="_compute_period_display", store=True)

    worked_day_ids = fields.One2many(
        "ph.payroll.payslip.worked.day",
        "payslip_id",
        string="Worked Days",
        copy=False,
    )

    input_line_ids = fields.One2many(
        "ph.payroll.payslip.input",
        "payslip_id",
        string="Salary Inputs",
        copy=False,
    )

    line_ids = fields.One2many(
        "ph.payroll.payslip.line",
        "payslip_id",
        string="Payslip Lines",
        copy=False,
    )

    amount_basic = fields.Monetary(string="Basic", currency_field="currency_id", compute="_compute_totals", store=True)
    amount_gross = fields.Monetary(string="Gross", currency_field="currency_id", compute="_compute_totals", store=True)
    amount_net = fields.Monetary(string="Net", currency_field="currency_id", compute="_compute_totals", store=True)
    amount_employer_cost = fields.Monetary(
        string="Employer Cost",
        currency_field="currency_id",
        compute="_compute_totals",
        store=True,
    )

    work_entry_count = fields.Integer(string="Work Entries", compute="_compute_work_entry_count")

    note = fields.Text(string="Notes")

    _sql_constraints = [
        ("date_check", "CHECK(date_to >= date_from)", "End date must be after start date."),
    ]

    @api.depends("date_from", "date_to")
    def _compute_period_display(self):
        for slip in self:
            if slip.date_from and slip.date_to:
                slip.period_display = f"{slip.date_from} → {slip.date_to}"
            else:
                slip.period_display = ""

    @api.depends("line_ids.total", "line_ids.code")
    def _compute_totals(self):
        for slip in self:
            basic = 0.0
            gross = 0.0
            net = 0.0
            employer_contrib = 0.0
            for line in slip.line_ids:
                if line.code == "BASIC":
                    basic = line.total
                if line.code == "GROSS":
                    gross = line.total
                if line.code == "NET":
                    net = line.total
                if line.code and line.code.endswith("_ER"):
                    employer_contrib += line.total
            slip.amount_basic = basic
            slip.amount_gross = gross
            slip.amount_net = net
            slip.amount_employer_cost = gross + employer_contrib

    def _get_work_entry_domain(self):
        self.ensure_one()
        start_dt = fields.Datetime.to_datetime(self.date_from)
        stop_dt = fields.Datetime.to_datetime(self.date_to) + timedelta(days=1)
        return [
            ("employee_id", "=", self.employee_id.id),
            ("state", "!=", "cancelled"),
            ("date_start", "<", stop_dt),
            ("date_stop", ">", start_dt),
        ]

    def _compute_work_entry_count(self):
        WorkEntry = self.env["ph.payroll.work.entry"].sudo()
        for slip in self:
            if not slip.employee_id or not slip.date_from or not slip.date_to:
                slip.work_entry_count = 0
                continue
            slip.work_entry_count = WorkEntry.search_count(slip._get_work_entry_domain())

    @api.constrains("date_from", "date_to")
    def _check_dates(self):
        for rec in self:
            if rec.date_from and rec.date_to and rec.date_to < rec.date_from:
                raise ValidationError("End date must be after start date.")

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get("name", "New") == "New":
                vals["name"] = self.env["ir.sequence"].next_by_code("ph.payroll.payslip") or "New"
        return super().create(vals_list)

    def action_compute_sheet(self):
        for slip in self:
            if slip.state in ("done", "paid", "cancelled"):
                raise UserError("You cannot compute a validated/paid/cancelled payslip.")
            slip._compute_worked_days()
            slip._compute_lines()
            # Align with Odoo Payroll: computing a sheet puts it in Validated.
            slip.state = "done"

    def action_mark_paid(self):
        self.filtered(lambda s: s.state == "done").write({"state": "paid"})

    def action_unpaid(self):
        self.filtered(lambda s: s.state == "paid").write({"state": "done"})

    def action_revert(self):
        self.filtered(lambda s: s.state in ("done", "paid", "computed")).write({"state": "draft"})

    def action_reset_to_draft(self):
        self.action_revert()

    def action_cancel(self):
        self.write({"state": "cancelled"})

    def action_open_work_entries(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": "Work Entries",
            "res_model": "ph.payroll.work.entry",
            "view_mode": "gantt,list,form",
            "target": "current",
            "domain": self._get_work_entry_domain(),
            "context": {"search_default_active": 1},
        }

    def _get_calendar(self):
        self.ensure_one()
        return getattr(self.employee_id, "resource_calendar_id", False)

    def _get_day_intervals(self, calendar, day):
        if not calendar:
            return []
        dow = str(day.weekday())
        attendances = calendar.attendance_ids.filtered(lambda a: a.dayofweek == dow)
        intervals = []
        for att in attendances:
            if att.hour_from is None or att.hour_to is None:
                continue
            if float(att.hour_from) >= float(att.hour_to):
                continue
            intervals.append((float(att.hour_from), float(att.hour_to)))
        intervals.sort(key=lambda x: x[0])
        return intervals

    def _compute_planned_hours(self, calendar):
        self.ensure_one()
        if not calendar or not self.date_from or not self.date_to:
            return 0.0
        total = 0.0
        day = self.date_from
        while day <= self.date_to:
            for h_from, h_to in self._get_day_intervals(calendar, day):
                total += max(0.0, h_to - h_from)
            day += timedelta(days=1)
        return total

    def _compute_worked_days(self):
        self.ensure_one()
        self.worked_day_ids.unlink()

        WorkEntry = self.env["ph.payroll.work.entry"].sudo()
        entries = WorkEntry.search(self._get_work_entry_domain())
        if not entries:
            return

        calendar = self._get_calendar()
        hours_per_day = float(getattr(calendar, "hours_per_day", 0.0) or 0.0) or 8.0
        planned_hours = self._compute_planned_hours(calendar)

        hours_by_type = {}
        for e in entries:
            if not e.type_id:
                continue
            hours_by_type.setdefault(e.type_id, 0.0)
            hours_by_type[e.type_id] += float(e.duration_hours or 0.0)

        monthly_wage = float(getattr(self.employee_id, "ph_monthly_wage", 0.0) or 0.0)

        line_vals = []
        seq = 10
        for wtype, hours in sorted(hours_by_type.items(), key=lambda kv: (kv[0].sequence, kv[0].id)):
            days = hours / hours_per_day if hours_per_day else 0.0
            amount = 0.0
            if wtype.kind == "attendance" and planned_hours:
                amount = monthly_wage * (hours / planned_hours)
            line_vals.append(
                {
                    "payslip_id": self.id,
                    "sequence": seq,
                    "type_id": wtype.id,
                    "name": wtype.name,
                    "code": wtype.code,
                    "number_of_days": days,
                    "number_of_hours": hours,
                    "amount": amount,
                }
            )
            seq += 10

        self.env["ph.payroll.payslip.worked.day"].create(line_vals)

    def _compute_lines(self):
        self.ensure_one()

        self.line_ids.unlink()

        employee = self.employee_id
        company = self.company_id

        if not self.structure_id and company.ph_payroll_default_structure_id:
            self.structure_id = company.ph_payroll_default_structure_id

        Rule = self.env["ph.payroll.rule"]
        if self.structure_id:
            rules = Rule.search(
                [("active", "=", True), ("id", "in", self.structure_id.rule_ids.ids)],
                order="sequence, id",
            )
        else:
            rules = Rule.search([("active", "=", True)], order="sequence, id")

        # Provide a contract-like object so seeded rules that reference `contract.wage` keep working.
        monthly_wage = float(getattr(employee, "ph_monthly_wage", 0.0) or 0.0)
        calendar = self._get_calendar()
        planned_hours = self._compute_planned_hours(calendar)
        attendance_hours = sum(
            self.worked_day_ids.filtered(lambda wd: wd.type_id and wd.type_id.kind == "attendance").mapped("number_of_hours")
        )
        prorated_wage = monthly_wage
        if planned_hours and attendance_hours:
            prorated_wage = monthly_wage * (float(attendance_hours) / float(planned_hours))
        contract = SimpleNamespace(wage=float(prorated_wage or 0.0))

        localdict = {
            "employee": employee,
            "company": company,
            "payslip": self,
            "contract": contract,
            "rules": {},
            "categories": {},
            "worked_days": {},
            "inputs": {},
        }

        for wd in self.worked_day_ids:
            if not wd.code:
                continue
            localdict["worked_days"][wd.code] = {
                "days": wd.number_of_days,
                "hours": wd.number_of_hours,
                "amount": wd.amount,
            }

        for inp in self.input_line_ids:
            if not inp.code:
                continue
            localdict["inputs"][inp.code] = float(inp.amount or 0.0)

        # Inject helper functions once per computation
        helpers = self.env["ph.payroll.compute.helper"].get_localdict_helpers(
            company_id=company.id, date=self.date_to
        )
        localdict.update(helpers)

        # Apply salary adjustments (approved) as category totals + also expose in localdict inputs.
        adjustments = self.env["ph.payroll.salary.adjustment"].search(
            [
                ("employee_id", "=", employee.id),
                ("state", "=", "approved"),
                ("date_start", "<=", self.date_to),
                "|",
                ("date_end", "=", False),
                ("date_end", ">=", self.date_from),
            ]
        )

        adj_allow = 0.0
        adj_ded = 0.0
        for adj in adjustments:
            if adj.adjustment_type in ("allowance", "bonus", "other"):
                adj_allow += adj.amount
            elif adj.adjustment_type == "deduction":
                adj_ded += adj.amount

        localdict["inputs"]["ADJ_ALLOW"] = adj_allow
        localdict["inputs"]["ADJ_DED"] = adj_ded

        # Pre-fill categories so seeded GROSS rule (BASIC + ALW) can include adjustments.
        if adj_allow:
            localdict["categories"]["ALW"] = adj_allow

        # Ensure deductions affect NET computation consistently.
        if adj_ded:
            localdict["categories"]["DED"] = adj_ded

        # Execute rules
        line_vals = []
        for rule in rules:
            amount = rule.compute_rule(localdict)

            localdict["rules"][rule.code] = amount

            cat_code = rule.category_id.code
            localdict["categories"][cat_code] = localdict["categories"].get(cat_code, 0.0) + amount

            line_vals.append(
                {
                    "payslip_id": self.id,
                    "rule_id": rule.id,
                    "name": rule.name,
                    "code": rule.code,
                    "category_id": rule.category_id.id,
                    "amount": amount,
                    "quantity": 1.0,
                    "rate": 100.0,
                }
            )

        # Add a dedicated Salary Adjustments line (optional but makes it visible)
        if adj_allow:
            line_vals.append(
                {
                    "payslip_id": self.id,
                    "rule_id": False,
                    "name": "Salary Adjustments (Allowances)",
                    "code": "ADJ_ALW",
                    "category_id": self.env["ph.payroll.rule.category"].search([("code", "=", "ALW")], limit=1).id,
                    "amount": adj_allow,
                    "quantity": 1.0,
                    "rate": 100.0,
                }
            )
        if adj_ded:
            line_vals.append(
                {
                    "payslip_id": self.id,
                    "rule_id": False,
                    "name": "Salary Adjustments (Deductions)",
                    "code": "ADJ_DED",
                    "category_id": self.env["ph.payroll.rule.category"].search([("code", "=", "DED")], limit=1).id,
                    "amount": abs(adj_ded),
                    "quantity": 1.0,
                    "rate": 100.0,
                }
            )

        self.env["ph.payroll.payslip.line"].create(line_vals)
