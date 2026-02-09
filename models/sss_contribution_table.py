# -*- coding: utf-8 -*-

from odoo import api, fields, models
from odoo.exceptions import ValidationError


class PhPayrollSSSContributionTable(models.Model):
    _name = "ph.payroll.sss.table"
    _description = "SSS Contribution Table"
    _order = "company_id, effective_date desc, salary_from asc"

    active = fields.Boolean(default=True)

    company_id = fields.Many2one(
        "res.company",
        required=True,
        default=lambda self: self.env.company,
        index=True,
    )
    currency_id = fields.Many2one(
        related="company_id.currency_id",
        store=False,
        readonly=True,
    )

    effective_date = fields.Date(
        required=True,
        default=fields.Date.context_today,
        index=True,
        help="Date this table becomes effective for the company.",
    )

    salary_from = fields.Monetary(required=True, currency_field="currency_id")
    salary_to = fields.Monetary(required=True, currency_field="currency_id")

    employee_contribution = fields.Monetary(
        string="Employee Share",
        required=True,
        currency_field="currency_id",
    )
    employer_contribution = fields.Monetary(
        string="Employer Share",
        required=True,
        currency_field="currency_id",
    )

    total_contribution = fields.Monetary(
        compute="_compute_total_contribution",
        currency_field="currency_id",
        store=False,
    )

    name = fields.Char(compute="_compute_name", store=False)

    @api.depends("salary_from", "salary_to", "employee_contribution", "employer_contribution")
    def _compute_name(self):
        for rec in self:
            rec.name = f"{rec.salary_from:g} - {rec.salary_to:g}"

    @api.depends("employee_contribution", "employer_contribution")
    def _compute_total_contribution(self):
        for rec in self:
            rec.total_contribution = (rec.employee_contribution or 0.0) + (rec.employer_contribution or 0.0)

    @api.constrains("salary_from", "salary_to")
    def _check_salary_range(self):
        for rec in self:
            if rec.salary_from < 0 or rec.salary_to < 0:
                raise ValidationError("Salary range must be non-negative.")
            if rec.salary_from > rec.salary_to:
                raise ValidationError("Salary From must be less than or equal to Salary To.")

    @api.constrains("company_id", "effective_date", "salary_from", "salary_to", "active")
    def _check_no_overlap(self):
        for rec in self:
            if not rec.active:
                continue
            domain = [
                ("id", "!=", rec.id),
                ("active", "=", True),
                ("company_id", "=", rec.company_id.id),
                ("effective_date", "=", rec.effective_date),
                ("salary_from", "<=", rec.salary_to),
                ("salary_to", ">=", rec.salary_from),
            ]
            if self.search_count(domain):
                raise ValidationError(
                    "SSS salary ranges cannot overlap for the same company and effective date."
                )

    @api.model
    def get_contribution(self, base_amount, company_id=None, date=None):
        """Lookup the contribution bracket for a base amount.

        This is intended for future payslip computation. Returns a dict:
        {"employee": x, "employer": y, "total": z, "rule_id": record_id}
        """
        company = self.env["res.company"].browse(company_id) if company_id else self.env.company
        date = date or fields.Date.context_today(self)

        # Pick the latest effective table <= date
        candidates = self.search(
            [
                ("company_id", "=", company.id),
                ("active", "=", True),
                ("effective_date", "<=", date),
            ],
            order="effective_date desc",
            limit=1,
        )
        if not candidates:
            return {"employee": 0.0, "employer": 0.0, "total": 0.0, "rule_id": False}

        effective = candidates.effective_date
        line = self.search(
            [
                ("company_id", "=", company.id),
                ("active", "=", True),
                ("effective_date", "=", effective),
                ("salary_from", "<=", base_amount),
                ("salary_to", ">=", base_amount),
            ],
            limit=1,
        )
        if not line:
            return {"employee": 0.0, "employer": 0.0, "total": 0.0, "rule_id": False}

        employee = float(line.employee_contribution or 0.0)
        employer = float(line.employer_contribution or 0.0)
        return {"employee": employee, "employer": employer, "total": employee + employer, "rule_id": line.id}
