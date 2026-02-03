from app import db
from datetime import datetime
import uuid
import os
import enum

class DocumentType(enum.Enum):
    GST = 'gst'
    TDS = 'tds'
    INCOME_TAX = 'income_tax'
    ROC = 'roc'
    PF = 'pf'
    ESIC = 'esic'
    CONTRACT = 'contract'
    AGREEMENT = 'agreement'
    CERTIFICATE = 'certificate'
    FINANCIAL_STATEMENT = 'financial_statement'
    OTHER = 'other'

class DocumentStatus(enum.Enum):
    DRAFT = 'draft'
    PENDING_REVIEW = 'pending_review'
    APPROVED = 'approved'
    REJECTED = 'rejected'
    EXPIRED = 'expired'
    ARCHIVED = 'archived'

class Document(db.Model):
    __tablename__ = 'documents'
    
    id = db.Column(db.Integer, primary_key=True)
    uuid = db.Column(db.String(36), unique=True, default=lambda: str(uuid.uuid4()))
    company_id = db.Column(db.Integer, db.ForeignKey('companies.id'), nullable=False)
    
    # Document info
    title = db.Column(db.String(500), nullable=False)
    description = db.Column(db.Text)
    document_type = db.Column(db.Enum(DocumentType), nullable=False)
    category = db.Column(db.String(100))  # GST Return, TDS Certificate, etc.
    
    # File info
    filename = db.Column(db.String(500), nullable=False)
    original_filename = db.Column(db.String(500), nullable=False)
    file_extension = db.Column(db.String(10))
    file_size = db.Column(db.Integer)  # In bytes
    mime_type = db.Column(db.String(100))
    
    # Storage
    storage_path = db.Column(db.String(1000), nullable=False)
    storage_provider = db.Column(db.String(50), default='local')  # local, s3, gcs
    storage_url = db.Column(db.String(1000))
    
    # Versioning
    version = db.Column(db.Integer, default=1)
    parent_document_id = db.Column(db.Integer, db.ForeignKey('documents.id'))
    is_latest_version = db.Column(db.Boolean, default=True)
    
    # Status
    status = db.Column(db.Enum(DocumentStatus), default=DocumentStatus.DRAFT)
    
    # Dates
    document_date = db.Column(db.Date)  # Date on document
    valid_from = db.Column(db.Date)
    valid_until = db.Column(db.Date)
    
    # Compliance linkage
    compliance_record_id = db.Column(db.Integer, db.ForeignKey('compliance_records.id'))
    
    # OCR and metadata
    ocr_text = db.Column(db.Text)
    extracted_metadata = db.Column(db.JSON)
    tags = db.Column(db.JSON)
    
    # Security
    is_encrypted = db.Column(db.Boolean, default=False)
    encryption_key_id = db.Column(db.String(100))
    access_control = db.Column(db.JSON)  # User/role based access
    
    # Audit
    uploaded_by_user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    reviewed_by_user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    review_notes = db.Column(db.Text)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    company = db.relationship('Company', back_populates='documents')
    compliance_record = db.relationship('ComplianceRecord')
    uploaded_by = db.relationship('User', foreign_keys=[uploaded_by_user_id])
    reviewed_by = db.relationship('User', foreign_keys=[reviewed_by_user_id])
    versions = db.relationship('Document', 
                             backref=db.backref('parent', remote_side=[id]),
                             lazy='dynamic')
    
    # Indexes
    __table_args__ = (
        db.Index('idx_document_company_type', 'company_id', 'document_type'),
        db.Index('idx_document_compliance', 'compliance_record_id', 'company_id'),
        db.Index('idx_document_status', 'status', 'valid_until'),
    )
    
    @property
    def is_valid(self):
        """Check if document is currently valid"""
        if self.status != DocumentStatus.APPROVED:
            return False
        
        today = datetime.utcnow().date()
        
        if self.valid_until and today > self.valid_until:
            return False
        
        if self.valid_from and today < self.valid_from:
            return False
        
        return True
    
    @property
    def download_url(self):
        """Get download URL"""
        if self.storage_url:
            return self.storage_url
        return f"/api/document/{self.uuid}/download"
    
    def extract_metadata(self):
        """Extract metadata from document (simplified)"""
        # In production, integrate with OCR service
        # This is simplified for demo
        
        metadata = {
            'extracted_at': datetime.utcnow().isoformat(),
            'file_size': self.file_size,
            'mime_type': self.mime_type
        }
        
        # Simple text extraction for common document types
        if self.file_extension in ['pdf', 'txt']:
            # Would integrate with PyPDF2 or similar
            pass
        
        self.extracted_metadata = metadata
        return metadata
    
    def create_new_version(self, new_file_data, user_id, notes=None):
        """Create new version of document"""
        # Mark current as not latest
        self.is_latest_version = False
        
        # Create new document
        new_doc = Document(
            company_id=self.company_id,
            title=self.title,
            description=self.description,
            document_type=self.document_type,
            category=self.category,
            parent_document_id=self.id,
            version=self.version + 1,
            is_latest_version=True,
            uploaded_by_user_id=user_id,
            compliance_record_id=self.compliance_record_id,
            document_date=self.document_date,
            valid_from=self.valid_from,
            valid_until=self.valid_until,
            tags=self.tags,
            access_control=self.access_control
        )
        
        if notes:
            new_doc.review_notes = notes
        
        return new_doc
    
    def to_dict(self):
        return {
            'id': self.id,
            'uuid': self.uuid,
            'title': self.title,
            'description': self.description,
            'document_type': self.document_type.value if self.document_type else None,
            'category': self.category,
            'original_filename': self.original_filename,
            'file_size': self.file_size,
            'file_extension': self.file_extension,
            'version': self.version,
            'is_latest_version': self.is_latest_version,
            'status': self.status.value if self.status else None,
            'is_valid': self.is_valid,
            'document_date': self.document_date.isoformat() if self.document_date else None,
            'valid_from': self.valid_from.isoformat() if self.valid_from else None,
            'valid_until': self.valid_until.isoformat() if self.valid_until else None,
            'download_url': self.download_url,
            'compliance_record_id': self.compliance_record_id,
            'uploaded_by': self.uploaded_by.to_dict() if self.uploaded_by else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'tags': self.tags,
            'extracted_metadata': self.extracted_metadata
        }