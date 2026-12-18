import uuid
import os
from fastapi import UploadFile, File

from pathlib import Path

from fastapi import FastAPI, Depends, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from sqlalchemy import inspect, text

from .database import Base, engine, get_db
from . import models, schemas
from .security import (
    hash_password,
    verify_password,
    create_token,
    token_user_id
)

# إنشاء الجداول ثم ترقية قواعد البيانات السابقة دون حذف بياناتها
Base.metadata.create_all(bind=engine)

def migrate_database():
    columns = {c["name"] for c in inspect(engine).get_columns("warranty_invitations")}
    migrations = {
        "invoice_file_name": "VARCHAR(255)",
        "invoice_file_path": "VARCHAR(500)",
        "invoice_content_type": "VARCHAR(100)",
        "invoice_required": "BOOLEAN NOT NULL DEFAULT FALSE",
    }
    with engine.begin() as connection:
        for column, definition in migrations.items():
            if column not in columns:
                connection.execute(text(f"ALTER TABLE warranty_invitations ADD COLUMN {column} {definition}"))

migrate_database()

# إعداد التطبيق
app = FastAPI(
    title="DHAMANI API",
    version="0.1.0",
    description="منصة ضماني لإدارة المنتجات والضمانات والصيانة"
)

# إعداد الواجهة
FRONTEND = Path(__file__).resolve().parents[2] / "frontend"
app.mount("/assets", StaticFiles(directory=FRONTEND), name="assets")

# إعداد المصادقة وإظهار Authorize في Swagger
security = HTTPBearer()


def current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    uid = token_user_id(credentials.credentials)

    user = db.get(models.User, uid) if uid else None

    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="جلسة غير صالحة")

    return user


# الصفحة الرئيسية
@app.get("/")
def home():
    return FileResponse(FRONTEND / "index.html")

@app.get("/manifest.webmanifest")
def web_manifest():
    return FileResponse(FRONTEND / "manifest.webmanifest", media_type="application/manifest+json")

@app.get("/sw.js")
def service_worker():
    return FileResponse(FRONTEND / "sw.js", media_type="application/javascript", headers={"Service-Worker-Allowed": "/"})


# فحص النظام
@app.get("/api/health")
def health():
    return {"status": "ok", "service": "DHAMANI"}


# إنشاء حساب
@app.post("/api/auth/register")
def register(data: schemas.RegisterIn, db: Session = Depends(get_db)):
    if db.query(models.User).filter_by(email=data.email.lower()).first():
        raise HTTPException(status_code=409, detail="البريد مسجل مسبقاً")

    user = models.User(
        full_name=data.full_name,
        email=data.email.lower(),
        password_hash=hash_password(data.password),
        role=data.role
    )

    db.add(user)
    db.commit()
    db.refresh(user)

    return {
        "access_token": create_token(user.id),
        "token_type": "bearer",
        "user": schemas.UserOut.model_validate(user).model_dump()
    }


# تسجيل الدخول
@app.post("/api/auth/login")
def login(data: schemas.LoginIn, db: Session = Depends(get_db)):
    user = db.query(models.User).filter_by(email=data.email.lower()).first()

    if not user or not verify_password(data.password, user.password_hash):
        raise HTTPException(status_code=401, detail="بيانات الدخول غير صحيحة")

    return {
        "access_token": create_token(user.id),
        "token_type": "bearer",
        "user": schemas.UserOut.model_validate(user).model_dump()
    }


# بيانات المستخدم الحالي
@app.get("/api/me", response_model=schemas.UserOut)
def me(user=Depends(current_user)):
    return user


# إضافة منتج وضمان
@app.post("/api/products")
def add_product(
    data: schemas.ProductIn,
    user=Depends(current_user),
    db: Session = Depends(get_db)
):
    if user.role != "consumer":
        raise HTTPException(status_code=403, detail="هذه الخدمة متاحة لحساب العميل فقط")
    product = models.Product(
        owner_id=user.id,
        brand=data.brand,
        name=data.name,
        serial_number=data.serial_number,
        purchase_date=data.purchase_date,
        store_name=data.store_name
    )

    db.add(product)
    db.flush()

    warranty = models.Warranty(
        product_id=product.id,
        start_date=data.warranty_start,
        end_date=data.warranty_end,
        provider=data.warranty_provider,
        terms=data.warranty_terms
    )

    db.add(warranty)
    db.commit()
    db.refresh(product)

    return {
        "id": product.id,
        "brand": product.brand,
        "name": product.name,
        "serial_number": product.serial_number,
        "warranty": {
            "start_date": warranty.start_date,
            "end_date": warranty.end_date,
            "provider": warranty.provider,
            "verified": warranty.verified
        }
    }


