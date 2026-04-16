# Pharmacy Management System — Implementation Plan

## Context

Dr. Nahla Hamid Shabl's pharmacy needs a digital system to replace manual operations for inventory tracking, sales processing, prescription handling, supplier coordination, and reporting. The SRS defines 8 functional requirements across 3 user roles (Administrator, Pharmacist, Cashier) with 5 concurrent users.

**Tech Stack:** Django + Django REST Framework | React + Vite | MySQL

---

## 1. Project Structure

```
pharmacy/
├── backend/
│   ├── manage.py
│   ├── requirements.txt
│   ├── pharmacy_project/          # Django project settings
│   │   ├── settings.py
│   │   ├── urls.py
│   │   └── wsgi.py
│   ├── accounts/                  # Auth & RBAC (US-01, US-08)
│   │   ├── models.py             # Custom User model with roles
│   │   ├── serializers.py
│   │   ├── views.py
│   │   ├── permissions.py        # Role-based permission classes
│   │   └── urls.py
│   ├── medicines/                 # Medicine & Expiry (US-02, US-03)
│   │   ├── models.py             # Medicine model
│   │   ├── serializers.py
│   │   ├── views.py
│   │   ├── filters.py            # Search by name/barcode/supplier
│   │   └── urls.py
│   ├── customers/                 # Customer tracking
│   │   ├── models.py             # Customer model (name, phone)
│   │   ├── serializers.py
│   │   ├── views.py              # Customer search + last order lookup
│   │   └── urls.py
│   ├── sales/                     # Sales & Returns (US-04, US-05)
│   │   ├── models.py             # Invoice, InvoiceItem, Return
│   │   ├── serializers.py
│   │   ├── views.py
│   │   └── urls.py
│   ├── suppliers/                 # Supplier Management (US-06)
│   │   ├── models.py
│   │   ├── serializers.py
│   │   ├── views.py
│   │   └── urls.py
│   └── reports/                   # Reporting & Analytics (US-07)
│       ├── views.py              # 7 report endpoints
│       └── urls.py
├── frontend/
│   ├── package.json
│   ├── vite.config.js
│   ├── src/
│   │   ├── main.jsx
│   │   ├── App.jsx
│   │   ├── api/                  # Axios API service layer
│   │   │   └── axios.js
│   │   ├── context/              # Auth context
│   │   │   └── AuthContext.jsx
│   │   ├── components/           # Shared components
│   │   │   ├── Layout.jsx
│   │   │   ├── Sidebar.jsx
│   │   │   ├── ProtectedRoute.jsx
│   │   │   └── ...
│   │   └── pages/
│   │       ├── Login.jsx
│   │       ├── Dashboard.jsx
│   │       ├── medicines/
│   │       ├── sales/
│   │       ├── returns/
│   │       ├── customers/
│   │       ├── suppliers/
│   │       └── reports/
│   └── public/
└── README.md
```

---

## 2. Database Schema

### `accounts_user` (extends AbstractUser)
| Column       | Type         | Notes                              |
|--------------|--------------|------------------------------------|
| id           | INT PK       | Auto-increment                     |
| username     | VARCHAR(150) | Unique                             |
| password     | VARCHAR(128) | Hashed by Django                   |
| email        | VARCHAR(254) |                                    |
| first_name   | VARCHAR(150) |                                    |
| last_name    | VARCHAR(150) |                                    |
| role         | VARCHAR(20)  | ENUM: admin, pharmacist, cashier   |
| is_active    | BOOLEAN      | Default True                       |

### `suppliers_supplier`
| Column       | Type         | Notes          |
|--------------|--------------|----------------|
| id           | INT PK       | Auto-increment |
| name         | VARCHAR(255) | Required       |
| phone        | VARCHAR(20)  |                |
| address      | TEXT         |                |
| email        | VARCHAR(254) |                |
| created_at   | DATETIME     | Auto           |

