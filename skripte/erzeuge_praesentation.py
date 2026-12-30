#!/usr/bin/env python3
"""Create a PDF draft with child projections and a monthly-rate overview."""

from __future__ import annotations

import argparse
import json
from calendar import monthrange
from dataclasses import dataclass
from datetime import date
from math import ceil
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, A4
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATA = PROJECT_ROOT / "daten" / "depots_2026-12-29.json"
DEFAULT_PERFORMANCE = (
    PROJECT_ROOT / "daten" / "produktentwicklung_5_jahre_2026-12-29.json"
)
DEFAULT_OUTPUT = (
    PROJECT_ROOT / "auswertungen" / "Depotentwicklung_Entwurf_2026-12-29_v5.pdf"
)
YEAR_DAYS = 365.2425
MONTH_DAYS = YEAR_DAYS / 12


@dataclass(frozen=True)
class Child:
    name: str
    parent: str
    birth_date: date
    cash_eur: float
    market_value_eur: float
    total_invested_eur: float
    positions: tuple[dict[str, object], ...]

    @property
    def current_value_eur(self) -> float:
        return self.cash_eur + self.market_value_eur


@dataclass(frozen=True)
class ProductPerformance:
    product: str
    source: str
    source_label: str
    method: str
    start_date: date
    end_date: date
    start_value: float
    end_value: float
    total_return: float
    annualized_return: float
    history: tuple[tuple[date, float], ...]


@dataclass(frozen=True)
class Settings:
    valuation_date: date
    target_real_eur: float
    inflation_rate: float
    planning_return: float
    broker: str
    legal_owner: str
    children: tuple[Child, ...]
    product_performance: dict[str, ProductPerformance]


def as_record(value: object, label: str) -> dict[str, object]:
    if not isinstance(value, dict):
        raise ValueError(f"{label} muss ein JSON-Objekt sein.")
    return value


def as_number(value: object, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (float, int)):
        raise ValueError(f"{label} muss eine Zahl sein.")
    return float(value)


def as_text(value: object, label: str) -> str:
    if not isinstance(value, str) or not value:
        raise ValueError(f"{label} muss ein nichtleerer Text sein.")
    return value


def parse_date(value: object, label: str) -> date:
    try:
        return date.fromisoformat(as_text(value, label))
    except ValueError as error:
        raise ValueError(f"{label} muss ein Datum im Format JJJJ-MM-TT sein.") from error


def load_settings(path: Path, performance_path: Path) -> Settings:
    raw = json.loads(path.read_text(encoding="utf-8"))
    record = as_record(raw, "Wurzel")
    valuation_date = parse_date(record.get("valuation_date"), "valuation_date")
    target_real_eur = as_number(record.get("target_real_eur"), "target_real_eur")
    inflation_rate = as_number(record.get("inflation_rate"), "inflation_rate")
    planning_return = as_number(record.get("planning_return"), "planning_return")
    broker = as_text(record.get("broker"), "broker")
    legal_owner = as_text(record.get("legal_owner"), "legal_owner")
    raw_children = record.get("children")
    if not isinstance(raw_children, list) or not raw_children:
        raise ValueError("children muss eine nichtleere Liste sein.")

    children: list[Child] = []
    seen_names: set[str] = set()
    for index, raw_child in enumerate(raw_children):
        child_record = as_record(raw_child, f"children[{index}]")
        name = as_text(child_record.get("name"), f"children[{index}].name")
        if name in seen_names:
            raise ValueError(f"Kind {name!r} kommt mehrfach vor.")
        seen_names.add(name)
        parent = as_text(child_record.get("parent"), f"{name}.parent")
        birth_date = parse_date(child_record.get("birth_date"), f"{name}.birth_date")
        cash_eur = as_number(child_record.get("cash_eur"), f"{name}.cash_eur")
        total_invested_eur = as_number(
            child_record.get("total_invested_eur"),
            f"{name}.total_invested_eur",
        )
        raw_positions = child_record.get("positions")
        if not isinstance(raw_positions, list):
            raise ValueError(f"{name}.positions muss eine Liste sein.")
        positions: list[dict[str, object]] = []
        market_value_eur = 0.0
        for position_index, raw_position in enumerate(raw_positions):
            position = as_record(raw_position, f"{name}.positions[{position_index}]")
            isin = as_text(position.get("isin"), f"{name}.positions[{position_index}].isin")
            market_value = as_number(
                position.get("market_value_eur"),
                f"{name}.positions[{position_index}].market_value_eur",
            )
            positions.append(position)
            market_value_eur += market_value
        if birth_date >= valuation_date:
            raise ValueError(f"{name}.birth_date muss vor dem Bewertungsstichtag liegen.")
        if cash_eur < 0 or market_value_eur < 0 or total_invested_eur < 0:
            raise ValueError(f"{name}: Depotwerte dürfen nicht negativ sein.")
        children.append(
            Child(
                name=name,
                parent=parent,
                birth_date=birth_date,
                cash_eur=cash_eur,
                market_value_eur=market_value_eur,
                total_invested_eur=total_invested_eur,
                positions=tuple(positions),
            )
        )

    if target_real_eur <= 0:
        raise ValueError("target_real_eur muss größer als null sein.")
    if inflation_rate <= -1 or planning_return <= -1:
        raise ValueError("Inflation und Rendite müssen größer als -100 % sein.")
    performance_raw = as_record(
        json.loads(performance_path.read_text(encoding="utf-8")),
        "Produktentwicklung",
    )
    period_start = parse_date(performance_raw.get("period_start"), "period_start")
    period_end = parse_date(performance_raw.get("period_end"), "period_end")
    raw_series = as_record(performance_raw.get("series"), "series")
    product_performance: dict[str, ProductPerformance] = {}
    for isin, raw_performance in raw_series.items():
        performance = as_record(raw_performance, f"series.{isin}")
        raw_history = performance.get("history")
        if not isinstance(raw_history, list) or not raw_history:
            raise ValueError(f"series.{isin}.history muss nicht leer sein.")
        history: list[tuple[date, float]] = []
        for index, raw_point in enumerate(raw_history):
            if (
                not isinstance(raw_point, list)
                or len(raw_point) != 2
            ):
                raise ValueError(f"series.{isin}.history[{index}] muss Datum/Wert sein.")
            history.append(
                (
                    parse_date(raw_point[0], f"series.{isin}.history[{index}].date"),
                    as_number(raw_point[1], f"series.{isin}.history[{index}].index"),
                )
            )
        total_return = as_number(
            performance.get("total_return"), f"series.{isin}.total_return"
        )
        annualized_return = as_number(
            performance.get("annualized_return"),
            f"series.{isin}.annualized_return",
        )
        if (
            history[0][0] != period_start
            or history[-1][0] != period_end
            or abs(history[0][1] - 100) > 0.01
            or abs(history[-1][1] / history[0][1] - 1 - total_return) > 0.001
            or abs((1 + total_return) ** (1 / 5) - 1 - annualized_return) > 0.001
        ):
            raise ValueError(f"series.{isin} enthält inkonsistente Renditedaten.")
        product_performance[isin] = ProductPerformance(
            product=as_text(performance.get("product"), f"series.{isin}.product"),
            source=as_text(performance.get("source"), f"series.{isin}.source"),
            source_label=as_text(
                performance.get("source_label"), f"series.{isin}.source_label"
            ),
            method=as_text(performance.get("method"), f"series.{isin}.method"),
            start_date=period_start,
            end_date=period_end,
            start_value=as_number(
                performance.get("start_value"), f"series.{isin}.start_value"
            ),
            end_value=as_number(
                performance.get("end_value"), f"series.{isin}.end_value"
            ),
            total_return=total_return,
            annualized_return=annualized_return,
            history=tuple(history),
        )
    for child in children:
        for position in child.positions:
            isin = str(position.get("isin", ""))
            if isin not in product_performance:
                raise ValueError(
                    f"Für {child.name} / ISIN {isin} fehlen 5-Jahres-Produktdaten."
                )
    return Settings(
        valuation_date=valuation_date,
        target_real_eur=target_real_eur,
        inflation_rate=inflation_rate,
        planning_return=planning_return,
        broker=broker,
        legal_owner=legal_owner,
        children=tuple(children),
        product_performance=product_performance,
    )


