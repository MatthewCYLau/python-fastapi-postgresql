from datetime import datetime, date, timedelta

DATETIME_FORMAT_CODE = "%Y-%m-%d"


def validate_date_string(date_text):
    try:
        if date_text != datetime.strptime(date_text, DATETIME_FORMAT_CODE).strftime(
            DATETIME_FORMAT_CODE
        ):
            raise ValueError("Invalid date input. Must be in format YYYY-MM-DD")
        return True
    except ValueError:
        return False


def add_working_days(
    start_date: date | None = None, working_days_ahead: int = 2
) -> date:
    current = start_date or date.today()
    remaining = working_days_ahead

    while remaining > 0:
        current += timedelta(days=1)
        if current.weekday() < 5:  # Monday–Friday
            remaining -= 1

    return current
