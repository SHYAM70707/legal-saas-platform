import unittest
import json
from datetime import datetime, timedelta
from app import create_app, db
from app.models import User, Company, ComplianceRule, ComplianceRecord, ComplianceType, ComplianceStatus
from config import TestingConfig


class ComplianceTestCase(unittest.TestCase):
    """Compliance tests"""
    
    def setUp(self):
        """Set up test environment"""
        self.app = create_app(TestingConfig)
        self.client = self.app.test_client()
        self.app_context = self.app.app_context()
        self.app_context.push()
        
        # Create test database
        db.create_all()
        
        # Create test company and user
        self._create_test_data()
    
    def tearDown(self):
        """Clean up after tests"""
        db.session.remove()
        db.drop_all()
        self.app_context.pop()
    
    def _create_test_data(self):
        """Create test company and user"""
        # Create company
        self.company = Company(
            name='Test Compliance Company',
            email='test@compliance.com',
            registration_date=datetime.now().date(),
            company_type='private_limited',
            city='Mumbai',
            state='Maharashtra',
            country='India'
        )
        db.session.add(self.company)
        db.session.flush()
        
        # Create user
        self.user = User(
            email='test@compliance.com',
            first_name='Test',
            last_name='User',
            company_id=self.company.id,
            role='admin'
        )
        self.user.set_password('Test@12345')
        db.session.add(self.user)
        
        # Create compliance rule
        self.rule = ComplianceRule(
            company_id=self.company.id,
            compliance_type=ComplianceType.GST,
            rule_code='GSTR3B',
            name='GST Return (GSTR-3B)',
            frequency='monthly',
            due_day=20,
            late_fee_per_day=50.0,
            max_penalty=5000.0,
            is_active=True
        )
        db.session.add(self.rule)
        
        # Create compliance record
        self.record = ComplianceRecord(
            company_id=self.company.id,
            rule_id=self.rule.id,
            period_year=2024,
            period_month=1,
            period_label='January 2024',
            due_date=datetime.now().date() + timedelta(days=7),
            status=ComplianceStatus.PENDING
        )
        db.session.add(self.record)
        
        db.session.commit()
    
    def test_get_compliance_rules(self):
        """Test getting compliance rules"""
        # Login first
        response = self.client.post(
            '/api/auth/login',
            data=json.dumps({
                'email': 'test@compliance.com',
                'password': 'Test@12345'
            }),
            content_type='application/json'
        )
        
        access_token = json.loads(response.data)['data']['tokens']['access_token']
        
        headers = {
            'Authorization': f'Bearer {access_token}'
        }
        
        response = self.client.get(
            '/api/compliance/rules',
            headers=headers
        )
        
        self.assertEqual(response.status_code, 200)
        
        response_data = json.loads(response.data)
        self.assertTrue(response_data['success'])
        self.assertGreater(len(response_data['data']), 0)
    
    def test_get_compliance_records(self):
        """Test getting compliance records"""
        # Login first
        response = self.client.post(
            '/api/auth/login',
            data=json.dumps({
                'email': 'test@compliance.com',
                'password': 'Test@12345'
            }),
            content_type='application/json'
        )
        
        access_token = json.loads(response.data)['data']['tokens']['access_token']
        
        headers = {
            'Authorization': f'Bearer {access_token}'
        }
        
        response = self.client.get(
            '/api/compliance/records',
            headers=headers
        )
        
        self.assertEqual(response.status_code, 200)
        
        response_data = json.loads(response.data)
        self.assertTrue(response_data['success'])
        self.assertIn('records', response_data['data'])
    
    def test_get_upcoming_compliance(self):
        """Test getting upcoming compliance"""
        # Login first
        response = self.client.post(
            '/api/auth/login',
            data=json.dumps({
                'email': 'test@compliance.com',
                'password': 'Test@12345'
            }),
            content_type='application/json'
        )
        
        access_token = json.loads(response.data)['data']['tokens']['access_token']
        
        headers = {
            'Authorization': f'Bearer {access_token}'
        }
        
        response = self.client.get(
            '/api/compliance/upcoming?days=30',
            headers=headers
        )
        
        self.assertEqual(response.status_code, 200)
        
        response_data = json.loads(response.data)
        self.assertTrue(response_data['success'])
        self.assertIn('upcoming', response_data['data'])
        self.assertIn('overdue', response_data['data'])
    
    def test_submit_compliance(self):
        """Test submitting compliance"""
        # Login first
        response = self.client.post(
            '/api/auth/login',
            data=json.dumps({
                'email': 'test@compliance.com',
                'password': 'Test@12345'
            }),
            content_type='application/json'
        )
        
        access_token = json.loads(response.data)['data']['tokens']['access_token']
        
        headers = {
            'Authorization': f'Bearer {access_token}'
        }
        
        data = {
            'reference': 'REF12345',
            'notes': 'Test submission'
        }
        
        response = self.client.post(
            f'/api/compliance/{self.record.id}/submit',
            data=json.dumps(data),
            headers=headers,
            content_type='application/json'
        )
        
        self.assertEqual(response.status_code, 200)
        
        response_data = json.loads(response.data)
        self.assertTrue(response_data['success'])
        self.assertEqual(response_data['data']['status'], 'submitted')
    
    def test_get_compliance_summary(self):
        """Test getting compliance summary"""
        # Login first
        response = self.client.post(
            '/api/auth/login',
            data=json.dumps({
                'email': 'test@compliance.com',
                'password': 'Test@12345'
            }),
            content_type='application/json'
        )
        
        access_token = json.loads(response.data)['data']['tokens']['access_token']
        
        headers = {
            'Authorization': f'Bearer {access_token}'
        }
        
        response = self.client.get(
            '/api/compliance/summary',
            headers=headers
        )
        
        self.assertEqual(response.status_code, 200)
        
        response_data = json.loads(response.data)
        self.assertTrue(response_data['success'])
        self.assertIn('overall', response_data['data'])
        self.assertIn('by_type', response_data['data'])
    
    def test_penalty_calculation(self):
        """Test penalty calculation"""
        # Create overdue record
        overdue_record = ComplianceRecord(
            company_id=self.company.id,
            rule_id=self.rule.id,
            period_year=2023,
            period_month=12,
            period_label='December 2023',
            due_date=datetime.now().date() - timedelta(days=30),
            status=ComplianceStatus.PENDING
        )
        db.session.add(overdue_record)
        db.session.commit()
        
        # Calculate penalty
        penalty = self.rule.calculate_penalty(30)
        
        self.assertGreater(penalty, 0)
        self.assertEqual(penalty, 50.0 * 30)  # 50 per day * 30 days
    
    def test_compliance_calendar(self):
        """Test compliance calendar"""
        # Login first
        response = self.client.post(
            '/api/auth/login',
            data=json.dumps({
                'email': 'test@compliance.com',
                'password': 'Test@12345'
            }),
            content_type='application/json'
        )
        
        access_token = json.loads(response.data)['data']['tokens']['access_token']
        
        headers = {
            'Authorization': f'Bearer {access_token}'
        }
        
        response = self.client.get(
            '/api/compliance/calendar?month=1&year=2024',
            headers=headers
        )
        
        self.assertEqual(response.status_code, 200)
        
        response_data = json.loads(response.data)
        self.assertTrue(response_data['success'])
        self.assertIsInstance(response_data['data'], list)


if __name__ == '__main__':
    unittest.main()