### `medicines_medicine`
| Column         | Type          | Notes                                    |
|----------------|---------------|------------------------------------------|
| id             | INT PK        | Auto-increment                           |
| name           | VARCHAR(255)  | Required                                 |
| type           | VARCHAR(20)   | ENUM: tablet, syrup, capsule, injection  |
| quantity       | INT           | >= 0                                     |
| purchase_price | DECIMAL(10,2) |                                          |
| selling_price  | DECIMAL(10,2) |                                          |
| expiry_date    | DATE          |                                          |
| supplier       | FK(Supplier)  | ON DELETE SET NULL                       |
| barcode        | VARCHAR(100)  | Unique, indexed                          |
| is_refrigerated| BOOLEAN       | Default False (for return policy)        |
| is_dairy       | BOOLEAN       | Default False (for return policy)        |
| low_stock_threshold | INT      | Default 10                               |
| created_at     | DATETIME      | Auto                                     |
| updated_at     | DATETIME      | Auto                                     |

### `customers_customer`
| Column       | Type         | Notes                              |
|--------------|--------------|------------------------------------|
| id           | INT PK       | Auto-increment                     |
| name         | VARCHAR(255) | Required                           |
| phone        | VARCHAR(20)  | Indexed, searchable                |
| created_at   | DATETIME     | Auto                               |

### `sales_invoice`
| Column         | Type          | Notes                           |
|----------------|---------------|---------------------------------|
| id             | INT PK        | Auto-increment                  |
| invoice_number | VARCHAR(50)   | Unique, auto-generated          |
| customer       | FK(Customer)  | Nullable — links to customer    |
| total_amount   | DECIMAL(10,2) |                                 |
| discount       | DECIMAL(10,2) | Default 0                       |
| final_amount   | DECIMAL(10,2) |                                 |
| payment_method | VARCHAR(20)   | ENUM: cash, instapay            |
| created_by     | FK(User)      | The cashier                     |
| created_at     | DATETIME      | Auto                            |

### `sales_invoiceitem`
| Column         | Type          | Notes               |
|----------------|---------------|----------------------|
| id             | INT PK        | Auto-increment       |
| invoice        | FK(Invoice)   | ON DELETE CASCADE    |
| medicine       | FK(Medicine)  | ON DELETE PROTECT    |
| quantity       | INT           |                      |
| unit_price     | DECIMAL(10,2) | Snapshot of selling_price |
| subtotal       | DECIMAL(10,2) | quantity * unit_price|

### `sales_return`
| Column         | Type          | Notes                          |
|----------------|---------------|--------------------------------|
| id             | INT PK        | Auto-increment                 |
| invoice        | FK(Invoice)   | Original invoice               |
| medicine       | FK(Medicine)  |                                |
| quantity       | INT           | Quantity returned              |
| reason         | TEXT          | Optional                       |
| processed_by   | FK(User)      |                                |
| created_at     | DATETIME      | Auto                           |

---

## 3. Backend API Endpoints

### Auth (`/api/auth/`)
| Method | Endpoint         | Description              | Roles     |
|--------|------------------|--------------------------|-----------|
| POST   | `/login/`        | Login, return JWT tokens | All       |
| POST   | `/logout/`       | Blacklist refresh token  | All       |
| GET    | `/me/`           | Current user profile     | All       |
| POST   | `/users/`        | Create user              | Admin     |
| GET    | `/users/`        | List users               | Admin     |
| PUT    | `/users/:id/`    | Update user              | Admin     |
| DELETE | `/users/:id/`    | Deactivate user          | Admin     |

### Medicines (`/api/medicines/`)
| Method | Endpoint              | Description              | Roles              |
|--------|-----------------------|--------------------------|--------------------|
| GET    | `/`                   | List/search medicines    | Admin, Pharmacist  |
| POST   | `/`                   | Add medicine             | Admin, Pharmacist  |
| GET    | `/:id/`               | Medicine detail          | Admin, Pharmacist  |
| PUT    | `/:id/`               | Update medicine          | Admin, Pharmacist  |
| DELETE | `/:id/`               | Delete medicine          | Admin, Pharmacist  |
| GET    | `/expiring/`          | Near-expiry medicines    | Admin, Pharmacist  |
| GET    | `/low-stock/`         | Low-stock medicines      | Admin, Pharmacist  |
| GET    | `/search/?q=`         | Search by name/barcode   | All                |

