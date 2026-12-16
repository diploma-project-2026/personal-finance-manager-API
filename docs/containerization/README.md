# Containerization

## 1. Overview

Personal Finance Manager uses Docker and Docker Compose to provide
a reproducible and isolated application environment.

The containerized architecture includes three services:

- React frontend and Spring Boot backend.
- PostgreSQL database.
- Python ML worker for receipt recognition.

The existing cloud deployment uses Render and Neon PostgreSQL.
The local Docker Compose environment is independent of the cloud
deployment and uses its own database and persistent storage.

## 2. Architecture

```mermaid
flowchart TD
    Browser[Web Browser] -->|HTTP 10000| App

    subgraph Docker Network
        App[React + Spring Boot]
        DB[(PostgreSQL 18)]
        Worker[Python ML Worker]

        App -->|JDBC| DB
        Worker -->|psycopg| DB
    end

    App -->|HTTPS| Cloudinary[Cloudinary]
    Worker -->|Downloads receipt images| Cloudinary
    DB --> Volume[(PostgreSQL Data Volume)]
    Worker --> Models[Read-only LayoutLMv3 Model Directory]
    Worker --> Cache[(ML Model Cache)]
```

The React frontend is compiled into static assets and packaged
with the Spring Boot application.

The backend communicates with PostgreSQL through JDBC.

The ML worker polls the database for uploaded receipts,
downloads receipt images, performs recognition and stores
processing results in the database.

## 3. System Requirements

### Software

- Docker Desktop or Docker Engine.
- Docker Compose.
- AMD64 Linux container support.
- Git.
- Internet access for dependencies and model downloads.

### Recommended Hardware

| Resource | Recommendation |
|---|---|
| CPU | 4 cores or more |
| Host RAM | 8 GB or more; 16 GB preferred |
| Docker memory allocation | At least 6 GiB |
| GPU | Not required |
| Disk space | At least 15 GB of available space |

Hardware recommendations are estimates based on the container
configuration and observed resource consumption. They are not
experimentally established minimum requirements.

Running only the application and PostgreSQL requires fewer
resources than running the complete ML-enabled stack.

## 4. Project Structure

```text
personal-finance-manager/
├── Dockerfile
├── .dockerignore
├── .env.example
├── docker-compose.mvp.yaml
├── docker-compose.worker.yaml
├── frontend/
│   └── pfm-frontend/
├── src/
├── ml-worker/
│   ├── Dockerfile
│   ├── .dockerignore
│   ├── requirements.txt
│   ├── app/
│   └── models/
│       └── layoutlmv3_receipts_final/
└── docs/
    └── containerization/
        └── README.md
```

The core application configuration is defined in
`docker-compose.mvp.yaml`.

The additional `docker-compose.worker.yaml` file extends
the core configuration with the ML worker.

This separation allows developers to run the application
without loading resource-intensive machine learning models.

The existing legacy MinIO Compose configuration is not
required for the containerized MVP described in this document.

## 5. Quick Start

All commands should be executed from the project root.

### 5.1. Configure Environment Variables

Linux and macOS:

```bash
cp .env.example .env
```

Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

Configure the database username and a strong local database
password in the `.env` file.

Configure valid Cloudinary credentials if receipt upload
functionality is required.

Placeholder Cloudinary values can be used for testing
the core application without external receipt storage.

Do not commit the real `.env` file.

### 5.2. Start the Core Application

```bash
docker compose -f docker-compose.mvp.yaml up -d --build
```

Open the application:

http://localhost:10000

### 5.3. Start the Complete Stack

Before starting the ML worker, make sure that the trained
LayoutLMv3 model is available at:

```text
ml-worker/models/layoutlmv3_receipts_final/
```

The model weights are not embedded into the Docker image
and must be provided separately.

Start all three services:

```bash
docker compose -f docker-compose.mvp.yaml -f docker-compose.worker.yaml up -d --build
```

The first ML worker startup may download additional
pretrained OCR models.

### 5.4. Check Container Status

```bash
docker compose -f docker-compose.mvp.yaml -f docker-compose.worker.yaml ps
```

