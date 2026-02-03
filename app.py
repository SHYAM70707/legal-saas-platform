import os
from app import create_app, db
from app.models import User, Company, ComplianceRule, ComplianceRecord, Subscription, Document
from flask_migrate import Migrate
import click
from datetime import datetime, timedelta
import schedule
import time
import threading
from app.services.reminder_service import ReminderService
from app.services.compliance_service import ComplianceService

app = create_app(os.getenv('FLASK_CONFIG', 'config.DevelopmentConfig'))
migrate = Migrate(app, db)

def run_scheduler():
    """Background scheduler for compliance reminders"""
    reminder_service = ReminderService()
    
    # Schedule daily reminder check at 9 AM
    schedule.every().day.at("09:00").do(reminder_service.send_daily_reminders)
    
    # Schedule weekly summary every Monday at 10 AM
    schedule.every().monday.at("10:00").do(reminder_service.send_weekly_summary)
    
    # Schedule monthly compliance generation on 1st of every month
    schedule.every().month.at("00:00").do(generate_monthly_compliance)
    
    while True:
        schedule.run_pending()
        time.sleep(60)

def generate_monthly_compliance():
    """Generate compliance records for new month"""
    with app.app_context():
        companies = Company.query.filter_by(is_active=True).all()
        for company in companies:
            compliance_service = ComplianceService(company.id)
            compliance_service.generate_monthly_records()

@app.cli.command("create-admin")
@click.option('--email', prompt=True)
@click.option('--password', prompt=True, hide_input=True)
@click.option('--company-name', prompt=True)
def create_admin(email, password, company_name):
    """Create admin user and company"""
    from app.services.auth_service import AuthService
    
    company_data = {
        'name': company_name,
        'email': email,
        'registration_date': datetime.now().date(),
        'company_type': 'private_limited'
    }
    
    admin_data = {
        'email': email,
        'password': password,
        'first_name': 'Admin',
        'last_name': 'User',
        'role': 'admin'
    }
    
    company, user, message = AuthService.register_company_and_admin(company_data, admin_data)
    
    if company and user:
        click.echo(f"Admin created successfully:")
        click.echo(f"Company: {company.name}")
        click.echo(f"Admin Email: {user.email}")
        click.echo(f"Admin ID: {user.id}")
    else:
        click.echo(f"Error: {message}")

@app.cli.command("generate-compliance")
@click.option('--company-id', type=int)
def generate_compliance(company_id):
    """Generate compliance records for company"""
    with app.app_context():
        if company_id:
            company = Company.query.get(company_id)
            if company:
                compliance_service = ComplianceService(company.id)
                compliance_service.initialize_company_compliance()
                click.echo(f"Compliance generated for {company.name}")
        else:
            companies = Company.query.filter_by(is_active=True).all()
            for company in companies:
                compliance_service = ComplianceService(company.id)
                compliance_service.initialize_company_compliance()
                click.echo(f"Compliance generated for {company.name}")

@app.cli.command("send-test-reminders")
def send_test_reminders():
    """Send test reminders for overdue compliance"""
    with app.app_context():
        reminder_service = ReminderService()
        reminder_service.send_daily_reminders()
        click.echo("Test reminders sent")

if __name__ == '__main__':
    # Start scheduler in separate thread
    scheduler_thread = threading.Thread(target=run_scheduler, daemon=True)
    scheduler_thread.start()
    
    app.run(host='0.0.0.0', port=5000, debug=app.config['DEBUG'])