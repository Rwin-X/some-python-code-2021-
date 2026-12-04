"""English / Persian strings and number formatting. Pure Python, no Qt."""
from __future__ import annotations

from typing import Optional

LANGS = ("en", "fa")

TEXT: dict[str, tuple[str, str]] = {
    # navigation
    "nav.project": ("Project", "پروژه"),
    "nav.products": ("Products & Sales", "محصولات و فروش"),
    "nav.costs": ("Investment & Costs", "سرمایه‌گذاری و هزینه‌ها"),
    "nav.financing": ("Financing", "تأمین مالی"),
    "nav.results": ("Results", "نتایج"),
    "nav.sens": ("Sensitivity", "تحلیل حساسیت"),
    "nav.report": ("Report", "گزارش"),
    # toolbar and messages
    "tb.new": ("New", "جدید"),
    "tb.open": ("Open", "باز کردن"),
    "tb.save": ("Save", "ذخیره"),
    "tb.lang": ("Persian", "English"),
    "msg.saved": ("Project saved", "پروژه ذخیره شد"),
    "msg.loaded": ("Project loaded", "پروژه بارگذاری شد"),
    "msg.load_failed": ("Could not open file", "باز کردن فایل ممکن نشد"),
    "msg.new_title": ("New project", "پروژه جدید"),
    "msg.new_text": ("Discard the current project and start a new one?",
                     "پروژه فعلی کنار گذاشته شود و پروژه جدید شروع شود؟"),
    "msg.ok": ("Discard", "کنار گذاشتن"),
    "msg.cancel": ("Cancel", "انصراف"),
    "msg.calc_error": ("Cannot calculate", "محاسبه ممکن نیست"),
    "na": ("n/a", "ندارد"),
    # validation
    "err.period": ("Construction and operation periods must be at least 1 year.",
                   "دوره ساخت و بهره‌برداری باید دست‌کم یک سال باشد."),
    "err.horizon": ("Total horizon (construction + operation) must not exceed 60 years.",
                    "افق کل (ساخت + بهره‌برداری) نباید از ۶۰ سال بیشتر باشد."),
    "err.equity": ("Equity share must be between 0 and 100%.",
                   "سهم آورده باید بین ۰ و ۱۰۰ درصد باشد."),
    "w.loan_not_repaid": ("Loan is not fully repaid within the horizon.",
                          "وام تا پایان افق پروژه کاملاً بازپرداخت نمی‌شود."),
    "w.no_products": ("No products defined: revenue is zero.",
                      "هیچ محصولی تعریف نشده است: فروش صفر است."),
    # section titles
    "s.general": ("General", "عمومی"),
    "s.rates": ("Rates and taxes", "نرخ‌ها و مالیات"),
    "s.products": ("Products", "محصولات"),
    "s.util": ("Capacity utilization", "بهره‌برداری از ظرفیت"),
    "s.capex": ("Investment items", "اقلام سرمایه‌گذاری"),
    "s.opex": ("Fixed operating costs (per year)", "هزینه‌های ثابت عملیاتی (سالانه)"),
    "s.phasing": ("Investment phasing", "زمان‌بندی سرمایه‌گذاری"),
    "s.loan": ("Equity and loan", "آورده و وام"),
    "s.sens_npv": ("NPV after change in variable", "ارزش فعلی خالص پس از تغییر متغیر"),
    "s.sens_irr": ("IRR after change in variable", "نرخ بازده داخلی پس از تغییر متغیر"),
    # form fields
    "f.name": ("Project name", "نام پروژه"),
    "f.currency": ("Currency", "واحد پول"),
    "f.base_year": ("Base year", "سال پایه"),
    "f.constr": ("Construction period (years)", "دوره ساخت (سال)"),
    "f.oper": ("Operation period (years)", "دوره بهره‌برداری (سال)"),
    "f.disc": ("Discount rate (project)", "نرخ تنزیل (پروژه)"),
    "f.disc_eq": ("Discount rate (equity)", "نرخ تنزیل (سهام‌داران)"),
    "f.tax": ("Corporate tax rate", "نرخ مالیات بر شرکت‌ها"),
    "f.pinfl": ("Price inflation per year", "تورم قیمت فروش در سال"),
    "f.cinfl": ("Cost inflation per year", "تورم هزینه‌ها در سال"),
    "f.cont": ("Contingency on investment", "ذخیره احتیاطی سرمایه‌گذاری"),
    "f.nwc": ("Net working capital (% of revenue)", "سرمایه در گردش خالص (درصد فروش)"),
    "f.salv": ("Salvage value (% of investment)", "ارزش اسقاط (درصد سرمایه‌گذاری)"),
    "f.recover": ("Recover working capital at end", "بازیابی سرمایه در گردش در پایان"),
    "f.util_first": ("Utilization in first year", "بهره‌برداری در سال اول"),
    "f.util_ramp": ("Ramp-up period (years)", "دوره رشد (سال)"),
    "f.util_max": ("Utilization at full capacity", "بهره‌برداری در ظرفیت کامل"),
    "f.phasing": ("Percent per construction year, comma separated",
                  "درصد در هر سال ساخت، با کاما جدا شود"),
    "f.equity": ("Equity share of investment", "سهم آورده از سرمایه‌گذاری"),
    "f.loan_rate": ("Loan interest rate", "نرخ بهره وام"),
    "f.grace": ("Grace period (operation years)", "دوره تنفس (سال بهره‌برداری)"),
    "f.repay": ("Repayment period (years)", "دوره بازپرداخت (سال)"),
    # table columns and buttons
    "c.name": ("Name", "نام"),
    "c.unit": ("Unit", "واحد"),
    "c.price": ("Price per unit", "قیمت هر واحد"),
    "c.capacity": ("Capacity per year", "ظرفیت سالانه"),
    "c.varcost": ("Variable cost per unit", "هزینه متغیر هر واحد"),
    "c.amount": ("Amount", "مبلغ"),
    "c.life": ("Depreciation life (years)", "عمر استهلاک (سال)"),
    "c.variable": ("Variable", "متغیر"),
    "c.switch": ("Switching value", "مقدار بحرانی"),
    "b.add": ("Add row", "افزودن ردیف"),
    "b.remove": ("Remove row", "حذف ردیف"),
    # results
    "m.npv": ("NPV (project)", "ارزش فعلی خالص (پروژه)"),
    "m.irr": ("IRR (project)", "نرخ بازده داخلی (پروژه)"),
    "m.mirr": ("MIRR", "نرخ بازده داخلی اصلاح‌شده"),
    "m.payback": ("Payback (years)", "دوره بازگشت سرمایه (سال)"),
    "m.payback_disc": ("Discounted payback (years)", "دوره بازگشت تنزیل‌شده (سال)"),
    "m.npv_eq": ("NPV (equity)", "ارزش فعلی خالص (سهام‌داران)"),
    "m.irr_eq": ("IRR (equity)", "نرخ بازده داخلی (سهام‌داران)"),
    "m.dscr_min": ("Minimum DSCR", "حداقل نسبت پوشش بدهی"),
    "m.dscr_avg": ("Average DSCR", "میانگین نسبت پوشش بدهی"),
    "m.be": ("Break-even utilization", "نقطه سربه‌سر (درصد ظرفیت)"),
    "m.pi": ("Profitability index", "شاخص سودآوری"),
    "m.capex": ("Total investment", "کل سرمایه‌گذاری"),
    "m.loan": ("Loan amount", "مبلغ وام"),
    # schedules and rows
    "sch.sales": ("Production and sales", "تولید و فروش"),
    "sch.income": ("Income statement", "صورت سود و زیان"),
    "sch.debt": ("Finance and debt service", "منابع مالی و بازپرداخت بدهی"),
    "sch.cashflow": ("Cash flow", "جریان نقدی"),
    "r.year": ("Year", "سال"),
    "r.util": ("Capacity utilization", "بهره‌برداری از ظرفیت"),
    "r.rev_total": ("Total revenue", "فروش کل"),
    "r.var_cost": ("Variable costs", "هزینه‌های متغیر"),
    "r.fixed_cost": ("Fixed costs", "هزینه‌های ثابت"),
    "r.ebitda": ("EBITDA", "سود قبل از بهره، مالیات و استهلاک"),
    "r.depreciation": ("Depreciation", "استهلاک"),
    "r.ebit": ("EBIT", "سود عملیاتی"),
    "r.interest": ("Interest", "بهره"),
    "r.ebt": ("Profit before tax", "سود قبل از مالیات"),
    "r.tax": ("Tax", "مالیات"),
    "r.net_profit": ("Net profit", "سود خالص"),
    "r.loan_draw": ("Loan drawdown", "دریافت وام"),
    "r.idc": ("Interest during construction (capitalized)", "بهره دوره ساخت (سرمایه‌ای‌شده)"),
    "r.loan_open": ("Loan, opening balance", "مانده ابتدای دوره وام"),
    "r.principal": ("Principal repayment", "بازپرداخت اصل وام"),
    "r.loan_close": ("Loan, closing balance", "مانده پایان دوره وام"),
    "r.debt_service": ("Debt service", "خدمت بدهی"),
    "r.cfads": ("Cash flow available for debt service", "جریان نقدی قابل‌استفاده برای بازپرداخت بدهی"),
    "r.dscr": ("DSCR", "نسبت پوشش خدمت بدهی"),
    "r.unlev_tax": ("Tax (before interest effect)", "مالیات (بدون اثر بهره)"),
    "r.capex": ("Investment", "سرمایه‌گذاری"),
    "r.d_nwc": ("Change in working capital", "تغییر سرمایه در گردش"),
    "r.nwc_recovery": ("Working capital recovery", "بازیابی سرمایه در گردش"),
    "r.salvage": ("Salvage value", "ارزش اسقاط"),
    "r.pcf": ("Net cash flow (project)", "جریان نقدی خالص (پروژه)"),
    "r.pcf_cum": ("Cumulative cash flow", "جریان نقدی تجمعی"),
    "r.pcf_disc": ("Discounted cash flow", "جریان نقدی تنزیل‌شده"),
    "r.ecf": ("Net cash flow (equity)", "جریان نقدی خالص (سهام‌داران)"),
    "r.ecf_cum": ("Cumulative (equity)", "تجمعی (سهام‌داران)"),
    # sensitivity variables
    "v.price": ("Sales price", "قیمت فروش"),
    "v.volume": ("Sales volume", "حجم فروش"),
    "v.var_cost": ("Variable costs", "هزینه‌های متغیر"),
    "v.fixed_cost": ("Fixed costs", "هزینه‌های ثابت"),
    "v.capex": ("Investment cost", "هزینه سرمایه‌گذاری"),
    "sens.hint": ("Change applied to the variable, relative to the base case.",
                  "تغییر اعمال‌شده بر متغیر نسبت به حالت پایه."),
    "sens.switch_hint": ("Switching value: relative change at which NPV becomes zero.",
                         "مقدار بحرانی: تغییر نسبی که در آن ارزش فعلی خالص صفر می‌شود."),
    # report
    "rep.title": ("Feasibility analysis report", "گزارش تحلیل توجیه‌پذیری"),
    "rep.summary": ("Project summary", "خلاصه پروژه"),
    "rep.indicators": ("Key indicators", "شاخص‌های کلیدی"),
    "rep.annual": ("Annual summary", "خلاصه سالانه"),
    "rep.export": ("Export HTML", "خروجی HTML"),
    "rep.exported": ("Report exported", "گزارش ذخیره شد"),
    "rep.horizon": ("Horizon (construction + operation)", "افق (ساخت + بهره‌برداری)"),
    "rep.equity_amount": ("Equity amount", "مبلغ آورده"),
    "rep.disclaimer": (
        "Independent educational tool, not affiliated with UNIDO or the COMFAR software. "
        "Verify results before making decisions.",
        "ابزار مستقل و آموزشی؛ وابسته به UNIDO یا نرم‌افزار COMFAR نیست. "
        "پیش از تصمیم‌گیری نتایج را راستی‌آزمایی کنید."),
}

_FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
_TO_LATIN = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩٫٬،", "01234567890123456789.,,")


def tr(key: str, lang: str = "en") -> str:
    en, fa = TEXT[key]
    return fa if lang == "fa" else en


def digits(text: str, lang: str) -> str:
    return text.translate(_FA_DIGITS) if lang == "fa" else text


def fmt_num(v: Optional[float], lang: str = "en", decimals: int = 0) -> str:
    if v is None:
        return tr("na", lang)
    s = f"{v:,.{decimals}f}"
    if lang == "fa":
        s = s.translate(_FA_DIGITS).replace(",", "٬").replace(".", "٫")
    return s


def fmt_pct(v: Optional[float], lang: str = "en", decimals: int = 1) -> str:
    if v is None:
        return tr("na", lang)
    s = fmt_num(v * 100.0, lang, decimals)
    return s + ("٪" if lang == "fa" else "%")


def parse_number(text: str) -> float:
    """Accepts Latin, Persian and Arabic-Indic digits and separators."""
    t = text.strip().translate(_TO_LATIN).replace(",", "").replace(" ", "")
    return float(t) if t else 0.0


def parse_numbers(text: str) -> list:
    """Comma separated list; the Persian comma is accepted."""
    parts = text.translate(_TO_LATIN).replace("،", ",").split(",")
    out = []
    for part in parts:
        part = part.strip()
        if part:
            try:
                out.append(float(part))
            except ValueError:
                pass
    return out
