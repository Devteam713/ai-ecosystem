"""Full summary assembly + Markdown rendering."""
from __future__ import annotations

from .costs import cost_of_ownership, repair_history
from .fuel import fuel_summary
from .ingest import coverage
from .maintenance import maintenance_schedule
from .register import renewal_alerts, vehicle_register


def summarize(data, as_of, window_days=30, window_miles=500,
              vehicle_id=None):
    return {
        "coverage": coverage(data, as_of),
        "register": vehicle_register(data, as_of, window_days, vehicle_id),
        "maintenance": maintenance_schedule(data, as_of, window_days,
                                            window_miles, vehicle_id),
        "renewal_alerts": renewal_alerts(data, as_of, window_days,
                                         vehicle_id),
        "fuel": fuel_summary(data, vehicle_id),
        "repairs": repair_history(data, vehicle_id),
        "cost_of_ownership": cost_of_ownership(data, vehicle_id),
    }


def _fmt(v):
    if isinstance(v, dict) and v.get("available") is False:
        return f"unavailable ({v['reason']})"
    if isinstance(v, dict) and "value" in v:
        return str(v["value"])
    return "unavailable" if v is None else str(v)


def render_markdown(summary):
    cov = summary["coverage"]
    lines = ["# Fleet / Vehicle Report", "",
             f"As of: {cov['as_of']}  |  Vehicles: {cov['vehicles']}  |  "
             f"Maintenance tasks: {cov['maintenance_tasks']}  |  "
             f"Fuel entries: {cov['fuel_entries']}  |  "
             f"Repairs: {cov['repairs']}"]
    if cov.get("data_label"):
        lines += ["", f"> {cov['data_label']}"]
    for w in cov.get("warnings", []):
        lines.append(f"> Warning: {w}")
    lines += ["", "## Vehicles"]
    for v in summary["register"]["vehicles"]:
        lines.append(
            f"- **{v['id']}** {v.get('name') or ''} "
            f"({v.get('year')} {v.get('make')} {v.get('model')}) "
            f"mileage {_fmt(v['current_mileage'])}, "
            f"VIN {v['vin_masked']}, plate {v['plate_masked']}")
        for kind in ("insurance", "registration"):
            r = v[kind]
            if isinstance(r, dict) and r.get("status") in ("overdue",
                                                           "due_soon", "ok"):
                lines.append(f"  - {kind}: expires {r['expires']} "
                             f"({r['days_remaining']} days, {r['status']})")
            else:
                lines.append(f"  - {kind}: {_fmt(r)}")
    lines += ["", "## Maintenance alerts"]
    alerts = [t for t in summary["maintenance"]["tasks"]
              if t["status"] in ("overdue", "due_soon")]
    if not alerts:
        lines.append("- none overdue or due soon")
    for t in alerts:
        lines.append(f"- [{t['status']}] {t['vehicle_id']}: {t['task']} "
                     f"(due {t['next_due_date']}, "
                     f"{t['days_remaining']} days / "
                     f"{t['miles_remaining']} miles remaining)")
    lines += ["", "## Fuel, repairs, ownership"]
    for vid, f in summary["fuel"]["vehicles"].items():
        tco = summary["cost_of_ownership"]["vehicles"][vid]
        rep = summary["repairs"]["vehicles"][vid]
        lines.append(
            f"- **{vid}**: MPG {_fmt(f['mpg'])}, fuel cost/mile "
            f"{_fmt(f['fuel_cost_per_mile'])}, fuel total "
            f"{_fmt(f['total_fuel_cost'])}, repairs "
            f"{rep['repair_count']} totaling "
            f"{_fmt(rep['total_repair_cost'])}, TCO "
            f"{_fmt(tco['total_cost_of_ownership'])} "
            f"(known subtotal {tco['known_subtotal']}), "
            f"TCO/mile {_fmt(tco['tco_cost_per_mile'])}")
    lines.append("")
    return "\n".join(lines)
