# -*- coding: utf-8 -*-

from odoo import api, fields, models


class PhPayrollEmploymentType(models.Model):
    _name = "ph.payroll.employment.type"
    _description = "PH Payroll Employment Type"
    _order = "name"

    name = fields.Char(required=True, index=True)
    active = fields.Boolean(default=True)


class PhPayrollContractType(models.Model):
    _name = "ph.payroll.contract.type"
    _description = "PH Payroll Contract Type"
    _order = "name"

    name = fields.Char(required=True, index=True)
    active = fields.Boolean(default=True)


class PhPayrollPayCategory(models.Model):
    _name = "ph.payroll.pay.category"
    _description = "PH Payroll Pay Category"
    _order = "name"

    name = fields.Char(required=True, index=True)
    active = fields.Boolean(default=True)


class PhPayrollContractTemplate(models.Model):
    _name = "ph.payroll.contract.template"
    _description = "PH Payroll Contract Template"
    _order = "name"

    name = fields.Char(required=True, index=True)
    active = fields.Boolean(default=True)

    company_id = fields.Many2one("res.company", string="Company", default=lambda self: self.env.company, index=True)

    job_id = fields.Many2one("hr.job", string="Job", ondelete="set null")
    department_id = fields.Many2one("hr.department", string="Department", ondelete="set null")
    hr_responsible_id = fields.Many2one("res.users", string="HR Responsible", ondelete="set null")

    analytic_distribution = fields.Json(string="Analytic Distribution")
    analytic_precision = fields.Integer(string="Analytic Precision", compute="_compute_analytic_precision")

    pay_schedule = fields.Selection(
        [
            ("month", "month"),
            ("semi_monthly", "semi-monthly"),
            ("bi_weekly", "bi-weekly"),
            ("weekly", "weekly"),
        ],
        string="Pay Schedule",
        default="month",
        required=True,
    )

    wage_type = fields.Selection(
        [
            ("fixed", "Fixed Wage"),
            ("hourly", "Hourly Wage"),
        ],
        string="Wage Type",
        default="fixed",
        required=True,
    )
    wage = fields.Monetary(string="Wage", currency_field="currency_id", default=0.0)
    currency_id = fields.Many2one(related="company_id.currency_id", readonly=True)

    employment_type_id = fields.Many2one(
        "ph.payroll.employment.type",
        string="Employment Type",
        ondelete="restrict",
    )
    contract_type_id = fields.Many2one(
        "ph.payroll.contract.type",
        string="Contract Type",
        ondelete="restrict",
    )
    pay_category_id = fields.Many2one(
        "ph.payroll.pay.category",
        string="Pay Category",
        ondelete="restrict",
    )

    work_entry_source = fields.Selection(
        [
            ("attendance", "Attendances"),
            ("manual", "Manual"),
        ],
        string="Work Entry Source",
        default="attendance",
        required=True,
    )

    calendar_id = fields.Many2one(
        "resource.calendar",
        string="Working Hours",
        help="Default working hours for employees/contracts using this template.",
        ondelete="restrict",
    )

    wage_on_signature = fields.Monetary(string="Wage on Signature", currency_field="currency_id", default=0.0)
    monthly_cost = fields.Monetary(string="Monthly Cost", currency_field="currency_id", compute="_compute_costs", store=True)
    yearly_cost = fields.Monetary(string="Yearly Cost", currency_field="currency_id", compute="_compute_costs", store=True)

    retirement_401k_percent = fields.Float(string="401(k)", digits=(16, 4), default=0.0)
    retirement_matching_percent = fields.Float(string="Matching Amount", digits=(16, 4), default=0.0)
    retirement_matching_yearly_cap_percent = fields.Float(string="Matching Yearly Cap", digits=(16, 4), default=0.0)

    benefit_medical = fields.Monetary(string="Medical", currency_field="currency_id", default=0.0)
    benefit_dental = fields.Monetary(string="Dental", currency_field="currency_id", default=0.0)
    benefit_vision = fields.Monetary(string="Vision", currency_field="currency_id", default=0.0)
    benefit_fsa = fields.Monetary(string="FSA", currency_field="currency_id", default=0.0)
    benefit_fsa_dependent_care = fields.Monetary(string="FSA Dependent Care", currency_field="currency_id", default=0.0)
    benefit_hsa = fields.Monetary(string="HSA", currency_field="currency_id", default=0.0)

    post_tax_roth_401k_percent = fields.Float(string="ROTH 401(k)", digits=(16, 4), default=0.0)

    other_benefit_commuter = fields.Monetary(string="Commuter", currency_field="currency_id", default=0.0)

    input_line_ids = fields.One2many(
        "ph.payroll.contract.template.input",
        "template_id",
        string="Inputs",
        copy=True,
    )
    signatory_ids = fields.One2many(
        "ph.payroll.contract.template.signatory",
        "template_id",
        string="Signatories",
        copy=True,
    )

    @api.depends("wage_type", "wage")
    def _compute_costs(self):
        for rec in self:
            monthly = float(rec.wage or 0.0)
            rec.monthly_cost = monthly
            rec.yearly_cost = monthly * 12.0

    @api.depends("company_id")
    def _compute_analytic_precision(self):
        for rec in self:
            currency = rec.company_id.currency_id if rec.company_id else False
            rec.analytic_precision = int(getattr(currency, "decimal_places", 2) or 2)

    def action_open_inputs(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": "Inputs",
            "res_model": "ph.payroll.contract.template.input",
            "view_mode": "list,form",
            "target": "current",
            "domain": [("template_id", "=", self.id)],
            "context": {"default_template_id": self.id},
        }


