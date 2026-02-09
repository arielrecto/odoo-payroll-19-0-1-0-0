# -*- coding: utf-8 -*-

from odoo import api, fields, models


class HrEmployee(models.Model):
    _inherit = "hr.employee"

    ph_tin = fields.Char(string="TIN")
    ph_sss_no = fields.Char(string="SSS No.")
    ph_philhealth_no = fields.Char(string="PhilHealth No.")
    ph_pagibig_no = fields.Char(string="Pag-IBIG MID No.")

    ph_payroll_apply_sss = fields.Boolean(string="Apply SSS", default=True)
    ph_payroll_apply_philhealth = fields.Boolean(string="Apply PhilHealth", default=True)
    ph_payroll_apply_pagibig = fields.Boolean(string="Apply Pag-IBIG", default=True)

    ph_payroll_tax_status = fields.Selection(
        [
            ("default", "Default"),
            ("sme", "Single / Married (No Dependent)"),
        ],
        string="Tax Status",
        default="default",
    )

    ph_monthly_wage = fields.Monetary(
        string="Monthly Wage",
        currency_field="company_currency_id",
        help="Base monthly wage used by PH Payroll payslips.",
        default=0.0,
    )
    company_currency_id = fields.Many2one(
        related="company_id.currency_id",
        readonly=True,
    )

    ph_payroll_contract_ids = fields.One2many(
        "ph.payroll.contract",
        "employee_id",
        string="Contracts",
        readonly=True,
    )
    ph_payroll_contract_count = fields.Integer(compute="_compute_ph_payroll_contract_count")

    ph_payroll_current_contract_id = fields.Many2one(
        "ph.payroll.contract",
        string="Current Contract",
        compute="_compute_ph_payroll_current_contract",
        store=False,
    )

    ph_payroll_contract_date_start = fields.Date(string="Contract Start", compute="_compute_ph_payroll_contract_overview")
    ph_payroll_contract_date_end = fields.Date(string="Contract End", compute="_compute_ph_payroll_contract_overview")
    ph_payroll_contract_wage_type = fields.Selection(
        [
            ("fixed", "Fixed Wage"),
            ("hourly", "Hourly Wage"),
        ],
        string="Wage Type",
        compute="_compute_ph_payroll_contract_overview",
    )
    ph_payroll_contract_wage = fields.Monetary(
        string="Wage",
        currency_field="company_currency_id",
        compute="_compute_ph_payroll_contract_overview",
    )
    ph_payroll_employment_type_id = fields.Many2one(
        "ph.payroll.employment.type",
        string="Employment Type",
        compute="_compute_ph_payroll_contract_overview",
    )
    ph_payroll_contract_type_id = fields.Many2one(
        "ph.payroll.contract.type",
        string="Contract Type",
        compute="_compute_ph_payroll_contract_overview",
    )
    ph_payroll_pay_category_id = fields.Many2one(
        "ph.payroll.pay.category",
        string="Pay Category",
        compute="_compute_ph_payroll_contract_overview",
    )

    ph_payroll_yearly_cost = fields.Monetary(
        string="Yearly Cost",
        currency_field="company_currency_id",
        compute="_compute_ph_payroll_contract_overview",
    )
    ph_payroll_monthly_cost = fields.Monetary(
        string="Monthly Cost",
        currency_field="company_currency_id",
        compute="_compute_ph_payroll_contract_overview",
    )
    ph_payroll_wage_on_signature = fields.Monetary(
        string="Wage on Signature",
        currency_field="company_currency_id",
        compute="_compute_ph_payroll_contract_overview",
    )
    ph_payroll_work_entry_source = fields.Selection(
        [
            ("attendance", "Attendances"),
            ("manual", "Manual"),
        ],
        string="Work Entry Source",
        compute="_compute_ph_payroll_contract_overview",
    )

    ph_payroll_retirement_401k_percent = fields.Float(
        string="401(k)",
        digits=(16, 4),
        compute="_compute_ph_payroll_contract_overview",
    )
    ph_payroll_retirement_matching_percent = fields.Float(
        string="Matching Amount",
        digits=(16, 4),
        compute="_compute_ph_payroll_contract_overview",
    )
    ph_payroll_retirement_matching_yearly_cap_percent = fields.Float(
        string="Matching Yearly Cap",
        digits=(16, 4),
        compute="_compute_ph_payroll_contract_overview",
    )

    ph_payroll_benefit_medical = fields.Monetary(
        string="Medical",
        currency_field="company_currency_id",
        compute="_compute_ph_payroll_contract_overview",
    )
    ph_payroll_benefit_dental = fields.Monetary(
        string="Dental",
        currency_field="company_currency_id",
        compute="_compute_ph_payroll_contract_overview",
    )
    ph_payroll_benefit_vision = fields.Monetary(
        string="Vision",
        currency_field="company_currency_id",
        compute="_compute_ph_payroll_contract_overview",
    )
    ph_payroll_benefit_fsa = fields.Monetary(
        string="FSA",
        currency_field="company_currency_id",
        compute="_compute_ph_payroll_contract_overview",
    )
    ph_payroll_benefit_fsa_dependent_care = fields.Monetary(
        string="FSA Dependent Care",
        currency_field="company_currency_id",
        compute="_compute_ph_payroll_contract_overview",
    )
    ph_payroll_benefit_hsa = fields.Monetary(
        string="HSA",
        currency_field="company_currency_id",
        compute="_compute_ph_payroll_contract_overview",
    )

    ph_payroll_post_tax_roth_401k_percent = fields.Float(
        string="ROTH 401(k)",
        digits=(16, 4),
        compute="_compute_ph_payroll_contract_overview",
    )
    ph_payroll_other_benefit_commuter = fields.Monetary(
        string="Commuter",
        currency_field="company_currency_id",
        compute="_compute_ph_payroll_contract_overview",
    )

    @api.depends("ph_payroll_contract_ids")
    def _compute_ph_payroll_contract_count(self):
        for rec in self:
            rec.ph_payroll_contract_count = len(rec.ph_payroll_contract_ids)

    def _compute_ph_payroll_current_contract(self):
        Contract = self.env["ph.payroll.contract"].sudo()
        for rec in self:
            contract = Contract.search(
                [
                    ("employee_id", "=", rec.id),
                    ("state", "in", ("open", "draft")),
                ],
                order="date_start desc, id desc",
                limit=1,
            )
            rec.ph_payroll_current_contract_id = contract

    @api.depends("ph_payroll_current_contract_id")
    def _compute_ph_payroll_contract_overview(self):
        for rec in self:
            c = rec.ph_payroll_current_contract_id
            rec.ph_payroll_contract_date_start = c.date_start if c else False
            rec.ph_payroll_contract_date_end = c.date_end if c else False
            rec.ph_payroll_contract_wage_type = c.wage_type if c else False
            rec.ph_payroll_contract_wage = c.wage if c else 0.0
            rec.ph_payroll_employment_type_id = c.employment_type_id if c else False
            rec.ph_payroll_contract_type_id = c.contract_type_id if c else False
            rec.ph_payroll_pay_category_id = c.pay_category_id if c else False
            rec.ph_payroll_yearly_cost = c.yearly_cost if c else 0.0
            rec.ph_payroll_monthly_cost = c.monthly_cost if c else 0.0
            rec.ph_payroll_wage_on_signature = c.wage_on_signature if c else 0.0
            rec.ph_payroll_work_entry_source = c.work_entry_source if c else False

            rec.ph_payroll_retirement_401k_percent = c.retirement_401k_percent if c else 0.0
            rec.ph_payroll_retirement_matching_percent = c.retirement_matching_percent if c else 0.0
            rec.ph_payroll_retirement_matching_yearly_cap_percent = c.retirement_matching_yearly_cap_percent if c else 0.0

            rec.ph_payroll_benefit_medical = c.benefit_medical if c else 0.0
            rec.ph_payroll_benefit_dental = c.benefit_dental if c else 0.0
            rec.ph_payroll_benefit_vision = c.benefit_vision if c else 0.0
            rec.ph_payroll_benefit_fsa = c.benefit_fsa if c else 0.0
            rec.ph_payroll_benefit_fsa_dependent_care = c.benefit_fsa_dependent_care if c else 0.0
            rec.ph_payroll_benefit_hsa = c.benefit_hsa if c else 0.0

            rec.ph_payroll_post_tax_roth_401k_percent = c.post_tax_roth_401k_percent if c else 0.0
            rec.ph_payroll_other_benefit_commuter = c.other_benefit_commuter if c else 0.0

    def action_open_ph_payroll_contracts(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": "Contracts",
            "res_model": "ph.payroll.contract",
            "view_mode": "list,form",
            "target": "current",
            "domain": [("employee_id", "=", self.id)],
            "context": {"default_employee_id": self.id},
        }

    def action_new_ph_payroll_contract(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": "New Contract",
            "res_model": "ph.payroll.contract",
            "view_mode": "form",
            "target": "current",
            "context": {
                "default_employee_id": self.id,
                "default_date_start": fields.Date.context_today(self),
                "default_state": "open",
                "default_calendar_id": getattr(self, "resource_calendar_id", False) and self.resource_calendar_id.id or False,
            },
        }

    def action_load_ph_payroll_contract_template(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": "Load a Template",
            "res_model": "ph.payroll.load.contract.template.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {"default_employee_id": self.id},
        }
