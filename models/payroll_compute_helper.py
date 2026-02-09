# -*- coding: utf-8 -*-

from odoo import api, models


class PhPayrollComputeHelper(models.AbstractModel):
    """
    Helper mixin that provides contribution/tax lookup methods
    for use in salary rule Python code execution context.
    """

    _name = "ph.payroll.compute.helper"
    _description = "Philippine Payroll Computation Helpers"

    @api.model
    def get_localdict_helpers(self, company_id=None, date=None):
        """
        Return a dict of helper functions to inject into salary rule evaluation context.
        These allow rules to call contribution tables easily.
        """
        company = self.env["res.company"].browse(company_id) if company_id else self.env.company
        date = date or self.env.context.get("date_to") or self.env.context.get("date")

        # Cache within a single rule evaluation context to keep EE/ER aligned.
        # Keyed by (kind, base_amount, schedule)
        cache = {}

        def compute_sss(base_amount):
            """Lookup SSS contribution."""
            key = ("sss", float(base_amount or 0.0))
            if key not in cache:
                cache[key] = (
                    self.env["ph.payroll.sss.table"]
                    .sudo()
                    .get_contribution(base_amount, company_id=company.id, date=date)
                )
            return cache[key]

        def compute_philhealth(base_amount):
            """Lookup PhilHealth contribution."""
            key = ("philhealth", float(base_amount or 0.0))
            if key not in cache:
                cache[key] = (
                    self.env["ph.payroll.philhealth.table"]
                    .sudo()
                    .get_contribution(base_amount, company_id=company.id, date=date)
                )
            return cache[key]

        def compute_pagibig(base_amount):
            """Lookup Pag-IBIG contribution."""
            key = ("pagibig", float(base_amount or 0.0))
            if key not in cache:
                cache[key] = (
                    self.env["ph.payroll.pagibig.table"]
                    .sudo()
                    .get_contribution(base_amount, company_id=company.id, date=date)
                )
            return cache[key]

        def compute_tax(taxable_amount, schedule="monthly"):
            """Lookup withholding tax."""
            key = ("tax", float(taxable_amount or 0.0), schedule)
            if key not in cache:
                cache[key] = (
                    self.env["ph.payroll.withholding.table"]
                    .sudo()
                    .compute_tax(
                        taxable_amount,
                        schedule=schedule,
                        company_id=company.id,
                        date=date,
                    )
                )
            return cache[key]

        def get_rule_param(code, default=0.0):
            """Fetch a rule parameter for the company and date.

            Mirrors the idea of hr_payroll rule parameters, but scoped to PH Payroll.
            """
            return (
                self.env["ph.payroll.rule.parameter"]
                .sudo()
                .get_parameter(code, company_id=company.id, date=date, default=default)
            )

        return {
            "compute_sss": compute_sss,
            "compute_philhealth": compute_philhealth,
            "compute_pagibig": compute_pagibig,
            "compute_tax": compute_tax,
            "get_rule_param": get_rule_param,
        }
