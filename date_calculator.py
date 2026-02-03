from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta
from typing import Optional


class DateCalculator:
    """Date calculation utilities for Indian compliance"""
    
    @staticmethod
    def get_monthly_due_date(period_start: datetime, due_day: int) -> datetime:
        """
        Calculate monthly due date (e.g., GST on 20th of next month)
        """
        # Due date is in the following month
        due_month = period_start.month + 1
        due_year = period_start.year
        
        if due_month > 12:
            due_month = 1
            due_year += 1
        
        # Adjust for month length
        try:
            return datetime(due_year, due_month, due_day)
        except ValueError:
            # If day doesn't exist in month, use last day
            if due_month == 12:
                next_month = 1
                next_year = due_year + 1
            else:
                next_month = due_month + 1
                next_year = due_year
            
            last_day = (datetime(next_year, next_month, 1) - timedelta(days=1)).day
            adjusted_day = min(due_day, last_day)
            return datetime(due_year, due_month, adjusted_day)
    
    @staticmethod
    def get_quarterly_due_date(period_start: datetime, due_day: int) -> datetime:
        """
        Calculate quarterly due date
        Quarters: Apr-Jun (Q1), Jul-Sep (Q2), Oct-Dec (Q3), Jan-Mar (Q4)
        """
        quarter_month = period_start.month
        
        # Determine quarter
        if 1 <= quarter_month <= 3:  # Jan-Mar (Q4)
            quarter_end_month = 3
        elif 4 <= quarter_month <= 6:  # Apr-Jun (Q1)
            quarter_end_month = 6
        elif 7 <= quarter_month <= 9:  # Jul-Sep (Q2)
            quarter_end_month = 9
        else:  # Oct-Dec (Q3)
            quarter_end_month = 12
        
        # Due date is in month following quarter end
        due_month = quarter_end_month + 1
        due_year = period_start.year
        
        if due_month > 12:
            due_month = 1
            due_year += 1
        
        try:
            return datetime(due_year, due_month, due_day)
        except ValueError:
            # Adjust for month length
            if due_month == 12:
                next_month = 1
                next_year = due_year + 1
            else:
                next_month = due_month + 1
                next_year = due_year
            
            last_day = (datetime(next_year, next_month, 1) - timedelta(days=1)).day
            adjusted_day = min(due_day, last_day)
            return datetime(due_year, due_month, adjusted_day)
    
    @staticmethod
    def get_half_yearly_due_date(period_start: datetime, due_day: int) -> datetime:
        """
        Calculate half-yearly due date
        Half-years: Apr-Sep, Oct-Mar
        """
        if 4 <= period_start.month <= 9:  # Apr-Sep
            half_year_end_month = 9
        else:  # Oct-Mar
            half_year_end_month = 3
        
        due_month = half_year_end_month + 1
        due_year = period_start.year
        
        if due_month > 12:
            due_month = 1
            due_year += 1
        
        try:
            return datetime(due_year, due_month, due_day)
        except ValueError:
            # Adjust for month length
            if due_month == 12:
                next_month = 1
                next_year = due_year + 1
            else:
                next_month = due_month + 1
                next_year = due_year
            
            last_day = (datetime(next_year, next_month, 1) - timedelta(days=1)).day
            adjusted_day = min(due_day, last_day)
            return datetime(due_year, due_month, adjusted_day)
    
    @staticmethod
    def get_annual_due_date(period_start: datetime, due_month: int, due_day: int) -> datetime:
        """
        Calculate annual due date
        """
        due_year = period_start.year
        
        try:
            return datetime(due_year, due_month, due_day)
        except ValueError:
            # Adjust for month length
            if due_month == 12:
                next_month = 1
                next_year = due_year + 1
            else:
                next_month = due_month + 1
                next_year = due_year
            
            last_day = (datetime(next_year, next_month, 1) - timedelta(days=1)).day
            adjusted_day = min(due_day, last_day)
            return datetime(due_year, due_month, adjusted_day)
    
    @staticmethod
    def get_financial_year(date: datetime = None) -> str:
        """Get financial year string (e.g., '2023-24')"""
        if not date:
            date = datetime.now()
        
        year = date.year
        month = date.month
        
        # Indian financial year: April to March
        if month >= 4:
            return f"{year}-{str(year + 1)[-2:]}"
        else:
            return f"{year - 1}-{str(year)[-2:]}"
    
    @staticmethod
    def get_quarter(date: datetime = None) -> tuple:
        """Get quarter number and label"""
        if not date:
            date = datetime.now()
        
        month = date.month
        
        if 4 <= month <= 6:
            return (1, f"Q1 (Apr-Jun {date.year})")
        elif 7 <= month <= 9:
            return (2, f"Q2 (Jul-Sep {date.year})")
        elif 10 <= month <= 12:
            return (3, f"Q3 (Oct-Dec {date.year})")
        else:
            return (4, f"Q4 (Jan-Mar {date.year})")
    
    @staticmethod
    def is_working_day(date: datetime) -> bool:
        """Check if date is a working day (Mon-Fri)"""
        # Monday = 0, Sunday = 6
        return date.weekday() < 5
    
    @staticmethod
    def add_working_days(start_date: datetime, days: int) -> datetime:
        """Add working days to a date (skip weekends)"""
        current_date = start_date
        days_added = 0
        
        while days_added < days:
            current_date += timedelta(days=1)
            if DateCalculator.is_working_day(current_date):
                days_added += 1
        
        return current_date
    
    @staticmethod
    def get_days_between(start_date: datetime, end_date: datetime) -> int:
        """Get number of days between two dates"""
        if start_date > end_date:
            start_date, end_date = end_date, start_date
        
        return (end_date - start_date).days
    
    @staticmethod
    def get_working_days_between(start_date: datetime, end_date: datetime) -> int:
        """Get number of working days between two dates"""
        if start_date > end_date:
            start_date, end_date = end_date, start_date
        
        days = (end_date - start_date).days + 1
        full_weeks, extra_days = divmod(days, 7)
        
        # Working days in full weeks
        working_days = full_weeks * 5
        
        # Working days in extra days
        start_weekday = start_date.weekday()
        for day in range(extra_days):
            if (start_weekday + day) % 7 < 5:  # Monday-Friday
                working_days += 1
        
        return working_days