### Customers (`/api/customers/`)
| Method | Endpoint              | Description                                      | Roles     |
|--------|-----------------------|--------------------------------------------------|-----------|
| GET    | `/`                   | List customers                                   | All       |
| POST   | `/`                   | Create customer (or auto-created during sale)     | All       |
| GET    | `/search/?q=`         | Search by name or phone number                   | All       |
| GET    | `/:id/last-order/`    | Get customer's most recent invoice with items     | All       |
| GET    | `/:id/orders/`        | Get full order history for a customer             | All       |

### Sales (`/api/sales/`)
| Method | Endpoint              | Description               | Roles          |
|--------|-----------------------|---------------------------|----------------|
| POST   | `/invoices/`          | Create invoice (sale)     | Cashier, Admin |
| GET    | `/invoices/`          | List/search invoices      | All            |
| GET    | `/invoices/:id/`      | Invoice detail            | All            |
| GET    | `/invoices/:id/print/`| Printable receipt         | All            |

### Returns (`/api/returns/`)
| Method | Endpoint              | Description               | Roles                    |
|--------|-----------------------|---------------------------|--------------------------|
| POST   | `/`                   | Process return            | Cashier, Pharmacist      |
| GET    | `/`                   | List returns              | Admin, Pharmacist        |

### Suppliers (`/api/suppliers/`)
| Method | Endpoint              | Description              | Roles     |
|--------|-----------------------|--------------------------|-----------|
| GET    | `/`                   | List suppliers           | Admin     |
| POST   | `/`                   | Add supplier             | Admin     |
| GET    | `/:id/`               | Supplier detail          | Admin     |
| PUT    | `/:id/`               | Update supplier          | Admin     |
| DELETE | `/:id/`               | Delete supplier          | Admin     |
| GET    | `/:id/transactions/`  | Supplier's transactions  | Admin     |

### Reports (`/api/reports/`)
| Method | Endpoint              | Description               | Roles     |
|--------|-----------------------|---------------------------|-----------|
| GET    | `/daily-sales/`       | Daily sales report        | Admin     |
| GET    | `/monthly-sales/`     | Monthly sales report      | Admin     |
| GET    | `/inventory/`         | Inventory status          | Admin     |
| GET    | `/low-stock/`         | Low-stock medicines       | Admin     |
| GET    | `/expired/`           | Expired medicines         | Admin     |
| GET    | `/profit/`            | Profit report             | Admin     |
| GET    | `/most-sold/`         | Most sold medicines       | Admin     |
| GET    | `/out-of-stock/`      | Out-of-stock medicines    | Admin     |

---

## 4. Frontend Pages

| Page                | Route                  | Role Access              |
|---------------------|------------------------|--------------------------|
| Login               | `/login`               | Public                   |
| Dashboard           | `/`                    | All (role-specific)      |
| Medicine List       | `/medicines`           | Admin, Pharmacist        |
| Add/Edit Medicine   | `/medicines/new`, `/medicines/:id/edit` | Admin, Pharmacist |
| Expiry Alerts       | `/medicines/expiring`  | Admin, Pharmacist        |
| POS / New Sale      | `/sales/new`           | Cashier, Admin           |
| Invoice History     | `/sales`               | All                      |
| Invoice Detail      | `/sales/:id`           | All                      |
| Process Return      | `/returns/new`         | Cashier, Pharmacist      |
| Return History      | `/returns`             | Admin, Pharmacist        |
| Customer Lookup     | `/customers`           | All                      |
| Customer Orders     | `/customers/:id/orders`| All                      |
| Supplier List       | `/suppliers`           | Admin                    |
| Add/Edit Supplier   | `/suppliers/new`, `/suppliers/:id/edit` | Admin          |
| Reports Dashboard   | `/reports`             | Admin                    |
| User Management     | `/users`               | Admin                    |

