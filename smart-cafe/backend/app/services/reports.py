"""Sales reporting. Revenue only counts verified PAID orders (attributed to paid_at)."""

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import Cafe, Order, OrderItem, PaymentStatus


def cafe_zone(cafe: Cafe) -> ZoneInfo:
    try:
        return ZoneInfo(cafe.timezone or "UTC")
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("UTC")


def parse_date(value: str | None, field: str) -> date:
    if not value:
        raise AppError(422, "DATE_REQUIRED", f"Parameter '{field}' is required (YYYY-MM-DD).")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise AppError(422, "DATE_INVALID", f"Parameter '{field}' must be YYYY-MM-DD.") from exc


def period_bounds(
    cafe: Cafe, period: str, start_date: str | None = None, end_date: str | None = None
) -> tuple[datetime, datetime, ZoneInfo, date, date]:
    tz = cafe_zone(cafe)
    today = datetime.now(tz).date()
    if period == "daily":
        first = last = today
    elif period == "weekly":
        first, last = today - timedelta(days=6), today
    elif period == "monthly":
        first, last = today.replace(day=1), today
    elif period == "custom":
        first = parse_date(start_date, "start")
        last = parse_date(end_date, "end")
        if last < first:
            raise AppError(422, "DATE_RANGE_INVALID", "End date must not be before start date.")
        if (last - first).days > 366:
            raise AppError(422, "DATE_RANGE_TOO_LARGE", "Custom range is limited to 366 days.")
    else:
        raise AppError(422, "PERIOD_INVALID", "Period must be daily, weekly, monthly, or custom.")

    start_utc = datetime.combine(first, time.min, tzinfo=tz).astimezone(timezone.utc)
    end_utc = datetime.combine(last + timedelta(days=1), time.min, tzinfo=tz).astimezone(timezone.utc)
    return start_utc, end_utc, tz, first, last


def build_report(
    db: Session,
    cafe: Cafe,
    period: str,
    start_date: str | None = None,
    end_date: str | None = None,
) -> dict:
    start_utc, end_utc, tz, first, last = period_bounds(cafe, period, start_date, end_date)
    paid_filters = (
        Order.cafe_id == cafe.id,
        Order.payment_status == PaymentStatus.PAID,
        Order.paid_at.is_not(None),
        Order.paid_at >= start_utc,
        Order.paid_at < end_utc,
    )

    paid_orders, total_revenue = db.execute(
        select(func.count(Order.id), func.coalesce(func.sum(Order.grand_total), 0)).where(*paid_filters)
    ).one()
    items_sold = db.scalar(
        select(func.coalesce(func.sum(OrderItem.quantity), 0))
        .join(Order, OrderItem.order_id == Order.id)
        .where(*paid_filters)
    )

    day_expr = func.date(func.timezone(str(tz.key), Order.paid_at))
    daily_rows = db.execute(
        select(day_expr.label("day"), func.count(Order.id), func.coalesce(func.sum(Order.grand_total), 0))
        .where(*paid_filters)
        .group_by(day_expr)
        .order_by(day_expr)
    ).all()
    by_day = {row[0]: (row[1], row[2]) for row in daily_rows}
    daily = []
    cursor = first
    while cursor <= last:
        count, revenue = by_day.get(cursor, (0, 0))
        daily.append({"date": cursor.isoformat(), "revenue": float(revenue), "orders": int(count)})
        cursor += timedelta(days=1)

    top_rows = db.execute(
        select(
            OrderItem.product_name_snapshot,
            func.sum(OrderItem.quantity),
            func.sum(OrderItem.line_total),
        )
        .join(Order, OrderItem.order_id == Order.id)
        .where(*paid_filters)
        .group_by(OrderItem.product_name_snapshot)
        .order_by(func.sum(OrderItem.line_total).desc())
        .limit(5)
    ).all()

    revenue = float(total_revenue)
    paid_count = int(paid_orders)
    return {
        "period": period,
        "start_date": first.isoformat(),
        "end_date": last.isoformat(),
        "timezone": str(tz.key),
        "summary": {
            "total_revenue": revenue,
            "paid_orders": paid_count,
            "items_sold": int(items_sold or 0),
            "average_order_value": round(revenue / paid_count, 2) if paid_count else 0,
        },
        "daily": daily,
        "top_products": [
            {"product_name": row[0], "quantity": int(row[1]), "revenue": float(row[2])} for row in top_rows
        ],
    }
