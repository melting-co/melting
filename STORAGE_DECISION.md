# Storage Strategy: PostgreSQL + S3 Hybrid

## TL;DR

**Use PostgreSQL for:** Structured data, resume text (for search)
**Use S3 for:** Resume files (PDF/DOCX), attachments, images

---

## Why Not Store Files in PostgreSQL?

### PostgreSQL BLOB Problems

❌ **Database bloat**: 1000 users × 2MB resume = 2GB in database
❌ **Slow backups**: Binary data makes pg_dump slow
❌ **Expensive**: Database storage costs more than S3
❌ **Connection limits**: File downloads consume DB connections
❌ **Harder to scale**: Can't use CDN for file delivery

### Example Cost Comparison

| Storage Type | 1GB/month | 100GB/month | Notes |
|--------------|-----------|-------------|-------|
| PostgreSQL (Render) | $7/month (includes 1GB) | ~$700/month | Shared with data |
| AWS S3 | $0.023/month | $2.30/month | **99% cheaper!** |

---

## Recommended Architecture

### Database Schema (PostgreSQL)

```sql
CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email VARCHAR(255) UNIQUE NOT NULL,
    name VARCHAR(255) NOT NULL,

    -- Resume data
    resume_text TEXT,                    -- Extracted text for SEARCH
    resume_file_url TEXT,                -- S3 URL to original file
    resume_file_name VARCHAR(255),       -- "john_doe_resume.pdf"
    resume_uploaded_at TIMESTAMP,

    skills JSONB DEFAULT '[]'::JSONB,
    preferences JSONB DEFAULT '{}'::JSONB,

    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Full-text search on resume text
CREATE INDEX idx_users_resume_search
ON users USING GIN(to_tsvector('english', COALESCE(resume_text, '')));
```

**Key Points:**
- `resume_text`: Extracted from PDF, used for search/matching
- `resume_file_url`: S3 URL like `https://s3.amazonaws.com/melting-resumes/user-123/resume.pdf`
- Full-text search works on `resume_text` column

---

## Resume Upload Flow

```
┌─────────────┐
│   Frontend  │
└──────┬──────┘
       │ 1. Upload resume.pdf (multipart/form-data)
       ▼
┌─────────────────────────────────────────────────────┐
│                  Backend (FastAPI)                  │
├─────────────────────────────────────────────────────┤
│ 2. Validate file                                    │
│    - Check file size (< 5MB)                        │
│    - Check file type (PDF/DOCX only)                │
│                                                     │
│ 3. Extract text from PDF                           │
│    - Use PyPDF2 or pdfplumber                      │
│    - Parse text content for searching              │
│                                                     │
│ 4. Upload to S3                                    │
│    - Key: users/{user_id}/resume.pdf               │
│    - Get S3 URL                                    │
│                                                     │
│ 5. Update database                                 │
│    - resume_text = extracted_text                  │
│    - resume_file_url = s3_url                      │
│    - resume_file_name = "resume.pdf"               │
│    - resume_uploaded_at = NOW()                    │
└─────────────────────────────────────────────────────┘
       │
       │ 6. Return success
       ▼
┌─────────────┐
│   Frontend  │
│ "Resume uploaded!" │
└─────────────┘
```

---

## Implementation Code Examples

### FileManager (core/managers/file_manager.py)

```python
from core.integrations.s3_client import s3_client
from core.utils.pdf_extractor import extract_text_from_pdf
from core.dao.users_dao import users_dao
from core.exceptions import ValidationException

class FileManager:
    """Handles file uploads to S3 and text extraction"""

    async def upload_resume(self, user_id: str, file: UploadFile) -> dict:
        """
        Upload resume to S3 and extract text.

        Args:
            user_id: UUID of user
            file: FastAPI UploadFile object

        Returns:
            {
                "file_url": "https://s3...",
                "text_extracted": "Resume text...",
                "file_name": "resume.pdf"
            }

        Raises:
            ValidationException: If file invalid
        """

        # Step 1: Validate file
        if file.size > 5 * 1024 * 1024:  # 5MB
            raise ValidationException("Resume must be under 5MB")

        if not file.filename.endswith(('.pdf', '.docx')):
            raise ValidationException("Only PDF and DOCX files allowed")

        # Step 2: Extract text
        file_bytes = await file.read()
        extracted_text = extract_text_from_pdf(file_bytes)

        # Step 3: Upload to S3
        s3_key = f"users/{user_id}/resume.pdf"
        file_url = await s3_client.upload_file(
            file_bytes,
            s3_key,
            content_type=file.content_type
        )

        # Step 4: Update database
        await users_dao.update(user_id, {
            "resume_text": extracted_text,
            "resume_file_url": file_url,
            "resume_file_name": file.filename,
            "resume_uploaded_at": datetime.now()
        })

        return {
            "file_url": file_url,
            "text_extracted": extracted_text[:200],  # Preview
            "file_name": file.filename
        }

    async def get_resume_download_url(self, user_id: str) -> str:
        """Generate signed S3 URL for resume download (expires in 1 hour)"""
        user = await users_dao.get_by_id(user_id)

        if not user.resume_file_url:
            raise ValidationException("No resume uploaded")

        # Generate presigned URL (valid for 1 hour)
        return s3_client.generate_presigned_url(user.resume_file_url)
```

### S3Client (integrations/s3_client.py)