The expected result is that all three services report
a healthy container status.

### 5.5. View Application Logs

```bash
docker compose -f docker-compose.mvp.yaml logs --tail=80 app
```

### 5.6. View ML Worker Logs

```bash
docker compose -f docker-compose.mvp.yaml -f docker-compose.worker.yaml logs -f ml-worker
```

Successful model initialization is indicated by:

```text
Receipt Worker ready.
Waiting for UPLOADED receipts...
```

### 5.7. Stop the Application

```bash
docker compose -f docker-compose.mvp.yaml -f docker-compose.worker.yaml down
```

Named volumes are preserved after stopping and removing
the containers.

Do not use the `-v` option unless the stored database data
and model caches are no longer required.

## 6. Docker Images

| Image | Purpose | Base image | Disk usage |
|---|---|---|---:|
| personal-finance-manager:0.0.1 | Frontend and REST API | eclipse-temurin:21-jre-alpine | 423 MB |
| postgres:18-alpine | Persistent database | Official PostgreSQL Alpine image | 449 MB |
| personal-finance-ml-worker:0.0.1 | Receipt recognition | python:3.11-slim-bookworm | 3.09 GB |

### 6.1. Application Image

The application Dockerfile uses three build stages.

| Stage | Base image | Purpose |
|---|---|---|
| frontend-build | node:22-alpine | Install dependencies and compile React |
| backend-build | maven:3.9-eclipse-temurin-21 | Build Spring Boot and package frontend assets |
| runtime | eclipse-temurin:21-jre-alpine | Execute the packaged Java application |

The Node.js build stage compiles the React application.

The Maven build stage copies the generated frontend assets
into Spring Boot static resources and packages the application
as an executable JAR.

The final runtime image contains the Java Runtime Environment
and application JAR without the frontend build tools, Maven,
Java compiler or source code.

The application runs as a non-root user.

### 6.2. PostgreSQL Image

The project uses the official `postgres:18-alpine` image.

PostgreSQL 18 was selected to maintain compatibility
with the existing database environment.

Database files are stored in a named Docker volume mounted at:

```text
/var/lib/postgresql
```

Database schema initialization and migrations are managed
by Liquibase when the backend starts.

### 6.3. ML Worker Image

The worker uses `python:3.11-slim-bookworm`.

This image provides a lightweight Python environment
with compatibility for native machine learning dependencies.

The worker uses the following technologies:

- PyTorch and Torchvision.
- docTR.
- TrOCR.
- LayoutLMv3.
- OpenCV.
- Transformers.
- psycopg.

CPU-based PyTorch is used to avoid requiring CUDA libraries
and dedicated NVIDIA GPU hardware.

The image also applies the following optimizations:

- Slim Python base image.
- Installation without unnecessary recommended OS packages.
- Removal of APT package lists.
- Python dependency installation without pip cache.
- Exclusion of datasets, model weights and test files
  from the build context.
- External model storage through a read-only bind mount.
- Persistent caching of downloaded pretrained models.

The worker runs as a non-root user.

A separate `.dockerignore` file prevents unnecessary files
from being included in the Docker build context.

## 7. Container Configuration

| Service | Exposed port | RAM limit | CPU limit | Healthcheck |
|---|---|---:|---:|---|
| app | 127.0.0.1:10000 | 768 MiB | 1.0 | HTTP request |
| db | 5432, internal only | 512 MiB | 0.5 | pg_isready |
| ml-worker | None | 4 GiB | 2.0 | Database query |

The application is published on localhost only.

The database and ML worker are not directly exposed
to external networks through published host ports.

All services use a restart policy of `unless-stopped`.

### 7.1. Startup Dependencies

Docker Compose controls the service startup order:

1. PostgreSQL starts.
2. PostgreSQL passes its healthcheck.
3. Spring Boot starts and applies Liquibase migrations.
4. The application passes its HTTP healthcheck.
5. The ML worker starts and initializes its models.

The ML worker depends on both the database
and the application being healthy.

### 7.2. Healthchecks

