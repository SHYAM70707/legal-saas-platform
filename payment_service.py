import os
import uuid
from datetime import datetime
from typing import Dict, Any, Optional, Tuple, List
import magic
from werkzeug.utils import secure_filename
from app import db
from app.models import Document, DocumentType, DocumentStatus, Company, User
from app.utils.security import validate_file_upload
import boto3
from botocore.exceptions import ClientError
import PyPDF2
from io import BytesIO


class DocumentService:
    """
    Document management service
    File upload, storage, and processing
    """
    
    def __init__(self, company_id: int, user_id: int):
        self.company_id = company_id
        self.user_id = user_id
        self.s3_client = None
        self._initialize_s3()
    
    def _initialize_s3(self):
        """Initialize AWS S3 client"""
        from flask import current_app
        
        access_key = current_app.config.get('AWS_ACCESS_KEY_ID')
        secret_key = current_app.config.get('AWS_SECRET_ACCESS_KEY')
        region = current_app.config.get('AWS_REGION')
        
        if access_key and secret_key:
            self.s3_client = boto3.client(
                's3',
                aws_access_key_id=access_key,
                aws_secret_access_key=secret_key,
                region_name=region
            )
    
    def upload_document(
        self,
        file,
        title: str,
        document_type: str,
        category: str = None,
        metadata: Dict[str, Any] = None
    ) -> Tuple[bool, str, Optional[Document]]:
        """
        Upload document to storage
        """
        try:
            # Validate file
            is_valid, error_message = validate_file_upload(
                file.filename,
                file.content_type,
                max_size_mb=50
            )
            
            if not is_valid:
                return False, error_message, None
            
            # Secure filename
            original_filename = secure_filename(file.filename)
            file_extension = original_filename.rsplit('.', 1)[-1].lower() if '.' in original_filename else ''
            
            # Generate unique filename
            unique_filename = f"{uuid.uuid4().hex}.{file_extension}"
            
            # Determine storage path
            storage_path = self._get_storage_path(unique_filename)
            
            # Save file based on storage provider
            if self.s3_client:
                storage_url = self._upload_to_s3(file, storage_path)
                storage_provider = 's3'
            else:
                storage_url = self._upload_local(file, storage_path)
                storage_provider = 'local'
            
            # Get file size
            file.seek(0, os.SEEK_END)
            file_size = file.tell()
            file.seek(0)
            
            # Get MIME type
            mime_type = magic.from_buffer(file.read(2048), mime=True)
            file.seek(0)
            
            # Create document record
            document = Document(
                company_id=self.company_id,
                title=title,
                description=metadata.get('description') if metadata else None,
                document_type=DocumentType(document_type),
                category=category,
                filename=unique_filename,
                original_filename=original_filename,
                file_extension=file_extension,
                file_size=file_size,
                mime_type=mime_type,
                storage_path=storage_path,
                storage_provider=storage_provider,
                storage_url=storage_url,
                uploaded_by_user_id=self.user_id,
                document_date=metadata.get('document_date') if metadata else None,
                valid_from=metadata.get('valid_from') if metadata else None,
                valid_until=metadata.get('valid_until') if metadata else None,
                tags=metadata.get('tags', []),
                access_control=metadata.get('access_control', {})
            )
            
            db.session.add(document)
            db.session.flush()
            
            # Process document (OCR, metadata extraction)
            if metadata and metadata.get('auto_process', True):
                self.process_document(document, file)
            
            db.session.commit()
            
            return True, "Document uploaded successfully", document
            
        except Exception as e:
            db.session.rollback()
            import traceback
            print(f"Document upload error: {str(e)}")
            print(traceback.format_exc())
            return False, f"Document upload failed: {str(e)}", None
    
    def _get_storage_path(self, filename: str) -> str:
        """Generate storage path"""
        company = Company.query.get(self.company_id)
        date_str = datetime.now().strftime('%Y/%m/%d')
        
        return f"companies/{company.uuid}/documents/{date_str}/{filename}"
    
    def _upload_to_s3(self, file, storage_path: str) -> str:
        """Upload file to AWS S3"""
        from flask import current_app
        
        bucket_name = current_app.config.get('AWS_S3_BUCKET')
        
        if not bucket_name:
            raise Exception("S3 bucket not configured")
        
        # Upload file
        self.s3_client.upload_fileobj(
            file,
            bucket_name,
            storage_path,
            ExtraArgs={
                'ContentType': file.content_type,
                'ACL': 'private'
            }
        )
        
        # Generate URL
        url = f"https://{bucket_name}.s3.amazonaws.com/{storage_path}"
        
        return url
    
    def _upload_local(self, file, storage_path: str) -> str:
        """Upload file to local storage"""
        from flask import current_app
        
        upload_folder = current_app.config['UPLOAD_FOLDER']
        full_path = os.path.join(upload_folder, storage_path)
        
        # Create directory if not exists
        os.makedirs(os.path.dirname(full_path), exist_ok=True)
        
        # Save file
        file.save(full_path)
        
        return f"/uploads/{storage_path}"
    
    def process_document(self, document: Document, file=None):
        """Process document (OCR, metadata extraction)"""
        try:
            # Reset file pointer
            if file:
                file.seek(0)
            
            # Extract text if PDF
            if document.file_extension == 'pdf':
                extracted_text = self._extract_pdf_text(file)
                if extracted_text:
                    document.ocr_text = extracted_text
            
            # Extract metadata
            metadata = self._extract_metadata(document, file)
            document.extracted_metadata = metadata
            
            # Auto-categorize if no category
            if not document.category:
                document.category = self._auto_categorize(document)
            
        except Exception as e:
            print(f"Document processing error: {str(e)}")
    
    def _extract_pdf_text(self, file) -> Optional[str]:
        """Extract text from PDF"""
        try:
            pdf_reader = PyPDF2.PdfReader(file)
            text = ""
            
            for page in pdf_reader.pages:
                text += page.extract_text() + "\n"
            
            return text if text.strip() else None
            
        except Exception as e:
            print(f"PDF text extraction error: {str(e)}")
            return None
    
    def _extract_metadata(self, document: Document, file=None) -> Dict[str, Any]:
        """Extract metadata from document"""
        metadata = {
            'processed_at': datetime.utcnow().isoformat(),
            'file_size': document.file_size,
            'mime_type': document.mime_type,
            'file_extension': document.file_extension
        }
        
        # Extract dates from filename and text
        dates = self._extract_dates(document.original_filename)
        if dates:
            metadata['extracted_dates'] = dates
        
        # Extract amounts if financial document
        if document.document_type in [DocumentType.FINANCIAL_STATEMENT, DocumentType.GST, DocumentType.TDS]:
            amounts = self._extract_amounts(document.ocr_text)
            if amounts:
                metadata['extracted_amounts'] = amounts
        
        return metadata
    
    def _extract_dates(self, text: str) -> List[str]:
        """Extract dates from text"""
        import re
        
        date_patterns = [
            r'\d{1,2}[-/]\d{1,2}[-/]\d{2,4}',  # DD-MM-YYYY
            r'\d{4}[-/]\d{1,2}[-/]\d{1,2}',    # YYYY-MM-DD
            r'\d{1,2}\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{4}'  # 15 Jan 2024
        ]
        
        dates = []
        for pattern in date_patterns:
            dates.extend(re.findall(pattern, text, re.IGNORECASE))
        
        return dates[:10]  # Limit to 10 dates
    
    def _extract_amounts(self, text: str) -> List[str]:
        """Extract amounts from text"""
        import re
        
        if not text:
            return []
        
        # Indian currency patterns
        patterns = [
            r'₹\s*(\d{1,3}(?:,\d{2})*(?:\.\d{2})?)',
            r'Rs\.?\s*(\d{1,3}(?:,\d{2})*(?:\.\d{2})?)',
            r'INR\s*(\d{1,3}(?:,\d{2})*(?:\.\d{2})?)'
        ]
        
        amounts = []
        for pattern in patterns:
            amounts.extend(re.findall(pattern, text))
        
        return amounts[:20]  # Limit to 20 amounts
    
    def _auto_categorize(self, document: Document) -> str:
        """Auto-categorize document based on type and content"""
        category_map = {
            DocumentType.GST: 'GST Returns',
            DocumentType.TDS: 'TDS Certificates',
            DocumentType.INCOME_TAX: 'Income Tax',
            DocumentType.ROC: 'ROC Filings',
            DocumentType.PF: 'PF Returns',
            DocumentType.ESIC: 'ESIC Returns',
            DocumentType.CONTRACT: 'Legal Contracts',
            DocumentType.AGREEMENT: 'Agreements',
            DocumentType.CERTIFICATE: 'Certificates',
            DocumentType.FINANCIAL_STATEMENT: 'Financial Statements'
        }
        
        return category_map.get(document.document_type, 'Other')
    
    def get_document(self, document_id: int) -> Optional[Document]:
        """Get document by ID with permission check"""
        document = Document.query.get(document_id)
        
        if not document or document.company_id != self.company_id:
            return None
        
        # Check access control
        user = User.query.get(self.user_id)
        if not self._check_document_access(document, user):
            return None
        
        return document
    
    def _check_document_access(self, document: Document, user: User) -> bool:
        """Check if user has access to document"""
        # Admin has full access
        if user.role.value == 'admin':
            return True
        
        # Check document access control
        if document.access_control:
            allowed_roles = document.access_control.get('roles', [])
            allowed_users = document.access_control.get('users', [])
            
            if user.role.value in allowed_roles or user.id in allowed_users:
                return True
        
        # Uploader has access
        if document.uploaded_by_user_id == user.id:
            return True
        
        # Default: no access
        return False
    
    def update_document(
        self, 
        document_id: int, 
        update_data: Dict[str, Any]
    ) -> Tuple[bool, str, Optional[Document]]:
        """Update document metadata"""
        try:
            document = self.get_document(document_id)
            if not document:
                return False, "Document not found or access denied", None
            
            # Update allowed fields
            allowed_fields = ['title', 'description', 'category', 'document_date', 
                            'valid_from', 'valid_until', 'tags', 'access_control']
            
            updated = False
            for field in allowed_fields:
                if field in update_data:
                    setattr(document, field, update_data[field])
                    updated = True
            
            if updated:
                document.updated_at = datetime.utcnow()
                db.session.commit()
            
            return True, "Document updated successfully", document
            
        except Exception as e:
            db.session.rollback()
            return False, f"Document update failed: {str(e)}", None
    
    def delete_document(self, document_id: int) -> Tuple[bool, str]:
        """Delete document"""
        try:
            document = self.get_document(document_id)
            if not document:
                return False, "Document not found or access denied"
            
            # Delete from storage
            if document.storage_provider == 's3':
                self._delete_from_s3(document.storage_path)
            else:
                self._delete_local(document.storage_path)
            
            # Delete from database
            db.session.delete(document)
            db.session.commit()
            
            return True, "Document deleted successfully"
            
        except Exception as e:
            db.session.rollback()
            return False, f"Document deletion failed: {str(e)}"
    
    def _delete_from_s3(self, storage_path: str):
        """Delete file from S3"""
        from flask import current_app
        
        bucket_name = current_app.config.get('AWS_S3_BUCKET')
        if bucket_name and self.s3_client:
            try:
                self.s3_client.delete_object(Bucket=bucket_name, Key=storage_path)
            except ClientError as e:
                print(f"S3 delete error: {str(e)}")
    
    def _delete_local(self, storage_path: str):
        """Delete file from local storage"""
        from flask import current_app
        
        upload_folder = current_app.config['UPLOAD_FOLDER']
        full_path = os.path.join(upload_folder, storage_path)
        
        if os.path.exists(full_path):
            os.remove(full_path)
    
    def get_document_url(self, document_id: int, download: bool = False) -> Tuple[bool, str, Optional[str]]:
        """Get document URL for viewing/downloading"""
        try:
            document = self.get_document(document_id)
            if not document:
                return False, "Document not found or access denied", None
            
            if document.storage_provider == 's3':
                url = self._generate_s3_url(document, download)
            else:
                url = document.storage_url
            
            return True, "Document URL generated", url
            
        except Exception as e:
            return False, f"Failed to generate document URL: {str(e)}", None
    
    def _generate_s3_url(self, document: Document, download: bool) -> str:
        """Generate S3 pre-signed URL"""
        from flask import current_app
        
        bucket_name = current_app.config.get('AWS_S3_BUCKET')
        
        params = {
            'Bucket': bucket_name,
            'Key': document.storage_path
        }
        
        if download:
            params['ResponseContentDisposition'] = f'attachment; filename="{document.original_filename}"'
        
        # Generate pre-signed URL (valid for 1 hour)
        url = self.s3_client.generate_presigned_url(
            'get_object',
            Params=params,
            ExpiresIn=3600
        )
        
        return url
    
    def search_documents(
        self, 
        query: str = None,
        document_type: str = None,
        category: str = None,
        start_date: datetime = None,
        end_date: datetime = None,
        page: int = 1,
        per_page: int = 20
    ) -> Dict[str, Any]:
        """Search documents with filters"""
        from sqlalchemy import or_
        
        # Base query
        query_obj = Document.query.filter_by(company_id=self.company_id)
        
        # Text search
        if query:
            query_obj = query_obj.filter(
                or_(
                    Document.title.ilike(f'%{query}%'),
                    Document.description.ilike(f'%{query}%'),
                    Document.ocr_text.ilike(f'%{query}%')
                )
            )
        
        # Document type filter
        if document_type:
            query_obj = query_obj.filter_by(document_type=DocumentType(document_type))
        
        # Category filter
        if category:
            query_obj = query_obj.filter_by(category=category)
        
        # Date range filter
        if start_date:
            query_obj = query_obj.filter(Document.created_at >= start_date)
        if end_date:
            query_obj = query_obj.filter(Document.created_at <= end_date)
        
        # Order by creation date
        query_obj = query_obj.order_by(Document.created_at.desc())
        
        # Pagination
        paginated = query_obj.paginate(page=page, per_page=per_page, error_out=False)
        
        return {
            'documents': [doc.to_dict() for doc in paginated.items],
            'pagination': {
                'page': paginated.page,
                'per_page': paginated.per_page,
                'total': paginated.total,
                'pages': paginated.pages
            }
        }