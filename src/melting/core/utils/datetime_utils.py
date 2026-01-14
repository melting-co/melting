"""
DateTime utilities with format fallback support.

This module provides datetime parsing utilities that can handle multiple
common datetime formats, particularly useful when dealing with data from
different sources (APIs, databases, etc.).
"""
# Date parsing requires trying multiple formats

from datetime import date, datetime, timedelta, timezone


def strptime_with_fallback(date_string: str, primary_format: str) -> datetime:
    """
    Parse a datetime string with automatic fallback to common formats.

    This is useful when dealing with datetime data from various sources
    that might use different formats (e.g., APIs returning ISO format,
    databases returning different formats).

    Args:
        date_string: The datetime string to parse
        primary_format: The primary format to try first

    Returns:
        A datetime object

    Raises:
        ValueError: If none of the formats match
    """
    # Try the primary format first
    try:
        return datetime.strptime(date_string, primary_format)
    except ValueError:  # noqa: ignore principle linter - multi-format parsing, raises at end
        pass

    # Common fallback formats to try
    fallback_formats = [
        # ISO formats with timezone
        "%Y-%m-%dT%H:%M:%SZ",  # 2023-01-01T00:00:00Z
        "%Y-%m-%dT%H:%M:%S%z",  # 2023-01-01T00:00:00+00:00
        "%Y-%m-%dT%H:%M:%S.%fZ",  # 2023-01-01T00:00:00.000Z
        "%Y-%m-%dT%H:%M:%S.%f%z",  # 2023-01-01T00:00:00.000+00:00
        # ISO formats without timezone
        "%Y-%m-%dT%H:%M:%S",  # 2023-01-01T00:00:00
        "%Y-%m-%dT%H:%M:%S.%f",  # 2023-01-01T00:00:00.000
        # Common database formats
        "%Y-%m-%d %H:%M:%S",  # 2023-01-01 00:00:00
        "%Y-%m-%d %H:%M:%S.%f",  # 2023-01-01 00:00:00.000
        # Date only formats
        "%Y-%m-%d",  # 2023-01-01
        "%Y/%m/%d",  # 2023/01/01
        "%m/%d/%Y",  # 01/01/2023
        "%d/%m/%Y",  # 01/01/2023 (European)
        # US format with time
        "%m/%d/%Y %H:%M:%S",  # 01/01/2023 00:00:00
        "%m-%d-%Y %H:%M:%S",  # 01-01-2023 00:00:00
    ]

    # Skip the primary format if it's already in our fallback list
    for fmt in fallback_formats:
        if fmt == primary_format:
            continue
        try:
            return datetime.strptime(date_string, fmt)
        except ValueError:
            continue

    # If nothing worked, try fromisoformat as a last resort
    # This handles many ISO variations that strptime might miss
    try:
        # Handle 'Z' timezone suffix by replacing with '+00:00'
        if date_string.endswith("Z"):
            date_string = date_string[:-1] + "+00:00"
        return datetime.fromisoformat(date_string)
    except (ValueError, AttributeError):  # noqa: ignore principle linter - multi-format parsing, raises at end
        pass

    # If all else fails, raise an error with helpful information
    raise ValueError(
        f"Unable to parse datetime string '{date_string}' with primary format '{primary_format}'. "
        f"Tried {len(fallback_formats) + 1} common formats."
    )


# Create a wrapped datetime module that includes our enhanced strptime
class DateTimeModule:
    """
    A wrapper around the datetime module that provides enhanced functionality.

    This class mimics the datetime module but adds fallback support for strptime.
    """

    def __init__(self):
        # Expose the standard datetime module components
        self.datetime = datetime
        self.date = date
        self.timezone = timezone
        self.timedelta = timedelta

    def strptime(self, date_string: str, format: str) -> datetime:
        """
        Parse a datetime string with automatic fallback to common formats.

        This method wraps the standard datetime.strptime with fallback logic.
        """
        return strptime_with_fallback(date_string, format)


def calculate_business_days_since(from_date: datetime) -> int:
    """
    Count business days between from_date and today (excludes weekends).

    Business days are Monday-Friday. This counts how many business days have
    passed since from_date (not including from_date itself).

    Args:
        from_date: The starting date (datetime or date object)

    Returns:
        Number of business days that have passed

    Examples (if today is Thursday):
    - Monday → 3 business days
    - Last Friday → 4 business days (Fri→Mon→Tue→Wed→Thu)
    - Last Thursday → 5 business days
    """
    today = datetime.now().date()

    # Handle string input (ISO format from database)
    if isinstance(from_date, str):
        from_date = datetime.fromisoformat(from_date.replace('Z', '+00:00'))

    from_day = from_date.date() if hasattr(from_date, 'date') else from_date
    business_days = 0
    current = from_day

    while current < today:
        current += timedelta(days=1)
        # Monday=0, Tuesday=1, ..., Friday=4, Saturday=5, Sunday=6
        if current.weekday() < 5:  # Mon-Fri
            business_days += 1

    return business_days


def add_business_days(start_date: datetime, days: int) -> datetime:
    """
    Add business days to a date, skipping weekends.

    Args:
        start_date: Starting datetime
        days: Number of business days to add

    Returns:
        Target datetime (same time of day)
    """
    if days <= 0:
        return start_date

    current = start_date
    added = 0

    while added < days:
        current += timedelta(days=1)
        # Skip weekends (Saturday=5, Sunday=6)
        if current.weekday() < 5:
            added += 1

    return current


def get_next_business_day(date_input: datetime) -> datetime:
    """
    Get the next business day from a date.

    If the date is a business day, returns the same date.
    If weekend, returns Monday.
    """
    while date_input.weekday() >= 5:  # Saturday or Sunday
        date_input += timedelta(days=1)
    return date_input


# Create a singleton instance
datetime_with_fallback = DateTimeModule()
