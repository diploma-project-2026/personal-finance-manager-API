# CI/CD — Personal Finance Manager

## 1. Overview

Personal Finance Manager uses GitHub Actions for Continuous Integration (CI) and Render for automated Continuous Deployment (CD).

The CI/CD pipeline provides:

- Automated backend testing.
- Automated frontend testing.
- Code formatting verification.
- Static code analysis.
- Test coverage reporting.
- Docker image building.
- Docker integration testing.
- Automatic deployment after successful CI checks.
- Test reports and build artifacts.

The project includes:

- React frontend.
- Spring Boot backend.
- PostgreSQL database.
- Python ML worker for receipt recognition.

The React frontend and Spring Boot backend are packaged into a single Docker image and deployed on Render.

The production database is hosted on Neon PostgreSQL.

The ML worker is built and validated during CI but is not currently deployed as part of the Render web service.

### Project Information

| Parameter | Value |
|---|---|
| Project | Personal Finance Manager |
| CI platform | GitHub Actions |
| CD platform | Render |
| Cloud database | Neon PostgreSQL |
| Submission branch | `ci-cd-submission` |
| Verification date | December 18, 2026 |
| Backend | Java 21, Spring Boot |
| Frontend | React, TypeScript, Vite |
| ML Worker | Python 3.11 |
| Containerization | Docker, Docker Compose |

### Repository Links

