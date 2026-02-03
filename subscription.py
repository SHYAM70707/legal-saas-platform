from app import db
from datetime import datetime, timedelta
import enum

class SubscriptionPlan(enum.Enum):
    FREE = 'free'
    BASIC = 'basic'
    PROFESSIONAL = 'professional'
    ENTERPRISE = 'enterprise'

class SubscriptionStatus(enum.Enum):
    TRIAL = 'trial'
    ACTIVE = 'active'
    CANCELLED = 'cancelled'
    EXPIRED = 'expired'
    SUSPENDED = 'suspended'

class PaymentStatus(enum.Enum):
    PENDING = 'pending'
    COMPLETED = 'completed'
    FAILED = 'failed'
    REFUNDED = 'refunded'

class Subscription(db.Model):
    __tablename__ = 'subscriptions'
    
    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey('companies.id'), unique=True, nullable=False)
    
    # Subscription details
    plan = db.Column(db.Enum(SubscriptionPlan), nullable=False, default=SubscriptionPlan.FREE)
    status = db.Column(db.Enum(SubscriptionStatus), nullable=False, default=SubscriptionStatus.TRIAL)
    
    # Pricing
    amount = db.Column(db.Float, nullable=False, default=0.0)  # Monthly amount in INR
    tax_rate = db.Column(db.Float, default=18.0)  # GST percentage
    currency = db.Column(db.String(3), default='INR')
    billing_cycle = db.Column(db.String(20), default='monthly')  # monthly, quarterly, annual
    
    # Dates
    start_date = db.Column(db.DateTime, default=datetime.utcnow)
    end_date = db.Column(db.DateTime)
    trial_end_date = db.Column(db.DateTime, default=lambda: datetime.utcnow() + timedelta(days=14))
    cancelled_at = db.Column(db.DateTime)
    
    # Limits
    max_users = db.Column(db.Integer, default=2)
    max_documents = db.Column(db.Integer, default=20)
    max_storage_mb = db.Column(db.Integer, default=100)
    ai_requests_per_month = db.Column(db.Integer, default=10)
    
    # Features
    features = db.Column(db.JSON, default=list)  # List of enabled features
    
    # Payment information
    payment_gateway_subscription_id = db.Column(db.String(100))
    payment_gateway_customer_id = db.Column(db.String(100))
    payment_method = db.Column(db.String(50))
    
    # Metadata
    notes = db.Column(db.Text)
    metadata = db.Column(db.JSON)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    company = db.relationship('Company', back_populates='subscription')
    invoices = db.relationship('Invoice', back_populates='subscription', lazy='dynamic')
    
    # Indexes
    __table_args__ = (
        db.Index('idx_subscription_status', 'status', 'end_date'),
        db.Index('idx_subscription_plan', 'plan', 'status'),
    )
    
    @property
    def is_active(self):
        """Check if subscription is currently active"""
        now = datetime.utcnow()
        
        if self.status == SubscriptionStatus.ACTIVE:
            if self.end_date and now > self.end_date:
                return False
            return True
        
        if self.status == SubscriptionStatus.TRIAL:
            if self.trial_end_date and now < self.trial_end_date:
                return True
        
        return False
    
    @property
    def is_trial(self):
        """Check if subscription is in trial period"""
        if self.status == SubscriptionStatus.TRIAL:
            if self.trial_end_date and datetime.utcnow() < self.trial_end_date:
                return True
        return False
    
    @property
    def days_remaining(self):
        """Get days remaining in subscription/trial"""
        if self.status == SubscriptionStatus.TRIAL and self.trial_end_date:
            remaining = (self.trial_end_date - datetime.utcnow()).days
        elif self.end_date:
            remaining = (self.end_date - datetime.utcnow()).days
        else:
            return None
        
        return max(0, remaining)
    
    @property
    def total_amount(self):
        """Calculate total amount including tax"""
        tax_amount = (self.amount * self.tax_rate) / 100
        return self.amount + tax_amount
    
    def get_features(self):
        """Get features based on plan"""
        from config import Config
        
        plan_features = Config.SUBSCRIPTION_PLANS.get(self.plan.value, {})
        return {
            'max_users': plan_features.get('max_users', self.max_users),
            'max_documents': plan_features.get('max_documents', self.max_documents),
            'compliance_rules': plan_features.get('compliance_rules', []),
            'ai_access': plan_features.get('ai_access', False),
            'api_access': plan_features.get('api_access', False),
            'custom_rules': plan_features.get('custom_rules', False)
        }
    
    def has_feature(self, feature):
        """Check if subscription includes specific feature"""
        features = self.get_features()
        
        if feature in ['max_users', 'max_documents']:
            return True  # These are always available, just limited
        
        return features.get(feature, False)
    
    def check_usage(self):
        """Check current usage against limits"""
        from app.models import User, Document
        
        user_count = User.query.filter_by(company_id=self.company_id, is_active=True).count()
        document_count = Document.query.filter_by(company_id=self.company_id).count()
        
        return {
            'users': {
                'used': user_count,
                'limit': self.max_users,
                'percentage': (user_count / self.max_users * 100) if self.max_users > 0 else 0
            },
            'documents': {
                'used': document_count,
                'limit': self.max_documents,
                'percentage': (document_count / self.max_documents * 100) if self.max_documents > 0 else 0
            }
        }
    
    def to_dict(self):
        """Serialize subscription for API"""
        features = self.get_features()
        
        return {
            'id': self.id,
            'company_id': self.company_id,
            'plan': self.plan.value,
            'status': self.status.value,
            'is_active': self.is_active,
            'is_trial': self.is_trial,
            'amount': self.amount,
            'total_amount': self.total_amount,
            'tax_rate': self.tax_rate,
            'currency': self.currency,
            'billing_cycle': self.billing_cycle,
            'start_date': self.start_date.isoformat() if self.start_date else None,
            'end_date': self.end_date.isoformat() if self.end_date else None,
            'trial_end_date': self.trial_end_date.isoformat() if self.trial_end_date else None,
            'days_remaining': self.days_remaining,
            'max_users': self.max_users,
            'max_documents': self.max_documents,
            'max_storage_mb': self.max_storage_mb,
            'ai_requests_per_month': self.ai_requests_per_month,
            'features': features,
            'usage': self.check_usage()
        }