---

## 5. Key Implementation Details

### Authentication
- Use `djangorestframework-simplejwt` for JWT tokens
- Custom User model extending `AbstractUser` with a `role` field
- Store access token in memory, refresh token in httpOnly cookie
- Token refresh endpoint for seamless session management

### Role-Based Access Control
- Custom DRF permission classes: `IsAdmin`, `IsPharmacist`, `IsCashier`
- Combine permissions per view: e.g., `IsAdmin | IsPharmacist` for medicine views
- Frontend: `ProtectedRoute` component checks role before rendering pages
- Sidebar navigation filtered by role

### Expiry Monitoring
- On login/dashboard load, query medicines where `expiry_date <= today + 6 months`
- Display alert banner on dashboard
- Dedicated expiring medicines page with list

### Customer Tracking & Order Lookup
- `Customer` model stores name and phone number
- During sale, cashier can optionally select or create a customer
- Customer search endpoint supports partial match on both name and phone (`icontains`)
- `GET /api/customers/:id/last-order/` returns the most recent invoice (ordered by `-created_at`, limit 1) with all invoice items and medicine details
- Customer Lookup page: search bar at top, type name or phone → results list → click customer → shows their last order details (invoice number, date, items, total, payment method)

### Sales / POS
- POS page: search medicine by barcode/name, add to cart, adjust quantity
- Auto-calculate running total with optional discount field
- Optional customer field: search existing customers or create new one inline
- Select payment method (Cash/Instapay), submit creates invoice linked to customer
- Stock is decremented atomically using `F()` expressions in Django
- Prevent sale if quantity > stock (validate in serializer)
- Receipt: printable HTML page via `window.print()`

### Return Management
- Lookup original invoice by number or date
- Validate: within 14 days, not refrigerated/dairy, quantity <= sold quantity
- On approval: restore stock using `F()` expressions, create Return record

### Reporting
- Each report is a separate DRF view with queryset aggregation
- Use Django ORM `annotate()`, `aggregate()`, `values()` for SQL grouping
- Frontend: display as tables with optional export to CSV

---

## 6. Implementation Order (Sprint-Aligned)

### Sprint 1: Foundation & Authentication (Weeks 1-2)
1. Initialize Django project with MySQL config
2. Initialize React project with Vite
3. Create custom User model with role field
4. Set up JWT authentication (login/logout/refresh)
5. Build permission classes (IsAdmin, IsPharmacist, IsCashier)
6. Create User CRUD API (admin only)
7. Build React: Login page, AuthContext, ProtectedRoute, Layout/Sidebar
8. Build React: User management page (admin)
9. Seed initial admin user via Django management command

**Files to create:**
- `backend/accounts/models.py` — Custom User model
- `backend/accounts/serializers.py` — User, Login, Token serializers
- `backend/accounts/views.py` — Login, UserViewSet
- `backend/accounts/permissions.py` — Role permission classes
- `frontend/src/context/AuthContext.jsx`
- `frontend/src/components/ProtectedRoute.jsx`
- `frontend/src/components/Layout.jsx`
- `frontend/src/pages/Login.jsx`

### Sprint 2: Inventory & Expiry Management (Weeks 3-4)
1. Create Medicine model with all required fields
2. Build Medicine CRUD API with search/filter
3. Build expiry monitoring endpoint (medicines expiring within 6 months)
4. Build low-stock alert endpoint
5. Build React: Medicine list page with search bar (name/barcode/supplier)
6. Build React: Add/Edit medicine form
7. Build React: Expiry alerts page
8. Build React: Dashboard with expiry/low-stock alert banners

**Files to create:**
- `backend/medicines/models.py` — Medicine model
- `backend/medicines/serializers.py`
- `backend/medicines/views.py` — MedicineViewSet + expiry/low-stock views
- `backend/medicines/filters.py` — django-filter for search
- `frontend/src/pages/medicines/MedicineList.jsx`
- `frontend/src/pages/medicines/MedicineForm.jsx`
- `frontend/src/pages/medicines/ExpiryAlerts.jsx`
- `frontend/src/pages/Dashboard.jsx`