class PhPayrollContract(models.Model):
    _name = "ph.payroll.contract"
    _description = "PH Payroll Contract"
    _order = "date_start desc, id desc"

    name = fields.Char(required=True, default="New", copy=False)

    employee_id = fields.Many2one(
        "hr.employee",
        string="Employee",
        required=True,
        index=True,
        ondelete="cascade",
    )
    company_id = fields.Many2one(
        "res.company",
        related="employee_id.company_id",
        store=True,
        readonly=True,
        index=True,
    )
    currency_id = fields.Many2one(related="company_id.currency_id", readonly=True)

    date_start = fields.Date(string="Start Date", required=True, index=True)
    date_end = fields.Date(string="End Date")

    job_id = fields.Many2one("hr.job", string="Job", ondelete="set null")
    department_id = fields.Many2one("hr.department", string="Department", ondelete="set null")
    hr_responsible_id = fields.Many2one("res.users", string="HR Responsible", ondelete="set null")

    analytic_distribution = fields.Json(string="Analytic Distribution")
    analytic_precision = fields.Integer(string="Analytic Precision", compute="_compute_analytic_precision")

    pay_schedule = fields.Selection(
        [
            ("month", "month"),
            ("semi_monthly", "semi-monthly"),
            ("bi_weekly", "bi-weekly"),
            ("weekly", "weekly"),
        ],
        string="Pay Schedule",
        default="month",
        required=True,
    )

    state = fields.Selection(
        [
            ("draft", "New"),
            ("open", "Running"),
            ("close", "Expired"),
            ("cancel", "Cancelled"),
        ],
        string="Status",
        default="draft",
        required=True,
        index=True,
    )

    wage_type = fields.Selection(
        [
            ("fixed", "Fixed Wage"),
            ("hourly", "Hourly Wage"),
        ],
        string="Wage Type",
        default="fixed",
        required=True,
    )

    wage = fields.Monetary(string="Wage", currency_field="currency_id", default=0.0)

    employment_type_id = fields.Many2one(
        "ph.payroll.employment.type",
        string="Employment Type",
        ondelete="restrict",
    )
    contract_type_id = fields.Many2one(
        "ph.payroll.contract.type",
        string="Contract Type",
        ondelete="restrict",
    )
    pay_category_id = fields.Many2one(
        "ph.payroll.pay.category",
        string="Pay Category",
        ondelete="restrict",
    )

    work_entry_source = fields.Selection(
        [
            ("attendance", "Attendances"),
            ("manual", "Manual"),
        ],
        string="Work Entry Source",
        default="attendance",
        required=True,
    )

    calendar_id = fields.Many2one(
        "resource.calendar",
        string="Working Hours",
        help="Working hours for this employee/contract.",
        ondelete="restrict",
    )

    wage_on_signature = fields.Monetary(
        string="Wage on Signature",
        currency_field="currency_id",
        default=0.0,
    )

    retirement_401k_percent = fields.Float(string="401(k)", digits=(16, 4), default=0.0)
    retirement_matching_percent = fields.Float(string="Matching Amount", digits=(16, 4), default=0.0)
    retirement_matching_yearly_cap_percent = fields.Float(string="Matching Yearly Cap", digits=(16, 4), default=0.0)

    benefit_medical = fields.Monetary(string="Medical", currency_field="currency_id", default=0.0)
    benefit_dental = fields.Monetary(string="Dental", currency_field="currency_id", default=0.0)
    benefit_vision = fields.Monetary(string="Vision", currency_field="currency_id", default=0.0)
    benefit_fsa = fields.Monetary(string="FSA", currency_field="currency_id", default=0.0)
    benefit_fsa_dependent_care = fields.Monetary(string="FSA Dependent Care", currency_field="currency_id", default=0.0)
    benefit_hsa = fields.Monetary(string="HSA", currency_field="currency_id", default=0.0)

    post_tax_roth_401k_percent = fields.Float(string="ROTH 401(k)", digits=(16, 4), default=0.0)

    other_benefit_commuter = fields.Monetary(string="Commuter", currency_field="currency_id", default=0.0)

    input_line_ids = fields.One2many(
        "ph.payroll.contract.input",
        "contract_id",
        string="Inputs",
        copy=True,
    )
    signatory_ids = fields.One2many(
        "ph.payroll.contract.signatory",
        "contract_id",
        string="Signatories",
        copy=True,
    )

    monthly_cost = fields.Monetary(
        string="Monthly Cost",
        currency_field="currency_id",
        compute="_compute_costs",
        store=True,
    )
    yearly_cost = fields.Monetary(
        string="Yearly Cost",
        currency_field="currency_id",
        compute="_compute_costs",
        store=True,
    )

    template_id = fields.Many2one(
        "ph.payroll.contract.template",
        string="Template",
        ondelete="set null",
    )

    is_current = fields.Boolean(compute="_compute_is_current", store=True)

    @api.depends("wage_type", "wage")
    def _compute_costs(self):
        for rec in self:
            monthly = float(rec.wage or 0.0)
            # Keep it simple for now; hourly can be expanded later.
            rec.monthly_cost = monthly
            rec.yearly_cost = monthly * 12.0

    @api.depends("date_start", "date_end", "state")
    def _compute_is_current(self):
        today = fields.Date.context_today(self)
        for rec in self:
            if rec.state not in ("open", "draft"):
                rec.is_current = False
                continue
            if rec.date_start and rec.date_start > today:
                rec.is_current = False
                continue
            if rec.date_end and rec.date_end < today:
                rec.is_current = False
                continue
            rec.is_current = True

    @api.model_create_multi
    def create(self, vals_list):
        seq = self.env["ir.sequence"].sudo()
        for vals in vals_list:
            if vals.get("name") in (False, "New"):
                vals["name"] = seq.next_by_code("ph.payroll.contract") or "New"
        records = super().create(vals_list)
        records._sync_employee_contract_fields()
        return records

    def write(self, vals):
        res = super().write(vals)
        self._sync_employee_contract_fields()
        return res

    def _sync_employee_contract_fields(self):
        # When a contract specifies working hours, keep the employee Payroll tab in sync
        # (work entry generation uses employee.resource_calendar_id).
        for rec in self:
            if rec.calendar_id and rec.employee_id:
                rec.employee_id.resource_calendar_id = rec.calendar_id
            if rec.wage_type == "fixed" and rec.employee_id:
                rec.employee_id.ph_monthly_wage = rec.wage or 0.0

    @api.depends("company_id")
    def _compute_analytic_precision(self):
        for rec in self:
            currency = rec.company_id.currency_id if rec.company_id else False
            rec.analytic_precision = int(getattr(currency, "decimal_places", 2) or 2)

    @api.onchange("template_id")
    def _onchange_template_id(self):
        for rec in self:
            t = rec.template_id
            if not t:
                continue
            rec.job_id = t.job_id
            rec.department_id = t.department_id
            rec.hr_responsible_id = t.hr_responsible_id
            rec.analytic_distribution = t.analytic_distribution
            rec.pay_schedule = t.pay_schedule
            rec.wage_type = t.wage_type
            rec.wage = t.wage
            rec.employment_type_id = t.employment_type_id
            rec.contract_type_id = t.contract_type_id
            rec.pay_category_id = t.pay_category_id
            rec.work_entry_source = t.work_entry_source
            rec.calendar_id = t.calendar_id
            rec.wage_on_signature = t.wage_on_signature
            rec.retirement_401k_percent = t.retirement_401k_percent
            rec.retirement_matching_percent = t.retirement_matching_percent
            rec.retirement_matching_yearly_cap_percent = t.retirement_matching_yearly_cap_percent
            rec.benefit_medical = t.benefit_medical
            rec.benefit_dental = t.benefit_dental
            rec.benefit_vision = t.benefit_vision
            rec.benefit_fsa = t.benefit_fsa
            rec.benefit_fsa_dependent_care = t.benefit_fsa_dependent_care
            rec.benefit_hsa = t.benefit_hsa
            rec.post_tax_roth_401k_percent = t.post_tax_roth_401k_percent
            rec.other_benefit_commuter = t.other_benefit_commuter

            # Reset + copy template inputs/signatories (only in onchange/new record context)
            rec.input_line_ids = [(5, 0, 0)] + [
                (0, 0, {"input_type_id": l.input_type_id.id, "amount": l.amount, "sequence": l.sequence})
                for l in t.input_line_ids
            ]
            rec.signatory_ids = [(5, 0, 0)] + [
                (0, 0, {"name": s.name, "user_id": s.user_id.id, "sequence": s.sequence})
                for s in t.signatory_ids
            ]

    def action_load_template(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": "Load a Template",
            "res_model": "ph.payroll.load.contract.template.wizard",
            "view_mode": "form",
            "target": "new",
            "context": {
                "default_employee_id": self.employee_id.id,
            },
        }

    def action_open(self):
        self.write({"state": "open"})

    def action_close(self):
        self.write({"state": "close"})

    def action_cancel(self):
        self.write({"state": "cancel"})

    def action_reset_to_draft(self):
        self.write({"state": "draft"})


