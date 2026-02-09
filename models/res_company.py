# -*- coding: utf-8 -*-

from odoo import api, fields, models


class ResCompany(models.Model):
    _inherit = "res.company"

    ph_payroll_has_coa = fields.Boolean(
        string="Has Chart of Accounts",
        compute="_compute_ph_payroll_has_coa",
        compute_sudo=True,
    )

    ph_payroll_salary_expense_account_id = fields.Many2one(
        comodel_name="account.account",
        string="Salary Expense Account",
    )
    ph_payroll_salary_payable_account_id = fields.Many2one(
        comodel_name="account.account",
        string="Salary Payable Account",
    )

    ph_payroll_sss_expense_account_id = fields.Many2one(
        comodel_name="account.account",
        string="SSS Expense Account",
    )
    ph_payroll_sss_payable_account_id = fields.Many2one(
        comodel_name="account.account",
        string="SSS Payable Account",
    )

    ph_payroll_pagibig_expense_account_id = fields.Many2one(
        comodel_name="account.account",
        string="Pag-IBIG Expense Account",
    )
    ph_payroll_pagibig_payable_account_id = fields.Many2one(
        comodel_name="account.account",
        string="Pag-IBIG Payable Account",
    )

    ph_payroll_philhealth_expense_account_id = fields.Many2one(
        comodel_name="account.account",
        string="PhilHealth Expense Account",
    )
    ph_payroll_philhealth_payable_account_id = fields.Many2one(
        comodel_name="account.account",
        string="PhilHealth Payable Account",
    )

    ph_payroll_withholding_tax_payable_account_id = fields.Many2one(
        comodel_name="account.account",
        string="Withholding Tax Payable Account",
    )

    ph_payroll_default_structure_id = fields.Many2one(
        comodel_name="ph.payroll.structure",
        string="Default Salary Structure",
        compute="_compute_ph_payroll_default_structure_id",
        inverse="_inverse_ph_payroll_default_structure_id",
        store=False,
        domain="[('company_id', '=', id)]",
        help="Default salary structure used when creating new PH Payroll payslips.",
    )

    def _ph_payroll_default_structure_param_key(self):
        self.ensure_one()
        return f"ph_payroll.default_structure_id.company_{self.id}"

    def _compute_ph_payroll_default_structure_id(self):
        IrConfig = self.env["ir.config_parameter"].sudo()
        Structure = self.env["ph.payroll.structure"].sudo()
        for company in self:
            structure_id = IrConfig.get_param(company._ph_payroll_default_structure_param_key())
            try:
                structure_id = int(structure_id) if structure_id else False
            except Exception:
                structure_id = False

            structure = Structure.browse(structure_id).exists() if structure_id else Structure.browse()
            if structure and structure.company_id.id != company.id:
                structure = Structure.browse()
            company.ph_payroll_default_structure_id = structure

    def _inverse_ph_payroll_default_structure_id(self):
        IrConfig = self.env["ir.config_parameter"].sudo()
        for company in self:
            structure = company.ph_payroll_default_structure_id
            IrConfig.set_param(
                company._ph_payroll_default_structure_param_key(),
                str(structure.id or ""),
            )

    def _compute_ph_payroll_has_coa(self):
        Account = self.env["account.account"].sudo()
        if "company_id" in Account._fields:
            company_domain = lambda company: [("company_id", "=", company.id)]
        elif "company_ids" in Account._fields:
            company_domain = lambda company: [("company_ids", "in", company.id)]
        else:
            company_domain = None
        for company in self:
            if not company_domain:
                company.ph_payroll_has_coa = False
                continue
            company.ph_payroll_has_coa = bool(Account.search(company_domain(company), limit=1))
