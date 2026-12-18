let token = localStorage.getItem("dhamani_token") || "";

const $ = id => document.getElementById(id);

async function api(path, options = {}) {
  const headers = {
    ...(options.headers || {}),
    ...(token ? { Authorization: "Bearer " + token } : {})
  };

  const res = await fetch(path, { ...options, headers });
  const data = await res.json().catch(() => ({}));

  if (!res.ok) {
    throw new Error(data.detail || "حدث خطأ");
  }

  return data;
}

function showRegister() {
  $("registerBox").hidden = false;
}

async function login() {
  try {
    const d = await api("/api/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        email: $("email").value,
        password: $("password").value
      })
    });

    token = d.access_token;
    localStorage.setItem("dhamani_token", token);

    await loadWorkspace();
    $("authMsg").textContent = "تم تسجيل الدخول";
  } catch (e) {
    $("authMsg").textContent = e.message;
  }
}

async function register() {
  try {
    const d = await api("/api/auth/register", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        full_name: $("fullName").value,
        email: $("email").value,
        password: $("password").value,
        role: $("role").value
      })
    });

    token = d.access_token;
    localStorage.setItem("dhamani_token", token);

    await loadWorkspace();
  } catch (e) {
    $("authMsg").textContent = e.message;
  }
}

function logout() {
  token = "";
  localStorage.removeItem("dhamani_token");
  $("workspace").hidden = true;
}

async function loadWorkspace() {
  try {
    await api("/api/me");
    $("workspace").hidden = false;
    await Promise.all([loadProducts(), loadTickets()]);
  } catch (e) {
    logout();
    $("authMsg").textContent = "سجل الدخول للمتابعة";
  }
}

async function addProduct() {
  try {
    await api("/api/products", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        brand: $("brand").value,
        name: $("productName").value,
        serial_number: $("serial").value || null,
        purchase_date: $("purchase").value || null,
        store_name: $("store").value || null,
        warranty_start: $("wstart").value,
        warranty_end: $("wend").value,
        warranty_provider: $("provider").value || null,
        warranty_terms: $("terms").value || null
      })
    });

    $("productMsg").textContent = "تم حفظ المنتج";
    await loadProducts();
  } catch (e) {
    $("productMsg").textContent = e.message;
  }
}

async function loadProducts() {
  const items = await api("/api/products");

  $("productCount").textContent = items.length;

  const cards = await Promise.all(items.map(async p => {
    let invoices = [];

    try {
      invoices = await api(`/api/products/${p.id}/invoices`);
    } catch (e) {
      console.error("تعذر تحميل فواتير المنتج", p.id, e);
    }

    const invoiceHtml = invoices.length
      ? invoices.map(i => `
          <div class="invoice-item">
            <span>${esc(i.file_name)}</span>
            <button type="button"
              onclick="downloadInvoice(${i.id})">
              تنزيل الفاتورة
            </button>
          </div>
        `).join("")
      : "<small>لا توجد فواتير مرفقة.</small>";

    return `
      <article class="product-card">
        <b>${esc(p.brand)} — ${esc(p.name)}</b>

        <small>
          الرقم التسلسلي:
          ${esc(p.serial_number || "غير مسجل")}
        </small>

        <small>
          الضمان:
          ${p.warranty
            ? esc(p.warranty.start_date) + " إلى " +
              esc(p.warranty.end_date)
            : "غير مسجل"}
        </small>

        <small>
          ${p.warranty?.verified
            ? "ضمان موثق"
            : "بانتظار التحقق من الضمان"}
        </small>

        <hr>

        <b>فواتير المنتج</b>

        <div class="invoice-list">
          ${invoiceHtml}
        </div>

        <label>
          إرفاق فاتورة جديدة:
          <input
            type="file"
            accept=".pdf,.jpg,.jpeg,.png,.webp"
            onchange="uploadInvoice(${p.id}, this.files[0], this)"
          >
        </label>

        <small id="invoiceMsg-${p.id}"></small>
      </article>
    `;
  }));

  $("productList").innerHTML =
    cards.join("") || "<p>لا توجد منتجات مسجلة بعد.</p>";

  $("ticketProduct").innerHTML = items.map(p => `
    <option value="${p.id}">
      ${esc(p.brand)} — ${esc(p.name)}
    </option>
  `).join("");
}

async function uploadInvoice(productId, file, input) {
  if (!file) return;

  const msg = $(`invoiceMsg-${productId}`);

  if (file.size > 10 * 1024 * 1024) {
    msg.textContent = "حجم الملف أكبر من 10 ميجابايت";
    input.value = "";
    return;
  }

  const allowedTypes = [
    "application/pdf",
    "image/jpeg",
    "image/png",
    "image/webp"
  ];

  if (!allowedTypes.includes(file.type)) {
    msg.textContent = "يسمح فقط بملفات PDF والصور المدعومة";
    input.value = "";
    return;
  }

  try {
    msg.textContent = "جارٍ رفع الفاتورة...";

    const formData = new FormData();
    formData.append("file", file);

    await api(`/api/products/${productId}/invoice`, {
      method: "POST",
      body: formData
    });

    msg.textContent = "تم رفع الفاتورة بنجاح";
    await loadProducts();
  } catch (e) {
    msg.textContent = e.message;
  }
}

async function downloadInvoice(invoiceId) {
  try {
    const res = await fetch(
      `/api/invoices/${invoiceId}/download`,
      {
        headers: {
          Authorization: "Bearer " + token
        }
      }
    );

    if (!res.ok) {
      throw new Error("تعذر تنزيل الفاتورة");
    }

    const blob = await res.blob();
    const url = URL.createObjectURL(blob);

    const a = document.createElement("a");
    a.href = url;
    a.download = "DHAMANI-invoice";
    document.body.appendChild(a);
    a.click();
    a.remove();

    URL.revokeObjectURL(url);
  } catch (e) {
    alert(e.message);
  }
}

async function addTicket() {
  try {
    await api("/api/tickets", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        product_id: Number($("ticketProduct").value),
        issue: $("issue").value,
        appointment_date: $("appointment").value || null
      })
    });

    $("ticketMsg").textContent = "تم إرسال طلب الصيانة";
    $("issue").value = "";

    await loadTickets();
  } catch (e) {
    $("ticketMsg").textContent = e.message;
  }
}

async function loadTickets() {
  const items = await api("/api/tickets");

  $("ticketCount").textContent = items.length;

  $("ticketList").innerHTML = items.map(t => `
    <p>
      طلب #${t.id} — ${esc(t.status)} — ${esc(t.issue)}
    </p>
  `).join("") || "<p>لا توجد طلبات صيانة.</p>";
}

function esc(v) {
  return String(v ?? "").replace(/[&<>"']/g, c => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;"
  }[c]));
}

if (token) {
  loadWorkspace();
}