def year_fraction(start: date, end: date) -> float:
    return (end - start).days / YEAR_DAYS


def month_fraction(start: date, end: date) -> float:
    return (end - start).days / MONTH_DAYS


def maturity_date(child: Child) -> date:
    return child.birth_date.replace(year=child.birth_date.year + 18)


def planned_month_end_dates(settings: Settings, end_before: date) -> list[date]:
    current_year = settings.valuation_date.year
    current_month = settings.valuation_date.month + 1
    if current_month == 13:
        current_year += 1
        current_month = 1
    dates: list[date] = []
    while True:
        payment_date = date(
            current_year,
            current_month,
            monthrange(current_year, current_month)[1],
        )
        if payment_date >= end_before:
            break
        dates.append(payment_date)
        current_month += 1
        if current_month == 13:
            current_year += 1
            current_month = 1
    return dates


def historical_month_end_dates(settings: Settings, child: Child) -> list[date]:
    current_year = child.birth_date.year
    current_month = child.birth_date.month
    dates: list[date] = []
    while True:
        payment_date = date(
            current_year,
            current_month,
            monthrange(current_year, current_month)[1],
        )
        if payment_date > settings.valuation_date:
            break
        if payment_date > child.birth_date:
            dates.append(payment_date)
        current_month += 1
        if current_month == 13:
            current_year += 1
            current_month = 1
    return dates


def average_monthly_contribution(settings: Settings, child: Child) -> float:
    dates = historical_month_end_dates(settings, child)
    if not dates:
        return 0.0
    return child.total_invested_eur / len(dates)


def annualized_product_return(settings: Settings, child: Child) -> float:
    invested_value = child.market_value_eur
    if invested_value <= 0:
        return settings.planning_return
    weighted_return = 0.0
    for position in child.positions:
        market_value = as_number(position.get("market_value_eur"), child.name)
        if market_value <= 0:
            continue
        isin = str(position.get("isin", ""))
        weighted_return += (
            market_value
            * settings.product_performance[isin].annualized_return
        )
    return weighted_return / invested_value


def product_history_for_child(
    settings: Settings,
    child: Child,
) -> tuple[tuple[date, float], ...]:
    if child.market_value_eur <= 0:
        return ()
    weighted_points: dict[date, float] = {}
    for position in child.positions:
        market_value = as_number(position.get("market_value_eur"), child.name)
        if market_value <= 0:
            continue
        isin = str(position.get("isin", ""))
        performance = settings.product_performance[isin]
        weight = market_value / child.market_value_eur
        for point_date, index_value in performance.history:
            weighted_points[point_date] = (
                weighted_points.get(point_date, 0.0) + weight * index_value
            )
    return tuple(sorted(weighted_points.items()))


def nominal_target(settings: Settings, child: Child) -> float:
    years = year_fraction(settings.valuation_date, maturity_date(child))
    return settings.target_real_eur * (1 + settings.inflation_rate) ** years


def required_monthly_rate(
    settings: Settings,
    child: Child,
    annual_return: float | None = None,
) -> float:
    annual_return = (
        settings.planning_return if annual_return is None else annual_return
    )
    monthly_growth = (1 + annual_return) ** (1 / 12)
    maturity = maturity_date(child)
    payments = planned_month_end_dates(settings, maturity)
    initial_growth = monthly_growth ** month_fraction(settings.valuation_date, maturity)
    contributions_growth = sum(
        monthly_growth ** month_fraction(payment_date, maturity)
        for payment_date in payments
    )
    if not contributions_growth:
        raise ValueError(f"Für {child.name} gibt es keine verbleibenden Monatsraten.")
    rate = (
        nominal_target(settings, child)
        - child.cash_eur
        - child.market_value_eur * initial_growth
    ) / contributions_growth
    return max(0.0, rate)


