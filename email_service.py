from flask import current_app
from flask_mail import Message
from app import mail
from typing import List, Dict, Any, Optional
import logging


class EmailService:
    """
    Email service for sending various types of emails
    """
    
    def __init__(self):
        self.logger = logging.getLogger(__name__)
    
    def send_welcome_email(self, to_email: str, user_name: str, company_name: str) -> bool:
        """Send welcome email to new user"""
        subject = f"Welcome to Legal Compliance SaaS - {company_name}"
        
        text_body = f"""
        Welcome {user_name}!
        
        Thank you for registering {company_name} on Legal Compliance SaaS Platform.
        
        Your account has been created successfully. You can now:
        1. Track your compliance deadlines
        2. Upload and manage documents
        3. Receive automatic reminders
        4. Generate compliance reports
        
        Login at: https://app.legal-saas.com
        
        If you have any questions, please contact our support team.
        
        Best regards,
        Legal Compliance SaaS Team
        """
        
        html_body = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <style>
                body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
                .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
                .header {{ background-color: #4a6fa5; color: white; padding: 20px; text-align: center; }}
                .content {{ padding: 20px; background-color: #f9f9f9; }}
                .footer {{ text-align: center; padding: 20px; color: #666; font-size: 12px; }}
                .btn {{ display: inline-block; background-color: #4a6fa5; color: white; 
                       padding: 10px 20px; text-decoration: none; border-radius: 4px; }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h2>Welcome to Legal Compliance SaaS</h2>
                </div>
                
                <div class="content">
                    <p>Dear {user_name},</p>
                    
                    <p>Thank you for registering <strong>{company_name}</strong> on our platform.</p>
                    
                    <p>Your account has been created successfully. You can now:</p>
                    
                    <ul>
                        <li>Track your compliance deadlines</li>
                        <li>Upload and manage documents</li>
                        <li>Receive automatic reminders</li>
                        <li>Generate compliance reports</li>
                    </ul>
                    
                    <p>
                        <a href="https://app.legal-saas.com" class="btn">
                            Go to Dashboard
                        </a>
                    </p>
                    
                    <p>If you have any questions, please contact our support team.</p>
                </div>
                
                <div class="footer">
                    <p>Best regards,<br>Legal Compliance SaaS Team</p>
                </div>
            </div>
        </body>
        </html>
        """
        
        return self._send_email(to_email, subject, text_body, html_body)
    
    def send_compliance_reminder(
        self, 
        to_email: str, 
        user_name: str,
        company_name: str,
        compliance_items: List[Dict[str, Any]]
    ) -> bool:
        """Send compliance reminder email"""
        subject = f"Compliance Reminder - {company_name}"
        
        # Categorize items
        overdue_items = [item for item in compliance_items if item.get('is_overdue', False)]
        upcoming_items = [item for item in compliance_items if not item.get('is_overdue', False)]
        
        # Text body
        text_lines = []
        text_lines.append(f"Compliance Reminder for {company_name}")
        text_lines.append("=" * 50)
        
        if overdue_items:
            text_lines.append("\n🚨 OVERDUE COMPLIANCE:")
            text_lines.append("-" * 30)
            for item in overdue_items:
                text_lines.append(f"• {item['name']}")
                text_lines.append(f"  Due: {item['due_date']} (Overdue: {item.get('days_overdue', 0)} days)")
                if item.get('penalty'):
                    text_lines.append(f"  Estimated Penalty: ₹{item['penalty']:.2f}")
                text_lines.append("")
        
        if upcoming_items:
            text_lines.append("\n📅 UPCOMING COMPLIANCE:")
            text_lines.append("-" * 30)
            for item in upcoming_items:
                text_lines.append(f"• {item['name']}")
                text_lines.append(f"  Due: {item['due_date']} (in {item.get('days_until_due', 0)} days)")
                text_lines.append("")
        
        text_lines.append("\nPlease take necessary action to avoid penalties.")
        text_lines.append("\nLogin to your dashboard: https://app.legal-saas.com")
        text_lines.append("\nBest regards,")
        text_lines.append("Legal Compliance SaaS Team")
        
        text_body = "\n".join(text_lines)
        
        # HTML body
        html_body = self._generate_compliance_reminder_html(
            user_name, company_name, overdue_items, upcoming_items
        )
        
        return self._send_email(to_email, subject, text_body, html_body)
    
    def _generate_compliance_reminder_html(
        self, 
        user_name: str,
        company_name: str,
        overdue_items: List[Dict[str, Any]],
        upcoming_items: List[Dict[str, Any]]
    ) -> str:
        """Generate HTML for compliance reminder"""
        html = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <style>
                body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
                .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
                .header {{ background-color: #4a6fa5; color: white; padding: 20px; text-align: center; }}
                .section {{ margin: 20px 0; }}
                .section-title {{ color: #d9534f; font-weight: bold; margin-bottom: 10px; }}
                .item {{ background: white; padding: 15px; margin: 10px 0; border-left: 4px solid #4a6fa5; }}
                .overdue {{ border-left-color: #d9534f; }}
                .upcoming {{ border-left-color: #f0ad4e; }}
                .btn {{ display: inline-block; background-color: #4a6fa5; color: white; 
                       padding: 10px 20px; text-decoration: none; border-radius: 4px; }}
                .footer {{ text-align: center; margin-top: 20px; padding-top: 20px; border-top: 1px solid #eee; color: #666; }}
            </style>
        </head>
        <body>
            <div class="container">
                <div class="header">
                    <h2>Compliance Reminder</h2>
                    <h3>{company_name}</h3>
                </div>
        """
        
        if overdue_items:
            html += """
                <div class="section">
                    <div class="section-title">🚨 OVERDUE COMPLIANCE</div>
            """
            
            for item in overdue_items:
                penalty = item.get('penalty', 0)
                html += f"""
                    <div class="item overdue">
                        <strong>{item['name']}</strong><br>
                        Due: {item['due_date']} (Overdue: {item.get('days_overdue', 0)} days)<br>
                        {"Penalty: ₹" + str(penalty) if penalty > 0 else ""}
                    </div>
                """
            
            html += "</div>"
        
        if upcoming_items:
            html += """
                <div class="section">
                    <div class="section-title">📅 UPCOMING COMPLIANCE</div>
            """
            
            for item in upcoming_items:
                html += f"""
                    <div class="item upcoming">
                        <strong>{item['name']}</strong><br>
                        Due: {item['due_date']} (in {item.get('days_until_due', 0)} days)
                    </div>
                """
            
            html += "</div>"
        
        html += f"""
                <p>Please take necessary action to avoid penalties.</p>
                
                <a href="https://app.legal-saas.com" class="btn">Go to Dashboard</a>
                
                <div class="footer">
                    <p>Best regards,<br>Legal Compliance SaaS Team</p>
                    <p>This is an automated email. Please do not reply.</p>
                </div>
            </div>
        </body>
        </html>
        """
        
        return html
    
    def send_password_reset_email(self, to_email: str, reset_token: str, user_name: str) -> bool:
        """Send password reset email"""
        reset_link = f"https://app.legal-saas.com/reset-password?token={reset_token}"
        
        subject = "Password Reset Request - Legal Compliance SaaS"
        
        text_body = f"""
        Hello {user_name},
        
        You requested to reset your password for Legal Compliance SaaS.
        
        Please click the link below to reset your password:
        {reset_link}
        
        This link will expire in 24 hours.
        
        If you didn't request this, please ignore this email.
        
        Best regards,
        Legal Compliance SaaS Team
        """
        
        html_body = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <style>
                body {{ font-family: Arial, sans-serif; line-height: 1.6; }}
                .btn {{ display: inline-block; background-color: #4a6fa5; color: white; 
                       padding: 12px 24px; text-decoration: none; border-radius: 4px; }}
            </style>
        </head>
        <body>
            <h2>Password Reset Request</h2>
            <p>Hello {user_name},</p>
            <p>You requested to reset your password for Legal Compliance SaaS.</p>
            <p>Please click the button below to reset your password:</p>
            <p><a href="{reset_link}" class="btn">Reset Password</a></p>
            <p>This link will expire in 24 hours.</p>
            <p>If you didn't request this, please ignore this email.</p>
            <p>Best regards,<br>Legal Compliance SaaS Team</p>
        </body>
        </html>
        """
        
        return self._send_email(to_email, subject, text_body, html_body)
    
    def send_invoice_email(self, to_email: str, user_name: str, invoice_data: Dict[str, Any]) -> bool:
        """Send invoice email"""
        subject = f"Invoice #{invoice_data['invoice_number']} - Legal Compliance SaaS"
        
        text_body = f"""
        Invoice #{invoice_data['invoice_number']}
        
        Dear {user_name},
        
        Please find your invoice attached.
        
        Invoice Details:
        - Invoice Number: {invoice_data['invoice_number']}
        - Date: {invoice_data['invoice_date']}
        - Amount: ₹{invoice_data['amount']:.2f}
        - Tax: ₹{invoice_data['tax_amount']:.2f}
        - Total: ₹{invoice_data['total_amount']:.2f}
        - Due Date: {invoice_data['due_date']}
        
        You can view and pay your invoice at:
        https://app.legal-saas.com/invoices/{invoice_data['invoice_number']}
        
        Thank you for your business!
        
        Best regards,
        Legal Compliance SaaS Team
        """
        
        html_body = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <style>
                body {{ font-family: Arial, sans-serif; line-height: 1.6; }}
                .invoice-details {{ background: #f9f9f9; padding: 15px; border-radius: 4px; }}
                .btn {{ display: inline-block; background-color: #4a6fa5; color: white; 
                       padding: 12px 24px; text-decoration: none; border-radius: 4px; }}
            </style>
        </head>
        <body>
            <h2>Invoice #{invoice_data['invoice_number']}</h2>
            <p>Dear {user_name},</p>
            <p>Please find your invoice details below:</p>
            
            <div class="invoice-details">
                <p><strong>Invoice Number:</strong> {invoice_data['invoice_number']}</p>
                <p><strong>Date:</strong> {invoice_data['invoice_date']}</p>
                <p><strong>Amount:</strong> ₹{invoice_data['amount']:.2f}</p>
                <p><strong>Tax:</strong> ₹{invoice_data['tax_amount']:.2f}</p>
                <p><strong>Total:</strong> ₹{invoice_data['total_amount']:.2f}</p>
                <p><strong>Due Date:</strong> {invoice_data['due_date']}</p>
            </div>
            
            <p>
                <a href="https://app.legal-saas.com/invoices/{invoice_data['invoice_number']}" class="btn">
                    View & Pay Invoice
                </a>
            </p>
            
            <p>Thank you for your business!</p>
            <p>Best regards,<br>Legal Compliance SaaS Team</p>
        </body>
        </html>
        """
        
        return self._send_email(to_email, subject, text_body, html_body)
    
    def send_support_email(self, to_email: str, user_name: str, support_request: Dict[str, Any]) -> bool:
        """Send support request confirmation"""
        subject = f"Support Request Received - {support_request.get('subject', 'General Inquiry')}"
        
        text_body = f"""
        Support Request Received
        
        Dear {user_name},
        
        We have received your support request and will get back to you within 24 hours.
        
        Request Details:
        - Subject: {support_request.get('subject', 'General Inquiry')}
        - Category: {support_request.get('category', 'General')}
        - Priority: {support_request.get('priority', 'Normal')}
        
        Your Message:
        {support_request.get('message', '')}
        
        Thank you for contacting us.
        
        Best regards,
        Legal Compliance SaaS Support Team
        """
        
        html_body = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <style>
                body {{ font-family: Arial, sans-serif; line-height: 1.6; }}
                .request-details {{ background: #f9f9f9; padding: 15px; border-radius: 4px; }}
                .message {{ background: #fff3cd; padding: 15px; border-radius: 4px; margin: 15px 0; }}
            </style>
        </head>
        <body>
            <h2>Support Request Received</h2>
            <p>Dear {user_name},</p>
            <p>We have received your support request and will get back to you within 24 hours.</p>
            
            <div class="request-details">
                <p><strong>Subject:</strong> {support_request.get('subject', 'General Inquiry')}</p>
                <p><strong>Category:</strong> {support_request.get('category', 'General')}</p>
                <p><strong>Priority:</strong> {support_request.get('priority', 'Normal')}</p>
            </div>
            
            <div class="message">
                <strong>Your Message:</strong><br>
                {support_request.get('message', '')}
            </div>
            
            <p>Thank you for contacting us.</p>
            <p>Best regards,<br>Legal Compliance SaaS Support Team</p>
        </body>
        </html>
        """
        
        return self._send_email(to_email, subject, text_body, html_body)
    
    def _send_email(self, to_email: str, subject: str, text_body: str, html_body: str) -> bool:
        """Send email using Flask-Mail"""
        try:
            msg = Message(
                subject=subject,
                recipients=[to_email],
                sender=current_app.config['MAIL_DEFAULT_SENDER']
            )
            
            msg.body = text_body
            msg.html = html_body
            
            mail.send(msg)
            
            self.logger.info(f"Email sent to {to_email}: {subject}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to send email to {to_email}: {str(e)}")
            return False