### Sprint 3: Sales Processing, Customers & Returns (Weeks 5-6)
1. Create Customer model (name, phone)
2. Build Customer search API (search by name or phone, get last order)
3. Create Invoice, InvoiceItem, Return models (Invoice FK to Customer)
4. Build sale creation API (atomic: create invoice + deduct stock + link customer)
5. Build invoice listing/search API
6. Build return processing API with eligibility validation
7. Build React: Customer lookup page (search by name/phone → show last order)
8. Build React: POS page (search medicine, select/create customer, checkout)
9. Build React: Invoice history with search
10. Build React: Invoice detail / printable receipt
11. Build React: Return processing page

**Files to create:**
- `backend/customers/models.py` — Customer model
- `backend/customers/serializers.py` — Customer + last order serializers
- `backend/customers/views.py` — Search + last order views
- `backend/sales/models.py` — Invoice, InvoiceItem, Return
- `backend/sales/serializers.py`
- `backend/sales/views.py`
- `frontend/src/pages/customers/CustomerLookup.jsx`
- `frontend/src/pages/customers/CustomerOrders.jsx`
- `frontend/src/pages/sales/POS.jsx`
- `frontend/src/pages/sales/InvoiceList.jsx`
- `frontend/src/pages/sales/InvoiceDetail.jsx`
- `frontend/src/pages/returns/ProcessReturn.jsx`

### Sprint 4: Supplier Management & Reporting (Weeks 7-8)
1. Create Supplier model
2. Build Supplier CRUD API
3. Build supplier transaction history endpoint
4. Build all 7 report endpoints with Django ORM aggregation
5. Build React: Supplier list, add/edit forms
6. Build React: Reports dashboard with 7 report views
7. Add CSV export to report endpoints

**Files to create:**
- `backend/suppliers/models.py`
- `backend/suppliers/serializers.py`
- `backend/suppliers/views.py`
- `backend/reports/views.py` — 7 report views
- `frontend/src/pages/suppliers/SupplierList.jsx`
- `frontend/src/pages/suppliers/SupplierForm.jsx`
- `frontend/src/pages/reports/ReportsDashboard.jsx`

### Sprint 5: Testing, Integration & Polish (Weeks 9-10)
1. Write Django unit tests for all API endpoints
2. Write Django integration tests for sales/return workflows
3. Test role-based access (ensure unauthorized access is blocked)
4. Performance testing (all transactions < 2 seconds)
5. Fix bugs and UI polish
6. Create seed data management command
7. Write deployment configuration

---

## 7. Key Dependencies

### Backend (requirements.txt)
```
django>=5.1
djangorestframework>=3.15
djangorestframework-simplejwt>=5.3
django-cors-headers>=4.3
django-filter>=24.0
mysqlclient>=2.2
python-decouple>=3.8
```

### Frontend (package.json)
```
react, react-dom, react-router-dom
axios
antd (Ant Design — tables, forms, layout components)
@ant-design/icons
```

---

## 8. Verification Plan

1. **Auth:** Login with each role, verify correct dashboard and sidebar items
2. **RBAC:** Attempt to access unauthorized endpoints — expect 403
3. **Medicines:** Add/edit/delete/search medicines, verify stock tracking
4. **Expiry:** Add a medicine expiring within 6 months, verify alert appears
5. **Sales:** Complete a full sale flow: search → add to cart → pay → receipt
6. **Stock:** After sale, verify medicine quantity decreased
7. **Returns:** Return an item within 14 days — verify stock restored
8. **Returns (rejected):** Attempt return after 14 days or for refrigerated item — expect rejection
9. **Customer Lookup:** Search customer by phone → see last order details; search by name → same result
10. **Suppliers:** Full CRUD + view transaction history
11. **Reports:** Generate each of the 7 report types, verify data accuracy
12. **Performance:** All API responses < 2 seconds
13. **Run:** `python manage.py test` for backend, manual testing for frontend