def projected_balance_on(
    settings: Settings,
    child: Child,
    allocated_monthly_budget: float,
    as_of: date,
    annual_return: float,
) -> float | None:
    if as_of < settings.valuation_date:
        return None
    monthly_growth = (1 + annual_return) ** (1 / 12)
    growth_from_snapshot = monthly_growth ** month_fraction(
        settings.valuation_date, as_of
    )
    balance = child.cash_eur + child.market_value_eur * growth_from_snapshot
    for payment_date in planned_month_end_dates(settings, maturity_date(child)):
        if payment_date <= as_of:
            balance += allocated_monthly_budget * (
                monthly_growth ** month_fraction(payment_date, as_of)
            )
    return balance


def anniversary(child: Child, age: int) -> date:
    return child.birth_date.replace(year=child.birth_date.year + age)


def age_at(child: Child, on_date: date) -> float:
    return (on_date - child.birth_date).days / YEAR_DAYS


def historical_invested_capital_points(
    settings: Settings,
    child: Child,
) -> list[tuple[float, float]]:
    current_age = age_at(child, settings.valuation_date)
    dates = historical_month_end_dates(settings, child)
    if not dates or child.total_invested_eur <= 0:
        return [(0.0, 0.0), (current_age, 0.0)]

    monthly_contribution = child.total_invested_eur / len(dates)
    points: list[tuple[float, float]] = [(0.0, 0.0)]
    for index, payment_date in enumerate(dates, start=1):
        points.append(
            (age_at(child, payment_date), monthly_contribution * index)
        )
    points.append((current_age, child.total_invested_eur))
    return points


def format_eur(value: float, decimals: int = 0) -> str:
    rendered = f"{value:,.{decimals}f}"
    return rendered.replace(",", "X").replace(".", ",").replace("X", ".")


def wrap_text(text: str, font_name: str, font_size: float, max_width: float) -> list[str]:
    words = text.split()
    lines: list[str] = []
    line = ""
    for word in words:
        candidate = word if not line else f"{line} {word}"
        if stringWidth(candidate, font_name, font_size) <= max_width:
            line = candidate
        else:
            if line:
                lines.append(line)
            line = word
    if line:
        lines.append(line)
    return lines


def draw_wrapped(
    pdf: canvas.Canvas,
    text: str,
    x: float,
    y: float,
    width: float,
    *,
    font_size: float = 8,
    leading: float = 10,
    color: colors.Color = colors.black,
) -> float:
    pdf.setFillColor(color)
    pdf.setFont("Helvetica", font_size)
    for line in wrap_text(text, "Helvetica", font_size, width):
        pdf.drawString(x, y, line)
        y -= leading
    return y


def draw_card(
    pdf: canvas.Canvas,
    x: float,
    y: float,
    width: float,
    label: str,
    value: str,
    sublabel: str,
) -> None:
    pdf.setFillColor(colors.HexColor("#F1F5F9"))
    pdf.roundRect(x, y, width, 43, 7, fill=1, stroke=0)
    pdf.setFillColor(colors.HexColor("#475569"))
    pdf.setFont("Helvetica", 7)
    pdf.drawString(x + 9, y + 31, label.upper())
    pdf.setFillColor(colors.HexColor("#102A43"))
    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawString(x + 9, y + 16, value)
    pdf.setFillColor(colors.HexColor("#64748B"))
    pdf.setFont("Helvetica", 6.5)
    pdf.drawString(x + 9, y + 6, sublabel)


