from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import create_access_token, create_refresh_token, jwt_required, get_jwt_identity
from app.services.auth_service import AuthService
from app.utils.validators import validate_email, validate_password_strength
from app import limiter

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/register', methods=['POST'])
@limiter.limit("10 per hour")
def register():
    """Register new company and admin user"""
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({
                'success': False,
                'message': 'No data provided'
            }), 400
        
        # Validate required fields
        required = ['company', 'admin_user']
        for field in required:
            if field not in data:
                return jsonify({
                    'success': False,
                    'message': f'Missing required field: {field}'
                }), 400
        
        company_data = data['company']
        admin_data = data['admin_user']
        
        # Validate company data
        if not company_data.get('name') or not company_data.get('email'):
            return jsonify({
                'success': False,
                'message': 'Company name and email are required'
            }), 400
        
        if not company_data.get('registration_date'):
            return jsonify({
                'success': False,
                'message': 'Company registration date is required'
            }), 400
        
        # Validate admin data
        if not admin_data.get('email') or not admin_data.get('password'):
            return jsonify({
                'success': False,
                'message': 'Admin email and password are required'
            }), 400
        
        if not admin_data.get('first_name'):
            return jsonify({
                'success': False,
                'message': 'Admin first name is required'
            }), 400
        
        # Register company and admin
        company, admin_user, message = AuthService.register_company_and_admin(company_data, admin_data)
        
        if not company or not admin_user:
            return jsonify({
                'success': False,
                'message': message
            }), 400
        
        # Generate tokens
        tokens = AuthService.generate_tokens(admin_user)
        
        return jsonify({
            'success': True,
            'message': 'Registration successful',
            'data': {
                'company': company.to_dict(),
                'user': admin_user.to_dict(),
                'tokens': tokens
            }
        }), 201
        
    except Exception as e:
        current_app.logger.error(f"Registration error: {str(e)}")
        return jsonify({
            'success': False,
            'message': 'Registration failed'
        }), 500

@auth_bp.route('/login', methods=['POST'])
@limiter.limit("20 per hour")
def login():
    """User login"""
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({
                'success': False,
                'message': 'No data provided'
            }), 400
        
        email = data.get('email')
        password = data.get('password')
        
        if not email or not password:
            return jsonify({
                'success': False,
                'message': 'Email and password are required'
            }), 400
        
        # Authenticate user
        user, message = AuthService.authenticate_user(email, password)
        
        if not user:
            return jsonify({
                'success': False,
                'message': message
            }), 401
        
        # Generate tokens
        tokens = AuthService.generate_tokens(user)
        
        return jsonify({
            'success': True,
            'message': 'Login successful',
            'data': {
                'user': user.to_dict(),
                'tokens': tokens
            }
        })
        
    except Exception as e:
        current_app.logger.error(f"Login error: {str(e)}")
        return jsonify({
            'success': False,
            'message': 'Login failed'
        }), 500

@auth_bp.route('/refresh', methods=['POST'])
def refresh():
    """Refresh access token"""
    try:
        data = request.get_json()
        refresh_token = data.get('refresh_token') if data else None
        
        if not refresh_token:
            return jsonify({
                'success': False,
                'message': 'Refresh token is required'
            }), 400
        
        tokens = AuthService.refresh_token(refresh_token)
        
        if not tokens:
            return jsonify({
                'success': False,
                'message': 'Invalid or expired refresh token'
            }), 401
        
        return jsonify({
            'success': True,
            'message': 'Token refreshed',
            'data': tokens
        })
        
    except Exception as e:
        current_app.logger.error(f"Token refresh error: {str(e)}")
        return jsonify({
            'success': False,
            'message': 'Token refresh failed'
        }), 500

@auth_bp.route('/forgot-password', methods=['POST'])
@limiter.limit("5 per hour")
def forgot_password():
    """Request password reset"""
    try:
        data = request.get_json()
        email = data.get('email') if data else None
        
        if not email:
            return jsonify({
                'success': False,
                'message': 'Email is required'
            }), 400
        
        success, message = AuthService.reset_password_request(email)
        
        return jsonify({
            'success': success,
            'message': message
        }), 200 if success else 400
        
    except Exception as e:
        current_app.logger.error(f"Forgot password error: {str(e)}")
        return jsonify({
            'success': False,
            'message': 'Password reset failed'
        }), 500

@auth_bp.route('/reset-password', methods=['POST'])
def reset_password():
    """Reset password using token"""
    try:
        data = request.get_json()
        
        if not data:
            return jsonify({
                'success': False,
                'message': 'No data provided'
            }), 400
        
        token = data.get('token')
        new_password = data.get('new_password')
        
        if not token or not new_password:
            return jsonify({
                'success': False,
                'message': 'Token and new password are required'
            }), 400
        
        success, message = AuthService.reset_password(token, new_password)
        
        return jsonify({
            'success': success,
            'message': message
        }), 200 if success else 400
        
    except Exception as e:
        current_app.logger.error(f"Reset password error: {str(e)}")
        return jsonify({
            'success': False,
            'message': 'Password reset failed'
        }), 500

@auth_bp.route('/logout', methods=['POST'])
@jwt_required()
def logout():
    """User logout"""
    # JWT is stateless, so logout is client-side
    return jsonify({
        'success': True,
        'message': 'Logout successful'
    })

@auth_bp.route('/me', methods=['GET'])
@jwt_required()
def get_current_user():
    """Get current user info"""
    try:
        current_user = get_jwt_identity()
        
        from app.models import User
        user = User.query.get(current_user)
        
        if not user:
            return jsonify({
                'success': False,
                'message': 'User not found'
            }), 404
        
        return jsonify({
            'success': True,
            'data': user.to_dict()
        })
        
    except Exception as e:
        current_app.logger.error(f"Get user error: {str(e)}")
        return jsonify({
            'success': False,
            'message': 'Failed to get user info'
        }), 500