- [GitHub Repository](https://github.com/diploma-project-2026/personal-finance-manager-API)
- [CI/CD Submission Branch](https://github.com/diploma-project-2026/personal-finance-manager-API/tree/ci-cd-submission)
- [GitHub Actions](https://github.com/diploma-project-2026/personal-finance-manager-API/actions)

---

## 2. CI/CD Architecture

```mermaid
flowchart TD
    A[Push / Pull Request / Manual CI Run] --> B[GitHub Actions]

    B --> C[Backend Tests and Quality Checks]
    B --> D[Frontend Tests and Build]
    B --> E[ML Worker Docker Build]

    C --> F[Docker Integration Tests]
    D --> F
    E --> F

    F --> G{CI Checks Passed?}

    G -->|No| H[Failed CI]
    G -->|Yes| I{New Commit on Deployment Branch?}

    I -->|No| J[CI Results and Artifacts]
    I -->|Yes| K[Render Auto-Deploy]

    K --> L[Docker Application Build]
    L --> M[Live Web Application]

    M --> N[(Neon PostgreSQL)]
```

Backend, frontend and ML worker verification jobs run in parallel where possible.

Docker integration tests start only after the prerequisite jobs have completed successfully.

Render monitors CI checks for commits on the linked deployment branch.

Failed CI checks prevent automatic deployment of the corresponding commit.

---

## 3. Pipeline Configuration

The CI/CD configuration is stored in the repository.

```text
.github/
└── workflows/
    ├── ci.yml
    ├── automated-tests.yml
    └── api-documentation.yml

docs/
└── ci-cd/
    ├── README.md
    └── evidence/

frontend/
└── pfm-frontend/

ml-worker/
├── Dockerfile
└── requirements.txt

Dockerfile
docker-compose.mvp.yaml
docker-compose.worker.yaml
.env.example
pom.xml
```

### Configuration Files

| File | Purpose |
|---|---|
| `.github/workflows/ci.yml` | Main CI pipeline |
| `.github/workflows/automated-tests.yml` | Reusable backend and frontend verification workflow |
| `.github/workflows/api-documentation.yml` | OpenAPI documentation validation |
| `pom.xml` | Maven build, tests and quality checks |
| `frontend/pfm-frontend/package.json` | Frontend dependencies and scripts |
| `frontend/pfm-frontend/playwright.config.ts` | Browser test configuration |
| `Dockerfile` | Application Docker image |
| `ml-worker/Dockerfile` | ML worker Docker image |
| `docker-compose.mvp.yaml` | Application and PostgreSQL orchestration |
| `docker-compose.worker.yaml` | Optional ML worker orchestration |
| `.env.example` | Environment configuration template |

### Pipeline Triggers

The main CI pipeline supports:

- Push events.
- Pull request events.
- Manual workflow execution.

The automated tests workflow can be called from the main CI workflow or executed manually.

The API documentation workflow validates the OpenAPI specification independently according to its configured triggers.

Render automatically deploys new commits from the linked deployment branch after successful CI checks.

---

## 4. Continuous Integration

### 4.1. Backend Tests and Quality Checks

The backend verification stage uses Java 21 and Maven.

The main verification command is:

```bash
bash ./mvnw --batch-mode --no-transfer-progress clean verify
```

This stage includes:

- Java compilation.
- Automated backend tests.
- Maven verification.
- Spotless code formatting checks.
- SpotBugs static analysis.
- JaCoCo code coverage reporting.

### Backend Tools

| Tool | Purpose |
|---|---|
| Maven | Build and dependency management |
| JUnit | Automated Java testing |
| Mockito | Unit testing with mocked dependencies |
| Spotless | Code formatting verification |
| SpotBugs | Static code analysis |
| JaCoCo | Code coverage reporting |

Backend test results, coverage reports and static analysis reports are uploaded as GitHub Actions artifacts.

---

### 4.2. Frontend Tests and Build

The frontend verification stage uses Node.js 22.

Dependencies are installed using:

```bash
npm ci
```

This ensures that dependency installation follows the committed package lock file.

The frontend stage includes:

- ESLint verification.
- Prettier formatting verification.
- Vitest automated tests.
- Mock API verification.
- Playwright browser tests.
- Production frontend build.

### Frontend Tools

| Tool | Purpose |
|---|---|
| npm | Dependency management |
| ESLint | JavaScript and TypeScript linting |
| Prettier | Code formatting verification |
| Vitest | Automated frontend testing |
| Playwright | Browser-based testing |
| Vite | Production build |

The Playwright tests use the frontend mock API mode.

Actual backend authentication and session functionality are verified separately during Docker integration testing.

Frontend test reports and production build files are uploaded as workflow artifacts.

---

### 4.3. ML Worker Docker Build

The ML worker is responsible for receipt recognition.

It uses Python 3.11 and machine learning libraries, including:

- PyTorch.
- docTR.
- TrOCR.
- Transformers.
- OpenCV.
- LayoutLMv3.

The ML verification stage performs:

1. Python source compilation checks.
2. Docker image building.
3. Worker module import verification.
4. Docker image inspection.

The Docker build verifies that the worker dependencies can be installed and that the application modules can be imported from the resulting container image.

The CI stage does not perform complete OCR inference or measure receipt recognition accuracy.

Locally trained model weights are not stored in the Git repository.

---

### 4.4. Docker Integration Tests

The Docker integration stage validates the interaction between the application container and PostgreSQL.

The environment is created using:

```text
docker-compose.mvp.yaml
```

The pipeline performs:

1. Environment configuration.
2. Docker Compose configuration validation.
3. Application image building.
4. PostgreSQL container startup.
5. Application container startup.
6. Container healthcheck verification.
7. HTTP endpoint verification.
8. Authentication and session verification.
9. Container log collection.
10. Temporary environment cleanup.

### Integration Test Scenarios

| Scenario | Expected Result |
|---|---|
| PostgreSQL startup | Healthy container |
| Application startup | Healthy container |
| Application HTTP endpoint | Successful response |
| Unauthenticated user endpoint | HTTP 401 |
| CSRF token retrieval | Successful response |
| User registration | Successful response |
| Authenticated user session | Valid user data |

The integration database is temporary and independent of the production Neon database.

Temporary containers and volumes are removed after the CI job finishes.

This cleanup does not affect the deployed application or its persistent cloud database.

---

## 5. Continuous Deployment

The web application is deployed on Render using the application Dockerfile.

Render is connected directly to the GitHub repository.

### Render Configuration

| Parameter | Value |
|---|---|
| Service runtime | Docker |
| Repository | personal-finance-manager-API |
| Linked branch | `ci-cd-submission` |
| Dockerfile path | `./Dockerfile` |
| Docker build context | Repository root |
| Auto-Deploy | After CI Checks Pass |
| Database | Neon PostgreSQL |
| Network access | HTTPS |

### Automatic Deployment Process

1. A developer pushes a commit to the GitHub repository.
2. GitHub Actions starts the CI pipeline.
3. Automated tests and quality checks are executed.
4. Docker builds and integration tests are performed.
5. GitHub reports the CI results.
6. Render detects successful CI checks on the linked branch.
7. Render automatically starts the deployment.
8. The application Docker image is built and started.
9. The deployment becomes available through HTTPS.

Render is configured to prevent automatic deployment when detected CI checks fail.

A separate deployment hook is not required for this integration.

### Render Auto-Deploy Configuration

![Render Auto-Deploy Configuration](evidence/05-render-auto-deploy.png)

The service uses the `After CI Checks Pass` configuration instead of deploying immediately after every commit.

For reference:

[Render Deployment Documentation](https://render.com/docs/deploys)

---

## 6. Environment Configuration and Secrets

Application configuration is provided through environment variables.

Examples include:

| Variable | Purpose |
|---|---|
| `DB_URL` | PostgreSQL JDBC connection URL |
| `DB_USERNAME` | Database username |
| `DB_PASSWORD` | Database password |
| `CLOUDINARY_CLOUD_NAME` | Cloudinary cloud identifier |
| `CLOUDINARY_API_KEY` | Cloudinary API key |
| `CLOUDINARY_API_SECRET` | Cloudinary API secret |
| `SESSION_COOKIE_SECURE` | Secure session cookie configuration |
| `PORT` | Application HTTP port |

Production credentials are configured externally in Render.

The real local `.env` file is excluded from Git.

The `.env.example` file provides configuration placeholders without real credentials.

GitHub Actions uses an isolated integration database with temporary test configuration.

The CI workflow does not require production database credentials.

### Security Measures

- Environment-based secret configuration.
- Separation of CI and cloud databases.
- HTTPS access to the deployed application.
- Secure session cookie configuration for cloud deployment.
- Read-only repository permissions for CI jobs.
- Non-root execution of custom Docker containers.
- No deployment hook secret required by the CI workflow.

A complete repository-history secret audit and automated vulnerability scanning are outside the scope of the current CI/CD verification.

---

## 7. Pipeline Optimization

The CI/CD implementation includes several optimizations.

### Dependency Caching

GitHub Actions uses dependency caching for:

- Maven dependencies.
- npm dependencies.

Dependency caching can reduce repeated downloads during subsequent pipeline executions.

### Parallel Execution

The following stages can execute in parallel:

- Backend tests and quality checks.
- Frontend tests and build.
- ML worker Docker build.

Docker integration tests execute after the prerequisite stages have completed successfully.

### Multi-Stage Docker Build

The application Dockerfile uses three stages:

1. Node.js frontend build.
2. Maven backend build.
3. Java runtime image.

The final runtime image excludes Maven, Node.js build tooling and the Java compiler.

Additional containerization details are available in:

[Containerization Documentation](../containerization/README.md)

### Pipeline Concurrency

The main CI workflow uses concurrency configuration to cancel obsolete in-progress runs for the same Git reference.

This reduces unnecessary execution when multiple changes are pushed in a short period of time.

---

## 8. Pipeline Verification Results

The CI/CD verification was performed on December 18, 2026.

The following pipeline executions were recorded.

| Pipeline | Branch | Commit | Result | Duration |
|---|---|---|---|---|
| #41 | containerization-submission | `65be04a` | Failure | 57 seconds |
| #42 | ci-cd-submission | `4b8d2d3` | Success | 3 min 53 sec |
| #43 | ci-cd-submission | `3e1df21` | Success | 4 min 1 sec |

### Pipeline Execution Links

- [Pipeline #41 — Failed CI](https://github.com/diploma-project-2026/personal-finance-manager-API/actions/runs/49818265504)

- [Pipeline #42 — Successful CI](https://github.com/diploma-project-2026/personal-finance-manager-API/actions/runs/50282660603)

- [Pipeline #43 — Automatic CI/CD Verification](https://github.com/diploma-project-2026/personal-finance-manager-API/actions/runs/50286964035)

---

## 9. Failed Pipeline Example

### Pipeline #41

The previous CI pipeline failed during the Spotless formatting verification.

The pipeline result was:

- Spotless Format Check: FAILURE.
- SpotBugs Static Analysis: SUCCESS.

### Failure Evidence

![Failed Pipeline](evidence/01-failed-pipeline.png)

### Failure Analysis

Spotless detected formatting violations in 13 of 40 Java source files.

The remaining 27 files satisfied the formatting requirements.

The affected files included:

- `SpaController.java`
- `AuthController.java`
- Other Java source files.

The formatting check returned exit code 1, causing the workflow to fail.

### Failure Logs

![Spotless Failure Logs](evidence/02-spotless-failure.png)

### Corrective Action

The formatting violations were corrected using the Maven Spotless plugin.

On Windows:

```powershell
.\mvnw.cmd spotless:apply
```

After applying the formatting corrections, the application was verified again:

```powershell
.\mvnw.cmd clean verify
```

The corrected source code and updated CI configuration were committed to the `ci-cd-submission` branch.

The following pipeline executions, #42 and #43, completed successfully.

The original failed execution remains visible in GitHub Actions as evidence of the quality verification process.

This example demonstrates detection and remediation of code formatting violations.

It does not represent a failed Docker build or a failed deployment on the current deployment branch.

---

## 10. Successful Pipeline Example

### Pipeline #42

Commit:

```text
4b8d2d3
```

Commit message:

```text
ci: integrate automated tests, quality checks and Docker validation
```

All pipeline stages completed successfully.

### Stage Results

| Stage | Result | Duration |
|---|---|---|
| Backend tests and quality checks | PASS | 51 seconds |
| Frontend tests and build | PASS | 1 min 5 sec |
| ML worker Docker build | PASS | 2 min 17 sec |
| Docker integration tests | PASS | 1 min 23 sec |

Total workflow duration:

```text
3 minutes 53 seconds
```

### Successful Pipeline Evidence

![Successful CI Pipeline](evidence/03-successful-pipeline.png)

The pipeline generated six artifacts containing verification results and build outputs.

---

## 11. Automatic CI/CD Verification

### Pipeline #43

An additional control commit was created to verify the complete automatic deployment process without modifying the application source code.

```bash
git commit --allow-empty -m "ci: verify automatic deployment after successful checks"
```

```bash
git push origin ci-cd-submission
```

Commit:

```text
3e1df21
```

The push automatically triggered GitHub Actions.

All pipeline stages completed successfully.

| Stage | Result | Duration |
|---|---|---|
| Backend tests and quality checks | PASS | 28 seconds |
| Frontend tests and build | PASS | 1 min 9 sec |
| ML worker Docker build | PASS | 2 min 18 sec |
| Docker integration tests | PASS | 1 min 20 sec |

Total CI duration:

```text
4 minutes 1 second
```

### Automatic CI Evidence

![Automatic CI Verification](evidence/04-automatic-ci.png)

### Automatic Deployment Result

After successful CI execution, Render automatically started deployment of the same commit.

Render recorded:

```text
New commit via Auto-Deploy
```

The deployment later received the status:

```text
Live
```

### Deployment Evidence

![Automatic Render Deployment](evidence/06-render-deployment.png)

The same commit identifier was recorded in GitHub Actions and Render.

The deployment was triggered without using Manual Deploy.

This confirms successful execution of the automatic CI/CD deployment path.

---

## 12. Performance Measurements

### CI Execution Times

| Pipeline | Duration | Result |
|---|---|---|
| #41 | 57 seconds | Failure |
| #42 | 233 seconds | Success |
| #43 | 241 seconds | Success |

The average duration of the two successful CI executions was:

```text
237 seconds (3 minutes 57 seconds)
```

### Stage Execution Times

| Stage | Pipeline #42 | Pipeline #43 |
|---|---|---|
| Backend | 51 sec | 28 sec |
| Frontend | 65 sec | 69 sec |
| ML Worker | 137 sec | 138 sec |
| Docker Integration | 83 sec | 80 sec |

The total workflow duration is shorter than the sum of individual stage durations because some jobs execute in parallel.

### Deployment Time

| Operation | Measured Time |
|---|---|
| Successful CI Pipeline #43 | 4 min 1 sec |
| Render automatic deployment | Approximately 3 minutes |
| Complete CI/CD cycle | Approximately 7 minutes |

These measurements represent observed executions rather than a statistical performance benchmark.

---

## 13. Generated Artifacts

Successful CI pipeline executions generated six artifacts.

| Artifact | Description |
|---|---|
| `backend-coverage` | JaCoCo coverage report |
| `backend-test-results` | Backend automated test results |
| `container-integration-reports` | Docker integration logs and service information |
| `frontend-build` | Production frontend build |
| `frontend-test-results` | Frontend automated test reports |
| `spotbugs-report` | Static analysis report |

Artifacts can be downloaded from the corresponding GitHub Actions execution page.

ESLint, Prettier and Spotless verification results are available in the relevant workflow job logs.

The artifacts and logs are subject to GitHub repository access and retention settings.

---

## 14. Automated Test Verification

The following local verification results were recorded before submitting the updated CI configuration.

| Test or Check | Result |
|---|---|
| Maven build and verification | PASS |
| Backend automated tests | 16 passed |
| Spotless formatting check | PASS |
| SpotBugs static analysis | PASS |
| ESLint | PASS |
| Prettier formatting | PASS |
| Vitest | 5 passed |
| Mock API verification | PASS |
| Playwright browser tests | 2 passed |
| Frontend production build | PASS |

The backend test count includes 15 UserService tests and one minimal ApplicationTests method.

These counts describe the recorded local verification.

The exact results of hosted pipeline executions can be inspected through their published artifacts.

---

## 15. Post-Deployment Verification

The deployed application was manually verified after successful deployment.

### Functional Verification

| Scenario | Result |
|---|---|
| Application availability | PASS |
| Login to an existing account | PASS |
| Transaction creation | PASS |
| Transaction deletion | PASS |
| Access to previously created test transaction | PASS |
| Transaction persistence after automatic redeployment | PASS |

A test transaction was created before the automatic deployment.

After deployment, the developer logged into the existing account and verified that the transaction remained available.

This confirms that the tested transaction persisted in the external PostgreSQL database across application redeployment.

The database lifecycle is independent of the application container lifecycle.

---

## 16. Reproducing the Verification

### Requirements

- Git.
- Java 21.
- Maven Wrapper.
- Node.js 22.
- Docker.
- Docker Compose.
- Internet access for dependencies.

### Backend Verification

Windows:

```powershell
.\mvnw.cmd clean verify
```

Linux:

```bash
bash ./mvnw clean verify
```

### Frontend Verification

Navigate to the frontend directory:

```bash
cd frontend/pfm-frontend
```

Install dependencies:

```bash
npm ci
```

Run ESLint:

```bash
npm run lint
```

Check formatting:

```bash
npm exec -- prettier --check src server docs
```

Run automated tests:

```bash
npm test
```

Run mock API verification:

```bash
npm run test:api
```

Install the Playwright browser:

```bash
npx playwright install chromium
```

Run browser tests:

```bash
npm run test:e2e
```

Build the production frontend:

```bash
npm run build
```

### Docker Integration Environment

Return to the repository root:

```bash
cd ../..
```

If a local environment file does not exist, create one from the example.

Windows PowerShell:

```powershell
if (-not (Test-Path .env)) {
    Copy-Item .env.example .env
}
```

Configure the required local environment variables before starting the application.

Start the application and database services:

```bash
docker compose -f docker-compose.mvp.yaml up -d --build --wait
```

Check container status:

```bash
docker compose -f docker-compose.mvp.yaml ps
```

Open the application:

```text
http://localhost:10000
```

Stop the local environment without deleting persistent volumes:

```bash
docker compose -f docker-compose.mvp.yaml down
```

### GitHub Actions Verification

1. Open the repository.
2. Navigate to the Actions tab.
3. Select the CI Pipeline workflow.
4. Open an existing pipeline execution.
5. Inspect the job results and logs.
6. Download the required verification artifacts.

### Automatic Deployment Verification

1. Push an authorized commit to the linked deployment branch.
2. Wait for successful GitHub Actions execution.
3. Open the Render dashboard.
4. Navigate to the service Events section.
5. Verify the automatic deployment event.
6. Verify that the deployment status becomes Live.
7. Compare the deployed commit identifier with the GitHub Actions commit.

---

## 17. Logging and Monitoring

GitHub Actions provides:

- Individual stage execution logs.
- Test execution results.
- Error annotations.
- Pipeline duration.
- Generated artifacts.
- Commit and branch information.

Render provides:

- Deployment history.
- Deployment status.
- Application logs.
- Service metrics.
- Deployment commit information.
- Previous deployment and rollback controls.

These tools support investigation of CI failures and deployment problems.

Rollback functionality is available through Render, but rollback execution was not part of this verification.

---

## 18. Criterion Traceability

| Requirement | Implementation | How to Verify |
|---|---|---|
| Version-controlled CI configuration | `.github/workflows/ci.yml` | Inspect repository |
| Automated CI triggers | `ci.yml` | GitHub Actions history |
| Backend automated testing | `automated-tests.yml`, `pom.xml` | Backend job logs |
| Frontend automated testing | `automated-tests.yml` | Frontend job logs |
| Backend formatting verification | Spotless | Maven verification logs |
| Frontend linting | ESLint | Frontend job logs |
| Frontend formatting verification | Prettier | Frontend job logs |
| Static analysis | SpotBugs | `spotbugs-report` artifact |
| Code coverage reporting | JaCoCo | `backend-coverage` artifact |
| Automated frontend build | Vite | `frontend-build` artifact |
| ML worker Docker build | `ml-worker/Dockerfile` | ML worker build logs |
| Application Docker build | `Dockerfile` | Docker integration job |
| Integration testing | `docker-compose.mvp.yaml`, `ci.yml` | Integration logs and reports |
| Healthcheck verification | Docker Compose configuration | Container integration reports |
| Dependency caching | GitHub Actions configuration | Workflow configuration and logs |
| Parallel jobs | `ci.yml`, `automated-tests.yml` | Workflow execution graph |
| Successful pipeline evidence | Pipeline #42 and #43 | Evidence screenshots |
| Failed pipeline evidence | Pipeline #41 | Failure screenshot and logs |
| Failure remediation | Commit `4b8d2d3` | Commit history and successful pipelines |
| Test and build artifacts | GitHub Actions artifact uploads | Successful workflow executions |
| Continuous Deployment | Render | Service configuration |
| Deployment after successful CI | After CI Checks Pass | Render settings screenshot |
| Automatic deployment verification | Commit `3e1df21` | GitHub Actions and Render Events |
| Environment configuration | `.env.example`, Render settings | Inspect configuration template |
| Data persistence | Neon PostgreSQL | Post-deployment functional verification |
| Performance measurements | This document | Recorded pipeline executions |
| Architecture documentation | Mermaid diagram | This README |

---

## 19. Evidence Summary

| File | Description |
|---|---|
| [01-failed-pipeline.png](evidence/01-failed-pipeline.png) | Failed CI Pipeline #41 |
| [02-spotless-failure.png](evidence/02-spotless-failure.png) | Detailed Spotless failure logs |
| [03-successful-pipeline.png](evidence/03-successful-pipeline.png) | Successful CI Pipeline #42 |
| [04-automatic-ci.png](evidence/04-automatic-ci.png) | Successful automatic CI Pipeline #43 |
| [05-render-auto-deploy.png](evidence/05-render-auto-deploy.png) | Render CI-gated Auto-Deploy configuration |
| [06-render-deployment.png](evidence/06-render-deployment.png) | Successful automatic deployment |

---

## 20. Known Limitations

- The ML worker is built and import-tested during CI but is not currently deployed as part of the Render web service.

- Complete receipt recognition and OCR accuracy evaluation are outside the current CI pipeline.

- Locally trained model weights are not committed to the Git repository.

- Frontend browser tests use the mock API. Full production-browser regression testing is not currently implemented.

- JaCoCo coverage reports are generated, but no enforced minimum coverage threshold is claimed.

- The successful automatic deployment path was verified. Deployment blocking after a deliberately failed check on the current deployment branch was not experimentally tested.

- GitHub Actions reports warnings related to deprecated action versions and Node.js runtimes. These warnings did not prevent successful execution.

- Render rebuilds the application from repository source. The CI frontend build artifact is not directly promoted to production.

- Automated container vulnerability scanning and complete repository-history secret scanning are not currently implemented.

- Branch protection and mandatory code review rules are not claimed as part of this implementation.

- The Render free instance can suspend after inactivity, affecting application startup time.

- Recorded performance measurements are based on a limited number of executions.

---

## 21. Future Improvements

Planned CI/CD improvements include:

- Updating deprecated GitHub Actions versions.
- Increasing automated test coverage.
- Introducing minimum code coverage thresholds.
- Adding production-browser end-to-end testing.
- Adding automated dependency and container vulnerability scanning.
- Implementing automated ML inference verification.
- Deploying the ML worker as an independent cloud service.
- Introducing separate staging and production environments.
- Verifying deployment rollback procedures.
- Improving application monitoring and deployment notifications.

---

## 22. Conclusion

Personal Finance Manager implements an automated CI/CD process using GitHub Actions, Docker and Render.

The CI pipeline verifies backend code, frontend code, ML worker packaging and container integration.

Two successful CI executions were recorded after correcting the formatting violations detected by the previous pipeline.

Both successful executions generated six verification and build artifacts.

Automatic deployment was successfully verified using a control commit pushed to the linked deployment branch.

GitHub Actions completed successfully, Render automatically deployed the same commit, and the application became available without manual deployment.

The tested transaction remained available after application redeployment, confirming database persistence for the verified scenario.

The implemented CI/CD process provides automated quality verification, reproducible builds, integration testing, traceable execution results and automatic deployment after successful checks.

The documented limitations distinguish verified functionality from future improvements.