from datetime import datetime
from sqlalchemy import String, Integer, DateTime, ForeignKey, Text, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .database import Base


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    full_name: Mapped[str] = mapped_column(String(160))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(30), default="consumer")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    products = relationship("Product", back_populates="owner")


class Product(Base):
    __tablename__ = "products"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    brand: Mapped[str] = mapped_column(String(120))
    name: Mapped[str] = mapped_column(String(180))
    serial_number: Mapped[str | None] = mapped_column(String(160), nullable=True)
    purchase_date: Mapped[str | None] = mapped_column(String(20), nullable=True)
    store_name: Mapped[str | None] = mapped_column(String(180), nullable=True)
    owner = relationship("User", back_populates="products")
    warranty = relationship("Warranty", back_populates="product", uselist=False)


class Warranty(Base):
    __tablename__ = "warranties"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), unique=True)
    start_date: Mapped[str] = mapped_column(String(20))
    end_date: Mapped[str] = mapped_column(String(20))
    provider: Mapped[str | None] = mapped_column(String(180), nullable=True)
    terms: Mapped[str | None] = mapped_column(Text, nullable=True)
    verified: Mapped[bool] = mapped_column(Boolean, default=False)
    product = relationship("Product", back_populates="warranty")


class ServiceTicket(Base):
    __tablename__ = "service_tickets"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), index=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    service_center_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    issue: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(30), default="new")
    appointment_date: Mapped[str | None] = mapped_column(String(30), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Invoice(Base):
    __tablename__ = "invoices"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), index=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    file_name: Mapped[str] = mapped_column(String(255))
    file_path: Mapped[str] = mapped_column(String(500))
    content_type: Mapped[str] = mapped_column(String(100))
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


# طلب ضمان إلكتروني صادر من متجر
class WarrantyInvitation(Base):
    __tablename__ = "warranty_invitations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    store_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    customer_email: Mapped[str] = mapped_column(String(255), index=True)

    brand: Mapped[str] = mapped_column(String(120))
    name: Mapped[str] = mapped_column(String(180))
    serial_number: Mapped[str | None] = mapped_column(String(160), nullable=True)
    purchase_date: Mapped[str | None] = mapped_column(String(20), nullable=True)
    warranty_start: Mapped[str] = mapped_column(String(20))
    warranty_end: Mapped[str] = mapped_column(String(20))
    provider: Mapped[str | None] = mapped_column(String(180), nullable=True)
    terms: Mapped[str | None] = mapped_column(Text, nullable=True)

    # فاتورة الشراء المرفقة من المتجر قبل موافقة العميل
    invoice_file_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    invoice_file_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    invoice_content_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    invoice_required: Mapped[bool] = mapped_column(Boolean, default=False)

    status: Mapped[str] = mapped_column(String(20), default="pending")
    product_id: Mapped[int | None] = mapped_column(
        ForeignKey("products.id"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow
    )