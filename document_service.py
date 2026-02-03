import os
from datetime import datetime
from werkzeug.utils import secure_filename
from app.models.document import Document
from app import db

# Allowed file types
ALLOWED_EXTENSIONS = {"pdf", "doc", "docx", "png", "jpg", "jpeg"}

# Upload folder
UPLOAD_FOLDER = "app/static/uploads/documents"


def allowed_file(filename):
    """Check file extension"""
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def save_document(file, company_id, uploaded_by):
    """
    Document upload करके database में save करता है
    """

    if not file or file.filename == "":
        raise ValueError("कोई file select नहीं की गई")

    if not allowed_file(file.filename):
        raise ValueError("यह file type allowed नहीं है")

    # Secure filename
    filename = secure_filename(file.filename)

    # Company-wise folder
    company_folder = os.path.join(UPLOAD_FOLDER, str(company_id))
    os.makedirs(company_folder, exist_ok=True)

    # Unique filename
    timestamp = datetime.utcnow().strftime("%Y%m%d%H%M%S")
    final_filename = f"{timestamp}_{filename}"
    file_path = os.path.join(company_folder, final_filename)

    # Save file
    file.save(file_path)

    # Save record in database
    document = Document(
        company_id=company_id,
        uploaded_by=uploaded_by,
        filename=final_filename,
        file_path=file_path,
        uploaded_at=datetime.utcnow()
    )

    db.session.add(document)
    db.session.commit()

    return document


def get_company_documents(company_id):
    """
    Company के सारे documents लाता है
    """
    return Document.query.filter_by(company_id=company_id).order_by(Document.uploaded_at.desc()).all()


def get_document_by_id(document_id, company_id):
    """
    Single document fetch करता है (security check के साथ)
    """
    return Document.query.filter_by(id=document_id, company_id=company_id).first()


def delete_document(document_id, company_id):
    """
    Document delete करता है (file + DB record)
    """
    document = get_document_by_id(document_id, company_id)

    if not document:
        raise ValueError("Document नहीं मिला")

    # Delete file from storage
    if os.path.exists(document.file_path):
        os.remove(document.file_path)

    # Delete from DB
    db.session.delete(document)
    db.session.commit()

    return True
