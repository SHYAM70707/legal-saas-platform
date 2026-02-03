from app import db, bcrypt, mail
from app.models import User, Company, CompanySettings, Subscription, UserActivity
from app.utils.validators import validate_email, validate_password_strength
from app.utils.security import generate_verification_token, verify_token
from datetime import datetime, timedelta
import jwt
import uuid
from flask import current_app
from flask_mail import Message
from typing import Tuple, Optional, Dict, Any
import secrets


class AuthService:
    """Authentication and authorization service"""
    
    @staticmethod
    def register_company_and_admin(
        company_data: Dict[str, Any],
        admin_data: Dict[str, Any]
    ) -> Tuple[Optional[Company], Optional[User], str]:
        """Register new company with admin user"""
        try:
            # Validate email
            if not validate_email(admin_data.get('email')):
                return None, None, "Invalid email address"
            
            # Validate password
            password_error = validate_password_strength(admin_data.get('password'))
            if password_error:
                return None, None, password_error
            
            # Check if email exists
            if User.query.filter_by(email=admin_data['email']).first():
                return None, None, "Email already registered"
            
            # Check company registration number
            if company_data.get('registration_number'):
                existing = Company.query.filter_by(
                    registration_number=company_data['registration_number']
                ).first()
                if existing:
                    return None, None, "Company registration number already exists"
            
            # Start transaction
            # Create company
            company = Company(
                name=company_data['name'],
                legal_name=company_data.get('legal_name', company_data['name']),
                registration_number=company_data.get('registration_number'),
                company_type=company_data.get('company_type', 'private_limited'),
                registration_date=company_data.get('registration_date', datetime.now().date()),
                email=company_data['email'],
                phone=company_data.get('phone'),
                address_line1=company_data.get('address_line1'),
                city=company_data.get('city'),
                state=company_data.get('state'),
                country=company_data.get('country', 'India'),
                pin_code=company_data.get('pin_code')
            )
            db.session.add(company)
            db.session.flush()
            
            # Create company settings
            settings = CompanySettings(company_id=company.id)
            db.session.add(settings)
            
            # Create subscription (free trial)
            subscription = Subscription(
                company_id=company.id,
                plan='free',
                status='trial',
                amount=0.0,
                trial_end_date=datetime.utcnow() + timedelta(days=14)
            )
            db.session.add(subscription)
            
            # Create admin user
            admin_user = User(
                email=admin_data['email'],
                first_name=admin_data['first_name'],
                last_name=admin_data.get('last_name', ''),
                phone=admin_data.get('phone'),
                company_id=company.id,
                role='admin',
                is_verified=True,  # Admin is auto-verified
                verification_token=secrets.token_urlsafe(32)
            )
            admin_user.set_password(admin_data['password'])
            db.session.add(admin_user)
            db.session.flush()
            
            # Log activity
            activity = UserActivity(
                user_id=admin_user.id,
                activity_type='signup',
                description='Company registration with admin user',
                metadata={
                    'company_id': company.id,
                    'company_name': company.name
                }
            )
            db.session.add(activity)
            
            db.session.commit()
            
            # Send welcome email
            AuthService._send_welcome_email(admin_user, company)
            
            return company, admin_user, "Registration successful"
            
        except Exception as e:
            db.session.rollback()
            current_app.logger.error(f"Registration error: {str(e)}")
            return None, None, f"Registration failed: {str(e)}"
    
    @staticmethod
    def _send_welcome_email(user: User, company: Company):
        """Send welcome email to new user"""
        try:
            msg = Message(
                subject=f"Welcome to Legal Compliance SaaS - {company.name}",
                recipients=[user.email],
                sender=current_app.config['MAIL_DEFAULT_SENDER']
            )
            msg.body = f"""
            Welcome {user.first_name} {user.last_name},
            
            Thank you for registering {company.name} on Legal Compliance SaaS Platform.
            
            Your account has been created successfully.
            
            Login Credentials:
            Email: {user.email}
            
            You can login at: https://app.legal-saas.com
            
            Best regards,
            Legal Compliance SaaS Team
            """
            
            msg.html = f"""
            <h2>Welcome to Legal Compliance SaaS</h2>
            <p>Dear {user.first_name} {user.last_name},</p>
            <p>Thank you for registering <strong>{company.name}</strong> on our platform.</p>
            <p>Your account has been created successfully.</p>
            <p><strong>Login Details:</strong><br>
            Email: {user.email}</p>
            <p>You can login at: <a href="https://app.legal-saas.com">https://app.legal-saas.com</a></p>
            <p>Best regards,<br>
            Legal Compliance SaaS Team</p>
            """
            
            mail.send(msg)
            current_app.logger.info(f"Welcome email sent to {user.email}")
            
        except Exception as e:
            current_app.logger.error(f"Failed to send welcome email: {str(e)}")
    
    @staticmethod
    def authenticate_user(email: str, password: str) -> Tuple[Optional[User], str]:
        """Authenticate user with email and password"""
        try:
            user = User.query.filter_by(email=email, is_active=True).first()
            
            if not user:
                # Log failed attempt
                activity = UserActivity(
                    activity_type='login_failed',
                    description=f'Failed login attempt for email: {email}',
                    ip_address='127.0.0.1'  # Would get from request
                )
                db.session.add(activity)
                db.session.commit()
                return None, "Invalid credentials"
            
            # Check if account is locked
            if user.locked_until and user.locked_until > datetime.utcnow():
                return None, f"Account locked until {user.locked_until}"
            
            # Verify password
            if not user.check_password(password):
                user.failed_login_attempts += 1
                
                # Lock account after 5 failed attempts
                if user.failed_login_attempts >= 5:
                    user.locked_until = datetime.utcnow() + timedelta(hours=1)
                
                # Log failed attempt
                activity = UserActivity(
                    user_id=user.id,
                    activity_type='login_failed',
                    description='Incorrect password',
                    ip_address='127.0.0.1'
                )
                db.session.add(activity)
                db.session.commit()
                return None, "Invalid credentials"
            
            # Reset failed attempts on successful login
            user.failed_login_attempts = 0
            user.locked_until = None
            user.last_login = datetime.utcnow()
            
            # Log successful login
            activity = UserActivity(
                user_id=user.id,
                activity_type='login',
                description='Successful login',
                ip_address='127.0.0.1'
            )
            db.session.add(activity)
            db.session.commit()
            
            return user, "Authentication successful"
            
        except Exception as e:
            db.session.rollback()
            current_app.logger.error(f"Authentication error: {str(e)}")
            return None, f"Authentication error: {str(e)}"
    
    @staticmethod
    def generate_tokens(user: User) -> Dict[str, str]:
        """Generate JWT access and refresh tokens"""
        access_token = jwt.encode({
            'user_id': user.id,
            'company_id': user.company_id,
            'email': user.email,
            'role': user.role.value if user.role else None,
            'exp': datetime.utcnow() + current_app.config['JWT_ACCESS_TOKEN_EXPIRES'],
            'iat': datetime.utcnow(),
            'type': 'access'
        }, current_app.config['JWT_SECRET_KEY'], algorithm='HS256')
        
        refresh_token = jwt.encode({
            'user_id': user.id,
            'exp': datetime.utcnow() + current_app.config['JWT_REFRESH_TOKEN_EXPIRES'],
            'iat': datetime.utcnow(),
            'type': 'refresh'
        }, current_app.config['JWT_SECRET_KEY'], algorithm='HS256')
        
        return {
            'access_token': access_token,
            'refresh_token': refresh_token,
            'token_type': 'bearer',
            'expires_in': int(current_app.config['JWT_ACCESS_TOKEN_EXPIRES'].total_seconds())
        }
    
    @staticmethod
    def verify_token(token: str, token_type: str = 'access') -> Optional[User]:
        """Verify JWT token and return user"""
        try:
            payload = jwt.decode(token, current_app.config['JWT_SECRET_KEY'], algorithms=['HS256'])
            
            if payload.get('type') != token_type:
                return None
            
            user_id = payload.get('user_id')
            return User.query.get(user_id)
            
        except jwt.ExpiredSignatureError:
            return None
        except jwt.InvalidTokenError:
            return None
    
    @staticmethod
    def refresh_token(refresh_token: str) -> Optional[Dict[str, str]]:
        """Refresh access token using refresh token"""
        user = AuthService.verify_token(refresh_token, 'refresh')
        if not user:
            return None
        
        return AuthService.generate_tokens(user)
    
    @staticmethod
    def reset_password_request(email: str) -> Tuple[bool, str]:
        """Initiate password reset process"""
        try:
            user = User.query.filter_by(email=email, is_active=True).first()
            
            if not user:
                # Don't reveal if user exists for security
                return True, "If account exists, reset instructions sent"
            
            # Generate reset token
            reset_token = user.generate_reset_token()
            
            # Send reset email
            AuthService._send_password_reset_email(user, reset_token)
            
            return True, "Reset instructions sent to email"
            
        except Exception as e:
            current_app.logger.error(f"Password reset request error: {str(e)}")
            return False, "Password reset failed"
    
    @staticmethod
    def _send_password_reset_email(user: User, reset_token: str):
        """Send password reset email"""
        try:
            reset_link = f"https://app.legal-saas.com/reset-password?token={reset_token}"
            
            msg = Message(
                subject="Password Reset Request - Legal Compliance SaaS",
                recipients=[user.email],
                sender=current_app.config['MAIL_DEFAULT_SENDER']
            )
            
            msg.body = f"""
            Hello {user.first_name},
            
            You requested to reset your password for Legal Compliance SaaS.
            
            Please click the link below to reset your password:
            {reset_link}
            
            This link will expire in 24 hours.
            
            If you didn't request this, please ignore this email.
            
            Best regards,
            Legal Compliance SaaS Team
            """
            
            msg.html = f"""
            <h2>Password Reset Request</h2>
            <p>Hello {user.first_name},</p>
            <p>You requested to reset your password for Legal Compliance SaaS.</p>
            <p>Please click the link below to reset your password:</p>
            <p><a href="{reset_link}">Reset Password</a></p>
            <p>This link will expire in 24 hours.</p>
            <p>If you didn't request this, please ignore this email.</p>
            <p>Best regards,<br>
            Legal Compliance SaaS Team</p>
            """
            
            mail.send(msg)
            
            # Log activity
            activity = UserActivity(
                user_id=user.id,
                activity_type='password_reset_request',
                description='Password reset requested'
            )
            db.session.add(activity)
            db.session.commit()
            
        except Exception as e:
            current_app.logger.error(f"Failed to send reset email: {str(e)}")
    
    @staticmethod
    def reset_password(token: str, new_password: str) -> Tuple[bool, str]:
        """Reset password using token"""
        try:
            user = User.query.filter_by(reset_token=token, is_active=True).first()
            
            if not user:
                return False, "Invalid or expired reset token"
            
            # Validate password strength
            password_error = validate_password_strength(new_password)
            if password_error:
                return False, password_error
            
            # Update password
            user.set_password(new_password)
            user.reset_token = None
            
            # Log activity
            activity = UserActivity(
                user_id=user.id,
                activity_type='password_reset',
                description='Password reset successful'
            )
            db.session.add(activity)
            db.session.commit()
            
            return True, "Password reset successful"
            
        except Exception as e:
            db.session.rollback()
            current_app.logger.error(f"Password reset error: {str(e)}")
            return False, "Password reset failed"