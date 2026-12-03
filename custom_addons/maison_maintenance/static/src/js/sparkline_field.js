/** @odoo-module **/
import { registry } from "@web/core/registry";
import { Component } from "@odoo/owl";
import { standardFieldProps } from "@web/views/fields/standard_field_props";

const W = 160;
const H = 84;
const PAD = 6;
let nextId = 0;

export class MaisonSpark extends Component {
    static template = "maison_maintenance.Spark";
    static props = {
        value: { optional: true },
        series: { type: Array, optional: true },
        color: { type: String, optional: true },
        label: { type: String, optional: true },
    };

    setup() {
        this.gid = `mc-spark-${nextId++}`;
    }

    get summary() {
        return `${this.props.label || "Tren 12 bulan"}: ${(this.props.series || []).join(", ")}`;
    }

    get chart() {
        const s = this.props.series || [];
        if (s.length < 2) {
            return null;
        }
        const max = Math.max(...s, 0);
        const min = Math.min(...s, 0);
        const range = max - min || 1;
        const pts = s.map((v, i) => [
            PAD + (i * (W - 2 * PAD)) / (s.length - 1),
            H - PAD - ((v - min) / range) * (H - 3 * PAD),
        ]);
        const line = monotonePath(pts);
        const last = pts[pts.length - 1];
        const base = H - PAD;
        return { W, H, line, area: `${line} L${last[0]},${base} L${pts[0][0]},${base} Z`, last, base };
    }
}

export function monotonePath(pts) {
    const n = pts.length;
    const dx = [];
    const m = [];
    for (let i = 0; i < n - 1; i++) {
        dx.push(pts[i + 1][0] - pts[i][0]);
        m.push((pts[i + 1][1] - pts[i][1]) / dx[i]);
    }
    const t = [m[0]];
    for (let i = 1; i < n - 1; i++) {
        t.push(m[i - 1] * m[i] <= 0 ? 0 : (m[i - 1] + m[i]) / 2);
    }
    t.push(m[n - 2]);
    for (let i = 0; i < n - 1; i++) {
        if (m[i] === 0) {
            t[i] = 0;
            t[i + 1] = 0;
            continue;
        }
        const a = t[i] / m[i];
        const b = t[i + 1] / m[i];
        const h = a * a + b * b;
        if (h > 9) {
            const k = 3 / Math.sqrt(h);
            t[i] = k * a * m[i];
            t[i + 1] = k * b * m[i];
        }
    }
    let d = `M${pts[0][0]},${pts[0][1]}`;
    for (let i = 0; i < n - 1; i++) {
        const [x0, y0] = pts[i];
        const [x1, y1] = pts[i + 1];
        const h = dx[i] / 3;
        d += ` C${x0 + h},${y0 + t[i] * h} ${x1 - h},${y1 - t[i + 1] * h} ${x1},${y1}`;
    }
    return d;
}

export class MaisonSparklineField extends Component {
    static template = "maison_maintenance.SparklineField";
    static components = { MaisonSpark };
    static props = {
        ...standardFieldProps,
        kpi: String,
        color: { type: String, optional: true },
    };

    get data() {
        const all = this.props.record.data[this.props.name] || {};
        return all[this.props.kpi] || { value: "–", series: [] };
    }
}

registry.category("fields").add("maison_sparkline", {
    component: MaisonSparklineField,
    supportedTypes: ["json"],
    extractProps: ({ options }) => ({ kpi: options.kpi, color: options.color || "blue" }),
});
