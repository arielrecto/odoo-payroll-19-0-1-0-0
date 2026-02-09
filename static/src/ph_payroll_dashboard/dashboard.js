/** @odoo-module **/

import { Component, markup, onWillStart, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

export class PhPayrollDashboard extends Component {
    static template = "ph_payroll.PhPayrollDashboard";

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");

        this.state = useState({
            loading: true,
            period: "monthly",
            data: null,
            error: null,
        });

        onWillStart(async () => {
            await this.load();
        });
    }

    async load(period = this.state.period) {
        this.state.loading = true;
        this.state.error = null;
        try {
            const data = await this.orm.call("ph.payroll.dashboard", "get_dashboard_data", [], { period });
            this.state.data = data;
            this.state.period = data.period || period;
        } catch (e) {
            this.state.error = e;
        } finally {
            this.state.loading = false;
        }
    }

    async setPeriod(period) {
        if (period === this.state.period) {
            return;
        }
        await this.load(period);
    }

    async doAction(action) {
        if (!action) {
            return;
        }
        await this.action.doAction(action);
    }

    get warnings() {
        return this.state.data?.warnings || [];
    }

    get payRuns() {
        return this.state.data?.pay_runs || { recent: [], actions: {} };
    }

    get charts() {
        return this.state.data?.charts || {};
    }

    barPct(value, max) {
        if (!max) {
            return 0;
        }
        return Math.max(0, Math.min(100, (value / max) * 100));
    }

    html(value) {
        return markup(value || "");
    }
}

registry.category("actions").add("ph_payroll_dashboard", PhPayrollDashboard);