# عرض منتجات المستخدم
@app.get("/api/products")
def list_products(
    user=Depends(current_user),
    db: Session = Depends(get_db)
):
    if user.role != "consumer":
        raise HTTPException(status_code=403, detail="هذه الخدمة متاحة لحساب العميل فقط")
    rows = (
        db.query(models.Product)
        .filter_by(owner_id=user.id)
        .order_by(models.Product.id.desc())
        .all()
    )

    out = []

    for p in rows:
        w = p.warranty

        out.append({
            "id": p.id,
            "brand": p.brand,
            "name": p.name,
            "serial_number": p.serial_number,
            "purchase_date": p.purchase_date,
            "store_name": p.store_name,
            "warranty": None if not w else {
                "start_date": w.start_date,
                "end_date": w.end_date,
                "provider": w.provider,
                "verified": w.verified
            }
        })

    return out


# إنشاء طلب صيانة
@app.post("/api/tickets")
def create_ticket(
    data: schemas.TicketIn,
    user=Depends(current_user),
    db: Session = Depends(get_db)
):
    product = (
        db.query(models.Product)
        .filter_by(id=data.product_id, owner_id=user.id)
        .first()
    )

    if not product:
        raise HTTPException(status_code=404, detail="المنتج غير موجود في حسابك")

    ticket = models.ServiceTicket(
        product_id=product.id,
        customer_id=user.id,
        issue=data.issue,
        appointment_date=data.appointment_date
    )

    db.add(ticket)
    db.commit()
    db.refresh(ticket)

    return {
        "id": ticket.id,
        "status": ticket.status,
        "issue": ticket.issue
    }


# عرض طلبات الصيانة
@app.get("/api/tickets")
def list_tickets(
    user=Depends(current_user),
    db: Session = Depends(get_db)
):
    rows = (
        db.query(models.ServiceTicket)
        .filter_by(customer_id=user.id)
        .order_by(models.ServiceTicket.id.desc())
        .all()
    )

    return [
        {
            "id": t.id,
            "product_id": t.product_id,
            "issue": t.issue,
            "status": t.status,
            "appointment_date": t.appointment_date
        }
        for t in rows
    ]

# =========================
# الفواتير والمرفقات
# =========================

INVOICE_DIR = Path(os.getenv("DHAMANI_INVOICE_DIR", str(Path(__file__).resolve().parent / "uploads" / "invoices")))
INVOICE_DIR.mkdir(parents=True, exist_ok=True)

MAX_INVOICE_SIZE = 10 * 1024 * 1024

ALLOWED_INVOICE_TYPES = {
    "application/pdf": ".pdf",
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}


def validate_invoice_content(content: bytes, content_type: str) -> bool:
    if content_type == "application/pdf":
        return content.startswith(b"%PDF-")
    if content_type == "image/jpeg":
        return content.startswith(b"\xff\xd8\xff")
    if content_type == "image/png":
        return content.startswith(b"\x89PNG\r\n\x1a\n")
    if content_type == "image/webp":
        return len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP"
    return False


async def store_invoice_file(upload: UploadFile):
    extension = ALLOWED_INVOICE_TYPES.get(upload.content_type or "")
    if not extension:
        raise HTTPException(status_code=400, detail="يسمح فقط بملفات PDF و JPG و PNG و WEBP")
    content = await upload.read(MAX_INVOICE_SIZE + 1)
    if not content:
        raise HTTPException(status_code=400, detail="الملف فارغ")
    if len(content) > MAX_INVOICE_SIZE:
        raise HTTPException(status_code=413, detail="حجم الملف يتجاوز 10 ميجابايت")
    if not validate_invoice_content(content, upload.content_type):
        raise HTTPException(status_code=400, detail="محتوى الملف لا يطابق نوعه")
    filename = f"{uuid.uuid4().hex}{extension}"
    path = INVOICE_DIR / filename
    path.write_bytes(content)
    safe_name = Path(upload.filename or "invoice").name[:255]
    return path, safe_name, upload.content_type


# رفع فاتورة منتج
@app.post("/api/products/{product_id}/invoice")
async def upload_invoice(
    product_id: int,
    file: UploadFile = File(...),
    user=Depends(current_user),
    db: Session = Depends(get_db)
):
    product = db.query(models.Product).filter_by(
        id=product_id,
        owner_id=user.id
    ).first()

    if not product:
        raise HTTPException(status_code=404, detail="المنتج غير موجود")

    file_path, safe_name, content_type = await store_invoice_file(file)
    try:
        invoice = models.Invoice(
            product_id=product.id,
            owner_id=user.id,
            file_name=safe_name,
            file_path=str(file_path),
            content_type=content_type
        )
        db.add(invoice)
        db.commit()
        db.refresh(invoice)
    except Exception:
        db.rollback()
        file_path.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail="تعذر حفظ الفاتورة")

    return {
        "message": "تم رفع الفاتورة بنجاح",
        "invoice_id": invoice.id,
        "product_id": product.id,
        "file_name": invoice.file_name
    }


