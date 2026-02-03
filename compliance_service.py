from app import db
from app.models import Company, ComplianceRule, ComplianceRecord, ComplianceStatus, ComplianceType
from app.utils.date_calculator import DateCalculator
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Tuple
import json


class ComplianceService:
    """Core compliance engine for Indian companies"""
    
    def __init__(self, company_id: int):
        self.company_id = company_id
        self.company = Company.query.get(company_id)
        self.date_calculator = DateCalculator()
    
    def initialize_company_compliance(self) -> bool:
        """Initialize default compliance rules for company"""
        try:
            # Get company's required compliances
            required_compliances = self.company.get_required_compliances()
            
            # Create rules for each required compliance
            for comp_type in required_compliances:
                rule_data = self._get_compliance_rule_data(comp_type)
                
                if rule_data:
                    rule = ComplianceRule(
                        company_id=self.company_id,
                        compliance_type=ComplianceType(comp_type),
                        rule_code=rule_data['rule_code'],
                        name=rule_data['name'],
                        description=rule_data.get('description'),
                        authority=rule_data.get('authority'),
                        frequency=rule_data['frequency'],
                        due_day=rule_data.get('due_day'),
                        due_month=rule_data.get('due_month'),
                        grace_period_days=rule_data.get('grace_period_days', 0),
                        late_fee_per_day=rule_data.get('late_fee_per_day', 0.0),
                        late_fee_per_month=rule_data.get('late_fee_per_month', 0.0),
                        max_penalty=rule_data.get('max_penalty'),
                        risk_level=rule_data.get('risk_level', 'medium'),
                        base_risk_score=rule_data.get('base_risk_score', 50),
                        documents_required=json.dumps(rule_data.get('documents_required', [])),
                        is_active=True,
                        is_custom=False
                    )
                    db.session.add(rule)
            
            # Mark company as compliance initialized
            self.company.onboarding_completed = True
            db.session.flush()
            
            # Generate compliance records for current year
            self.generate_yearly_records(datetime.now().year)
            
            db.session.commit()
            return True
            
        except Exception as e:
            db.session.rollback()
            import traceback
            print(f"Compliance initialization error: {str(e)}")
            print(traceback.format_exc())
            return False
    
    def _get_compliance_rule_data(self, comp_type: str) -> Optional[Dict[str, Any]]:
        """Get compliance rule data based on type"""
        from config import Config
        
        base_rules = Config.COMPLIANCE_RULES.get(comp_type)
        if not base_rules:
            return None
        
        # Add type-specific adjustments
        rule_data = base_rules.copy()
        
        # GST adjustments based on turnover
        if comp_type == 'gst' and self.company.annual_turnover:
            if self.company.annual_turnover > 50000000:  > 5Cr
                rule_data['frequency'] = 'monthly'
            elif self.company.annual_turnover > 15000000:  > 1.5Cr
                rule_data['frequency'] = 'quarterly'
        
        # ROC adjustments for different company types
        if comp_type == 'roc':
            if self.company.company_type.value == 'llp':
                rule_data['forms'] = ['Form 11', 'Form 8']
        
        return rule_data
    
    def generate_yearly_records(self, year: int) -> List[ComplianceRecord]:
        """Generate compliance records for entire year"""
        try:
            rules = ComplianceRule.query.filter_by(
                company_id=self.company_id,
                is_active=True
            ).all()
            
            records = []
            for rule in rules:
                rule_records = self._generate_rule_records(rule, year)
                records.extend(rule_records)
            
            db.session.add_all(records)
            db.session.commit()
            return records
            
        except Exception as e:
            db.session.rollback()
            print(f"Yearly records generation error: {str(e)}")
            return []
    
    def _generate_rule_records(self, rule: ComplianceRule, year: int) -> List[ComplianceRecord]:
        """Generate records for a specific rule for entire year"""
        records = []
        
        if rule.frequency == 'monthly':
            for month in range(1, 13):
                period_start = datetime(year, month, 1)
                due_date = rule.calculate_due_date(period_start)
                
                record = ComplianceRecord(
                    company_id=self.company_id,
                    rule_id=rule.id,
                    period_year=year,
                    period_month=month,
                    period_label=f"{period_start.strftime('%B %Y')}",
                    due_date=due_date.date() if isinstance(due_date, datetime) else due_date,
                    status=ComplianceStatus.PENDING
                )
                records.append(record)
        
        elif rule.frequency == 'quarterly':
            quarters = [
                (1, 'Apr-Jun', datetime(year, 4, 1)),
                (2, 'Jul-Sep', datetime(year, 7, 1)),
                (3, 'Oct-Dec', datetime(year, 10, 1)),
                (4, 'Jan-Mar', datetime(year, 1, 1) if month == 1 else datetime(year + 1, 1, 1))
            ]
            
            for quarter_num, quarter_label, period_start in quarters:
                due_date = rule.calculate_due_date(period_start)
                
                record = ComplianceRecord(
                    company_id=self.company_id,
                    rule_id=rule.id,
                    period_year=year if quarter_num != 4 else year,
                    period_quarter=quarter_num,
                    period_label=f"{quarter_label} {year}",
                    due_date=due_date.date() if isinstance(due_date, datetime) else due_date,
                    status=ComplianceStatus.PENDING
                )
                records.append(record)
        
        elif rule.frequency == 'annual':
            # Use financial year
            fy_start = self.company.financial_year_start or datetime(year, 4, 1)
            due_date = rule.calculate_due_date(fy_start)
            
            record = ComplianceRecord(
                company_id=self.company_id,
                rule_id=rule.id,
                period_year=year,
                period_label=f"FY {year}-{year+1}",
                due_date=due_date.date() if isinstance(due_date, datetime) else due_date,
                status=ComplianceStatus.PENDING
            )
            records.append(record)
        
        return records
    
    def get_upcoming_compliance(self, days_ahead: int = 30) -> Tuple[List[ComplianceRecord], List[ComplianceRecord]]:
        """Get upcoming and overdue compliance records"""
        today = datetime.utcnow().date()
        future_date = today + timedelta(days=days_ahead)
        
        # Upcoming (due in next X days)
        upcoming = ComplianceRecord.query.filter(
            ComplianceRecord.company_id == self.company_id,
            ComplianceRecord.status == ComplianceStatus.PENDING,
            ComplianceRecord.due_date >= today,
            ComplianceRecord.due_date <= future_date
        ).order_by(ComplianceRecord.due_date).all()
        
        # Overdue
        overdue = ComplianceRecord.query.filter(
            ComplianceRecord.company_id == self.company_id,
            ComplianceRecord.status == ComplianceStatus.PENDING,
            ComplianceRecord.due_date < today
        ).order_by(ComplianceRecord.due_date).all()
        
        return upcoming, overdue
    
    def get_compliance_calendar(self, month: int = None, year: int = None) -> List[Dict[str, Any]]:
        """Get compliance calendar for month"""
        if not month:
            month = datetime.now().month
        if not year:
            year = datetime.now().year
        
        start_date = datetime(year, month, 1).date()
        if month == 12:
            end_date = datetime(year + 1, 1, 1).date()
        else:
            end_date = datetime(year, month + 1, 1).date()
        
        records = ComplianceRecord.query.filter(
            ComplianceRecord.company_id == self.company_id,
            ComplianceRecord.due_date >= start_date,
            ComplianceRecord.due_date < end_date
        ).order_by(ComplianceRecord.due_date).all()
        
        calendar = []
        for record in records:
            calendar.append({
                'id': record.id,
                'title': f"{record.rule.name if record.rule else 'Compliance'} - {record.period_label}",
                'start': record.due_date.isoformat(),
                'end': record.due_date.isoformat(),
                'type': record.rule.compliance_type.value if record.rule else 'custom',
                'status': record.status.value,
                'is_overdue': record.is_overdue,
                'days_until_due': record.days_until_due
            })
        
        return calendar
    
    def submit_compliance(
        self, 
        record_id: int, 
        user_id: int, 
        reference: str = None,
        documents: List[int] = None,
        notes: str = None
    ) -> Tuple[bool, str]:
        """Mark compliance record as submitted"""
        try:
            record = ComplianceRecord.query.get(record_id)
            
            if not record or record.company_id != self.company_id:
                return False, "Record not found"
            
            record.mark_submitted(user_id, reference, documents)
            
            if notes:
                record.verification_notes = notes
            
            # Log activity
            from app.models import UserActivity
            activity = UserActivity(
                user_id=user_id,
                activity_type='compliance_submission',
                description=f"Submitted {record.rule.name if record.rule else 'compliance'}",
                metadata={
                    'record_id': record_id,
                    'compliance_type': record.rule.compliance_type.value if record.rule else None,
                    'reference': reference
                }
            )
            db.session.add(activity)
            
            db.session.commit()
            return True, "Compliance submitted successfully"
            
        except Exception as e:
            db.session.rollback()
            return False, f"Submission failed: {str(e)}"
    
    def get_compliance_summary(self) -> Dict[str, Any]:
        """Get comprehensive compliance summary"""
        today = datetime.utcnow().date()
        
        # Overall stats
        total = ComplianceRecord.query.filter_by(company_id=self.company_id).count()
        completed = ComplianceRecord.query.filter_by(
            company_id=self.company_id,
            status=ComplianceStatus.COMPLETED
        ).count()
        
        pending = ComplianceRecord.query.filter_by(
            company_id=self.company_id,
            status=ComplianceStatus.PENDING
        ).count()
        
        overdue = ComplianceRecord.query.filter(
            ComplianceRecord.company_id == self.company_id,
            ComplianceRecord.status == ComplianceStatus.PENDING,
            ComplianceRecord.due_date < today
        ).count()
        
        # By type
        by_type = {}
        for comp_type in ComplianceType:
            type_count = ComplianceRecord.query.join(ComplianceRule).filter(
                ComplianceRecord.company_id == self.company_id,
                ComplianceRule.compliance_type == comp_type
            ).count()
            
            if type_count > 0:
                by_type[comp_type.value] = type_count
        
        # Risk assessment
        high_risk = ComplianceRecord.query.join(ComplianceRule).filter(
            ComplianceRecord.company_id == self.company_id,
            ComplianceRecord.status == ComplianceStatus.PENDING,
            ComplianceRecord.due_date < today + timedelta(days=7),
            ComplianceRule.risk_level == 'high'
        ).count()
        
        return {
            'overall': {
                'total': total,
                'completed': completed,
                'pending': pending,
                'overdue': overdue,
                'completion_rate': (completed / total * 100) if total > 0 else 0
            },
            'by_type': by_type,
            'risk_assessment': {
                'high_risk_count': high_risk,
                'next_7_days': self._get_next_7_days_count()
            }
        }
    
    def _get_next_7_days_count(self) -> int:
        """Get count of compliances due in next 7 days"""
        today = datetime.utcnow().date()
        next_week = today + timedelta(days=7)
        
        return ComplianceRecord.query.filter(
            ComplianceRecord.company_id == self.company_id,
            ComplianceRecord.status == ComplianceStatus.PENDING,
            ComplianceRecord.due_date >= today,
            ComplianceRecord.due_date <= next_week
        ).count()
    
    def generate_monthly_records(self):
        """Generate compliance records for new month (scheduled job)"""
        current_date = datetime.utcnow()
        current_month = current_date.month
        current_year = current_date.year
        
        # Check if records already generated for this month
        existing = ComplianceRecord.query.filter(
            ComplianceRecord.company_id == self.company_id,
            ComplianceRecord.period_year == current_year,
            ComplianceRecord.period_month == current_month
        ).first()
        
        if existing:
            return  # Already generated
        
        # Generate records for current month
        rules = ComplianceRule.query.filter_by(
            company_id=self.company_id,
            is_active=True,
            frequency='monthly'
        ).all()
        
        for rule in rules:
            due_date = rule.calculate_due_date(current_date)
            
            record = ComplianceRecord(
                company_id=self.company_id,
                rule_id=rule.id,
                period_year=current_year,
                period_month=current_month,
                period_label=f"{current_date.strftime('%B %Y')}",
                due_date=due_date.date() if isinstance(due_date, datetime) else due_date,
                status=ComplianceStatus.PENDING
            )
            db.session.add(record)
        
        db.session.commit()