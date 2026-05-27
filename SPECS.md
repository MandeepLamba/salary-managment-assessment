# Salary Management System — Technical Specifications

> **Version:** 0.1.0  
> **Last updated:** 2026-05-27  
> **Stack:** FastAPI · SQLAlchemy 2 · PostgreSQL · Pydantic v2 · React 18 · Chakra UI 2 · Recharts

---

## Table of Contents

1. [Data Models](#1-data-models)
2. [API Endpoints](#2-api-endpoints)
3. [Business Rules](#3-business-rules)
4. [Insight Metrics](#4-insight-metrics)
5. [Frontend Page Specs](#5-frontend-page-specs)
6. [Performance Requirements](#6-performance-requirements)

---

## 1. Data Models

### 1.1 `departments`

| Column        | Type                     | Constraints                          | Notes                          |
|---------------|--------------------------|--------------------------------------|--------------------------------|
| `id`          | `INTEGER`                | PK, auto-increment, not null         |                                |
| `name`        | `VARCHAR(120)`           | not null, unique                     | case-sensitive unique          |
| `description` | `TEXT`                   | nullable                             |                                |
| `created_at`  | `TIMESTAMPTZ`            | not null, default `now()`            | server-side default            |
| `updated_at`  | `TIMESTAMPTZ`            | not null, default `now()`, on-update | updated by app layer           |

**Indexes:**
- PK on `id`
- Unique index on `name`

---

### 1.2 `employees`

| Column            | Type                                                    | Constraints                            | Notes                                          |
|-------------------|---------------------------------------------------------|----------------------------------------|------------------------------------------------|
| `id`              | `INTEGER`                                               | PK, auto-increment, not null           |                                                |
| `first_name`      | `VARCHAR(80)`                                           | not null                               |                                                |
| `last_name`       | `VARCHAR(80)`                                           | not null                               |                                                |
| `email`           | `VARCHAR(254)`                                          | not null, unique, indexed              | RFC 5321 max length                            |
| `job_title`       | `VARCHAR(120)`                                          | not null                               |                                                |
| `country`         | `VARCHAR(80)`                                           | not null                               | full country name, e.g. "United States"        |
| `employment_type` | `ENUM('full_time','part_time','contract','intern')`     | not null                               |                                                |
| `department_id`   | `INTEGER`                                               | FK → departments.id RESTRICT, not null | cannot delete dept with employees              |
| `hire_date`       | `DATE`                                                  | not null                               |                                                |
| `is_active`       | `BOOLEAN`                                               | not null, default `true`               | soft-delete flag                               |
| `current_salary`  | `NUMERIC(14,2)`                                         | not null, check > 0                    | denormalised for fast reads; mirrored in log   |
| `currency`        | `CHAR(3)`                                               | not null, default `'USD'`              | ISO 4217                                       |
| `created_at`      | `TIMESTAMPTZ`                                           | not null, default `now()`              |                                                |
| `updated_at`      | `TIMESTAMPTZ`                                           | not null, default `now()`, on-update   |                                                |

**Indexes:**
- PK on `id`
- Unique index on `email`
- Single-column index on `department_id`
- **Composite** `ix_employees_country_job_title` on `(country, job_title)` — supports insight GROUP BY
- **Composite** `ix_employees_department_active` on `(department_id, is_active)` — supports headcount queries
- **Composite** `ix_employees_country_active` on `(country, is_active)` — supports country stats

---

### 1.3 `salary_history`

Append-only log. **No UPDATE or DELETE** operations are permitted on this table.

| Column          | Type                                                                                            | Constraints                               | Notes                                  |
|-----------------|-------------------------------------------------------------------------------------------------|-------------------------------------------|----------------------------------------|
| `id`            | `BIGINT`                                                                                        | PK, auto-increment, not null              |                                        |
| `employee_id`   | `INTEGER`                                                                                       | FK → employees.id CASCADE, not null, idx  | cascade delete if employee hard-deleted|
| `salary`        | `NUMERIC(14,2)`                                                                                 | not null, check > 0                       |                                        |
| `currency`      | `CHAR(3)`                                                                                       | not null, default `'USD'`                 | ISO 4217                               |
| `effective_date`| `DATE`                                                                                          | not null                                  | when the new salary took effect        |
| `reason`        | `ENUM('initial','annual_review','promotion','market_adjustment','correction','other')`          | not null                                  |                                        |
| `notes`         | `TEXT`                                                                                          | nullable, max 500 chars                   | optional human explanation             |
| `recorded_at`   | `TIMESTAMPTZ`                                                                                   | not null, default `now()`                 | wall-clock timestamp of the write      |

**Indexes:**
- PK on `id`
- Single-column index on `employee_id`
- **Composite** `ix_salary_history_employee_date` on `(employee_id, effective_date)` — supports time-series queries

---

## 2. API Endpoints

Base path: `/api/v1`  
All endpoints return `application/json`.  
All list endpoints are paginated (see §6).

### 2.1 Health

| Method | Path      | Description          |
|--------|-----------|----------------------|
| GET    | `/health` | Liveness / readiness |

**Response 200:**
```json
{ "status": "ok", "version": "0.1.0" }
```

---

### 2.2 Employees `/employees`

#### `GET /employees` — List employees

| Query param      | Type    | Default | Description                                              |
|------------------|---------|---------|----------------------------------------------------------|
| `page`           | int ≥ 1 | 1       |                                                          |
| `page_size`      | int 1–100 | 20   |                                                          |
| `search`         | string  | —       | ILIKE on first_name, last_name, email, job_title         |
| `department_id`  | int     | —       | Filter by department                                     |
| `country`        | string  | —       | Filter by country                                        |
| `employment_type`| string  | —       | `full_time \| part_time \| contract \| intern`           |
| `is_active`      | bool    | —       | If omitted, returns both active and inactive             |

**Response 200:**
```json
{
  "items": [ /* EmployeeResponse[] */ ],
  "total": 42,
  "page": 1,
  "page_size": 20,
  "pages": 3
}
```

---

#### `POST /employees` — Create employee

**Request body:** `EmployeeCreate`
```json
{
  "first_name": "Jane",
  "last_name": "Doe",
  "email": "jane.doe@acme.com",
  "job_title": "Senior Engineer",
  "country": "USA",
  "employment_type": "full_time",
  "department_id": 1,
  "hire_date": "2024-06-01",
  "current_salary": 110000.00,
  "currency": "USD"
}
```

**Responses:**
| Code | Meaning                              |
|------|--------------------------------------|
| 201  | Created — returns `EmployeeResponse` |
| 409  | email already in use                 |
| 404  | department_id not found              |
| 422  | Validation error (salary ≤ 0, etc.)  |

---

#### `GET /employees/{id}` — Get employee

**Response 200:** `EmployeeDetailResponse` (includes `salary_history[]`)  
**Response 404:** employee not found

---

#### `PATCH /employees/{id}` — Partial update

**Request body:** `EmployeeUpdate` (all fields optional)  
*Salary changes must use `/salary` endpoint.*

**Responses:**
| Code | Meaning                   |
|------|---------------------------|
| 200  | Updated `EmployeeResponse`|
| 404  | Not found                 |
| 409  | Duplicate email           |
| 422  | Validation error          |

---

#### `DELETE /employees/{id}` — Soft-delete

Sets `is_active = false`. Employee record is retained.

**Responses:** 204 success · 404 not found

---

#### `PATCH /employees/{id}/salary` — Update salary

**Request body:** `SalaryUpdateRequest`
```json
{
  "new_salary": 120000.00,
  "currency": "USD",
  "effective_date": "2025-01-01",
  "reason": "annual_review",
  "notes": "Annual performance review"
}
```

Updates `employees.current_salary` **and** appends a `salary_history` row atomically.

**Responses:**
| Code | Meaning                        |
|------|--------------------------------|
| 200  | `SalaryHistoryResponse`        |
| 404  | Employee not found             |
| 422  | new_salary ≤ 0                 |

---

#### `GET /employees/{id}/salary-history` — Salary history

**Response 200:** `SalaryHistoryResponse[]` ordered by `effective_date DESC`  
**Response 404:** employee not found

---

### 2.3 Departments `/departments`

#### `GET /departments` — List departments

| Query param | Type    | Default | Description                          |
|-------------|---------|---------|--------------------------------------|
| `page`      | int ≥ 1 | 1       |                                      |
| `page_size` | int 1–100 | 20   |                                      |
| `search`    | string  | —       | ILIKE on name                        |

**Response 200:** `PaginatedResponse[DepartmentWithHeadcount]`  
Each item includes `headcount` (active employees) and `total_payroll`.

---

#### `POST /departments` — Create

**Request body:** `DepartmentCreate` `{ "name": "Finance", "description": "..." }`

**Responses:** 201 success · 409 duplicate name · 422 validation

---

#### `GET /departments/{id}` — Get

**Response 200:** `DepartmentWithHeadcount` · 404 not found

---

#### `PATCH /departments/{id}` — Partial update

**Responses:** 200 success · 404 not found · 409 duplicate name

---

#### `DELETE /departments/{id}` — Hard-delete

**Responses:** 204 success · 404 not found · 409 active employees assigned

---

### 2.4 Insights `/insights`

All insight queries filter to `is_active = true` employees unless stated otherwise.

#### `GET /insights/summary` — Full dashboard payload
Returns all metrics in one request to minimise round-trips.

**Response 200:** `InsightsSummary`
```json
{
  "org_kpis": { ... },
  "by_country": [ ... ],
  "by_job_title_country": [ ... ],
  "salary_bands": [ ... ],
  "department_payroll": [ ... ]
}
```

---

#### `GET /insights/kpis` — Org-level KPIs

**Response 200:**
```json
{
  "total_employees": 150,
  "active_employees": 142,
  "total_annual_payroll": 14250000.00,
  "avg_salary": 100352.11,
  "median_salary": 95000.00,
  "highest_salary": 250000.00,
  "lowest_salary": 35000.00,
  "num_departments": 6,
  "num_countries": 4
}
```

---

#### `GET /insights/by-country` — Salary stats per country

**Response 200:** `CountrySalaryStats[]`
```json
[
  {
    "country": "USA",
    "count": 80,
    "min_salary": 50000,
    "max_salary": 250000,
    "avg_salary": 115000,
    "median_salary": 110000,
    "p25_salary": 85000,
    "p75_salary": 145000
  }
]
```

---

#### `GET /insights/by-job-title` — Avg salary per job title per country

| Query param | Type   | Description          |
|-------------|--------|----------------------|
| `country`   | string | Filter to one country|

**Response 200:** `JobTitleCountrySalary[]`

---

#### `GET /insights/salary-bands` — Salary distribution histogram

| Query param   | Type  | Default | Description                         |
|---------------|-------|---------|-------------------------------------|
| `band_size`   | float | 25000   | Width of each histogram bucket      |
| `country`     | string| —       | Optional filter                     |
| `department_id`| int  | —       | Optional filter                     |

**Response 200:** `SalaryBandBucket[]`
```json
[
  {
    "band_label": "75k–100k",
    "lower_bound": 75000,
    "upper_bound": 100000,
    "count": 35,
    "percentage": 24.65
  }
]
```

---

#### `GET /insights/department-payroll` — Payroll per department

**Response 200:** `DepartmentPayroll[]` ordered by `total_payroll DESC`

---

## 3. Business Rules

### 3.1 Employees

| Rule | Enforcement |
|------|-------------|
| `email` must be globally unique | DB unique constraint + 409 HTTP error |
| `current_salary` must be > 0 | Pydantic validator + DB check constraint |
| `department_id` must reference an existing department | FK constraint + 404 if not found |
| Every salary change (including creation) **must** record a `salary_history` row | Application layer — both writes in one DB transaction |
| Deleting an employee is a **soft-delete** (`is_active = false`) | Route uses PATCH semantics under the hood |
| Salary history is **append-only** — no UPDATE or DELETE on `salary_history` | Application convention; no cascade deletes except if employee is hard-deleted |
| `effective_date` on a salary change should not be far in the future | Validated: effective_date ≤ today + 30 days |

### 3.2 Departments

| Rule | Enforcement |
|------|-------------|
| `name` must be unique | DB unique constraint + 409 HTTP error |
| A department with active employees cannot be deleted | Application check → 409 |
| Deleting a department is a **hard-delete** | Only permitted when headcount = 0 |

### 3.3 Salary History

| Rule | Enforcement |
|------|-------------|
| Every row is immutable after insert | No UPDATE/DELETE routes exposed |
| `salary` must be > 0 | Pydantic + DB check |
| `reason` must be one of the defined enum values | Pydantic + DB enum |
| Creation record: first row always has `reason = 'initial'` | Application layer in `create_employee` |

---

## 4. Insight Metrics

### 4.1 Per-Country Salary Statistics

Computed for each country with ≥ 1 active employee:

| Metric          | Formula                                      |
|-----------------|----------------------------------------------|
| `count`         | `COUNT(*)`                                   |
| `min_salary`    | `MIN(current_salary)`                        |
| `max_salary`    | `MAX(current_salary)`                        |
| `avg_salary`    | `AVG(current_salary)`                        |
| `median_salary` | `PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY current_salary)` |
| `p25_salary`    | `PERCENTILE_CONT(0.25) WITHIN GROUP (...)`   |
| `p75_salary`    | `PERCENTILE_CONT(0.75) WITHIN GROUP (...)`   |

> **SQLite fallback (tests):** percentiles computed in Python after fetching all salary values (sorted list).

### 4.2 Average Salary per Job Title per Country

```sql
SELECT job_title, country, AVG(current_salary) AS avg_salary, COUNT(*) AS count
FROM employees
WHERE is_active = true
GROUP BY job_title, country
ORDER BY country, avg_salary DESC;
```

### 4.3 Salary Band Distribution

1. Determine `min_salary` and `max_salary` across filtered cohort.
2. Create bands of width `band_size` from floor(min/band_size)*band_size upward.
3. Count employees per band.
4. Compute `percentage = count / total * 100` (rounded to 2 dp).
5. Label format: `"75k–100k"` (divide by 1000, append 'k').

### 4.4 Department Payroll Totals

```sql
SELECT d.id, d.name,
       COUNT(e.id) AS headcount,
       SUM(e.current_salary) AS total_payroll,
       AVG(e.current_salary) AS avg_salary
FROM departments d
JOIN employees e ON e.department_id = d.id AND e.is_active = true
GROUP BY d.id, d.name
ORDER BY total_payroll DESC;
```

### 4.5 Org-Level KPIs

| KPI                   | Query                                                                |
|-----------------------|----------------------------------------------------------------------|
| `total_employees`     | `COUNT(*) FROM employees`                                            |
| `active_employees`    | `COUNT(*) FROM employees WHERE is_active = true`                     |
| `total_annual_payroll`| `SUM(current_salary) FROM employees WHERE is_active = true`          |
| `avg_salary`          | `AVG(current_salary) FROM employees WHERE is_active = true`          |
| `median_salary`       | percentile_cont(0.5) — see §4.1 note                                 |
| `highest_salary`      | `MAX(current_salary) FROM employees WHERE is_active = true`          |
| `lowest_salary`       | `MIN(current_salary) FROM employees WHERE is_active = true`          |
| `num_departments`     | `COUNT(DISTINCT department_id) FROM employees WHERE is_active = true`|
| `num_countries`       | `COUNT(DISTINCT country) FROM employees WHERE is_active = true`      |

---

## 5. Frontend Page Specs

### 5.1 Layout

```
┌──────────────────────────────────────────────────────────┐
│  Salary Management         [Employees]  [Insights]        │
├──────────────────────────────────────────────────────────┤
│                       <page content>                      │
└──────────────────────────────────────────────────────────┘
```

- Chakra UI `Flex`-based top navigation bar
- Two primary routes: `/employees` (default) and `/insights`
- Responsive: sidebar collapses to hamburger on mobile

---

### 5.2 Employees Page (`/employees`)

#### 5.2.1 Header Row
- Page title "Employees"
- `[+ Add Employee]` button → opens `EmployeeFormModal`

#### 5.2.2 Filter / Search Bar
- **Search input** — debounced 300 ms, queries `?search=`
- **Country select** — dropdown of distinct countries from API
- **Department select** — dropdown populated from `/departments`
- **Employment Type select** — `Full Time | Part Time | Contract | Intern`
- **Status toggle** — `All | Active | Inactive`
- `[Clear filters]` link

#### 5.2.3 Employee Table

| Column           | Sortable | Notes                                          |
|------------------|----------|------------------------------------------------|
| Name             | ✓        | `first_name last_name`; links to detail drawer |
| Email            | ✓        |                                                |
| Department       | ✓        |                                                |
| Job Title        | ✓        |                                                |
| Country          | ✓        |                                                |
| Employment Type  | —        | Badge                                          |
| Salary           | ✓        | Formatted with currency symbol                 |
| Status           | —        | `Active` / `Inactive` badge                    |
| Actions          | —        | Edit ✏ · Update Salary 💲 · Deactivate 🗑      |

- Pagination controls: `← Previous  Page X of Y  Next →`
- Row click → opens `EmployeeDetailDrawer`

#### 5.2.4 EmployeeFormModal

Used for both Create and Edit.

Fields:
- First Name (required)
- Last Name (required)
- Email (required, format-validated)
- Job Title (required)
- Country (required)
- Employment Type (select, required)
- Department (select, required)
- Hire Date (date picker, required)
- Current Salary (number, required, > 0) — **only shown on Create**
- Currency (select: USD | EUR | GBP | CAD | AUD)

Actions: `[Cancel]` `[Save]`

#### 5.2.5 SalaryUpdateModal

Triggered by "Update Salary" action button.

Fields:
- New Salary (number, required, > 0)
- Currency (select)
- Effective Date (date picker, required)
- Reason (select of enum values)
- Notes (textarea, optional)

Actions: `[Cancel]` `[Update Salary]`

#### 5.2.6 EmployeeDetailDrawer

Slide-in from right. Contains:
- Employee info header (name, title, department, status badge)
- Current salary with currency
- **Salary History** tab: table of `effective_date | salary | reason | notes`
- **Edit** button → opens `EmployeeFormModal`

---

### 5.3 Insights Page (`/insights`)

#### 5.3.1 KPI Cards Row (top of page)

6 cards displayed in a responsive `SimpleGrid`:

| Card                 | Value field              | Icon  |
|----------------------|--------------------------|-------|
| Active Employees     | `active_employees`       | 👥    |
| Avg Salary           | `avg_salary`             | 💰    |
| Median Salary        | `median_salary`          | 📊    |
| Total Payroll        | `total_annual_payroll`   | 🏦    |
| Countries            | `num_countries`          | 🌍    |
| Departments          | `num_departments`        | 🏢    |

#### 5.3.2 Charts Section

**Chart 1 — Average Salary by Country (Bar Chart)**
- X-axis: country name
- Y-axis: avg_salary
- Recharts `BarChart` with tooltip showing count + avg

**Chart 2 — Salary Band Distribution (Bar/Histogram Chart)**
- X-axis: band_label
- Y-axis: count (primary) + percentage line (secondary axis)
- Recharts `ComposedChart` (Bar + Line)
- Filter controls: Country select · Department select · Band Size input

**Chart 3 — Department Payroll (Horizontal Bar Chart)**
- Y-axis: department name
- X-axis: total_payroll
- Sorted descending; tooltip shows headcount + avg_salary

**Chart 4 — Salary Distribution by Job Title/Country (Table + optional chart)**
- Tabular form: columns `Job Title | Country | Avg Salary | Count`
- Filter: Country dropdown
- Sortable columns

#### 5.3.3 Salary Stats by Country (Detail Table)

| Column         | Description                      |
|----------------|----------------------------------|
| Country        |                                  |
| Employees      | count                            |
| Min Salary     |                                  |
| P25            |                                  |
| Median         |                                  |
| Avg Salary     |                                  |
| P75            |                                  |
| Max Salary     |                                  |

---

## 6. Performance Requirements

### 6.1 Pagination

- **All list endpoints** (`/employees`, `/departments`) are paginated.
- Default `page_size = 20`; max `page_size = 100`.
- Response always includes `total`, `page`, `page_size`, `pages`.
- Implemented with SQLAlchemy `.offset()` + `.limit()` for predictable performance.

### 6.2 Database Indexes

All indexes are declared in `models.py` using `Index()` — see §1 for the full list. Summary:

| Index name                         | Table            | Columns                        | Purpose                          |
|------------------------------------|------------------|--------------------------------|----------------------------------|
| PK indexes                         | all              | `id`                           | primary key lookup               |
| `ix_employees_email`               | employees        | `email`                        | unique login / search            |
| `ix_employees_department_id`       | employees        | `department_id`                | FK join                          |
| `ix_employees_country_job_title`   | employees        | `(country, job_title)`         | insight GROUP BY                 |
| `ix_employees_department_active`   | employees        | `(department_id, is_active)`   | headcount query                  |
| `ix_employees_country_active`      | employees        | `(country, is_active)`         | country stats filter             |
| `ix_salary_history_employee_date`  | salary_history   | `(employee_id, effective_date)`| time-series per employee         |

### 6.3 Search Debounce

- Frontend search input is **debounced at 300 ms** before firing the API request.
- Implementation: custom `useDebounce` hook in `frontend/src/hooks/useDebounce.js`.

### 6.4 API Response Targets

| Endpoint                  | Target p95 latency |
|---------------------------|--------------------|
| `GET /employees` (page 1) | < 150 ms           |
| `GET /insights/summary`   | < 500 ms           |
| `POST /employees`         | < 200 ms           |
| `PATCH /employees/{id}/salary` | < 200 ms      |

### 6.5 Frontend Bundle

- Code-split by route (`React.lazy` + `Suspense`)
- Recharts imported only on Insights page chunk
- Axios instance configured with `baseURL` from `REACT_APP_API_BASE_URL`

---

*End of specifications.*
