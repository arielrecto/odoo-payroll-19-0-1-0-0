# -*- coding: utf-8 -*-

from odoo import api, models


class PhPayrollSecurityBootstrap(models.AbstractModel):
    _name = "ph.payroll.security.bootstrap"
    _description = "PH Payroll security bootstrap"

    @api.model
    def setup_access(self):
        """Create access rights for new PH Payroll models without relying on model XMLIDs.

        Some environments do not have `model_*` external IDs for newly added models at upgrade time,
        which can break `ir.model.access.csv`. This bootstrap creates the access records directly.
        """
        groups = [
            self.env.ref("account.group_account_manager", raise_if_not_found=False),
            self.env.ref("hr.group_hr_user", raise_if_not_found=False),
        ]
        groups = [g for g in groups if g]
        if not groups:
            return

        model_names = [
            "ph.payroll.philhealth.table",
            "ph.payroll.pagibig.table",
            "ph.payroll.withholding.table",
            "ph.payroll.employment.type",
            "ph.payroll.contract.type",
            "ph.payroll.pay.category",
            "ph.payroll.contract.template",
            "ph.payroll.contract.template.input",
            "ph.payroll.contract.template.signatory",
            "ph.payroll.contract",
            "ph.payroll.contract.input",
            "ph.payroll.contract.signatory",
            "ph.payroll.load.contract.template.wizard",
            "ph.payroll.structure.type",
            "ph.payroll.structure",
            "ph.payroll.rule.category",
            "ph.payroll.rule",
            "ph.payroll.rule.parameter",
            "ph.payroll.salary.input.type",
            "ph.payroll.work.entry",
            "ph.payroll.work.entry.type",
            "ph.payroll.work.entry.generate.wizard",
            "ph.payroll.work.entry.reset.wizard",
            "ph.payroll.generate.pay.run.wizard",
            "ph.payroll.offcycle.payslip.wizard",
            "ph.payroll.salary.adjustment",
            "ph.payroll.payslip",
            "ph.payroll.payslip.worked.day",
            "ph.payroll.payslip.input",
            "ph.payroll.payslip.line",
            "ph.payroll.payslip.run",
        ]

        IrModel = self.env["ir.model"].sudo()
        IrModelAccess = self.env["ir.model.access"].sudo()
        IrModelData = self.env["ir.model.data"].sudo()

        for model_name in model_names:
            model_rec = IrModel.search([("model", "=", model_name)], limit=1)
            if not model_rec:
                continue

            for group in groups:
                # `res.groups` doesn't expose `xml_id` directly; resolve via ir.model.data when possible.
                imd = IrModelData.search(
                    [("model", "=", "res.groups"), ("res_id", "=", group.id)],
                    limit=1,
                )
                suffix = (
                    imd.complete_name.replace(".", "_")
                    if imd and imd.complete_name
                    else f"group_{group.id}"
                )
                access_name = f"access_{model_name.replace('.', '_')}_{suffix}"
                exists = IrModelAccess.search_count(
                    [
                        ("name", "=", access_name),
                        ("model_id", "=", model_rec.id),
                        ("group_id", "=", group.id),
                    ]
                )
                if exists:
                    continue

                IrModelAccess.create(
                    {
                        "name": access_name,
                        "model_id": model_rec.id,
                        "group_id": group.id,
                        "perm_read": True,
                        "perm_write": True,
                        "perm_create": True,
                        "perm_unlink": True,
                    }
                )

    @api.model
    def setup_employee_contracts_menu(self):
        """Add Contracts menu entry similar to standard Payroll/Employees apps.

        Creates (idempotently) a "Contracts" item:
        - Under the Employees app (HR) root menu.
        - Under the Payroll app > Employees dropdown (when `hr_payroll` is installed).

        This is done defensively (no hard depends) and only when `hr.contract` exists.
        """

        IrModel = self.env["ir.model"].sudo()
        has_contract_model = bool(IrModel.search([("model", "=", "hr.contract")], limit=1))
        if not has_contract_model:
            return

        Menu = self.env["ir.ui.menu"].sudo()

        action = False
        for xmlid in (
            "hr_contract.action_hr_contract",
            "hr_contract.hr_contract_action",
            "hr_contract.action_contract",
            "hr_contract.action_hr_contracts",
        ):
            action = self.env.ref(xmlid, raise_if_not_found=False)
            if action:
                break

        if not action:
            action = (
                self.env["ir.actions.act_window"]
                .sudo()
                .create(
                    {
                        "name": "Contracts",
                        "res_model": "hr.contract",
                        "view_mode": "list,form",
                        "target": "current",
                    }
                )
            )

        @api.model
        def setup_default_salary_structure(self):
            """Ensure each company has a default PH Payroll salary structure set.

            This keeps the PH Payroll payslip flow aligned with Payroll's standard approach
            (payslips are computed using a selected structure).
            """

            Company = self.env["res.company"].sudo()
            StructureType = self.env["ph.payroll.structure.type"].sudo()
            Structure = self.env["ph.payroll.structure"].sudo()
            Rule = self.env["ph.payroll.rule"].sudo()

            standard_rule_codes = [
                "BASIC",
                "GROSS",
                "SSS_EE",
                "SSS_ER",
                "PHILHEALTH_EE",
                "PHILHEALTH_ER",
                "PAGIBIG_EE",
                "PAGIBIG_ER",
                "TAX",
                "NET",
            ]
            rule_map = {
                r.code: r
                for r in Rule.search([("code", "in", standard_rule_codes)])
            }
            standard_rule_ids = [rule_map[c].id for c in standard_rule_codes if c in rule_map]

            for company in Company.search([]):
                # Ensure the Regular Pay structure exists per company.
                stype = StructureType.search(
                    [("company_id", "=", company.id), ("code", "=", "REGULAR")],
                    limit=1,
                )
                if not stype:
                    stype = StructureType.create(
                        {
                            "name": "Regular Pay",
                            "code": "REGULAR",
                            "company_id": company.id,
                            "active": True,
                        }
                    )

                structure = Structure.search(
                    [("company_id", "=", company.id), ("code", "=", "REGULAR_PAY")],
                    limit=1,
                )
                if not structure:
                    structure = Structure.create(
                        {
                            "name": "Regular Pay",
                            "code": "REGULAR_PAY",
                            "sequence": 5,
                            "structure_type_id": stype.id,
                            "company_id": company.id,
                            "active": True,
                            "rule_ids": [(6, 0, standard_rule_ids)] if standard_rule_ids else [],
                        }
                    )
                else:
                    if standard_rule_ids:
                        missing = set(standard_rule_ids) - set(structure.rule_ids.ids)
                        if missing:
                            structure.write({"rule_ids": [(4, rid) for rid in sorted(missing)]})

                # Set default only when missing.
                if not getattr(company, "ph_payroll_default_structure_id", False) and structure:
                    company.ph_payroll_default_structure_id = structure.id

        action_ref = f"ir.actions.act_window,{action.id}"

        def _ensure_contracts_menu(parent):
            if not parent:
                return
            menu = Menu.search(
                [("parent_id", "=", parent.id), ("name", "=", "Contracts")],
                limit=1,
            )
            if menu:
                if not menu.action:
                    menu.action = action_ref
                return

            groups = []
            hr_user_group = self.env.ref("hr.group_hr_user", raise_if_not_found=False)
            if hr_user_group:
                groups.append(hr_user_group.id)
            payroll_user_group = self.env.ref(
                "hr_payroll.group_hr_payroll_user", raise_if_not_found=False
            )
            if payroll_user_group:
                groups.append(payroll_user_group.id)

            vals = {
                "name": "Contracts",
                "parent_id": parent.id,
                "sequence": 35,
                "action": action_ref,
            }
            if groups:
                vals["groups_id"] = [(6, 0, sorted(set(groups)))]
            Menu.create(vals)

        # 1) Employees app root
        hr_root = self.env.ref("hr.menu_hr_root", raise_if_not_found=False)
        if not hr_root:
            # Fallback: try to locate the Employees root menu by name.
            hr_root = Menu.search([("name", "=", "Employees"), ("parent_id", "=", False)], limit=1)
        _ensure_contracts_menu(hr_root)

        # 2) Payroll app > Employees dropdown
        payroll_root = self.env.ref("hr_payroll.menu_hr_payroll_root", raise_if_not_found=False)
        if payroll_root:
            payroll_employees = Menu.search(
                [("parent_id", "=", payroll_root.id), ("name", "=", "Employees")],
                limit=1,
            )
            _ensure_contracts_menu(payroll_employees)

    @api.model
    def setup_ph_payroll_hr_menus(self):
        """Add HR-related menus under PH Payroll (when available).

        This keeps PH Payroll navigation similar to Odoo's default Payroll app:
        - Work Entries (if `hr.work.entry` exists)
        - Salary Adjustments under Employees dropdown (if a matching model exists)

        We avoid hard dependencies by checking `ir.model` first.
        """

        IrModel = self.env["ir.model"].sudo()
        Menu = self.env["ir.ui.menu"].sudo()
        ActWindow = self.env["ir.actions.act_window"].sudo()

        root_menu = self.env.ref("ph_payroll.menu_ph_payroll_root", raise_if_not_found=False)
        if not root_menu:
            return

        employees_parent = self.env.ref("ph_payroll.menu_ph_payroll_employees", raise_if_not_found=False)
        if not employees_parent:
            employees_parent = Menu.search(
                [("parent_id", "=", root_menu.id), ("name", "=", "Employees")],
                limit=1,
            )

        def _ensure_menu(parent, name, sequence, action=None):
            if not parent:
                return
            menu = Menu.search([("parent_id", "=", parent.id), ("name", "=", name)], limit=1)
            if menu:
                if action and not menu.action:
                    menu.action = action
                return
            vals = {
                "name": name,
                "parent_id": parent.id,
                "sequence": sequence,
            }
            if action:
                vals["action"] = action
            Menu.create(vals)

        def _find_action(xmlids):
            for xmlid in xmlids:
                act = self.env.ref(xmlid, raise_if_not_found=False)
                if act:
                    return act
            return False

        def _ensure_action(name, res_model, view_mode):
            action = ActWindow.search(
                [("res_model", "=", res_model), ("name", "=", name)], limit=1
            )
            if action:
                return action
            return ActWindow.create(
                {
                    "name": name,
                    "res_model": res_model,
                    "view_mode": view_mode,
                    "target": "current",
                }
            )

        # Work Entries
        if IrModel.search([("model", "=", "hr.work.entry")], limit=1):
            act = _find_action(
                (
                    "hr_work_entry.action_hr_work_entry",
                    "hr_work_entry.hr_work_entry_action",
                    "hr_payroll.action_hr_work_entry",
                )
            )
            if act and act._name == "ir.actions.act_window":
                action_ref = f"ir.actions.act_window,{act.id}"
            else:
                action = _ensure_action("Work Entries", "hr.work.entry", "list,form")
                action_ref = f"ir.actions.act_window,{action.id}"
            _ensure_menu(root_menu, "Work Entries", 9, action_ref)

        # Payslips
        if IrModel.search([("model", "=", "hr.payslip")], limit=1):
            act = _find_action(
                (
                    "hr_payroll.action_hr_payslip",
                    "hr_payroll.action_hr_payslip_list",
                    "hr_payroll.hr_payslip_action",
                )
            )
            if act and act._name == "ir.actions.act_window":
                action_ref = f"ir.actions.act_window,{act.id}"
            else:
                action = _ensure_action("Payslips", "hr.payslip", "list,form")
                action_ref = f"ir.actions.act_window,{action.id}"
            _ensure_menu(root_menu, "Payslips", 12, action_ref)

        # Reporting (dropdown) + Payroll Analysis
        reporting_menu = Menu.search(
            [("parent_id", "=", root_menu.id), ("name", "=", "Reporting")], limit=1
        )
        if not reporting_menu:
            reporting_menu = Menu.create(
                {
                    "name": "Reporting",
                    "parent_id": root_menu.id,
                    "sequence": 30,
                }
            )

        if IrModel.search([("model", "=", "hr.payslip")], limit=1):
            act = _find_action(
                (
                    "hr_payroll.action_hr_payroll_report",
                    "hr_payroll.action_hr_payroll_reporting",
                    "hr_payroll.action_hr_payslip_report",
                )
            )
            if act and act._name == "ir.actions.act_window":
                action_ref = f"ir.actions.act_window,{act.id}"
            else:
                action = _ensure_action("Payroll Analysis", "hr.payslip", "pivot,graph,list")
                action_ref = f"ir.actions.act_window,{action.id}"
            _ensure_menu(reporting_menu, "Payroll Analysis", 10, action_ref)

        # Salary Adjustments (model name varies by setup; try common candidates)
        if employees_parent:
            act = _find_action(
                (
                    "hr_payroll.action_hr_salary_adjustment",
                    "hr_payroll.action_salary_adjustment",
                    "hr_payroll.action_hr_payroll_salary_adjustment",
                    "hr_payroll.action_hr_payslip_input",
                )
            )
            action_ref = False
            if act and act._name == "ir.actions.act_window":
                action_ref = f"ir.actions.act_window,{act.id}"
            else:
                salary_adjustment_models = [
                    "hr.salary.adjustment",
                    "hr.payroll.salary.adjustment",
                    "hr.payroll.adjustment",
                ]
                adj_model = next(
                    (
                        m
                        for m in salary_adjustment_models
                        if IrModel.search([("model", "=", m)], limit=1)
                    ),
                    None,
                )
                if adj_model:
                    action = _ensure_action("Salary Adjustments", adj_model, "list,form")
                    action_ref = f"ir.actions.act_window,{action.id}"

            if action_ref:
                _ensure_menu(employees_parent, "Salary Adjustments", 20, action_ref)

    @api.model
    def setup_default_salary_structure(self):
        """Ensure each company has a default PH Payroll salary structure set.

        Called from `data/security_bootstrap.xml` during install/upgrade.
        Creates a PH-standard "Regular Pay" structure per company if missing,
        ensures it contains the standard PH rules, and assigns it as the company's
        default structure when none is configured.
        """

        Company = self.env["res.company"].sudo()

        IrModel = self.env["ir.model"].sudo()
        required_models = [
            "ph.payroll.structure.type",
            "ph.payroll.structure",
            "ph.payroll.rule",
        ]
        if any(not IrModel.search([("model", "=", m)], limit=1) for m in required_models):
            return

        StructureType = self.env["ph.payroll.structure.type"].sudo()
        Structure = self.env["ph.payroll.structure"].sudo()
        Rule = self.env["ph.payroll.rule"].sudo()

        standard_rule_codes = [
            "BASIC",
            "GROSS",
            "SSS_EE",
            "SSS_ER",
            "PHILHEALTH_EE",
            "PHILHEALTH_ER",
            "PAGIBIG_EE",
            "PAGIBIG_ER",
            "TAX",
            "NET",
        ]
        rule_map = {r.code: r for r in Rule.search([("code", "in", standard_rule_codes)])}
        standard_rule_ids = [rule_map[c].id for c in standard_rule_codes if c in rule_map]

        for company in Company.search([]):
            # Ensure Regular structure type exists per company.
            stype = StructureType.search(
                [("company_id", "=", company.id), ("code", "=", "REGULAR")],
                limit=1,
            )
            if not stype:
                stype = StructureType.create(
                    {
                        "name": "Regular Pay",
                        "code": "REGULAR",
                        "company_id": company.id,
                        "active": True,
                    }
                )

            structure = Structure.search(
                [("company_id", "=", company.id), ("code", "=", "REGULAR_PAY")],
                limit=1,
            )
            if not structure:
                vals = {
                    "name": "Regular Pay",
                    "code": "REGULAR_PAY",
                    "sequence": 5,
                    "structure_type_id": stype.id,
                    "company_id": company.id,
                    "active": True,
                }
                if standard_rule_ids:
                    vals["rule_ids"] = [(6, 0, standard_rule_ids)]
                structure = Structure.create(vals)
            else:
                if standard_rule_ids:
                    missing = set(standard_rule_ids) - set(structure.rule_ids.ids)
                    if missing:
                        structure.write({"rule_ids": [(4, rid) for rid in sorted(missing)]})

            # Persist default structure via company inverse (stored in ir.config_parameter).
            if not company.ph_payroll_default_structure_id and structure:
                company.ph_payroll_default_structure_id = structure

    @api.model
    def setup_default_salary_input_types(self):
        """Create PH-standard salary input types and link them to the Regular Pay structure.

        Mirrors Payroll's "Salary Input Types" and "Availability in Structure" behavior.
        """

        IrModel = self.env["ir.model"].sudo()
        required_models = [
            "ph.payroll.salary.input.type",
            "ph.payroll.structure",
            "res.company",
        ]
        if any(not IrModel.search([("model", "=", m)], limit=1) for m in required_models):
            return

        Company = self.env["res.company"].sudo()
        InputType = self.env["ph.payroll.salary.input.type"].sudo()
        Structure = self.env["ph.payroll.structure"].sudo()

        # PH-oriented defaults (kept generic; actual computation can use these codes later).
        defaults = [
            ("ALLOWANCE", "Allowance"),
            ("TAXABLE_ALLOW", "Taxable Allowance"),
            ("DE_MINIMIS", "De Minimis Benefit"),
            ("COLA", "Cost of Living Allowance (COLA)"),
            ("OT", "Overtime"),
            ("NIGHT_DIFF", "Night Differential"),
            ("HOLIDAY_PAY", "Holiday Pay"),
            ("RESTDAY_OT", "Rest Day Overtime"),
            ("BONUS", "Bonus"),
            ("13TH_MONTH", "13th Month Pay"),
            ("REIMBURSEMENT", "Reimbursement"),
            ("DEDUCTION", "Deduction"),
            ("LOAN", "Loan Deduction"),
            ("SSS_LOAN", "SSS Loan"),
            ("PAGIBIG_LOAN", "Pag-IBIG Loan"),
        ]

        for company in Company.search([]):
            regular_structure = Structure.search(
                [("company_id", "=", company.id), ("code", "=", "REGULAR_PAY")],
                limit=1,
            )

            for code, name in defaults:
                it = InputType.search(
                    [("company_id", "=", company.id), ("code", "=", code)],
                    limit=1,
                )
                if not it:
                    vals = {
                        "company_id": company.id,
                        "code": code,
                        "name": name,
                        "active": True,
                    }
                    if regular_structure:
                        vals["structure_ids"] = [(6, 0, [regular_structure.id])]
                    it = InputType.create(vals)
                else:
                    if regular_structure and regular_structure.id not in it.structure_ids.ids:
                        it.write({"structure_ids": [(4, regular_structure.id)]})
