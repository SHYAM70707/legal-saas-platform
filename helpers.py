import unittest
import json
from app import create_app, db
from app.models import User, Company
from config import TestingConfig


class AuthTestCase(unittest.TestCase):
    """Authentication tests"""
    
    def setUp(self):
        """Set up test environment"""
        self.app = create_app(TestingConfig)
        self.client = self.app.test_client()
        self.app_context = self.app.app_context()
        self.app_context.push()
        
        # Create test database
        db.create_all()
    
    def tearDown(self):
        """Clean up after tests"""
        db.session.remove()
        db.drop_all()
        self.app_context.pop()
    
    def test_register_company(self):
        """Test company registration"""
        data = {
            'company': {
                'name': 'Test Company Pvt Ltd',
                'email': 'test@company.com',
                'registration_date': '2024-01-01',
                'company_type': 'private_limited',
                'address_line1': 'Test Address',
                'city': 'Mumbai',
                'state': 'Maharashtra',
                'country': 'India',
                'pin_code': '400001'
            },
            'admin_user': {
                'email': 'admin@company.com',
                'password': 'Test@12345',
                'first_name': 'Test',
                'last_name': 'Admin',
                'phone': '9876543210'
            }
        }
        
        response = self.client.post(
            '/api/auth/register',
            data=json.dumps(data),
            content_type='application/json'
        )
        
        self.assertEqual(response.status_code, 201)
        
        response_data = json.loads(response.data)
        self.assertTrue(response_data['success'])
        self.assertIn('company', response_data['data'])
        self.assertIn('user', response_data['data'])
        self.assertIn('tokens', response_data['data'])
    
    def test_login(self):
        """Test user login"""
        # First create a user
        self.test_register_company()
        
        data = {
            'email': 'admin@company.com',
            'password': 'Test@12345'
        }
        
        response = self.client.post(
            '/api/auth/login',
            data=json.dumps(data),
            content_type='application/json'
        )
        
        self.assertEqual(response.status_code, 200)
        
        response_data = json.loads(response.data)
        self.assertTrue(response_data['success'])
        self.assertIn('tokens', response_data['data'])
        self.assertIn('access_token', response_data['data']['tokens'])
    
    def test_invalid_login(self):
        """Test invalid login credentials"""
        data = {
            'email': 'wrong@email.com',
            'password': 'wrongpassword'
        }
        
        response = self.client.post(
            '/api/auth/login',
            data=json.dumps(data),
            content_type='application/json'
        )
        
        self.assertEqual(response.status_code, 401)
        
        response_data = json.loads(response.data)
        self.assertFalse(response_data['success'])
    
    def test_refresh_token(self):
        """Test token refresh"""
        # Login first
        self.test_login()
        
        # Get refresh token from login response
        login_response = self.client.post(
            '/api/auth/login',
            data=json.dumps({
                'email': 'admin@company.com',
                'password': 'Test@12345'
            }),
            content_type='application/json'
        )
        
        refresh_token = json.loads(login_response.data)['data']['tokens']['refresh_token']
        
        data = {
            'refresh_token': refresh_token
        }
        
        response = self.client.post(
            '/api/auth/refresh',
            data=json.dumps(data),
            content_type='application/json'
        )
        
        self.assertEqual(response.status_code, 200)
        
        response_data = json.loads(response.data)
        self.assertTrue(response_data['success'])
        self.assertIn('access_token', response_data['data'])
    
    def test_password_reset(self):
        """Test password reset flow"""
        # Create user first
        self.test_register_company()
        
        # Request password reset
        data = {
            'email': 'admin@company.com'
        }
        
        response = self.client.post(
            '/api/auth/forgot-password',
            data=json.dumps(data),
            content_type='application/json'
        )
        
        self.assertEqual(response.status_code, 200)
        
        # In real test, would verify email and token
        # This is simplified for demo
        response_data = json.loads(response.data)
        self.assertTrue(response_data['success'])
    
    def test_get_current_user(self):
        """Test getting current user info"""
        # Login first
        self.test_login()
        
        # Get access token
        login_response = self.client.post(
            '/api/auth/login',
            data=json.dumps({
                'email': 'admin@company.com',
                'password': 'Test@12345'
            }),
            content_type='application/json'
        )
        
        access_token = json.loads(login_response.data)['data']['tokens']['access_token']
        
        # Get current user with token
        headers = {
            'Authorization': f'Bearer {access_token}'
        }
        
        response = self.client.get(
            '/api/auth/me',
            headers=headers
        )
        
        self.assertEqual(response.status_code, 200)
        
        response_data = json.loads(response.data)
        self.assertTrue(response_data['success'])
        self.assertIn('email', response_data['data'])
        self.assertEqual(response_data['data']['email'], 'admin@company.com')


if __name__ == '__main__':
    unittest.main()