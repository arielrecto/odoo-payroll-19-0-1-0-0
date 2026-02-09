# -*- coding: utf-8 -*-

from odoo import api, fields, models


_ACCOUNT_FIELDS = (
    "ph_payroll_salary_expense_account_id",
    "ph_payroll_salary_payable_account_id",
    "ph_payroll_sss_expense_account_id",
    "ph_payroll_sss_payable_account_id",
    "ph_payroll_pagibig_expense_account_id",
    "ph_payroll_pagibig_payable_account_id",
    "ph_payroll_philhealth_expense_account_id",
    "ph_payroll_philhealth_payable_account_id",
    "ph_payroll_withholding_tax_payable_account_id",
)


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    def _ph_payroll_account_domain(self):
        company = self.company_id or self.env.company
        if not company or not getattr(company, "ph_payroll_has_coa", False):
            return [("id", "=", False)]

        Account = self.env["account.account"]
        if "company_id" in Account._fields:
            return [("company_id", "=", company.id)]
        if "company_ids" in Account._fields:
            return [("company_ids", "in", company.id)]
        return [("id", "=", False)]

    ph_payroll_has_coa = fields.Boolean(related="company_id.ph_payroll_has_coa")

    ph_payroll_salary_expense_account_id = fields.Many2one(
        related="company_id.ph_payroll_salary_expense_account_id",
        readonly=False,
        domain=lambda self: self._ph_payroll_account_domain(),
    )
    ph_payroll_salary_payable_account_id = fields.Many2one(
        related="company_id.ph_payroll_salary_payable_account_id",
        readonly=False,
        domain=lambda self: self._ph_payroll_account_domain(),
    )

    ph_payroll_sss_expense_account_id = fields.Many2one(
        related="company_id.ph_payroll_sss_expense_account_id",
        readonly=False,
        domain=lambda self: self._ph_payroll_account_domain(),
    )
    ph_payroll_sss_payable_account_id = fields.Many2one(
        related="company_id.ph_payroll_sss_payable_account_id",
        readonly=False,
        domain=lambda self: self._ph_payroll_account_domain(),
    )

    ph_payroll_pagibig_expense_account_id = fields.Many2one(
        related="company_id.ph_payroll_pagibig_expense_account_id",
        readonly=False,
        domain=lambda self: self._ph_payroll_account_domain(),
    )
    ph_payroll_pagibig_payable_account_id = fields.Many2one(
        related="company_id.ph_payroll_pagibig_payable_account_id",
        readonly=False,
        domain=lambda self: self._ph_payroll_account_domain(),
    )

    ph_payroll_philhealth_expense_account_id = fields.Many2one(
        related="company_id.ph_payroll_philhealth_expense_account_id",
        readonly=False,
        domain=lambda self: self._ph_payroll_account_domain(),
    )
    ph_payroll_philhealth_payable_account_id = fields.Many2one(
        related="company_id.ph_payroll_philhealth_payable_account_id",
        readonly=False,
        domain=lambda self: self._ph_payroll_account_domain(),
    )

    ph_payroll_withholding_tax_payable_account_id = fields.Many2one(
        related="company_id.ph_payroll_withholding_tax_payable_account_id",
        readonly=False,
        domain=lambda self: self._ph_payroll_account_domain(),
    )

    ph_payroll_default_structure_id = fields.Many2one(
        related="company_id.ph_payroll_default_structure_id",
        readonly=False,
        domain=lambda self: [('company_id', '=', self.company_id.id)] if self.company_id else [],
    )

    @api.onchange("company_id")
    def _onchange_company_id_ph_payroll_account_domains(self):
        if not self.company_id:
            return

        Account = self.env["account.account"]
        if "company_id" in Account._fields:
            company_domain = lambda: [("company_id", "=", self.company_id.id)]
        elif "company_ids" in Account._fields:
            company_domain = lambda: [("company_ids", "in", self.company_id.id)]
        else:
            company_domain = lambda: []

        if not self.company_id.ph_payroll_has_coa:
            for fname in _ACCOUNT_FIELDS:
                self[fname] = False
            return {"domain": {fname: [("id", "=", False)] for fname in _ACCOUNT_FIELDS}}

        return {
            "domain": {
                fname: company_domain() for fname in _ACCOUNT_FIELDS
            }
        }