def draw_chart(
    pdf: canvas.Canvas,
    settings: Settings,
    child: Child,
    required_rate: float,
    annual_return: float,
    x: float,
    y: float,
    width: float,
    height: float,
) -> None:
    current_age = age_at(child, settings.valuation_date)
    annual_dates = [(age, anniversary(child, age)) for age in range(19)]
    invested_capital_points = historical_invested_capital_points(settings, child)

    def forecast_points(monthly_contribution: float) -> list[tuple[float, float]]:
        points = [(current_age, child.current_value_eur)]
        for age, on_date in annual_dates:
            if on_date <= settings.valuation_date:
                continue
            projected = projected_balance_on(
                settings, child, monthly_contribution, on_date, annual_return
            )
            if projected is not None:
                points.append((float(age), projected))
        return points

    no_contribution_points = forecast_points(0.0)
    target_rate_points = forecast_points(required_rate)

    max_value = max(
        *(point[1] for point in no_contribution_points),
        *(point[1] for point in target_rate_points),
        *(point[1] for point in invested_capital_points),
        child.current_value_eur,
    )
    max_value = max(1000.0, ceil(max_value * 1.08 / 1000) * 1000)
    plot_x = x + 39
    plot_y = y + 34
    plot_width = width - 50
    plot_height = height - 54
    current_x = plot_x + (current_age / 18) * plot_width

    pdf.setFillColor(colors.HexColor("#F1F5F9"))
    pdf.rect(plot_x, plot_y, max(0, current_x - plot_x), plot_height, fill=1, stroke=0)

    pdf.setFont("Helvetica-Bold", 9)
    pdf.setFillColor(colors.HexColor("#102A43"))
    pdf.drawString(
        x,
        y + height - 9,
        "Depotwert nominal: Bestand + Einzahlungen + Wertentwicklung",
    )

    for value in range(0, int(max_value) + 1, 1000):
        tick_y = plot_y + (value / max_value) * plot_height
        pdf.setStrokeColor(colors.HexColor("#D9E2EC"))
        pdf.setLineWidth(0.45)
        pdf.line(plot_x, tick_y, plot_x + plot_width, tick_y)
        pdf.setFillColor(colors.HexColor("#52606D"))
        pdf.setFont("Helvetica", 6.5)
        pdf.drawRightString(plot_x - 6, tick_y - 2, format_eur(value))

    for age in range(0, 19, 3):
        tick_x = plot_x + (age / 18) * plot_width
        pdf.setStrokeColor(colors.HexColor("#D9E2EC"))
        pdf.line(tick_x, plot_y, tick_x, plot_y + plot_height)
        pdf.setFillColor(colors.HexColor("#52606D"))
        pdf.setFont("Helvetica", 6.5)
        pdf.drawCentredString(tick_x, plot_y - 12, str(age))

    pdf.setStrokeColor(colors.HexColor("#829AB1"))
    pdf.setLineWidth(0.7)
    pdf.line(plot_x, plot_y, plot_x, plot_y + plot_height)
    pdf.line(plot_x, plot_y, plot_x + plot_width, plot_y)
    pdf.setFillColor(colors.HexColor("#52606D"))
    pdf.setFont("Helvetica", 7)
    pdf.drawCentredString(plot_x + plot_width / 2, plot_y - 24, "Alter in Jahren")

    def point_xy(point: tuple[float, float]) -> tuple[float, float]:
        age, value = point
        return (
            plot_x + (age / 18) * plot_width,
            plot_y + (value / max_value) * plot_height,
        )

    def draw_line(
        points: list[tuple[float, float]],
        color: colors.Color,
        line_width: float,
    ) -> None:
        if len(points) < 2:
            return
        pdf.setStrokeColor(color)
        pdf.setLineWidth(line_width)
        path = pdf.beginPath()
        first_x, first_y = point_xy(points[0])
        path.moveTo(first_x, first_y)
        for point in points[1:]:
            point_x, point_y = point_xy(point)
            path.lineTo(point_x, point_y)
        pdf.drawPath(path, stroke=1, fill=0)

    no_contribution_color = colors.HexColor("#E07A2D")
    target_rate_color = colors.HexColor("#15803D")
    invested_color = colors.HexColor("#64748B")
    actual_color = colors.HexColor("#0F766E")
    draw_line(invested_capital_points, invested_color, 1.3)
    draw_line(no_contribution_points, no_contribution_color, 1.8)
    pdf.setDash(3, 2)
    draw_line(target_rate_points, target_rate_color, 1.8)
    pdf.setDash()

    actual_x, actual_y = point_xy((current_age, child.current_value_eur))
    pdf.setFillColor(actual_color)
    pdf.circle(actual_x, actual_y, 3.5, fill=1, stroke=0)
    pdf.setStrokeColor(colors.HexColor("#64748B"))
    pdf.setDash(2, 2)
    pdf.line(current_x, plot_y, current_x, plot_y + plot_height)
    pdf.setDash()

    legend_y = y + 3
    legend_items = [
        (legend_y, x, no_contribution_color, "Bestand halten, keine Zukäufe"),
        (legend_y, x + 235, target_rate_color, "Zielrate"),
        (legend_y - 9, x, invested_color, "Bisher eingezahlt (gleichmäßig verteilt)"),
    ]
    for row_y, legend_x, legend_color, label in legend_items:
        pdf.setStrokeColor(legend_color)
        pdf.setLineWidth(2)
        pdf.line(legend_x, row_y + 3, legend_x + 18, row_y + 3)
        pdf.setFillColor(colors.HexColor("#334E68"))
        pdf.setFont("Helvetica", 6.5)
        pdf.drawString(legend_x + 22, row_y, label)
    actual_legend_x = x + 235
    actual_legend_y = legend_y - 9
    pdf.setFillColor(actual_color)
    pdf.circle(actual_legend_x, actual_legend_y + 3, 3, fill=1, stroke=0)
    pdf.setFillColor(colors.HexColor("#334E68"))
    pdf.setFont("Helvetica", 6.5)
    pdf.drawString(actual_legend_x + 7, actual_legend_y, "Ist 29.12.26")

    pdf.setFillColor(colors.HexColor("#52606D"))
    pdf.setFont("Helvetica-Oblique", 6.5)
    pdf.drawString(
        x,
        y - 17,
        "Die ISIN-Historie der letzten 5 Jahre steht separat darunter; vor dem Stichtag keine jährlichen Depot-Istwerte.",
    )