class PhPayrollLoadContractTemplateWizard(models.TransientModel):
    _name = "ph.payroll.load.contract.template.wizard"
    _description = "PH Payroll Load Contract Template"

    employee_id = fields.Many2one("hr.employee", required=True, ondelete="cascade")
    template_id = fields.Many2one(
        "ph.payroll.contract.template",
        string="Template",
        required=True,
        ondelete="restrict",
    )
    date_start = fields.Date(string="Start Date", required=True, default=fields.Date.context_today)
    date_end = fields.Date(string="End Date")

    def action_apply(self):
        self.ensure_one()
        template = self.template_id
        vals = {
            "employee_id": self.employee_id.id,
            "template_id": template.id,
            "name": template.name or "New",
            "date_start": self.date_start,
            "date_end": self.date_end,
            "job_id": template.job_id.id,
            "department_id": template.department_id.id,
            "hr_responsible_id": template.hr_responsible_id.id,
            "analytic_distribution": template.analytic_distribution,
            "pay_schedule": template.pay_schedule,
            "wage_type": template.wage_type,
            "wage": template.wage,
            "employment_type_id": template.employment_type_id.id,
            "contract_type_id": template.contract_type_id.id,
            "pay_category_id": template.pay_category_id.id,
            "work_entry_source": template.work_entry_source,
            "calendar_id": template.calendar_id.id,
            "wage_on_signature": template.wage_on_signature,
            "retirement_401k_percent": template.retirement_401k_percent,
            "retirement_matching_percent": template.retirement_matching_percent,
            "retirement_matching_yearly_cap_percent": template.retirement_matching_yearly_cap_percent,
            "benefit_medical": template.benefit_medical,
            "benefit_dental": template.benefit_dental,
            "benefit_vision": template.benefit_vision,
            "benefit_fsa": template.benefit_fsa,
            "benefit_fsa_dependent_care": template.benefit_fsa_dependent_care,
            "benefit_hsa": template.benefit_hsa,
            "post_tax_roth_401k_percent": template.post_tax_roth_401k_percent,
            "other_benefit_commuter": template.other_benefit_commuter,
            "state": "open",
            "input_line_ids": [
                (0, 0, {"input_type_id": l.input_type_id.id, "amount": l.amount, "sequence": l.sequence})
                for l in template.input_line_ids
            ],
            "signatory_ids": [
                (0, 0, {"name": s.name, "user_id": s.user_id.id, "sequence": s.sequence})
                for s in template.signatory_ids
            ],
        }
        contract = self.env["ph.payroll.contract"].create(vals)
        return {
            "type": "ir.actions.act_window",
            "name": "Contract",
            "res_model": "ph.payroll.contract",
            "view_mode": "form",
            "res_id": contract.id,
            "target": "current",
        }


