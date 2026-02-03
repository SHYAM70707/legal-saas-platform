from app import db, bcrypt
from datetime import datetime
import uuid
import enum

class UserRole(enum.Enum):
    ADMIN = 'admin'
    DIRECTOR = 'director'
    FOUNDER = 'founder'
    CA = 'ca'
    ACCOUNTANT = 'accountant'
    LEGAL_MANAGER = 'legal_manager'
    EMPLOYEE = 'employee'

class User(db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    uuid = db.Column(db.String(36), unique=True, default=lambda: str(uuid.uuid4()))
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    first_name = db.Column(db.String(64), nullable=False)
    last_name = db.Column(db.String(64), nullable=False)
    phone = db.Column(db.String(20))
    
    # Company association
    company_id = db.Column(db.Integer, db.ForeignKey('companies.id'), nullable=False)
    
    # Role and permissions
    role = db.Column(db.Enum(UserRole), nullable=False, default=UserRole.EMPLOYEE)
    permissions = db.Column(db.JSON, default=list)  # Custom permissions
    
    # Status
    is_active = db.Column(db.Boolean, default=True)
    is_verified = db.Column(db.Boolean, default=False)
    email_verified = db.Column(db.Boolean, default=False)
    phone_verified = db.Column(db.Boolean, default=False)
    
    # Security
    verification_token = db.Column(db.String(100))
    reset_token = db.Column(db.String(100))
    last_password_change = db.Column(db.DateTime, default=datetime.utcnow)
    failed_login_attempts = db.Column(db.Integer, default=0)
    locked_until = db.Column(db.DateTime)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_login = db.Column(db.DateTime)
    
    # Relationships
    company = db.relationship('Company', back_populates='users')
    activities = db.relationship('UserActivity', back_populates='user', lazy='dynamic')
    documents = db.relationship('Document', back_populates='uploaded_by', lazy='dynamic')
    
    # Indexes
    __table_args__ = (
        db.Index('idx_user_company', 'company_id', 'is_active'),
        db.Index('idx_user_email', 'email', 'is_active'),
        db.Index('idx_user_role', 'company_id', 'role'),
    )
    
    def __init__(self, **kwargs):
        super(User, self).__init__(**kwargs)
        if 'password' in kwargs:
            self.set_password(kwargs['password'])
    
    def set_password(self, password):
        """Hash and set password"""
        self.password_hash = bcrypt.generate_password_hash(password).decode('utf-8')
        self.last_password_change = datetime.utcnow()
    
    def check_password(self, password):
        """Verify password"""
        return bcrypt.check_password_hash(self.password_hash, password)
    
    def generate_reset_token(self):
        """Generate password reset token"""
        import secrets
        self.reset_token = secrets.token_urlsafe(32)
        db.session.commit()
        return self.reset_token
    
    def has_permission(self, permission):
        """Check if user has specific permission"""
        role_permissions = {
            UserRole.ADMIN: [
                'manage_users', 'manage_company', 'view_all_compliance',
                'manage_subscription', 'view_reports', 'manage_documents',
                'configure_rules', 'view_audit_logs'
            ],
            UserRole.DIRECTOR: [
                'view_all_compliance', 'view_reports', 'manage_documents',
                'configure_rules', 'view_audit_logs'
            ],
            UserRole.FOUNDER: [
                'view_all_compliance', 'view_reports', 'manage_documents'
            ],
            UserRole.CA: [
                'manage_compliance', 'view_reports', 'manage_documents',
                'configure_rules'
            ],
            UserRole.ACCOUNTANT: [
                'manage_compliance', 'view_reports', 'upload_documents'
            ],
            UserRole.LEGAL_MANAGER: [
                'view_all_compliance', 'manage_documents', 'view_reports'
            ],
            UserRole.EMPLOYEE: [
                'view_own_compliance', 'view_documents'
            ]
        }
        
        # Check role permissions
        if permission in role_permissions.get(self.role, []):
            return True
        
        # Check custom permissions
        if permission in self.permissions:
            return True
        
        return False
    
    def to_dict(self):
        """Serialize user for API"""
        return {
            'id': self.id,
            'uuid': self.uuid,
            'email': self.email,
            'first_name': self.first_name,
            'last_name': self.last_name,
            'phone': self.phone,
            'company_id': self.company_id,
            'role': self.role.value if self.role else None,
            'is_active': self.is_active,
            'is_verified': self.is_verified,
            'email_verified': self.email_verified,
            'phone_verified': self.phone_verified,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'last_login': self.last_login.isoformat() if self.last_login else None
        }
    
    def __repr__(self):
        return f'<User {self.email}>'

class UserActivity(db.Model):
    __tablename__ = 'user_activities'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    activity_type = db.Column(db.String(50), nullable=False)
    description = db.Column(db.Text)
    ip_address = db.Column(db.String(45))
    user_agent = db.Column(db.Text)
    metadata = db.Column(db.JSON)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    
    # Relationships
    user = db.relationship('User', back_populates='activities')
    
    __table_args__ = (
        db.Index('idx_activity_user_time', 'user_id', 'created_at'),
        db.Index('idx_activity_type', 'activity_type', 'created_at'),
    )
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'activity_type': self.activity_type,
            'description': self.description,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'metadata': self.metadata
        }