# عرض فواتير المنتج
@app.get("/api/products/{product_id}/invoices")
def list_invoices(
    product_id: int,
    user=Depends(current_user),
    db: Session = Depends(get_db)
):
    product = db.query(models.Product).filter_by(
        id=product_id,
        owner_id=user.id
    ).first()

    if not product:
        raise HTTPException(status_code=404, detail="المنتج غير موجود")

    invoices = db.query(models.Invoice).filter_by(
        product_id=product_id,
        owner_id=user.id
    ).order_by(models.Invoice.id.desc()).all()

    return [
        {
            "id": i.id,
            "file_name": i.file_name,
            "content_type": i.content_type,
            "uploaded_at": i.uploaded_at,
            "download_url": f"/api/invoices/{i.id}/download"
        }
        for i in invoices
    ]


# تنزيل الفاتورة
@app.get("/api/invoices/{invoice_id}/download")
def download_invoice(
    invoice_id: int,
    user=Depends(current_user),
    db: Session = Depends(get_db)
):
    invoice = db.query(models.Invoice).filter_by(
        id=invoice_id,
        owner_id=user.id
    ).first()

    if not invoice:
        raise HTTPException(status_code=404, detail="الفاتورة غير موجودة")

    path = Path(invoice.file_path)

    if not path.is_file():
        raise HTTPException(status_code=404, detail="ملف الفاتورة غير موجود")

    return FileResponse(
        path,
        media_type=invoice.content_type,
        filename=invoice.file_name
    )

@app.post("/api/store/warranties")
def create_store_warranty(
    data: schemas.StoreWarrantyIn,
    db: Session = Depends(get_db),
    user=Depends(current_user)
):
    if user.role != "store":
        raise HTTPException(status_code=403, detail="حساب متجر مطلوب")

    customer = db.query(models.User).filter_by(email=data.customer_email.lower()).first()
    if not customer or customer.role != "consumer" or not customer.is_active:
        raise HTTPException(status_code=404, detail="لا يوجد حساب عميل نشط بهذا البريد الإلكتروني")

    invitation = models.WarrantyInvitation(
        store_id=user.id,
        customer_email=data.customer_email.lower(),
        brand=data.brand,
        name=data.name,
        serial_number=data.serial_number,
        purchase_date=data.purchase_date,
        warranty_start=data.warranty_start,
        warranty_end=data.warranty_end,
        provider=data.provider,
        terms=data.terms,
        invoice_required=data.invoice_required,
    )
    db.add(invitation)
    db.commit()
    db.refresh(invitation)
    return {"message": "Warranty invitation created", "id": invitation.id}


@app.get("/api/customer/warranties/pending")
def pending_store_warranties(
    db: Session = Depends(get_db),
    user=Depends(current_user)
):
    if user.role != "consumer":
        raise HTTPException(status_code=403, detail="هذه الخدمة متاحة لحساب العميل فقط")
    invitations = db.query(models.WarrantyInvitation).filter(
        models.WarrantyInvitation.customer_email == user.email.lower(),
        models.WarrantyInvitation.status == "pending"
    ).order_by(models.WarrantyInvitation.id.desc()).all()
    return [{
        "id": item.id, "brand": item.brand, "name": item.name,
        "serial_number": item.serial_number, "purchase_date": item.purchase_date,
        "warranty_start": item.warranty_start, "warranty_end": item.warranty_end,
        "provider": item.provider, "terms": item.terms, "status": item.status,
        "invoice_attached": bool(item.invoice_file_path),
        "invoice_required": item.invoice_required,
    } for item in invitations]


@app.post("/api/store/warranties/{invitation_id}/invoice")
async def upload_store_warranty_invoice(
    invitation_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user=Depends(current_user)
):
    if user.role != "store":
        raise HTTPException(status_code=403, detail="حساب متجر مطلوب")
    invitation = db.query(models.WarrantyInvitation).filter_by(
        id=invitation_id, store_id=user.id, status="pending"
    ).first()
    if not invitation:
        raise HTTPException(status_code=404, detail="طلب الضمان غير موجود أو لم يعد معلقاً")
    path, safe_name, content_type = await store_invoice_file(file)
    old_path = Path(invitation.invoice_file_path) if invitation.invoice_file_path else None
    invitation.invoice_file_name = safe_name
    invitation.invoice_file_path = str(path)
    invitation.invoice_content_type = content_type
    invitation.invoice_required = True
    try:
        db.commit()
    except Exception:
        db.rollback()
        path.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail="تعذر حفظ فاتورة الضمان")
    if old_path and old_path != path:
        old_path.unlink(missing_ok=True)
    return {"message": "تم إرفاق فاتورة الشراء", "file_name": safe_name}