| Service | Interval | Timeout | Retries | Start period |
|---|---:|---:|---:|---:|
| app | 15 seconds | 5 seconds | 5 | 60 seconds |
| db | 10 seconds | 5 seconds | 5 | Default |
| ml-worker | 30 seconds | 10 seconds | 5 | 180 seconds |

The application healthcheck verifies that the HTTP server
responds successfully.

The PostgreSQL healthcheck uses `pg_isready`.

The ML worker healthcheck executes a database query
to verify connectivity.

The worker healthcheck does not verify model readiness
or recognition accuracy. Model initialization is additionally
verified using the `Receipt Worker ready` log message.

## 8. Environment Variables

| Variable | Purpose | Service |
|---|---|---|
| DB_USERNAME | Database username | app, db |
| DB_PASSWORD | Database password | app, db, ml-worker |
| DB_URL | JDBC connection URL | app |
| DB_HOST | Database hostname | ml-worker |
| DB_PORT | Database port | ml-worker |
| DB_NAME | Database name | ml-worker |
| DB_USER | Database username | ml-worker |
| POSTGRES_DB | PostgreSQL database name | db |
| POSTGRES_USER | PostgreSQL username | db |
| POSTGRES_PASSWORD | PostgreSQL password | db |
| CLOUDINARY_CLOUD_NAME | Cloudinary cloud name | app |
| CLOUDINARY_API_KEY | Cloudinary API key | app |
| CLOUDINARY_API_SECRET | Cloudinary API secret | app |
| PORT | Application HTTP port | app |
| SESSION_COOKIE_SECURE | Secure session cookie configuration | app |
| HF_HOME | Hugging Face model cache directory | ml-worker |
| EASYOCR_MODULE_PATH | EasyOCR cache directory | ml-worker |

The Compose configuration maps the shared database credentials
to the corresponding PostgreSQL and worker variables.

Secrets are supplied through the local `.env` file.

The `.env.example` file provides configuration placeholders
without containing real credentials.

`SESSION_COOKIE_SECURE=false` is used for local HTTP testing.
The cloud HTTPS deployment uses secure session cookies.

The local HTTP configuration must not be used as a public
production deployment.

## 9. Networks and Volumes

### 9.1. Docker Network

All three services communicate through a dedicated
bridge network named `finance-network`.

The network provides service discovery through
Docker Compose service names.

The application and worker connect to PostgreSQL using
the hostname `db`.

### 9.2. Persistent Storage

| Volume or mount | Purpose | Container path |
|---|---|---|
| postgres-data | Persistent PostgreSQL database | /var/lib/postgresql |
| ml-cache | Downloaded ML model cache | /home/worker/.cache |
| ml-worker/models | Trained ML model files | /app/models |

The PostgreSQL volume preserves database records
after container recreation.

The ML cache volume prevents unnecessary model downloads
during subsequent starts.

The trained model directory is mounted in read-only mode.

This allows model weights to be updated separately
without rebuilding the ML worker image.

## 10. Security and Best Practices

The container configuration implements the following practices:

- Non-root execution for custom application and worker images.
- Environment-based configuration.
- Separation of real secrets from version-controlled files.
- Restricted publication of application ports.
- No publicly published PostgreSQL port.
- Resource limits for all services.
- Dedicated Docker network.
- Read-only mount for trained ML models.
- Separate build and runtime stages for the application.
- Dedicated `.dockerignore` files.
- Tagged base images instead of the `latest` tag.

The configuration is intended for local development
and demonstration.

A production environment would additionally require
formal secret management, vulnerability scanning,
backup policies and further security hardening.

## 11. Performance Measurements

Measurements were collected on Windows using
Docker Desktop on December 16, 2026.

### 11.1. Docker Environment

| Component | Version |
|---|---|
| Docker Engine | 29.10.2 |
| Docker Desktop | 4.103.0 |
| Docker Compose | 5.8.1 |
| Container architecture | Linux AMD64 |

### 11.2. Image Sizes

| Image | Disk usage | Content size |
|---|---:|---:|
| Application | 423 MB | 137 MB |
| PostgreSQL | 449 MB | 124 MB |
| ML Worker | 3.09 GB | 691 MB |
| Application build stage | 1.15 GB | 401 MB |

