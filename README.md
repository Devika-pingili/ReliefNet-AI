# ReliefNet AI - Winter Relief Network

**ReliefNet AI** is a disaster and winter-relief management platform that connects inventory, shelter requests, collection points, and volunteer deliveries through one operational dashboard.

Built with React, Vite, Python, FastAPI, SQLite, and Scikit-learn.

## Problem

During severe winter weather and disasters, relief organizations can face:
- Fragmented inventory visibility.
- Delays in prioritizing urgent shelter requests.
- Manual volunteer coordination and duplicate delivery claims.
- Insufficient historical data for reliable demand forecasting.

## Solution

ReliefNet AI provides:
- Centralized inventory tracking for blankets, winter jackets, and sweaters.
- Urgency-based shelter request prioritization.
- Collection-point matching and stock allocation.
- Volunteer delivery claim and completion workflows.
- Experimental machine-learning demand forecasting.

## Features

### Implemented
- Inventory overview and collection-point stock tracking.
- Low-stock and critical-stock alerts.
- Collection-point creation and stock management.
- Shelter request creation, editing, cancellation, and prioritization.
- Inventory matching and atomic allocation.
- Volunteer delivery claims with concurrency protection.
- Delivery completion validation.
- Experimental Random Forest demand forecasting.
- Interactive Swagger API documentation.

### Planned
- Authentication and role-based access control.
- SMS and email notifications.
- AWS cloud deployment.

## Technology Stack

| Layer | Technology |
|---|---|
| Frontend | React, Vite |
| Backend | Python, FastAPI |
| Database | SQLite |
| Machine Learning | Scikit-learn, Random Forest |
| API Documentation | Swagger / OpenAPI |
| Testing | Pytest |

## Architecture

```mermaid
flowchart TD
    A[React + Vite Dashboard] -->|REST API| B[FastAPI Backend]
    B --> C[(SQLite Database)]
    B --> D[Random Forest Forecasting]
```

## Run Locally

### Prerequisites
- Python 3.13
- Node.js and npm

### Backend

```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

API documentation: http://127.0.0.1:8000/docs

### Frontend

Open another terminal:

```powershell
cd frontend
npm install
npm run dev
```

Dashboard: http://localhost:5173

## Run Tests

From the backend directory with its virtual environment activated:

```powershell
python -m pytest -v
```

The current automated test suite contains 25 tests.

## Demo Workflow

1. Inspect inventory and collection-point stock.
2. Create a shelter request.
3. Review request priority and matching collection points.
4. Allocate available inventory.
5. Claim the generated delivery as a volunteer.
6. Complete the delivery.
7. Verify updated inventory and volunteer statistics.

## Known Limitations

- The current prototype does not implement authentication.
- Forecasting requires at least 21 calendar days of history and 5 days containing requests per item. Otherwise, it reports insufficient history.
- SQLite is currently used for local, single-node demonstration purposes.
- AWS services have not yet been integrated or deployed.

## AWS Deployment - Future Architecture

The following is a proposed architecture, not an implemented integration:

- **AWS Amplify:** Frontend hosting.
- **AWS Lambda + API Gateway:** Serverless backend option.
- **Amazon RDS for PostgreSQL:** Managed production database.
- **Amazon Cognito:** Authentication and role management.

## Project Status

The local application has passed its current 25-test backend suite and a successful Vite production build.

AWS integration and cloud deployment remain future work.