class Invoice(db.Model):
    __tablename__ = 'invoices'
    
    id = db.Column(db.Integer, primary_key=True)
    subscription_id = db.Column(db.Integer, db.ForeignKey('subscriptions.id'), nullable=False)
    company_id = db.Column(db.Integer, db.ForeignKey('companies.id'), nullable=False)
    
    # Invoice details
    invoice_number = db.Column(db.String(50), unique=True, nullable=False, index=True)
    invoice_date = db.Column(db.DateTime, default=datetime.utcnow)
    due_date = db.Column(db.DateTime)
    
    # Amounts
    amount = db.Column(db.Float, nullable=False)
    tax_amount = db.Column(db.Float, default=0.0)
    total_amount = db.Column(db.Float, nullable=False)
    currency = db.Column(db.String(3), default='INR')
    
    # Payment details
    payment_status = db.Column(db.Enum(PaymentStatus), default=PaymentStatus.PENDING)
    payment_date = db.Column(db.DateTime)
    payment_method = db.Column(db.String(50))
    payment_gateway_id = db.Column(db.String(100))
    transaction_id = db.Column(db.String(100))
    
    # Billing period
    billing_period_start = db.Column(db.DateTime)
    billing_period_end = db.Column(db.DateTime)
    
    # Metadata
    notes = db.Column(db.Text)
    metadata = db.Column(db.JSON)
    
    # PDF
    pdf_url = db.Column(db.String(500))
    pdf_storage_path = db.Column(db.String(500))
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    subscription = db.relationship('Subscription', back_populates='invoices')
    company = db.relationship('Company', back_populates='invoices')
    
    # Indexes
    __table_args__ = (
        db.Index('idx_invoice_company', 'company_id', 'invoice_date'),
        db.Index('idx_invoice_payment_status', 'payment_status', 'due_date'),
    )
    
    def generate_invoice_number(self):
        """Generate unique invoice number"""
        if not self.invoice_number:
            date_str = datetime.utcnow().strftime('%Y%m%d')
            last_invoice = Invoice.query.filter(
                Invoice.invoice_number.like(f'INV-{date_str}-%')
            ).order_by(Invoice.id.desc()).first()
            
            if last_invoice:
                last_num = int(last_invoice.invoice_number.split('-')[-1])
                next_num = last_num + 1
            else:
                next_num = 1
            
            self.invoice_number = f'INV-{date_str}-{next_num:04d}'
    
    def generate_pdf(self):
        """Generate PDF invoice (simplified)"""
        # In production, use reportlab or similar to generate PDF
        # Store in S3 or local storage
        pass
    
    def to_dict(self):
        return {
            'id': self.id,
            'invoice_number': self.invoice_number,
            'invoice_date': self.invoice_date.isoformat() if self.invoice_date else None,
            'due_date': self.due_date.isoformat() if self.due_date else None,
            'amount': self.amount,
            'tax_amount': self.tax_amount,
            'total_amount': self.total_amount,
            'currency': self.currency,
            'payment_status': self.payment_status.value if self.payment_status else None,
            'payment_date': self.payment_date.isoformat() if self.payment_date else None,
            'payment_method': self.payment_method,
            'billing_period_start': self.billing_period_start.isoformat() if self.billing_period_start else None,
            'billing_period_end': self.billing_period_end.isoformat() if self.billing_period_end else None,
            'pdf_url': self.pdf_url
        }