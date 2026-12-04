"""Bilingual (English | Persian, side by side) HTML report. Pure Python, no Qt."""
from __future__ import annotations

from html import escape
from typing import Optional

from .calc import Result
from .i18n import fmt_num, fmt_pct, tr
from .model import Project

LIGHT = {"fg": "#1a1a1a", "muted": "#666666", "line": "#cccccc", "head": "#f0f0f0"}


def _rows_table(pairs: list, c: dict) -> str:
    out = [f'<table width="100%" cellspacing="0" cellpadding="4" style="border-collapse:collapse">']
    for label, value in pairs:
        out.append(f'<tr><td style="border-bottom:1px solid {c["line"]}">{escape(label)}</td>'
                   f'<td align="right" style="border-bottom:1px solid {c["line"]}">{escape(value)}</td></tr>')
    out.append("</table>")
    return "".join(out)


def _column(p: Project, r: Result, lang: str, c: dict) -> str:
    m = r.metrics
    t = lambda k: tr(k, lang)
    n = lambda v, d=0: fmt_num(v, lang, d)
    cur = p.currency
    summary = [
        (t("f.name"), p.name),
        (t("f.currency"), cur),
        (t("rep.horizon"), f"{n(p.construction_years)} + {n(p.operation_years)}"),
        (t("f.disc"), fmt_pct(p.discount_rate, lang)),
        (t("f.tax"), fmt_pct(p.tax_rate, lang)),
        (t("m.capex"), n(m["capex"])),
        (t("m.loan"), n(m["loan"])),
        (t("rep.equity_amount"), n(m["capex"] - m["loan"])),
    ]
    indicators = [
        (t("m.npv"), n(m["npv"])),
        (t("m.irr"), fmt_pct(m["irr"], lang)),
        (t("m.mirr"), fmt_pct(m["mirr"], lang)),
        (t("m.payback"), n(m["payback"], 1) if m["payback"] is not None else tr("na", lang)),
        (t("m.payback_disc"), n(m["payback_disc"], 1) if m["payback_disc"] is not None else tr("na", lang)),
        (t("m.pi"), n(m["pi"], 2) if m["pi"] is not None else tr("na", lang)),
        (t("m.npv_eq"), n(m["npv_equity"])),
        (t("m.irr_eq"), fmt_pct(m["irr_equity"], lang)),
        (t("m.dscr_min"), n(m["dscr_min"], 2) if m["dscr_min"] is not None else tr("na", lang)),
        (t("m.dscr_avg"), n(m["dscr_avg"], 2) if m["dscr_avg"] is not None else tr("na", lang)),
        (t("m.be"), fmt_pct(m["break_even"], lang)),
    ]
    cols = ["rev_total", "ebitda", "net_profit", "pcf", "ecf"]
    head = "".join(f'<th align="right" style="background:{c["head"]}">{escape(t("r." + k))}</th>' for k in cols)
    body = []
    for i, y in enumerate(r.years):
        cells = "".join(f'<td align="right" style="border-bottom:1px solid {c["line"]}">{n(r.rows[k][i])}</td>'
                        for k in cols)
        body.append(f'<tr><td style="border-bottom:1px solid {c["line"]}">{escape(n(y).replace("٬", "").replace(",", ""))}</td>{cells}</tr>')
    annual = (f'<table width="100%" cellspacing="0" cellpadding="3" style="border-collapse:collapse;font-size:small">'
              f'<tr><th align="left" style="background:{c["head"]}">{escape(t("r.year"))}</th>{head}</tr>'
              + "".join(body) + "</table>")
    warn = "".join(f'<p style="color:{c["muted"]}">{escape(t(w))}</p>' for w in r.warnings)
    return (f'<h2>{escape(t("rep.title"))}</h2>'
            f'<p style="color:{c["muted"]}"><small>{escape(t("rep.disclaimer"))}</small></p>'
            f'<h3>{escape(t("rep.summary"))}</h3>{_rows_table(summary, c)}'
            f'<h3>{escape(t("rep.indicators"))}</h3>{_rows_table(indicators, c)}{warn}'
            f'<h3>{escape(t("rep.annual"))} ({escape(cur)})</h3>{annual}')


def build_report_html(p: Project, r: Result, colors: Optional[dict] = None) -> str:
    c = colors or LIGHT
    left = _column(p, r, "en", c)
    right = _column(p, r, "fa", c)
    return (
        '<!DOCTYPE html><html><head><meta charset="utf-8">'
        f"<title>{escape(p.name)}</title></head>"
        f'<body style="color:{c["fg"]};font-family:Vazirmatn,Tahoma,Arial,sans-serif">'
        '<table width="100%" cellspacing="0" cellpadding="12"><tr>'
        f'<td width="50%" valign="top" dir="ltr" align="left">{left}</td>'
        f'<td width="50%" valign="top" dir="rtl" align="right">{right}</td>'
        "</tr></table></body></html>"
    )
