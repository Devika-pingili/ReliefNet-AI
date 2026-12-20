# ReliefNet AI – Winter Relief Network

**ReliefNet AI** is an intelligent disaster and winter-relief management platform that connects relief inventory, shelter requests, collection points, and volunteer deliveries through a unified operational dashboard.

It helps relief coordinators prioritize urgent requests, identify suitable collection points, manage deliveries, and explore demand forecasts using historical request data.

**Built with:** React, Vite, Python, FastAPI, SQLite, Scikit-learn, and AWS SAM (local Lambda emulation).

## Problem Statement

During severe winter conditions and disasters, relief organizations face several operational challenges:

- Fragmented visibility into available relief inventory.
- Delays in prioritizing urgent shelter requests.
- Inefficient matching between shelters and collection points.
- Manual volunteer and delivery coordination.
- Difficulty anticipating future demand with limited historical information.

## Our Solution

ReliefNet AI provides a centralized platform that connects shelters, inventory, collection points, and volunteers.

Its allocation intelligence evaluates pending requests based on urgency and stock availability, while its experimental forecasting module analyzes historical demand to support better planning.

## Key Features

### 1. Inventory Management
- Centralized inventory overview.
- Multiple collection-point management.
- Stock addition and tracking.
- Low-stock and critical-shortage alerts.

### 2. Intelligent Shelter Request Management
- Create, update, and cancel shelter requests.
- Categorize requests by urgency: Critical, High, Normal, and Low.
- Automatically prioritize pending requests.
- Match requests with collection points based on item availability.

### 3. AI Allocation Intelligence
- Python-based AWS Lambda recommendation engine.
- Local Lambda execution through AWS SAM.
- Priority-based request processing.
- Stock availability and geographic-distance scoring when coordinates are available.
- Stock-only scoring when location information is unavailable.
- Simulated stock reservations prevent recommendations from repeatedly using the same available stock.
- Recommendations do not modify actual inventory.

### 4. Volunteer and Delivery Management
- Volunteer registration through delivery claims.
- Delivery claim and completion workflows.
- Duplicate and concurrent claim protection.
- Volunteer delivery statistics.

### 5. AI Demand Forecasting
- Random Forest regression-based demand forecasting.
- Seven-day demand prediction.
- Historical request analysis.
- Forecast readiness indicators.
- Requires at least 21 calendar days of history and 5 days containing requests per item.
- Reports insufficient history rather than generating unsupported predictions.

## Technology Stack

| Layer | Technology |
|---|---|
| Frontend | React, Vite |
| Styling | Tailwind CSS |
| Backend | Python, FastAPI |
| Database | SQLite |
| Machine Learning | Scikit-learn, Random Forest |
| Serverless Recommendation Engine | AWS Lambda |
| Local AWS Emulation | AWS SAM CLI |
| API Integration | REST API |
| API Documentation | Swagger / OpenAPI |
| Testing | Pytest |

## System Architecture

```mermaid
flowchart TD
    A[React + Vite Dashboard] -->|REST API| B[FastAPI Backend]
    B --> C[(SQLite Database)]
    B --> D[Random Forest Forecasting]
    B -->|HTTP Request| E[AWS SAM Local API]
    E --> F[Lambda Allocation Engine]
    F -->|Recommendations| B
    B -->|Dashboard Data| A
```

**AWS implementation status:** The Lambda recommendation engine and API integration are implemented and tested locally using AWS SAM. Cloud deployment to AWS is not currently performed.

## Project Setup

### Prerequisites

- Python 3.13
- Node.js and npm
- Docker Desktop
- AWS SAM CLI (for local allocation intelligence)

### 1. Clone the repository

```powershell
git clone https://github.com/Devika-pingili/ReliefNet-AI.git
cd ReliefNet-AI
```

### 2. Start the FastAPI backend

