from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.services.compliance_service import ComplianceService
from app.models import ComplianceRecord, ComplianceRule, ComplianceStatus
from datetime import datetime
import json

compliance_bp = Blueprint('compliance', __name__)

@compliance_bp.route('/rules', methods=['GET'])
@jwt_required()
def get_compliance_rules():
    """Get compliance rules for company"""
    try:
        current_user = get_jwt_identity()
        
        from app.models import User
        user = User.query.get(current_user)
        
        if not user:
            return jsonify({
                'success': False,
                'message': 'User not found'
            }), 404
        
        rules = ComplianceRule.query.filter_by(
            company_id=user.company_id,
            is_active=True
        ).all()
        
        return jsonify({
            'success': True,
            'data': [rule.to_dict() for rule in rules]
        })
        
    except Exception as e:
        current_app.logger.error(f"Get compliance rules error: {str(e)}")
        return jsonify({
            'success': False,
            'message': 'Failed to retrieve compliance rules'
        }), 500

@compliance_bp.route('/records', methods=['GET'])
@jwt_required()
def get_compliance_records():
    """Get compliance records with filtering"""
    try:
        current_user = get_jwt_identity()
        
        from app.models import User
        user = User.query.get(current_user)
        
        if not user:
            return jsonify({
                'success': False,
                'message': 'User not found'
            }), 404
        
        # Get query parameters
        status = request.args.get('status')
        year = request.args.get('year')
        month = request.args.get('month')
        compliance_type = request.args.get('type')
        page = int(request.args.get('page', 1))
        per_page = int(request.args.get('per_page', 20))
        
        # Build query
        query = ComplianceRecord.query.filter_by(company_id=user.company_id)
        
        if status:
            query = query.filter_by(status=ComplianceStatus(status))
        
        if year:
            query = query.filter_by(period_year=int(year))
        
        if month:
            query = query.filter_by(period_month=int(month))
        
        if compliance_type:
            query = query.join(ComplianceRule).filter(
                ComplianceRule.compliance_type == compliance_type
            )
        
        # Order by due date
        query = query.order_by(ComplianceRecord.due_date)
        
        # Pagination
        paginated = query.paginate(page=page, per_page=per_page, error_out=False)
        
        return jsonify({
            'success': True,
            'data': {
                'records': [record.to_dict() for record in paginated.items],
                'pagination': {
                    'page': paginated.page,
                    'per_page': paginated.per_page,
                    'total': paginated.total,
                    'pages': paginated.pages
                }
            }
        })
        
    except Exception as e:
        current_app.logger.error(f"Get compliance records error: {str(e)}")
        return jsonify({
            'success': False,
            'message': 'Failed to retrieve compliance records'
        }), 500

@compliance_bp.route('/upcoming', methods=['GET'])
@jwt_required()
def get_upcoming_compliance():
    """Get upcoming and overdue compliance"""
    try:
        current_user = get_jwt_identity()
        
        from app.models import User
        user = User.query.get(current_user)
        
        if not user:
            return jsonify({
                'success': False,
                'message': 'User not found'
            }), 404
        
        days_ahead = int(request.args.get('days', 30))
        
        compliance_service = ComplianceService(user.company_id)
        upcoming, overdue = compliance_service.get_upcoming_compliance(days_ahead)
        
        return jsonify({
            'success': True,
            'data': {
                'upcoming': [record.to_dict() for record in upcoming],
                'overdue': [record.to_dict() for record in overdue]
            }
        })
        
    except Exception as e:
        current_app.logger.error(f"Get upcoming compliance error: {str(e)}")
        return jsonify({
            'success': False,
            'message': 'Failed to retrieve upcoming compliance'
        }), 500

@compliance_bp.route('/calendar', methods=['GET'])
@jwt_required()
def get_compliance_calendar():
    """Get compliance calendar for month"""
    try:
        current_user = get_jwt_identity()
        
        from app.models import User
        user = User.query.get(current_user)
        
        if not user:
            return jsonify({
                'success': False,
                'message': 'User not found'
            }), 404
        
        month = request.args.get('month')
        year = request.args.get('year')
        
        if month:
            month = int(month)
        if year:
            year = int(year)
        
        compliance_service = ComplianceService(user.company_id)
        calendar = compliance_service.get_compliance_calendar(month, year)
        
        return jsonify({
            'success': True,
            'data': calendar
        })
        
    except Exception as e:
        current_app.logger.error(f"Get calendar error: {str(e)}")
        return jsonify({
            'success': False,
            'message': 'Failed to retrieve calendar'
        }), 500