def draw_product_history(
    pdf: canvas.Canvas,
    child: Child,
    history: tuple[tuple[date, float], ...],
    x: float,
    y: float,
    width: float,
    height: float,
) -> None:
    pdf.setFillColor(colors.HexColor("#102A43"))
    pdf.setFont("Helvetica-Bold", 8)
    pdf.drawString(x, y + height - 9, "ISIN-Wertentwicklung letzte 5 Jahre")
    pdf.setFillColor(colors.HexColor("#52606D"))
    pdf.setFont("Helvetica", 6)
    pdf.drawRightString(x + width, y + height - 9, "Indexiert: Start = 100")
    if not history:
        pdf.setFillColor(colors.HexColor("#52606D"))
        pdf.setFont("Helvetica-Oblique", 8)
        pdf.drawString(x + 10, y + height / 2, "Keine Wertpapierposition / ISIN gemeldet.")
        return

    left = x + 35
    bottom = y + 19
    plot_width = width - 47
    plot_height = height - 42
    values = [value for _, value in history]
    minimum = min(80.0, min(values))
    maximum = max(120.0, max(values))
    tick_min = int(minimum // 20 * 20)
    tick_max = int(ceil(maximum / 20) * 20)
    if tick_max == tick_min:
        tick_max += 20

    for tick in range(tick_min, tick_max + 1, 20):
        tick_y = bottom + (tick - tick_min) / (tick_max - tick_min) * plot_height
        pdf.setStrokeColor(colors.HexColor("#D9E2EC"))
        pdf.setLineWidth(0.4)
        pdf.line(left, tick_y, left + plot_width, tick_y)
        pdf.setFillColor(colors.HexColor("#52606D"))
        pdf.setFont("Helvetica", 5.5)
        pdf.drawRightString(left - 4, tick_y - 2, str(tick))
    baseline_y = bottom + (100 - tick_min) / (tick_max - tick_min) * plot_height
    pdf.setStrokeColor(colors.HexColor("#94A3B8"))
    pdf.setDash(2, 2)
    pdf.line(left, baseline_y, left + plot_width, baseline_y)
    pdf.setDash()

    start_date = history[0][0]
    end_date = history[-1][0]
    total_days = max(1, (end_date - start_date).days)
    path = pdf.beginPath()
    for index, (point_date, value) in enumerate(history):
        point_x = left + (point_date - start_date).days / total_days * plot_width
        point_y = bottom + (value - tick_min) / (tick_max - tick_min) * plot_height
        if index == 0:
            path.moveTo(point_x, point_y)
        else:
            path.lineTo(point_x, point_y)
    pdf.setStrokeColor(colors.HexColor("#2563EB"))
    pdf.setLineWidth(1.5)
    pdf.drawPath(path, stroke=1, fill=0)

    pdf.setFillColor(colors.HexColor("#52606D"))
    pdf.setFont("Helvetica", 5.5)
    pdf.drawString(left, y + 4, start_date.strftime("%m.%Y"))
    pdf.drawRightString(left + plot_width, y + 4, end_date.strftime("%m.%Y"))


def draw_annual_table(
    pdf: canvas.Canvas,
    settings: Settings,
    child: Child,
    required_rate: float,
    annual_return: float,
    x: float,
    top: float,
    width: float,
) -> float:
    pdf.setFillColor(colors.HexColor("#102A43"))
    pdf.setFont("Helvetica-Bold", 9)
    pdf.drawString(x, top, "Jahreswerte der Prognosen")
    pdf.setFillColor(colors.HexColor("#52606D"))
    pdf.setFont("Helvetica", 6.5)
    pdf.drawString(
        x,
        top - 11,
        "Bestand halten ohne Zukäufe / Zielrate (EUR nominal)",
    )

    table_top = top - 25
    columns = [
        (x, 34, "Alter"),
        (x + 37, 91, "Halten"),
        (x + 132, width - 132, "Zielrate"),
    ]
    pdf.setFillColor(colors.HexColor("#E2E8F0"))
    pdf.rect(x, table_top - 14, width, 15, fill=1, stroke=0)
    pdf.setFillColor(colors.HexColor("#334E68"))
    pdf.setFont("Helvetica-Bold", 6.5)
    for column_x, column_width, label in columns:
        if label == "Alter":
            pdf.drawString(column_x + 2, table_top - 10, label)
        else:
            pdf.drawRightString(column_x + column_width - 2, table_top - 10, label)

    rows: list[tuple[str, float, float]] = []
    current_balance = child.current_value_eur
    rows.append(("Heute", current_balance, current_balance))
    for age in range(19):
        on_date = anniversary(child, age)
        if on_date <= settings.valuation_date:
            continue
        no_contribution = projected_balance_on(
            settings, child, 0.0, on_date, annual_return
        )
        target_rate = projected_balance_on(
            settings, child, required_rate, on_date, annual_return
        )
        if no_contribution is None or target_rate is None:
            continue
        rows.append((str(age), no_contribution, target_rate))

    row_y = table_top - 27
    row_height = 9.5
    for index, (age_label, no_contribution, target_rate) in enumerate(rows):
        if index % 2 == 0:
            pdf.setFillColor(colors.HexColor("#F8FAFC"))
            pdf.rect(x, row_y - 3, width, row_height, fill=1, stroke=0)
        pdf.setFillColor(colors.HexColor("#243B53"))
        pdf.setFont("Helvetica-Bold" if age_label == "Heute" else "Helvetica", 6.7)
        pdf.drawString(x + 2, row_y, age_label)
        pdf.drawRightString(x + 37 + 89, row_y, format_eur(no_contribution))
        pdf.drawRightString(x + width - 2, row_y, format_eur(target_rate))
        row_y -= row_height
    pdf.setStrokeColor(colors.HexColor("#CBD5E1"))
    pdf.line(x, row_y + 4, x + width, row_y + 4)
    return row_y


def strategy_note(child: Child) -> str:
    isins = {str(position.get("isin", "")) for position in child.positions}
    if not isins:
        return (
            "Noch keine Anlage gemeldet. Erst die gemeinsame Anlage- und "
            "Eigentumsregel beschließen. Für die Prognose wird mangels "
            "Renditehistorie die Planannahme verwendet."
        )
    if "LU0061928585" in isins:
        return (
            "Marian hält den aktiven ÖKOWORLD-Fonds, während drei Kinder den "
            "UBS-ETF halten. Die historische Rendite allein belegt keinen "
            "Produktnachteil; vor einem Wechsel Kosten, Steuer- und "
            "Handelsfolgen prüfen."
        )
    return (
        "Der UBS-ETF ist ausschüttend und auf Industrieländer/SRI gefiltert. "
        "Ausschüttungen bei der Anlageplanung berücksichtigen; prüfen, "
        "ob die Familie künftig eine breitere Weltabdeckung bevorzugt. "
        "Die historische Rendite allein ist keine Produktempfehlung."
    )


def valuation_warnings(settings: Settings, child: Child) -> list[str]:
    warnings: list[str] = []
    for position in child.positions:
        isin = str(position.get("isin", ""))
        units = as_number(position.get("units"), f"{child.name}.units")
        market_value = as_number(
            position.get("market_value_eur"), f"{child.name}.market_value_eur"
        )
        source_value = units * settings.product_performance[isin].end_value
        if source_value <= 0:
            continue
        difference = abs(market_value - source_value) / source_value
        if difference > 0.02:
            warnings.append(
                f"Prüfen: gemeldeter Wert {format_eur(market_value, 2)} EUR; "
                f"Stückzahl × letzter Quellen-NAV/Kurs "
                f"{format_eur(source_value, 2)} EUR."
            )
    return warnings


def draw_slide(
    pdf: canvas.Canvas,
    settings: Settings,
    child: Child,
    child_rate: float,
    annual_return: float,
) -> None:
    page_width, page_height = landscape(A4)
    maturity = maturity_date(child)
    end_no_contribution = projected_balance_on(
        settings, child, 0.0, maturity, annual_return
    )
    end_target_rate = projected_balance_on(
        settings, child, child_rate, maturity, annual_return
    )
    if (
        end_no_contribution is None or end_target_rate is None
    ):
        raise ValueError(f"Endwert für {child.name} konnte nicht berechnet werden.")
    end_years = year_fraction(settings.valuation_date, maturity)
    inflation_factor = (1 + settings.inflation_rate) ** end_years
    purchasing_power_no_contribution = end_no_contribution / inflation_factor
    purchasing_power_target_rate = end_target_rate / inflation_factor
    contribution_dates = historical_month_end_dates(settings, child)
    average_contribution = average_monthly_contribution(settings, child)
    history = product_history_for_child(settings, child)
    isins = sorted({str(position.get("isin", "")) for position in child.positions})
    isin_label = ", ".join(isins) if isins else "keine Wertpapierposition"
    product_labels = sorted(
        {
            settings.product_performance[isin].product
            for isin in isins
        }
    )
    product_label = ", ".join(product_labels) if product_labels else "keine Anlage gemeldet"
    performances = [
        settings.product_performance[isin]
        for isin in isins
    ]

    pdf.setFillColor(colors.HexColor("#102A43"))
    pdf.rect(0, page_height - 76, page_width, 76, fill=1, stroke=0)
    pdf.setFillColor(colors.white)
    pdf.setFont("Helvetica-Bold", 19)
    pdf.drawString(32, page_height - 34, child.name)
    pdf.setFont("Helvetica", 9)
    pdf.drawString(
        32,
        page_height - 52,
        f"Geboren {child.birth_date.strftime('%d.%m.%Y')}  |  "
        f"18. Geburtstag {maturity.strftime('%d.%m.%Y')}  |  "
        f"Bewertung {settings.valuation_date.strftime('%d.%m.%Y')}  |  {settings.broker}",
    )
    pdf.setFont("Helvetica", 7.5)
    pdf.drawString(
        32,
        page_height - 66,
        f"ISIN: {isin_label}  |  Produkt: {product_label}  |  Depotinhaber: {settings.legal_owner}",
    )
    pdf.setFillColor(colors.HexColor("#BFDBFE"))
    pdf.setFont("Helvetica", 7.5)
    pdf.drawRightString(
        page_width - 32,
        page_height - 35,
        "ENTWURF · gleiche Ziel-Kaufkraft: 5.000 EUR",
    )

    card_y = page_height - 127
    card_gap = 8
    card_width = (page_width - 64 - card_gap * 4) / 5
    card_xs = [32 + index * (card_width + card_gap) for index in range(5)]
    draw_card(
        pdf,
        card_xs[0],
        card_y,
        card_width,
        "Depotwert jetzt",
        f"{format_eur(child.current_value_eur, 2)} EUR",
        "inklusive Cash",
    )
    draw_card(
        pdf,
        card_xs[1],
        card_y,
        card_width,
        "Bisher investiert",
        f"{format_eur(child.total_invested_eur, 2)} EUR",
        "Gesamtbetrag laut Angabe",
    )
    draw_card(
        pdf,
        card_xs[2],
        card_y,
        card_width,
        "Ø Einzahlung historisch/Monat",
        f"{format_eur(average_contribution, 2)} EUR",
        (
            f"gleichmäßig über {len(contribution_dates)} Monate"
            if contribution_dates and child.total_invested_eur > 0
            else "keine Einzahlung gemeldet"
        ),
    )
    draw_card(
        pdf,
        card_xs[3],
        card_y,
        card_width,
        "5-Jahres-Zuwachs p.a.",
        f"{format_eur(annual_return * 100, 2)} %",
        (
            "geometrischer Mittelwert (CAGR)"
            if performances
            else "Planannahme mangels ISIN"
        ),
    )
    draw_card(
        pdf,
        card_xs[4],
        card_y,
        card_width,
        "Zielrate/Monat",
        f"{format_eur(child_rate, 2)} EUR",
        "für das individuelle Sparziel",
    )

    chart_x = 38
    chart_y = 226
    chart_width = 508
    chart_height = 222
    draw_chart(
        pdf,
        settings,
        child,
        child_rate,
        annual_return,
        chart_x,
        chart_y,
        chart_width,
        chart_height,
    )
    draw_product_history(
        pdf,
        child,
        history,
        chart_x,
        108,
        chart_width,
        98,
    )

    right_x = 566
    table_bottom = draw_annual_table(
        pdf,
        settings,
        child,
        child_rate,
        annual_return,
        right_x,
        page_height - 153,
        page_width - right_x - 32,
    )

    pdf.setFillColor(colors.HexColor("#EFF6FF"))
    note_top = table_bottom - 11
    note_height = max(79, note_top - 103)
    pdf.roundRect(right_x, 103, page_width - right_x - 32, note_height, 6, fill=1, stroke=0)
    note_y = 103 + note_height - 13
    note_y = draw_wrapped(
        pdf,
        (
            f"Sparziel: {format_eur(settings.target_real_eur, 0)} EUR Kaufkraft von heute. "
            f"Bei {settings.inflation_rate:.0%} Inflation und {end_years:.1f} Jahren "
            f"bis 18 ergibt das {format_eur(nominal_target(settings, child), 0)} EUR nominal."
        ),
        right_x + 9,
        note_y,
        page_width - right_x - 50,
        font_size=7.2,
        leading=9,
        color=colors.HexColor("#102A43"),
    )
    note_y -= 3
    note_y = draw_wrapped(
        pdf,
        (
            f"Mit 18 in heutiger Kaufkraft: Bestand ohne Zukäufe "
            f"{format_eur(purchasing_power_no_contribution, 0)} EUR; mit Zielrate "
            f"{format_eur(purchasing_power_target_rate, 0)} EUR. "
            f"Erforderliche persönliche Einzahlung: {format_eur(child_rate, 2)} EUR/Monat."
        ),
        right_x + 9,
        note_y,
        page_width - right_x - 50,
        font_size=6.8,
        leading=8.5,
        color=colors.HexColor("#334E68"),
    )
    note_y -= 3
    note_y = draw_wrapped(
        pdf,
        strategy_note(child),
        right_x + 9,
        note_y,
        page_width - right_x - 50,
        font_size=6.8,
        leading=8.5,
        color=colors.HexColor("#334E68"),
    )
    for warning in valuation_warnings(settings, child):
        note_y -= 2
        note_y = draw_wrapped(
            pdf,
            warning,
            right_x + 9,
            note_y,
            page_width - right_x - 50,
            font_size=6.5,
            leading=8,
            color=colors.HexColor("#B42318"),
        )
    for performance in performances:
        note_y -= 2
        source_text = (
            f"Quelle {performance.source_label}; "
            f"{performance.start_date.strftime('%d.%m.%Y')}–"
            f"{performance.end_date.strftime('%d.%m.%Y')}. "
            f"5J gesamt {format_eur(performance.total_return * 100, 2)} %."
        )
        source_start_y = note_y
        note_y = draw_wrapped(
            pdf,
            source_text,
            right_x + 9,
            note_y,
            page_width - right_x - 50,
            font_size=6,
            leading=7.5,
            color=colors.HexColor("#334E68"),
        )
        pdf.linkURL(
            performance.source,
            (
                right_x + 9,
                note_y - 2,
                page_width - 32,
                source_start_y + 7,
            ),
            relative=0,
            thickness=0,
        )

    pdf.setStrokeColor(colors.HexColor("#CBD5E1"))
    pdf.line(32, 88, page_width - 32, 88)
    return_assumption = (
        f"historischer 5J-CAGR {format_eur(annual_return * 100, 2)} % p.a."
        if performances
        else f"{format_eur(settings.planning_return * 100, 0)} % Planannahme mangels ISIN"
    )
    footer = (
        f"Zukunftsszenarien verwenden {return_assumption} als Rechenannahme, nicht als Prognose. "
        "Bestand halten heißt: keine Zukäufe; Cash wird ohne Zins fortgeschrieben. "
        "ETF-Dividenden laut Datenquelle reinvestiert; Renditen, Inflation und Steuern können abweichen."
    )
    draw_wrapped(
        pdf,
        footer,
        32,
        76,
        page_width - 64,
        font_size=6.6,
        leading=8,
        color=colors.HexColor("#52606D"),
    )
    pdf.showPage()


def draw_summary_slide(
    pdf: canvas.Canvas,
    settings: Settings,
    rates: dict[str, float],
    annual_returns: dict[str, float],
) -> None:
    page_width, page_height = landscape(A4)
    pdf.setFillColor(colors.HexColor("#102A43"))
    pdf.rect(0, page_height - 82, page_width, 82, fill=1, stroke=0)
    pdf.setFillColor(colors.white)
    pdf.setFont("Helvetica-Bold", 20)
    pdf.drawString(34, page_height - 35, "Zusammenfassung · monatliche Einzahlungen")
    pdf.setFont("Helvetica", 9)
    pdf.drawString(
        34,
        page_height - 56,
        "Individuelle Zielraten je Kind; Gesamtrate ist die rechnerische Summe.",
    )
    pdf.setFillColor(colors.HexColor("#102A43"))
    pdf.setFont("Helvetica-Bold", 9)
    pdf.drawString(38, page_height - 112, "So entsteht der Zielwert:")
    pdf.setFont("Helvetica", 8)
    pdf.drawString(
        38,
        page_height - 127,
        "5.000 EUR Kaufkraft von heute × (1 + 2 % Inflation)^(Jahre bis zum 18. Geburtstag)",
    )
    pdf.drawString(
        38,
        page_height - 141,
        "= nominal benötigter Depotwert mit 18. Die monatliche Rate wird mit der 5-Jahres-Rendite des gehaltenen Produkts berechnet.",
    )

    table_x = 38
    table_top = page_height - 175
    table_width = page_width - 76
    col_edges = [table_x, 115, 270, 355, 485, 620, table_x + table_width]
    headers = [
        "Kind",
        "ISIN",
        "5J Ø p.a.",
        "Nominales Ziel mit 18",
        "Halten: Kaufkraft mit 18",
        "Zielrate/Monat",
    ]
    pdf.setFillColor(colors.HexColor("#E2E8F0"))
    pdf.rect(table_x, table_top - 25, table_width, 25, fill=1, stroke=0)
    pdf.setFillColor(colors.HexColor("#334E68"))
    pdf.setFont("Helvetica-Bold", 7)
    for index, header in enumerate(headers):
        pdf.drawString(col_edges[index] + 4, table_top - 15, header)

    row_height = 30
    total_rate = 0.0
    for index, child in enumerate(settings.children):
        row_top = table_top - 25 - index * row_height
        if index % 2 == 0:
            pdf.setFillColor(colors.HexColor("#F8FAFC"))
            pdf.rect(table_x, row_top - row_height, table_width, row_height, fill=1, stroke=0)
        rate = rates[child.name]
        total_rate += rate
        annual_return = annual_returns[child.name]
        maturity = maturity_date(child)
        held_balance = projected_balance_on(
            settings, child, 0.0, maturity, annual_return
        )
        if held_balance is None:
            raise ValueError(f"Endwert für {child.name} konnte nicht berechnet werden.")
        real_held_balance = held_balance / (
            (1 + settings.inflation_rate)
            ** year_fraction(settings.valuation_date, maturity)
        )
        target = nominal_target(settings, child)
        positions = [position for position in child.positions]
        isin_text = ", ".join(sorted({str(pos.get("isin", "")) for pos in positions}))
        if not isin_text:
            isin_text = "keine"
        row_y = row_top - 18
        pdf.setFillColor(colors.HexColor("#243B53"))
        pdf.setFont("Helvetica-Bold", 8)
        pdf.drawString(col_edges[0] + 4, row_y, child.name)
        pdf.setFont("Helvetica", 7)
        pdf.drawString(col_edges[1] + 4, row_y, isin_text)
        pdf.drawRightString(col_edges[3] - 4, row_y, f"{format_eur(annual_return * 100, 2)} %")
        pdf.drawRightString(col_edges[4] - 4, row_y, f"{format_eur(real_held_balance, 0)} EUR")
        pdf.drawRightString(col_edges[5] - 4, row_y, f"{format_eur(rate, 2)} EUR")
        pdf.drawRightString(col_edges[6] - 4, row_y, f"{format_eur(target, 0)} EUR")
        row_end = row_y - 6
        pdf.setFillColor(colors.HexColor("#64748B"))
        pdf.setFont("Helvetica", 5.8)
        sources = sorted(
            {
                settings.product_performance[str(pos.get("isin", ""))].source_label
                for pos in positions
            }
        )
        source_text = (
            "; ".join(sources)
            if sources
            else f"Planannahme mangels Position: {settings.planning_return:.0%} p.a."
        )
        pdf.drawString(col_edges[1] + 4, row_end, source_text[:55])
    total_y = table_top - 25 - len(settings.children) * row_height - 16
    pdf.setStrokeColor(colors.HexColor("#CBD5E1"))
    pdf.line(table_x, total_y + 10, table_x + table_width, total_y + 10)
    pdf.setFillColor(colors.HexColor("#102A43"))
    pdf.setFont("Helvetica-Bold", 10)
    pdf.drawString(table_x + 4, total_y - 4, "Gesamtrate pro Monat")
    pdf.drawRightString(col_edges[5] - 4, total_y - 4, f"{format_eur(total_rate, 2)} EUR")

    source_y = 140
    pdf.setFillColor(colors.HexColor("#334E68"))
    pdf.setFont("Helvetica-Bold", 8)
    pdf.drawString(table_x, source_y, "Renditequellen und Berechnung")
    source_y -= 14
    for isin, performance in settings.product_performance.items():
        text = (
            f"{isin}: {performance.source_label}; annualisierter CAGR aus "
            f"{performance.start_date.strftime('%d.%m.%Y')} bis "
            f"{performance.end_date.strftime('%d.%m.%Y')} = "
            f"{format_eur(performance.annualized_return * 100, 2)} % p.a."
        )
        pdf.setFont("Helvetica", 7)
        pdf.drawString(table_x, source_y, text)
        pdf.linkURL(
            performance.source,
            (table_x, source_y - 2, page_width - table_x, source_y + 9),
            relative=0,
            thickness=0,
        )
        source_y -= 12
    pdf.setFont("Helvetica", 7)
    pdf.drawString(
        table_x,
        source_y - 2,
        "CAGR = geometrisch annualisierte Gesamtentwicklung; vergangene Wertentwicklung ist keine Prognose.",
    )
    pdf.drawString(
        table_x,
        source_y - 14,
        "ÖKOVISION C: NAV der thesaurierenden Klasse. UBS ETF: adjusted close in EUR, Dividenden reinvestiert angenommen.",
    )
    pdf.drawString(
        table_x,
        source_y - 26,
        f"Bei Lennard fehlt eine ISIN; für die Zielrate wird vorläufig {settings.planning_return:.0%} p.a. angenommen.",
    )
    warnings = [
        (child.name, warning)
        for child in settings.children
        for warning in valuation_warnings(settings, child)
    ]
    if warnings:
        child_name, warning = warnings[0]
        pdf.setFillColor(colors.HexColor("#B42318"))
        pdf.drawString(table_x, source_y - 38, f"{child_name}: {warning}")
    pdf.showPage()


def generate_pdf(settings: Settings, output_path: Path) -> None:
    annual_returns = {
        child.name: annualized_product_return(settings, child)
        for child in settings.children
    }
    rates = {
        child.name: required_monthly_rate(settings, child, annual_returns[child.name])
        for child in settings.children
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    pdf = canvas.Canvas(str(output_path), pagesize=landscape(A4), pageCompression=1)
    pdf.setTitle("Depotentwicklung Kinder – Entwurf Variante 5")
    pdf.setAuthor("Depot-Kinder-Auswertung")
    draw_summary_slide(pdf, settings, rates, annual_returns)
    for child in settings.children:
        draw_slide(
            pdf,
            settings,
            child,
            rates[child.name],
            annual_returns[child.name],
        )
    pdf.save()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Erzeugt eine fünfseitige PDF-Projektion für die Kinderdepots."
    )
    parser.add_argument(
        "--data",
        type=Path,
        default=DEFAULT_DATA,
        help="JSON-Snapshot mit Depotständen und Planannahmen.",
    )
    parser.add_argument(
        "--performance",
        type=Path,
        default=DEFAULT_PERFORMANCE,
        help="Fünfjahresdaten je ISIN mit Quelle.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Zielpfad des PDF-Berichts.",
    )
    arguments = parser.parse_args()
    settings = load_settings(arguments.data, arguments.performance)
    generate_pdf(settings, arguments.output)
    print(f"PDF erstellt: {arguments.output.resolve()}")


if __name__ == "__main__":
    main()