Image size measurements were collected using:

```bash
docker image ls
```

Disk usage and content size are reported separately
as provided by the Docker CLI.

### 11.3. Build and Startup Times

| Operation | Measured time |
|---|---:|
| Initial application image build | 97.4 seconds |
| Initial ML worker image build | 273.1 seconds |
| Corrected ML worker image build | 227.1 seconds |
| Export of cached application build stage | 20.7 seconds |
| Complete stack recreation until healthy | 48.39 seconds |

The corrected worker build included the previously missing
`python-doctr` dependency.

The stack recreation time was measured with existing
persistent volumes and cached ML models.

This measurement represents a fresh container startup
with existing images and persistent caches, rather than
a first-ever deployment involving model downloads.

The startup measurement was collected using PowerShell:

```powershell
Measure-Command {
    docker compose -f docker-compose.mvp.yaml -f docker-compose.worker.yaml up -d --wait
}
```

The measured time represents the completion of configured
container healthchecks, not a separate measurement
of ML inference readiness.

The first-ever cold startup with empty model caches
was not measured separately.

### 11.4. Resource Consumption

| Container | RAM usage | RAM limit | RAM utilization | CPU usage |
|---|---:|---:|---:|---:|
| Application | 274.8 MiB | 768 MiB | 35.78% | 0.10% |
| PostgreSQL | 50.73 MiB | 512 MiB | 9.91% | 0.00% |
| ML Worker | 943.1 MiB | 4096 MiB | 23.02% | 0.00% |

Combined observed memory consumption:

Approximately 1.24 GiB.

The configured combined memory limit is 5.25 GiB.

Measurements were collected using:

```bash
docker stats --no-stream
```

These measurements represent idle resource consumption
at the time of observation.

They are not peak usage measurements or load-test results.

### 11.5. Multi-stage Image Optimization

The application build-stage image was exported separately
to demonstrate the benefits of the multi-stage approach.

```bash
docker build --target backend-build -t pfm-build-baseline:0.0.1 .
```

| Metric | Build-stage image | Final runtime image |
|---|---:|---:|
| Disk usage | 1.15 GB | 423 MB |
| Content size | 401 MB | 137 MB |
| Maven and JDK build tools | Included | Excluded |
| Application source files | Included | Excluded |

Reported disk usage reduction:

```text
(1150 - 423) / 1150 * 100 = approximately 63.2%
```

Reported content size reduction:

```text
(401 - 137) / 401 * 100 = approximately 65.8%
```

The comparison demonstrates the size difference between
the application build stage and the optimized final runtime
stage of the same Dockerfile.

The build-stage image is used only as a measurement baseline
and is not part of the deployed application stack.

## 12. Verification Results

| Verification | Result |
|---|---|
| Docker installation | PASS |
| Hello World test container | PASS |
| Core Docker Compose configuration validation | PASS |
| Application image build | PASS |
| PostgreSQL container startup | PASS |
| Application database connection | PASS |
| ML worker image build | PASS |
| docTR initialization | PASS |
| TrOCR initialization | PASS |
| LayoutLMv3 initialization | PASS |
| ML worker initialization | PASS |
| Container healthchecks | PASS |
| Dedicated Docker network creation | PASS |
| Persistent volume creation | PASS |
| Complete stack recreation | PASS |
| Data persistence after container recreation | PASS |
| Image size measurement | PASS |
| Resource consumption measurement | PASS |
| Multi-stage image size comparison | PASS |
| Startup timing measurement | PASS |
| End-to-end receipt recognition in Docker | NOT VERIFIED |

Successful ML model initialization confirms that the
container can load its recognition components.

It does not independently confirm receipt processing quality
or full end-to-end functionality.

## 13. Data Persistence Test

### Objective

Verify that financial records remain available after
Docker containers are removed and recreated.

### Test Procedure

1. Start the containerized application.
2. Register or sign in using a test account.
3. Create a test transaction with the description
   `Docker persistence test`.
4. Stop and remove the containers:

```bash
docker compose -f docker-compose.mvp.yaml -f docker-compose.worker.yaml down
```