@app.get("/api/customer/warranties/{invitation_id}/invoice")
def download_pending_warranty_invoice(
    invitation_id: int,
    db: Session = Depends(get_db),
    user=Depends(current_user)
):
    if user.role != "consumer":
        raise HTTPException(status_code=403, detail="هذه الخدمة متاحة لحساب العميل فقط")
    invitation = db.query(models.WarrantyInvitation).filter_by(
        id=invitation_id, customer_email=user.email.lower(), status="pending"
    ).first()
    if not invitation or not invitation.invoice_file_path:
        raise HTTPException(status_code=404, detail="فاتورة الشراء غير متاحة")
    path = Path(invitation.invoice_file_path)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="ملف الفاتورة غير موجود")
    return FileResponse(path, media_type=invitation.invoice_content_type or "application/octet-stream",
                        filename=invitation.invoice_file_name or "invoice")


@app.post("/api/customer/warranties/{invitation_id}/accept")
def accept_store_warranty(
    invitation_id: int,
    db: Session = Depends(get_db),
    user=Depends(current_user)
):
    if user.role != "consumer":
        raise HTTPException(status_code=403, detail="هذه الخدمة متاحة لحساب العميل فقط")
    invitation = db.query(models.WarrantyInvitation).filter(
        models.WarrantyInvitation.id == invitation_id,
        models.WarrantyInvitation.customer_email == user.email.lower(),
        models.WarrantyInvitation.status == "pending"
    ).first()

    if not invitation:
        raise HTTPException(status_code=404, detail="Warranty invitation not found")

    if invitation.invoice_required and not invitation.invoice_file_path:
        raise HTTPException(status_code=409, detail="لم يرفق المتجر فاتورة الشراء بعد")
    if invitation.invoice_required and not Path(invitation.invoice_file_path).is_file():
        raise HTTPException(status_code=409, detail="ملف فاتورة الشراء غير متاح، اطلب من المتجر إعادة إرفاقه")

    store = db.query(models.User).filter(
        models.User.id == invitation.store_id
    ).first()

    product = models.Product(
        owner_id=user.id,
        brand=invitation.brand,
        name=invitation.name,
        serial_number=invitation.serial_number,
        purchase_date=invitation.purchase_date,
        store_name=store.full_name if store else None
    )
    db.add(product)
    db.flush()

    warranty = models.Warranty(
        product_id=product.id,
        start_date=invitation.warranty_start,
        end_date=invitation.warranty_end,
        provider=invitation.provider,
        terms=invitation.terms,
        verified=True
    )
    db.add(warranty)

    if invitation.invoice_file_path:
        db.add(models.Invoice(
            product_id=product.id,
            owner_id=user.id,
            file_name=invitation.invoice_file_name or "invoice",
            file_path=invitation.invoice_file_path,
            content_type=invitation.invoice_content_type or "application/octet-stream"
        ))

    invitation.status = "accepted"
    invitation.product_id = product.id
    db.commit()

    return {"message": "Warranty accepted", "product_id": product.id}


@app.post("/api/customer/warranties/{invitation_id}/reject")
def reject_store_warranty(
    invitation_id: int,
    db: Session = Depends(get_db),
    user=Depends(current_user)
):
    if user.role != "consumer":
        raise HTTPException(status_code=403, detail="هذه الخدمة متاحة لحساب العميل فقط")
    invitation = db.query(models.WarrantyInvitation).filter(
        models.WarrantyInvitation.id == invitation_id,
        models.WarrantyInvitation.customer_email == user.email.lower(),
        models.WarrantyInvitation.status == "pending"
    ).first()

    if not invitation:
        raise HTTPException(status_code=404, detail="Warranty invitation not found")

    invitation.status = "rejected"
    db.commit()
    return {"message": "Warranty rejected"}

@app.get("/api/store/warranties")
def list_store_warranties(db: Session = Depends(get_db), user=Depends(current_user)):
    if user.role != "store":
        raise HTTPException(status_code=403, detail="حساب متجر مطلوب")
    rows = db.query(models.WarrantyInvitation).filter_by(store_id=user.id).order_by(
        models.WarrantyInvitation.id.desc()
    ).limit(100).all()
    return [{
        "id": row.id, "customer_email": row.customer_email, "brand": row.brand,
        "name": row.name, "status": row.status,
        "invoice_attached": bool(row.invoice_file_path), "created_at": row.created_at
    } for row in rows]
