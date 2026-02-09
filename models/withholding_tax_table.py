# -*- coding: utf-8 -*-

from odoo import api, fields, models
from odoo.exceptions import ValidationError


class PhPayrollWithholdingTaxTable(models.Model):
    _name = "ph.payroll.withholding.table"
    _description = "Withholding Tax Table"
    _order = "company_id, schedule, effective_date desc, amount_from asc"

    active = fields.Boolean(default=True)

    company_id = fields.Many2one(
        "res.company",
        required=True,
        default=lambda self: self.env.company,
        index=True,
    )
    currency_id = fields.Many2one(related="company_id.currency_id", readonly=True)

    effective_date = fields.Date(
        required=True,
        default=fields.Date.context_today,
        index=True,
        help="Date this withholding tax table becomes effective for the company.",
    )

    schedule = fields.Selection(
        [
            ("monthly", "Monthly"),
            ("semi_monthly", "Semi-monthly"),
            ("weekly", "Weekly"),
            ("daily", "Daily"),
        ],
        required=True,
        default="monthly",
        index=True,
        help="Payroll period this table applies to.",
    )

    amount_from = fields.Monetary(
        string="Compensation From",
        required=True,
        currency_field="currency_id",
    )
    amount_to = fields.Monetary(
        string="Compensation To",
        required=True,
        currency_field="currency_id",
    )

    base_tax = fields.Monetary(
        string="Base Tax",
        required=True,
        currency_field="currency_id",
        help="Fixed tax amount for this bracket.",
    )
    excess_over = fields.Monetary(
        string="Excess Over",
        required=True,
        currency_field="currency_id",
        help="Apply the rate only on the amount exceeding this threshold.",
    )
    rate = fields.Float(
        string="Rate",
        required=True,
        digits=(16, 6),
        help="Tax rate to apply on the excess amount (e.g. 0.20 for 20%).",
    )

    name = fields.Char(compute="_compute_name", store=False)

    @api.depends("schedule", "amount_from", "amount_to")
    def _compute_name(self):
        for rec in self:
            rec.name = f"{dict(self._fields['schedule'].selection).get(rec.schedule)}: {rec.amount_from:g} - {rec.amount_to:g}"

    @api.constrains("amount_from", "amount_to")
    def _check_amount_range(self):
        for rec in self:
            if rec.amount_from < 0 or rec.amount_to < 0:
                raise ValidationError("Compensation range must be non-negative.")
            if rec.amount_from > rec.amount_to:
                raise ValidationError("Compensation From must be less than or equal to Compensation To.")

    @api.constrains("rate")
    def _check_rate(self):
        for rec in self:
            if rec.rate < 0 or rec.rate > 1:
                raise ValidationError("Rate must be between 0 and 1.")

    @api.constrains("company_id", "schedule", "effective_date", "amount_from", "amount_to", "active")
    def _check_no_overlap(self):
        for rec in self:
            if not rec.active:
                continue
            domain = [
                ("id", "!=", rec.id),
                ("active", "=", True),
                ("company_id", "=", rec.company_id.id),
                ("schedule", "=", rec.schedule),
                ("effective_date", "=", rec.effective_date),
                ("amount_from", "<=", rec.amount_to),
                ("amount_to", ">=", rec.amount_from),
            ]
            if self.search_count(domain):
                raise ValidationError(
                    "Withholding tax ranges cannot overlap for the same company, schedule, and effective date."
                )

    @api.model
    def compute_tax(self, taxable_amount, schedule="monthly", company_id=None, date=None):
        """Compute withholding tax for a taxable amount using the latest effective table.

        Returns a dict: {"tax": x, "rule_id": id, "schedule": schedule}

        Formula: tax = base_tax + max(0, taxable_amount - excess_over) * rate
        """
        company = self.env["res.company"].browse(company_id) if company_id else self.env.company
        date = date or fields.Date.context_today(self)

        latest = self.search(
            [
                ("company_id", "=", company.id),
                ("active", "=", True),
                ("schedule", "=", schedule),
                ("effective_date", "<=", date),
            ],
            order="effective_date desc",
            limit=1,
        )
        if not latest:
            return {"tax": 0.0, "rule_id": False, "schedule": schedule}

        effective = latest.effective_date
        line = self.search(
            [
                ("company_id", "=", company.id),
                ("active", "=", True),
                ("schedule", "=", schedule),
                ("effective_date", "=", effective),
                ("amount_from", "<=", taxable_amount),
                ("amount_to", ">=", taxable_amount),
            ],
            limit=1,
        )
        if not line:
            return {"tax": 0.0, "rule_id": False, "schedule": schedule}

        base_tax = float(line.base_tax or 0.0)
        excess_over = float(line.excess_over or 0.0)
        rate = float(line.rate or 0.0)

        excess = max(0.0, float(taxable_amount or 0.0) - excess_over)
        tax = base_tax + excess * rate
        return {"tax": tax, "rule_id": line.id, "schedule": schedule}