@compliance_bp.route('/<int:record_id>', methods=['GET'])
@jwt_required()
def get_compliance_record(record_id):
    """Get specific compliance record"""
    try:
        current_user = get_jwt_identity()
        
        from app.models import User
        user = User.query.get(current_user)
        
        if not user:
            return jsonify({
                'success': False,
                'message': 'User not found'
            }), 404
        
        record = ComplianceRecord.query.get(record_id)
        
        if not record or record.company_id != user.company_id:
            return jsonify({
                'success': False,
                'message': 'Record not found'
            }), 404
        
        return jsonify({
            'success': True,
            'data': record.to_dict()
        })
        
    except Exception as e:
        current_app.logger.error(f"Get compliance record error: {str(e)}")
        return jsonify({
            'success': False,
            'message': 'Failed to retrieve compliance record'
        }), 500

@compliance_bp.route('/<int:record_id>/submit', methods=['POST'])
@jwt_required()
def submit_compliance_record(record_id):
    """Submit compliance record"""
    try:
        current_user = get_jwt_identity()
        
        from app.models import User
        user = User.query.get(current_user)
        
        if not user:
            return jsonify({
                'success': False,
                'message': 'User not found'
            }), 404
        
        data = request.get_json()
        
        compliance_service = ComplianceService(user.company_id)
        
        success, message = compliance_service.submit_compliance(
            record_id=record_id,
            user_id=user.id,
            reference=data.get('reference'),
            documents=data.get('documents'),
            notes=data.get('notes')
        )
        
        if not success:
            return jsonify({
                'success': False,
                'message': message
            }), 400
        
        # Get updated record
        record = ComplianceRecord.query.get(record_id)
        
        return jsonify({
            'success': True,
            'message': 'Compliance submitted successfully',
            'data': record.to_dict()
        })
        
    except Exception as e:
        current_app.logger.error(f"Submit compliance error: {str(e)}")
        return jsonify({
            'success': False,
            'message': 'Failed to submit compliance'
        }), 500

@compliance_bp.route('/summary', methods=['GET'])
@jwt_required()
def get_compliance_summary():
    """Get compliance summary"""
    try:
        current_user = get_jwt_identity()
        
        from app.models import User
        user = User.query.get(current_user)
        
        if not user:
            return jsonify({
                'success': False,
                'message': 'User not found'
            }), 404
        
        compliance_service = ComplianceService(user.company_id)
        summary = compliance_service.get_compliance_summary()
        
        return jsonify({
            'success': True,
            'data': summary
        })
        
    except Exception as e:
        current_app.logger.error(f"Get summary error: {str(e)}")
        return jsonify({
            'success': False,
            'message': 'Failed to retrieve compliance summary'
        }), 500

@compliance_bp.route('/initialize', methods=['POST'])
@jwt_required()
def initialize_compliance():
    """Initialize compliance for company (admin only)"""
    try:
        current_user = get_jwt_identity()
        
        from app.models import User
        user = User.query.get(current_user)
        
        if not user:
            return jsonify({
                'success': False,
                'message': 'User not found'
            }), 404
        
        # Only admin can initialize
        if user.role.value != 'admin':
            return jsonify({
                'success': False,
                'message': 'Permission denied'
            }), 403
        
        compliance_service = ComplianceService(user.company_id)
        success = compliance_service.initialize_company_compliance()
        
        if not success:
            return jsonify({
                'success': False,
                'message': 'Failed to initialize compliance'
            }), 500
        
        return jsonify({
            'success': True,
            'message': 'Compliance initialized successfully'
        })
        
    except Exception as e:
        current_app.logger.error(f"Initialize compliance error: {str(e)}")
        return jsonify({
            'success': False,
            'message': 'Failed to initialize compliance'
        }), 500