# -*- coding: utf-8 -*-

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError


class PhPayrollRule(models.Model):
    _name = "ph.payroll.rule"
    _description = "Philippine Payroll Salary Rule"
    _order = "sequence, id"

    name = fields.Char(required=True, translate=True)
    code = fields.Char(
        required=True,
        help="Unique code for reference in other rule formulas (e.g., BASIC, SSS, TAX)",
    )
    sequence = fields.Integer(default=10, help="Execution order")
    active = fields.Boolean(default=True)

    category_id = fields.Many2one(
        "ph.payroll.rule.category",
        required=True,
        string="Category",
        help="Classification (e.g., Gross, Deduction, Net)",
    )

    condition_select = fields.Selection(
        [
            ("none", "Always True"),
            ("python", "Python Expression"),
        ],
        string="Condition Type",
        required=True,
        default="none",
        help="Determines if this rule is applicable for a given payslip.",
    )
    condition_python = fields.Text(
        string="Python Condition",
        default="result = True",
        help="Python code that returns 'result = True/False'. Available: contract, employee, payslip, categories, rules, worked_days.",
    )

    amount_select = fields.Selection(
        [
            ("code", "Python Code"),
            ("fix", "Fixed Amount"),
            ("percentage", "Percentage (%)"),
        ],
        string="Amount Type",
        required=True,
        default="code",
    )
    amount_python_compute = fields.Text(
        string="Python Code",
        default="result = 0.0",
        help="Python code that computes 'result' (the amount). Available: contract, employee, payslip, categories, rules, worked_days.",
    )
    amount_fix = fields.Float(string="Fixed Amount", digits="Payroll")
    amount_percentage = fields.Float(string="Percentage (%)", help="Applied on the base amount")
    amount_percentage_base = fields.Char(
        string="Percentage Base",
        help="Code of another rule to use as base (e.g., BASIC, GROSS)",
    )

    note = fields.Text(string="Description")

    _sql_constraints = [
        ("code_uniq", "unique(code)", "Rule code must be unique."),
    ]

    @api.constrains("amount_select", "amount_percentage_base")
    def _check_percentage_base(self):
        for rule in self:
            if rule.amount_select == "percentage" and not rule.amount_percentage_base:
                raise ValidationError("Percentage rules must specify a base rule code.")

    def compute_rule(self, localdict):
        """
        Compute a single salary rule and return the result amount.

        :param localdict: dictionary with context for evaluation (contract, employee, categories, rules, etc.)
        :return: float amount
        """
        self.ensure_one()

        # Inject helper functions into localdict if not already present
        if "compute_sss" not in localdict:
            payslip = localdict.get("payslip")
            company_id = payslip.company_id.id if payslip and getattr(payslip, "company_id", False) else self.env.company.id
            date = (
                payslip.date_to
                if payslip and getattr(payslip, "date_to", False)
                else (payslip.date_from if payslip and getattr(payslip, "date_from", False) else None)
            )
            helpers = self.env["ph.payroll.compute.helper"].get_localdict_helpers(company_id=company_id, date=date)
            localdict.update(helpers)

        # Check condition
        if self.condition_select == "python":
            try:
                safe_eval(self.condition_python, localdict, mode="exec", nocopy=True)
                if not localdict.get("result", False):
                    return 0.0
            except Exception as e:
                raise UserError(
                    f"Error evaluating condition for rule '{self.name}' (code: {self.code}):\n{e}"
                )

        # Compute amount
        if self.amount_select == "fix":
            return float(self.amount_fix or 0.0)

        elif self.amount_select == "percentage":
            base_code = self.amount_percentage_base
            base_amount = localdict.get("rules", {}).get(base_code, 0.0)
            return base_amount * (self.amount_percentage / 100.0)

        elif self.amount_select == "code":
            try:
                safe_eval(self.amount_python_compute, localdict, mode="exec", nocopy=True)
                return float(localdict.get("result", 0.0))
            except Exception as e:
                raise UserError(
                    f"Error computing amount for rule '{self.name}' (code: {self.code}):\n{e}"
                )

        return 0.0


# Import safe_eval from Odoo tools
from odoo.tools.safe_eval import safe_eval
