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

        # If yesterday was Sunday, we need to adjust our test
        if yesterday.weekday() == 6:  # Sunday
            # Skip - this test case doesn't apply
            pytest.skip("Yesterday was Sunday, skipping weekday test")
        elif yesterday.weekday() == 5:  # Saturday
            pytest.skip("Yesterday was Saturday, skipping weekday test")
        else:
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

        # From Monday to today, business days = weekdays only
        # If today is Monday (days_since_monday=0 or 7), result should be 5 (full week)
        # If today is Tuesday, result should be 1
        # etc.
        if days_since_monday == 7:  # Today is Monday, looking at last Monday
            assert result == 5  # Mon-Fri = 5 business days
        else:
            # days_since_monday gives us the weekday index (0=Mon, 1=Tue, etc.)
            assert result == days_since_monday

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

    def test_accepts_date_object(self):
        """Test that the function accepts date objects (not just datetime)"""
        from datetime import date

        today = date.today()
        yesterday = today - timedelta(days=1)

        # Should not raise an error
        result = calculate_business_days_since(yesterday)
        assert isinstance(result, int)
        assert result >= 0

    def test_accepts_datetime_object(self):
        """Test that the function accepts datetime objects"""
        now = datetime.now()
        yesterday = now - timedelta(days=1)

        # Should not raise an error
        result = calculate_business_days_since(yesterday)
        assert isinstance(result, int)
        assert result >= 0

    def test_two_weeks_is_ten_business_days(self):
        """Test that two weeks ago is approximately 10 business days"""
        two_weeks_ago = datetime.now() - timedelta(days=14)
        result = calculate_business_days_since(two_weeks_ago)
        # Should be exactly 10 business days
        assert result == 10
