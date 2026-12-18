from pydantic import BaseModel, EmailStr, Field
from typing import Optional, Literal
from datetime import date
from pydantic import field_validator, model_validator


Role = Literal["consumer", "store", "service_center", "admin"]


class RegisterIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    role: Literal["consumer", "store", "service_center"] = "consumer"

    @field_validator("password")
    @classmethod
    def bcrypt_password_limit(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("كلمة المرور يجب ألا تتجاوز 72 بايت")
        return value


class LoginIn(BaseModel):
    email: EmailStr
    password: str

    @field_validator("password")
    @classmethod
    def bcrypt_password_limit(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("كلمة المرور غير صالحة")
        return value


class UserOut(BaseModel):
    id: int
    full_name: str
    email: EmailStr
    role: str

    class Config:
        from_attributes = True


class ProductIn(BaseModel):
    brand: str = Field(min_length=1, max_length=120)
    name: str = Field(min_length=1, max_length=180)
    serial_number: Optional[str] = None
    purchase_date: Optional[str] = None
    store_name: Optional[str] = None
    warranty_start: str
    warranty_end: str
    warranty_provider: Optional[str] = None
    warranty_terms: Optional[str] = None

    @model_validator(mode="after")
    def validate_dates(self):
        try:
            start = date.fromisoformat(self.warranty_start)
            end = date.fromisoformat(self.warranty_end)
            purchase = date.fromisoformat(self.purchase_date) if self.purchase_date else None
        except ValueError as exc:
            raise ValueError("يجب إدخال التواريخ بصيغة YYYY-MM-DD") from exc
        if end < start:
            raise ValueError("تاريخ نهاية الضمان يجب أن يكون بعد بدايته")
        if purchase and purchase > end:
            raise ValueError("تاريخ الشراء غير صحيح")
        return self


class TicketIn(BaseModel):
    product_id: int
    issue: str = Field(min_length=5, max_length=3000)
    appointment_date: Optional[str] = None


# إصدار ضمان إلكتروني من المتجر
class StoreWarrantyIn(BaseModel):
    customer_email: EmailStr
    brand: str = Field(min_length=1, max_length=120)
    name: str = Field(min_length=1, max_length=180)
    serial_number: Optional[str] = None
    purchase_date: Optional[str] = None
    warranty_start: str
    warranty_end: str
    provider: Optional[str] = None
    terms: Optional[str] = None
    invoice_required: bool = True

    @model_validator(mode="after")
    def validate_warranty_dates(self):
        try:
            start = date.fromisoformat(self.warranty_start)
            end = date.fromisoformat(self.warranty_end)
            purchase = date.fromisoformat(self.purchase_date) if self.purchase_date else None
        except ValueError as exc:
            raise ValueError("يجب إدخال التواريخ بصيغة YYYY-MM-DD") from exc
        if end < start:
            raise ValueError("تاريخ نهاية الضمان يجب أن يكون بعد بدايته")
        if purchase and purchase > end:
            raise ValueError("تاريخ الشراء غير صحيح")
        return self


# عرض طلب الضمان للعميل
class WarrantyInvitationOut(BaseModel):
    id: int
    customer_email: EmailStr
    brand: str
    name: str
    serial_number: Optional[str] = None
    purchase_date: Optional[str] = None
    warranty_start: str
    warranty_end: str
    provider: Optional[str] = None
    terms: Optional[str] = None
    status: str

    class Config:
        from_attributes = True