5. Recreate the containers:

```bash
docker compose -f docker-compose.mvp.yaml -f docker-compose.worker.yaml up -d --wait
```

6. Sign in using the same account.
7. Open the transaction history.
8. Verify that the previously created transaction
   is still available.

### Expected Result

The transaction remains available after container recreation.

### Actual Result

The test transaction remained available in the transaction
history after the containers were removed and recreated.

### Final Status

PASS.

The test confirms that PostgreSQL data is preserved
through the configured named Docker volume.

## 14. Detected Issue and Resolution

### Issue

The initial ML worker startup failed with the error:

```text
ModuleNotFoundError: No module named 'doctr'
```

### Root Cause

The `python-doctr` dependency was missing
from `ml-worker/requirements.txt`.

### Resolution

The missing dependency was added to `requirements.txt`
and the worker Docker image was rebuilt.

### Result

The worker successfully initialized:

- docTR text detector.
- TrOCR recognition model.
- LayoutLMv3 semantic extraction model.
- Receipt assembler.

The container subsequently reached its operational state.

This issue demonstrates how containerization helped identify
a missing dependency that was required for reproducible
application execution.

## 15. Criterion Traceability

| Requirement | Implementation | How to verify |
|---|---|---|
| Dockerfile for the application | Dockerfile | Docker build |
| Dockerfile for the ML worker | ml-worker/Dockerfile | Docker build |
| Database image | postgres:18-alpine | Docker image ls |
| Multi-stage build | Application Dockerfile | Inspect build stages |
| Build context filtering | Both .dockerignore files | Docker build output |
| Container orchestration | docker-compose.mvp.yaml and docker-compose.worker.yaml | Docker Compose ps |
| Environment configuration | .env.example | Local startup |
| Persistent storage | Named PostgreSQL and ML cache volumes | Docker volume ls |
| Data persistence | PostgreSQL volume | Data persistence test |
| Container networking | finance-network | Docker network ls |
| Startup dependencies | Compose depends_on configuration | Startup logs |
| Healthchecks | Compose healthcheck configuration | Docker Compose ps |
| Resource limits | Compose mem_limit and cpus configuration | Docker stats |
| Non-root containers | USER instructions in Dockerfiles | Dockerfile inspection |
| Image optimization | Multi-stage Docker build and slim images | Image size comparison |
| Container architecture | Mermaid diagram | Section 2 |
| Hardware requirements | System Requirements | Section 3 |
| Image descriptions | Docker Images | Section 6 |
| Container descriptions | Container Configuration | Section 7 |
| Environment variables | Environment Variables | Section 8 |
| Build metrics | Performance Measurements | Section 11 |
| Startup metrics | Performance Measurements | Section 11 |
| Verification results | Verification Results | Section 12 |
| Reproduction instructions | Quick Start | Section 5 |
| Identified issues | Detected Issue and Resolution | Section 14 |

## 16. Known Limitations

- Trained LayoutLMv3 model weights must be available locally.
- Initial pretrained model downloads require internet access.
- The ML worker image is relatively large because of
  machine learning dependencies.
- Python dependencies are not fully version-pinned.
- The worker healthcheck verifies database connectivity,
  not recognition accuracy.
- End-to-end receipt recognition within the Docker stack
  requires additional verification.
- Cloudinary credentials are required for receipt upload
  functionality.
- Resource consumption under concurrent processing load
  has not been measured.
- First-ever startup with empty model caches has not
  been measured separately.
- The local environment is intended for development
  and demonstration, not production financial workloads.

## 17. Conclusion

Personal Finance Manager provides a working containerized
environment consisting of three independently managed services.

Docker Compose automates service orchestration, network
configuration, persistent storage, startup dependencies,
healthchecks and resource allocation.

The application and ML worker were successfully built
and initialized in Docker containers.

The PostgreSQL persistence test confirmed that financial
records remain available after container recreation.

The multi-stage application Dockerfile reduces reported
image disk usage by approximately 63.2% compared to
the intermediate build-stage image.

The containerized architecture establishes a foundation
for automated integration testing and CI/CD pipelines.