```python
import boto3
from botocore.config import Config

class S3Client:
    """AWS S3 client for file storage"""

    def __init__(self):
        self.s3 = boto3.client(
            's3',
            aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
            aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY"),
            region_name='us-east-1',
            config=Config(signature_version='s3v4')
        )
        self.bucket_name = "melting-resumes"

    async def upload_file(self, file_bytes: bytes, s3_key: str, content_type: str) -> str:
        """
        Upload file to S3.

        Returns:
            S3 URL: https://s3.amazonaws.com/melting-resumes/users/123/resume.pdf
        """
        self.s3.put_object(
            Bucket=self.bucket_name,
            Key=s3_key,
            Body=file_bytes,
            ContentType=content_type
        )

        return f"https://s3.amazonaws.com/{self.bucket_name}/{s3_key}"

    def generate_presigned_url(self, s3_key: str, expiration: int = 3600) -> str:
        """Generate signed URL that expires in 1 hour"""
        return self.s3.generate_presigned_url(
            'get_object',
            Params={
                'Bucket': self.bucket_name,
                'Key': s3_key
            },
            ExpiresIn=expiration
        )

s3_client = S3Client()
```

### PDF Extractor (utils/pdf_extractor.py)

```python
from pypdf import PdfReader
from io import BytesIO

def extract_text_from_pdf(file_bytes: bytes) -> str:
    """Extract text from PDF bytes"""
    pdf = PdfReader(BytesIO(file_bytes))

    text = ""
    for page in pdf.pages:
        text += page.extract_text()

    return text.strip()
```

### API Route (api/routes/resumes.py)

```python
from fastapi import APIRouter, UploadFile, File
from core.managers.file_manager import file_manager
from core.response_handler import handle_exceptions
from core.auth.user_context import get_current_user_id

router = APIRouter(prefix="/api/resumes", tags=["resumes"])

@router.post("/upload")
@handle_exceptions()
async def upload_resume(
    file: UploadFile = File(...),
    user_id: str = Depends(get_current_user_id)
):
    """Upload resume (PDF or DOCX)"""
    result = await file_manager.upload_resume(user_id, file)

    return {
        "status": "success",
        "message": "Resume uploaded successfully",
        "data": result
    }

@router.get("/download")
@handle_exceptions()
async def download_resume(user_id: str = Depends(get_current_user_id)):
    """Get presigned URL to download resume"""
    url = await file_manager.get_resume_download_url(user_id)

    return {
        "status": "success",
        "download_url": url  # Valid for 1 hour
    }
```

---

## AWS S3 Setup

### Step 1: Create S3 Bucket

```bash
aws s3 mb s3://melting-resumes --region us-east-1
```

### Step 2: Configure Bucket Settings

**Block Public Access**: ✅ Enabled (use signed URLs instead)
**Versioning**: ✅ Enabled (keep old resume versions)
**Encryption**: ✅ AES-256
**Lifecycle Rules**: Delete old versions after 90 days (optional)

### Step 3: Create IAM User

```bash
# Create user
aws iam create-user --user-name melting-app

# Create policy
cat > s3-policy.json <<EOF
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "s3:PutObject",
        "s3:GetObject",
        "s3:DeleteObject"
      ],
      "Resource": "arn:aws:s3:::melting-resumes/*"
    }
  ]
}
EOF

# Attach policy
aws iam put-user-policy --user-name melting-app --policy-name S3Access --policy-document file://s3-policy.json

# Create access key
aws iam create-access-key --user-name melting-app
```

### Step 4: Add Environment Variables

```bash
# .env
AWS_ACCESS_KEY_ID=AKIA...
AWS_SECRET_ACCESS_KEY=...
AWS_REGION=us-east-1
S3_BUCKET_NAME=melting-resumes
```

---

## Cost Estimate

### S3 Pricing (us-east-1)

| Item | Cost | Example |
|------|------|---------|
| Storage | $0.023/GB/month | 1000 users × 2MB = $0.046/month |
| PUT requests | $0.005 per 1000 | 1000 uploads = $0.005 |
| GET requests | $0.0004 per 1000 | 5000 downloads = $0.002 |
| **Total** | | **~$0.05/month** |

**AWS Free Tier (First 12 months):**
- 5GB storage
- 20,000 GET requests
- 2,000 PUT requests

**Realistically, S3 will be FREE for MVP!**

---

## Alternative: Local Storage (Not Recommended)

If you really want to avoid AWS:

```python
# Store in local filesystem
upload_dir = "data/uploads/resumes"
file_path = f"{upload_dir}/{user_id}/resume.pdf"

# Save file
os.makedirs(os.path.dirname(file_path), exist_ok=True)
with open(file_path, "wb") as f:
    f.write(file_bytes)

# Store path in database
resume_file_url = f"/uploads/resumes/{user_id}/resume.pdf"
```

**Problems:**
❌ Files lost on server restart (unless using Docker volumes)
❌ Can't scale horizontally (multiple servers can't share files)
❌ No CDN/fast delivery
❌ Have to implement download endpoints yourself

**Verdict**: Use S3 from day 1. It's free for MVP and saves headaches.

---

## Summary

✅ **Use PostgreSQL** for:
- All structured data
- Resume TEXT (for searching)
- Email bodies, job descriptions

✅ **Use S3** for:
- Resume FILES (PDF/DOCX)
- Future: Company logos, attachments

✅ **Cost**: Essentially free for MVP (AWS free tier)
✅ **Scalability**: S3 handles unlimited files
✅ **Performance**: Signed URLs = fast downloads
✅ **Best Practice**: Industry standard for file storage

**Implementation Effort**: ~4-6 hours to set up S3 + file upload flow
