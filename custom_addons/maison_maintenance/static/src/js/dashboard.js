/** @odoo-module **/
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { Component, onWillStart, useState } from "@odoo/owl";
import { MaisonSpark } from "./sparkline_field";

export class MaisonDashboard extends Component {
    static template = "maison_maintenance.Dashboard";
    static components = { MaisonSpark };
    static props = ["*"];

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = useState({ data: null });
        onWillStart(() => this.load());
    }

    async load() {
        this.state.data = await this.orm.call("maintenance.equipment", "maison_dashboard_data", []);
    }

    pct(n) {
        const total = this.state.data.status.total || 1;
        return `${(100 * n) / total}%`;
    }

    openRecord(model, id) {
        this.action.doAction({
            type: "ir.actions.act_window",
            res_model: model,
            res_id: id,
            views: [[false, "form"]],
        });
    }

    openRequests(name, domain) {
        this.action.doAction({
            type: "ir.actions.act_window",
            name,
            res_model: "maintenance.request",
            domain,
            views: [[false, "list"], [false, "kanban"], [false, "form"]],
        });
    }

    openEquipment(name, domain) {
        this.action.doAction({
            type: "ir.actions.act_window",
            name,
            res_model: "maintenance.equipment",
            domain,
            views: [[false, "kanban"], [false, "list"], [false, "form"]],
        });
    }

    reportDamage() {
        this.action.doAction({
            type: "ir.actions.act_window",
            name: "Laporan Kerusakan",
            res_model: "maintenance.request",
            views: [[false, "form"]],
            context: { default_maintenance_type: "corrective" },
        });
    }
}

registry.category("actions").add("maison_cmms_dashboard", MaisonDashboard);