class PhPayrollContractTemplateInput(models.Model):
    _name = "ph.payroll.contract.template.input"
    _description = "PH Payroll Contract Template Input"
    _order = "sequence, id"

    sequence = fields.Integer(default=10)
    template_id = fields.Many2one(
        "ph.payroll.contract.template",
        required=True,
        ondelete="cascade",
        index=True,
    )
    company_id = fields.Many2one(related="template_id.company_id", store=True, readonly=True)
    input_type_id = fields.Many2one(
        "ph.payroll.salary.input.type",
        string="Input Type",
        required=True,
        domain="[('company_id', '=', company_id)]",
        ondelete="restrict",
    )
    name = fields.Char(related="input_type_id.name", readonly=True)
    code = fields.Char(related="input_type_id.code", readonly=True, index=True)
    currency_id = fields.Many2one(related="template_id.currency_id", readonly=True)
    amount = fields.Monetary(currency_field="currency_id", default=0.0)


class PhPayrollContractInput(models.Model):
    _name = "ph.payroll.contract.input"
    _description = "PH Payroll Contract Input"
    _order = "sequence, id"

    sequence = fields.Integer(default=10)
    contract_id = fields.Many2one(
        "ph.payroll.contract",
        required=True,
        ondelete="cascade",
        index=True,
    )
    company_id = fields.Many2one(related="contract_id.company_id", store=True, readonly=True)
    input_type_id = fields.Many2one(
        "ph.payroll.salary.input.type",
        string="Input Type",
        required=True,
        domain="[('company_id', '=', company_id)]",
        ondelete="restrict",
    )
    name = fields.Char(related="input_type_id.name", readonly=True)
    code = fields.Char(related="input_type_id.code", readonly=True, index=True)
    currency_id = fields.Many2one(related="contract_id.currency_id", readonly=True)
    amount = fields.Monetary(currency_field="currency_id", default=0.0)


class PhPayrollContractTemplateSignatory(models.Model):
    _name = "ph.payroll.contract.template.signatory"
    _description = "PH Payroll Contract Template Signatory"
    _order = "sequence, id"

    sequence = fields.Integer(default=10)
    template_id = fields.Many2one(
        "ph.payroll.contract.template",
        required=True,
        ondelete="cascade",
        index=True,
    )
    name = fields.Char(string="Role/Title", required=True)
    user_id = fields.Many2one("res.users", string="User", ondelete="set null")


class PhPayrollContractSignatory(models.Model):
    _name = "ph.payroll.contract.signatory"
    _description = "PH Payroll Contract Signatory"
    _order = "sequence, id"

    sequence = fields.Integer(default=10)
    contract_id = fields.Many2one(
        "ph.payroll.contract",
        required=True,
        ondelete="cascade",
        index=True,
    )
    name = fields.Char(string="Role/Title", required=True)
    user_id = fields.Many2one("res.users", string="User", ondelete="set null")