```powershell
cd backend

python -m venv venv
.\venv\Scripts\Activate.ps1

python -m pip install -r requirements.txt

uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

API documentation:

http://127.0.0.1:8000/docs

### 3. Start the AWS SAM local API

Open another terminal from the project root.

```powershell
sam build --template-file .\aws\template.yaml

sam local start-api --template-file .\aws\template.yaml --region ap-south-1 --host 127.0.0.1 --port 3001
```

The local Lambda recommendation endpoint is:

`http://127.0.0.1:3001/recommendations`

Keep this terminal running while using the allocation intelligence feature.

### 4. Start the React frontend

Open another terminal:

```powershell
cd frontend

npm install
npm run dev
```

Dashboard:

http://localhost:5173

## Run Automated Tests

From the backend directory with the virtual environment activated:

```powershell
python -m pytest -v
```

**Latest verification: 25 tests passed.**

The test suite covers API endpoints, inventory management, shelter requests, allocation validation, delivery workflows, concurrent volunteer claims, and inventory statistics.

## Production Build Verification

From the frontend directory:

```powershell
npm run build
```

**Latest verification:** Vite production build completed successfully.

## Demo Workflow

1. Open the ReliefNet AI dashboard.
2. Review inventory and collection-point availability.
3. Create a shelter request.
4. Inspect the urgency-based priority queue.
5. Review AI allocation recommendations.
6. Allocate available inventory through the operational workflow.
7. Claim and complete a delivery as a volunteer.
8. Review updated inventory and volunteer statistics.
9. Explore the seven-day demand forecasting dashboard.

## Current Limitations

- Authentication and role-based access control are not implemented.
- Forecasting requires sufficient historical request data.
- SQLite is used for local demonstration and is not configured for distributed production workloads.
- Lambda is currently executed locally through AWS SAM rather than deployed to AWS.
- Geographic matching requires valid shelter and collection-point coordinates.

## Future Enhancements

- AWS cloud deployment.
- Amazon Cognito authentication and role-based access.
- Amazon RDS for PostgreSQL.
- AWS Amplify frontend hosting.
- SMS and email notifications.
- Expanded multilingual support for relief coordination.
- Improved forecasting with larger real-world datasets.

## Project Status

ReliefNet AI currently includes a working React frontend, FastAPI backend, SQLite database, machine-learning forecasting module, and locally emulated AWS Lambda allocation intelligence.

- Backend automated tests: **25/25 passed**
- Frontend production build: **Successful**
- Local AWS SAM Lambda integration: **Tested successfully**

**ReliefNet AI – Connecting resources, volunteers, and communities when they need help most.**

---

## Free Cloud Deployment (Render + Vercel)

### 1. Backend on Render (Free Tier)
1. Push this repository to GitHub.
2. In Render, create a **New Blueprint** (uses `render.yaml`) or a **New Web Service** pointing to `backend/`:
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `uvicorn main:app --host 0.0.0.0 --port $PORT`
3. Set environment variables on Render:
   - `FRONTEND_URL`: Your deployed Vercel URL (e.g. `https://reliefnet-ai.vercel.app`)
   - `RELIEFNET_DB_PATH`: `/tmp/reliefnet.db` (or omit to use the default local path)

> **SQLite Persistence Limitation**: Render's free tier uses an ephemeral filesystem. Any data written to SQLite (`reliefnet.db`) will reset when the service restarts or redeploys.

### 2. Frontend on Vercel (Free Tier)
1. Import this repository in Vercel and set the **Root Directory** to `frontend`.
2. Set the environment variable:
   - `VITE_API_URL`: Your deployed Render backend URL (e.g. `https://reliefnet-ai-backend.onrender.com`)
3. Deploy.

### 3. Optional Local AWS SAM Lambda Service
- The Allocation Intelligence panel can optionally connect to a local AWS SAM Lambda service (`127.0.0.1:3001`) during local development.
- In cloud deployments without a configured Lambda endpoint, the dashboard handles the unavailable service gracefully without crashing.
