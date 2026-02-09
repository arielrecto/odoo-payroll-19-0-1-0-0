from dateutil.relativedelta import relativedelta

from odoo import api, fields, models, _
from odoo.tools.misc import format_amount, format_date


class PhPayrollDashboard(models.AbstractModel):
    _name = "ph.payroll.dashboard"
    _description = "PH Payroll Dashboard"

    @api.model
    def _employee_base_domain(self):
        Employee = self.env["hr.employee"]
        domain = [("company_id", "in", self.env.companies.ids)]
        if "active" in Employee._fields:
            domain.append(("active", "=", True))
        return domain

    @api.model
    def _make_periods(self):
        today = fields.Date.context_today(self)

        monthly = []
        for i in range(3):
            start = today + relativedelta(months=i - 2, day=1)
            end = start + relativedelta(months=1, days=-1)
            monthly.append(
                {
                    "key": start.strftime("%Y-%m"),
                    "label": format_date(self.env, start, date_format="MMMM y"),
                    "date_from": start,
                    "date_to": end,
                }
            )

        yearly = []
        for i in range(3):
            start = today + relativedelta(years=i - 2, month=1, day=1)
            end = today + relativedelta(years=i - 2, month=12, day=31)
            yearly.append(
                {
                    "key": start.strftime("%Y"),
                    "label": format_date(self.env, start, date_format="y"),
                    "date_from": start,
                    "date_to": end,
                }
            )

        return {"monthly": monthly, "yearly": yearly}

    @api.model
    def _warning_action_employees(self, name, domain):
        return {
            "type": "ir.actions.act_window",
            "name": name,
            "res_model": "hr.employee",
            "view_mode": "kanban,list,form",
            "domain": domain,
            "context": dict(self.env.context),
        }

    @api.model
    def _warnings(self):
        Employee = self.env["hr.employee"]
        base = self._employee_base_domain()

        warnings = []

        def add_employee_warning(title, level, extra_domain):
            domain = list(base) + list(extra_domain)
            count = Employee.search_count(domain)
            if count:
                warnings.append(
                    {
                        "title": title,
                        "level": level,
                        "count": count,
                        "action": self._warning_action_employees(title, domain),
                    }
                )

        # Bank account warning (field availability varies by HR setup)
        if "bank_account_id" in Employee._fields:
            add_employee_warning(_("Employees without Bank Account"), "warning", [("bank_account_id", "=", False)])

        # Identification number (try common field names)
        ident_field = None
        for candidate in ("identification_id", "identification_number", "private_identification_id"):
            if candidate in Employee._fields:
                ident_field = candidate
                break
        if ident_field:
            add_employee_warning(_("Employees without Identification Number"), "warning", [(ident_field, "=", False)])

        # PH government IDs
        add_employee_warning(_("Employees without TIN"), "danger", [("ph_tin", "=", False)])
        add_employee_warning(_("Employees without SSS Number"), "danger", [("ph_sss_no", "=", False)])
        add_employee_warning(_("Employees without PhilHealth Number"), "danger", [("ph_philhealth_no", "=", False)])
        add_employee_warning(_("Employees without Pag-IBIG MID"), "danger", [("ph_pagibig_no", "=", False)])

        # Wage setup
        add_employee_warning(_("Employees without Monthly Wage"), "warning", [("ph_monthly_wage", "<=", 0)])

        # Missing mandate tables per company
        companies = self.env.companies
        missing = []
        for company in companies:
            missing_any = False
            for model_name in ("ph.payroll.sss.table", "ph.payroll.philhealth.table", "ph.payroll.pagibig.table", "ph.payroll.withholding.table"):
                model = self.env[model_name]
                dom = [("company_id", "=", company.id)]
                if "active" in model._fields:
                    dom.append(("active", "=", True))
                if not model.search_count(dom):
                    missing_any = True
                    break
            if missing_any:
                missing.append(company.id)
        if missing:
            warnings.append(
                {
                    "title": _("Companies missing PH mandate tables"),
                    "level": "warning",
                    "count": len(missing),
                    "action": {
                        "type": "ir.actions.act_window",
                        "name": _("Companies missing mandate tables"),
                        "res_model": "res.company",
                        "view_mode": "list,form",
                        "domain": [("id", "in", missing)],
                        "context": dict(self.env.context),
                    },
                }
            )

        return warnings

    @api.model
    def _chart_employer_cost(self, period_points):
        currency = self.env.company.currency_id
        Payslip = self.env["ph.payroll.payslip"]
        Line = self.env["ph.payroll.payslip.line"]
        employer_codes = ["SSS_ER", "PHILHEALTH_ER", "PAGIBIG_ER"]

        labels = []
        values = []
        formatted = []
        for p in period_points:
            labels.append(p["label"])
            dom_slip = [
                ("company_id", "in", self.env.companies.ids),
                ("state", "=", "done"),
                ("date_to", ">=", p["date_from"]),
                ("date_to", "<=", p["date_to"]),
            ]
            rg = Payslip.read_group(dom_slip, ["amount_gross:sum"], [])
            gross = float((rg[0].get("amount_gross_sum") or 0.0) if rg else 0.0)

            dom_line = [
                ("payslip_id.company_id", "in", self.env.companies.ids),
                ("payslip_id.state", "=", "done"),
                ("payslip_id.date_to", ">=", p["date_from"]),
                ("payslip_id.date_to", "<=", p["date_to"]),
                ("code", "in", employer_codes),
            ]
            rg2 = Line.read_group(dom_line, ["total:sum"], [])
            employer = float((rg2[0].get("total_sum") or 0.0) if rg2 else 0.0)

            total = gross + employer
            total = round(total, 2)
            values.append(total)
            formatted.append(format_amount(self.env, total, currency))

        return {"labels": labels, "values": values, "formatted": formatted}

    @api.model
    def _chart_employee_count(self, period_points):
        Payslip = self.env["ph.payroll.payslip"]
        labels = []
        values = []
        for p in period_points:
            labels.append(p["label"])
            dom = [
                ("company_id", "in", self.env.companies.ids),
                ("state", "=", "done"),
                ("date_to", ">=", p["date_from"]),
                ("date_to", "<=", p["date_to"]),
            ]
            grouped = Payslip.read_group(dom, ["employee_id"], ["employee_id"])
            values.append(len(grouped))
        return {"labels": labels, "values": values, "formatted": [str(v) for v in values]}

    @api.model
    def _pay_runs(self):
        Run = self.env["ph.payroll.payslip.run"]
        domain = [("company_id", "in", self.env.companies.ids)]
        recent = Run.search(domain, order="date_to desc, id desc", limit=6)

        return {
            "count": Run.search_count(domain),
            "recent": [
                {
                    "id": r.id,
                    "name": r.name,
                    "date_from": r.date_from,
                    "date_to": r.date_to,
                    "state": r.state,
                    "action": {
                        "type": "ir.actions.act_window",
                        "name": r.name,
                        "res_model": "ph.payroll.payslip.run",
                        "res_id": r.id,
                        "view_mode": "form",
                        "views": [(False, "form")],
                        "context": dict(self.env.context),
                    },
                }
                for r in recent
            ],
            "actions": {
                "open": {
                    "type": "ir.actions.act_window",
                    "name": _("Payslip Batches"),
                    "res_model": "ph.payroll.payslip.run",
                    "view_mode": "list,form",
                    "domain": domain,
                    "context": dict(self.env.context),
                },
                "new": {
                    "type": "ir.actions.act_window",
                    "name": _("New Payslip Batch"),
                    "res_model": "ph.payroll.payslip.run",
                    "view_mode": "form",
                    "views": [(False, "form")],
                    "target": "current",
                    "context": {**dict(self.env.context), "default_company_id": self.env.company.id},
                },
            },
        }

    @api.model
    def get_dashboard_data(self, period="monthly"):
        periods = self._make_periods()
        selected = periods.get(period) or periods["monthly"]

        return {
            "period": period,
            "warnings": self._warnings(),
            "pay_runs": self._pay_runs(),
            "charts": {
                "employer_cost": self._chart_employer_cost(selected),
                "employee_count": self._chart_employee_count(selected),
            },
            "note_html": (
                "<h2>Hello there,</h2>"
                "<p>This is your Philippines payroll dashboard.</p>"
                "<h3>Checklist</h3>"
                "<ol>"
                "<li>Complete employee details (TIN, SSS, PhilHealth, Pag-IBIG, bank).</li>"
                "<li>Maintain government mandate tables per company (SSS / PhilHealth / Pag-IBIG / WHT).</li>"
                "<li>Create Work Entries for the payroll period.</li>"
                "<li>Create a Payslip Batch, generate payslips, compute, then confirm.</li>"
                "</ol>"
                "<p><strong>Tip:</strong> Keep mandate tables effective-dated for compliance.</p>"
            ),
        }
