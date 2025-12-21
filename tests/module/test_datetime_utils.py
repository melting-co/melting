"""Module tests for datetime_utils"""
import pytest
from datetime import datetime, timedelta
from unittest.mock import patch

from melting.core.utils.datetime_utils import calculate_business_days_since


class TestCalculateBusinessDaysSince:
    """Tests for calculate_business_days_since function"""

    def test_same_day_returns_zero(self):
        """Test that same day returns 0 business days"""
        today = datetime.now()
        result = calculate_business_days_since(today)
        assert result == 0

    def test_one_weekday_ago(self):
        """Test that one weekday ago returns 1"""
        # Find a weekday (Mon-Fri) that was 1 day ago
        today = datetime.now()
        yesterday = today - timedelta(days=1)

        # If today is a weekend, skip - the function counts business days up to today
        if today.weekday() >= 5:  # Saturday or Sunday
            pytest.skip("Today is a weekend, skipping weekday test")

        # If yesterday was a weekend, skip
        if yesterday.weekday() >= 5:  # Saturday or Sunday
            pytest.skip("Yesterday was a weekend, skipping weekday test")

        result = calculate_business_days_since(yesterday)
        assert result == 1

    def test_weekend_days_not_counted(self):
        """Test that weekend days are not counted"""
        # Find the most recent Monday
        today = datetime.now()
        days_since_monday = today.weekday()  # Monday = 0
        last_monday = today - timedelta(days=days_since_monday)

        # If today is Monday, use last week's Monday
        if days_since_monday == 0:
            last_monday = today - timedelta(days=7)
            days_since_monday = 7

        # Calculate expected business days (only Mon-Fri count)
        result = calculate_business_days_since(last_monday)

        # From Monday to today, business days = weekdays only (not counting Monday itself)
        # The function counts business days AFTER from_date up to today
        # If today is Monday (days_since_monday=7), result should be 5 (Tue-Sat, but only Tue-Fri count = 4, wait no...)
        # Actually: from last Monday to this Monday = Tue, Wed, Thu, Fri, Sat, Sun, Mon
        # Business days = Tue, Wed, Thu, Fri, Mon = 5
        if days_since_monday == 7:  # Today is Monday, looking at last Monday
            assert result == 5  # Tue, Wed, Thu, Fri, Mon = 5 business days
        else:
            # For weekdays (Mon-Fri), days_since_monday equals business days
            # For Saturday (5), business days = 4 (Tue, Wed, Thu, Fri)
            # For Sunday (6), business days = 4 (Tue, Wed, Thu, Fri)
            expected = min(days_since_monday, 4) if days_since_monday >= 5 else days_since_monday
            assert result == expected

    def test_friday_to_monday(self):
        """Test that Friday to Monday is 1 business day (weekend not counted)"""
        # Find most recent Friday
        today = datetime.now()
        days_since_friday = (today.weekday() - 4) % 7  # Friday = 4

        if days_since_friday == 0:
            # Today is Friday
            last_friday = today - timedelta(days=7)
        else:
            last_friday = today - timedelta(days=days_since_friday)

        # Calculate the Monday after that Friday
        monday_after_friday = last_friday + timedelta(days=3)

        # Mock datetime.now() to be that Monday
        with patch('melting.core.utils.datetime_utils.datetime') as mock_datetime:
            mock_datetime.now.return_value = monday_after_friday
            # Also need to preserve the date method
            mock_datetime.side_effect = lambda *args, **kwargs: datetime(*args, **kwargs)

            result = calculate_business_days_since(last_friday)
            # Friday to Monday should be 1 business day (only Monday counts)
            assert result == 1

    def test_full_week_is_five_business_days(self):
        """Test that a full week (Mon-Mon) is 5 business days"""
        # Find the most recent Monday
        today = datetime.now()
        days_since_monday = today.weekday()

        if days_since_monday == 0:
            # Today is Monday
            this_monday = today
            last_monday = today - timedelta(days=7)
        else:
            this_monday = today - timedelta(days=days_since_monday)
            last_monday = this_monday - timedelta(days=7)

        # Mock datetime.now() to be this Monday
        with patch('melting.core.utils.datetime_utils.datetime') as mock_datetime:
            mock_datetime.now.return_value = this_monday
            mock_datetime.side_effect = lambda *args, **kwargs: datetime(*args, **kwargs)

            result = calculate_business_days_since(last_monday)
            assert result == 5

    def test_two_weeks_is_ten_business_days(self):
        """Test that two weeks ago is approximately 10 business days"""
        two_weeks_ago = datetime.now() - timedelta(days=14)
        result = calculate_business_days_since(two_weeks_ago)
        # Should be exactly 10 business days
        assert result == 10
