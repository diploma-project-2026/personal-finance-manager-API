# Back-end — Personal Finance Manager

## 1. Project Overview

Personal Finance Manager is a web application designed to manage
personal finances, track financial transactions, and process
financial data.

The back-end is responsible for:

- User registration and authentication.
- User account management.
- Financial transaction management.
- Transaction filtering by date and date range.
- Currency and category management at the service layer.
- Receipt processing logic.
- Database persistence.
- Input validation and centralized exception handling.
- Structured application logging.

### Submission Information

| Parameter | Value |
|---|---|
| Project | Personal Finance Manager |
| Criterion | Back-end |
| Submission branch | backend-submission |
| Verification date | December 18, 2026 |
| Build status | SUCCESS |
| Verified application code commit | fedc172 |
| CI Pipeline | #45 — Success |
| Production deployment | Live on Render |
| Automated tests | 79 passed |
| Business logic instruction coverage | 100% |
| Business logic branch coverage | 100% |

## 2. Technology Stack

| Technology | Purpose |
|---|---|
| Java 21 | Programming language |
| Spring Boot 4.1.1 | Back-end framework |
| Spring MVC | REST API implementation |
| Spring Security | Authentication and authorization |
| Spring Data JPA | Data access abstraction |
| Hibernate | Object-relational mapping |
| PostgreSQL | Relational database |
| Liquibase | Database schema migrations |
| Maven | Build and dependency management |
| JUnit 5 | Automated testing |
| Mockito | Dependency mocking |
| MockMvc | HTTP request and response testing |
| JaCoCo | Code coverage analysis |
| Spotless | Code formatting verification |
| SpotBugs | Static code analysis |
| SLF4J / Logback | Application logging |
| OpenAPI | API documentation |
| Docker | Application containerization |
| GitHub Actions | Continuous integration |
| Render | Application deployment |

Project dependencies and build configuration are defined in
[pom.xml](../../pom.xml).

## 3. Back-end Architecture

The back-end follows a layered architecture that separates
HTTP request processing, business logic, and data access.

### 3.1. Architecture Diagram

```mermaid
flowchart TD
    A[Frontend / React] --> B[Spring Security]
    B --> C[REST Controllers]
    C --> D[Service Layer]
    D --> E[Repository Layer]
    E --> F[Hibernate / Spring Data JPA]
    F --> G[(PostgreSQL)]
    D -. Exception propagated to MVC .-> H[Global Exception Handler]
    C -. Controller exception .-> H
    H --> I[JSON Error Response]
    H --> J[Structured JSON Logs]
```

### 3.2. Project Structure

```text
src/main/java/com/example/personal_finance_manager/
├── config/
├── controller/
│   └── api/
├── dto/
├── entity/
├── enums/
├── exception/
├── mapper/
├── repository/
├── service/
└── Application.java
```

### 3.3. Layer Responsibilities

| Component | Responsibility |
|---|---|
| Controller | Processes HTTP requests and returns responses |
| Service | Implements application business logic |
| Repository | Provides database access |
| Entity | Represents persistent domain objects |
| DTO | Transfers data between application components |
| Mapper | Converts objects between representations |
| Exception | Defines exceptions and centralized error handling |
| Config | Defines application and security configuration |

The separation of responsibilities improves maintainability,
testability, and modularity.

Source code:

[src/main/java](../../src/main/java)

Additional documentation:

- [Project Architecture](../ARCHITECTURE.md)
- [API Architecture](../api/guides/ARCHITECTURE.md)
- [API Design](../api/guides/DESIGN.md)

## 4. SOLID Principles

The application architecture applies separation of concerns,
dependency injection, and interface-based abstractions.

| Principle | Implementation |
|---|---|
| Single Responsibility Principle (SRP) | Controllers process HTTP requests, services implement business logic, and repositories handle persistence |
| Open/Closed Principle (OCP) | Repository operations and exception handlers can be extended with additional functionality |
| Liskov Substitution Principle (LSP) | Components depending on interfaces can use compatible implementations of those interfaces |
| Interface Segregation Principle (ISP) | Separate repository interfaces are used for different domain entities |
| Dependency Inversion Principle (DIP) | Services receive dependencies through constructor injection and depend on repository interfaces |

Dependency injection allows service dependencies to be replaced
with mocks during unit testing.

These examples demonstrate architectural application of SOLID
principles rather than claiming that every class independently
satisfies all five principles.

## 5. Database and ORM

PostgreSQL is used as the primary relational database.

Database access is implemented using Spring Data JPA and Hibernate.

### 5.1. Domain Entities

The domain model includes:

- User
- Transaction
- Category
- Currency
- Receipt
- LineItem
- Budget
- FinancialGoal
- GoalContribution
- TransactionConversion

Domain entities are located in the `entity` package.

Data access interfaces are located in the `repository` package.

### 5.2. Database Migrations

Liquibase is responsible for managing database schema changes
and migrations.

Hibernate validates mappings against the existing database schema.

```yaml
jpa:
  hibernate:
    ddl-auto: validate
```

Application configuration:

[application.yaml](../../src/main/resources/application.yaml)

### 5.3. Database Documentation

- [Logical Schema](../LOGICAL_SCHEMA.md)
- [Data Dictionary](../DATA_DICTIONARY.md)
- [Database Diagram](../DB_Scheme.png)

## 6. REST API

The front-end communicates with the back-end through a REST API.

### 6.1. Authentication Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | /api/auth/csrf | Obtain a CSRF token |
| POST | /api/auth/register | Register a new user |
| POST | /api/auth/login | Authenticate a user |
| GET | /api/auth/me | Retrieve the current user |
| POST | /api/auth/logout | Terminate the current session |

### 6.2. User Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | /api/users/{id} | Retrieve user information |
| PUT | /api/users/{id} | Update user information |
| DELETE | /api/users/{id} | Delete a user |

### 6.3. Transaction Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | /api/users/{id}/transactions | Create a transaction |
| GET | /api/users/{id}/transactions | Retrieve transaction history |
| GET | /api/users/{id}/transactions/{transactionId} | Retrieve a specific transaction |
| PUT | /api/users/{id}/transactions/{transactionId} | Update a transaction |
| DELETE | /api/users/{id}/transactions/{transactionId} | Delete a transaction |
| GET | /api/users/{id}/transactions/recent | Retrieve recent transactions |
| GET | /api/users/{id}/transactions/date/{date} | Filter transactions by date |
| GET | /api/users/{id}/transactions/filter | Filter transactions by date range |

### 6.4. API Documentation

API documentation is maintained in the `docs/api` directory.

Available documentation:

- [OpenAPI Specification](../api/openapi.yaml)
- [API README](../api/README.md)
- [API Endpoint Reference](../api/reference/ENDPOINTS.md)
- [Postman Collection](../api/examples/postman_collection.json)
- [Getting Started Guide](../api/guides/GETTING_STARTED.md)
- [Integration Guide](../api/guides/INTEGRATION.md)

The endpoint tables above describe the primary operations
implemented in the current back-end MVP.

The existing API design documentation may also include
functionality planned for further development.

## 7. Authentication and Security

Application security is implemented using Spring Security.

The security configuration includes:

- Session-based authentication.
- BCrypt password hashing.
- CSRF protection.
- Authorization checks for user-specific resources.
- Restrictions on protected API endpoints.
- HTTP-only session cookies.
- SameSite cookie configuration.

Security configuration is located in `SecurityConfig.java`.

Sensitive infrastructure configuration is supplied through
environment variables.

Examples include:

```text
DB_URL
DB_USERNAME
DB_PASSWORD
CLOUDINARY_CLOUD_NAME
CLOUDINARY_API_KEY
CLOUDINARY_API_SECRET
```

## 8. Centralized Exception Handling

Centralized REST API exception handling is implemented
in `GlobalExceptionHandler.java`.

The implementation uses Spring MVC's `@RestControllerAdvice`
and extends `ResponseEntityExceptionHandler`.

The handler provides consistent JSON error responses
containing an HTTP status and an error message.

### 8.1. Supported Error Scenarios

| Exception or scenario | HTTP status |
|---|---|
| UserNotFoundException | 404 Not Found |
| CurrencyNotFoundException | 404 Not Found |
| UserAlreadyExistsException | 409 Conflict |
| Invalid request parameters | 400 Bad Request |
| ResponseStatusException | Corresponding HTTP status |

The existing domain-specific exception classes remain separate
from the centralized response handling mechanism.

### 8.2. Error Response Structure

```json
{
  "status": 400,
  "message": "Amount must be positive"
}
```

### 8.3. Manual Verification

Centralized exception handling was verified using actual
HTTP requests against the locally running Spring Boot application.

#### Test 01 — Invalid Transaction Amount

Request:

```http
POST /api/users/10/transactions
```

Request body:

```json
{
  "amount": -25,
  "currencyCode": "EUR",
  "transactionDate": "2026-12-18",
  "description": "Invalid transaction test"
}
```

Expected HTTP status: 400.

Actual response:

```json
{
  "status": 400,
  "message": "Amount must be positive"
}
```

Result: PASS.

#### Test 02 — Duplicate User Registration

Request:

```http
POST /api/auth/register
```

The request attempts to register a user with an email address
that already exists in the database.

Expected HTTP status: 409.

Actual response:

```json
{
  "status": 409,
  "message": "User already exists with this email"
}
```

Result: PASS.

### 8.4. Verification Evidence

![Centralized Exception Handling](evidence/04-error-responses.png)

### 8.5. Automated Verification

Five additional MockMvc tests verify the centralized
exception handling implementation.

The tests cover:

- Missing user.
- Missing currency.
- Duplicate user.
- Explicit HTTP status exception.
- Invalid request path variable.

The exception handler applies to REST controllers.
Spring Security filter errors may be handled separately
by the security configuration.

## 9. Structured Logging

Structured application logging is implemented using
SLF4J, Logback, and Spring Boot's structured logging support.

### 9.1. Logging Configuration

The following configuration enables Logstash JSON logging:

```yaml
logging:
  structured:
    format:
      console: logstash
  level:
    liquibase: INFO
```

### 9.2. Structured Log Fields

API error records include structured fields such as:

| Field | Description |
|---|---|
| @timestamp | Event timestamp |
| message | Human-readable event description |
| logger_name | Source logger |
| thread_name | Request processing thread |
| level | Logging severity |
| event | Application event identifier |
| status | HTTP response status |
| exception | Exception class name |

### 9.3. Example Log Record

The following example contains selected fields from
an actual API error record:

```json
{
  "message": "API request failed",
  "level": "WARN",
  "event": "api_error",
  "status": 409,
  "exception": "UserAlreadyExistsException"
}
```

The handler uses WARN for client errors and ERROR
for handled server errors.

Structured logging improves log filtering, diagnostics,
and the ability to process logs programmatically.

### 9.4. Verification Evidence

![Structured JSON Logging](evidence/05-structured-logging.png)

The runtime logs confirm structured JSON logging
for both HTTP 400 and HTTP 409 error responses.

## 10. Automated Testing

Automated testing is implemented using JUnit 5,
Mockito, and MockMvc.

Test source code:

[src/test/java](../../src/test/java)

### 10.1. Testing Approach

Unit tests isolate service-layer business logic
from external dependencies.

Mockito is used to mock repositories and other
dependencies during testing.

MockMvc is used to verify HTTP response status codes
and JSON error response structures.

### 10.2. Test Classes

```text
src/test/java/com/example/personal_finance_manager/
├── controller/
│   └── api/
│       └── GlobalExceptionHandlerTest.java
├── service/
│   ├── AuthServiceTest.java
│   ├── CategoryServiceTest.java
│   ├── CustomUserDetailsServiceTest.java
│   ├── ReceiptServiceTest.java
│   ├── TransactionServiceTest.java
│   └── UserServiceTest.java
└── ApplicationTests.java
```

### 10.3. Test Execution Results

| Test class | Tests | Result |
|---|---:|---|
| ApplicationTests | 1 | PASS |
| AuthServiceTest | 4 | PASS |
| CategoryServiceTest | 16 | PASS |
| CustomUserDetailsServiceTest | 2 | PASS |
| ReceiptServiceTest | 12 | PASS |
| TransactionServiceTest | 24 | PASS |
| UserServiceTest | 15 | PASS |
| GlobalExceptionHandlerTest | 5 | PASS |
| **Total** | **79** | **PASS** |

Final local test execution:

```text
Tests run: 79
Failures: 0
Errors: 0
Skipped: 0
```

The test suite contains 73 service-layer tests,
5 exception-handler tests, and 1 application test.

## 11. Code Coverage

Code coverage is measured using JaCoCo.

The Back-end assessment criterion requires at least
70% unit test coverage of business logic.

Business logic in this project is primarily implemented
in the following package:

```text
com.example.personal_finance_manager.service
```

### 11.1. Coverage Before Improvements

| Metric | Initial coverage |
|---|---:|
| Service layer instruction coverage | 13% |
| Service layer branch coverage | 20% |
| Covered service lines | 27 / 153 |
| Covered service methods | 4 / 35 |

![Coverage Before Improvements](evidence/01-coverage-before.png)

### 11.2. Coverage After Improvements

| Metric | Final coverage |
|---|---:|
| Service layer instruction coverage | 100% |
| Service layer branch coverage | 100% |
| Covered service lines | 153 / 153 |
| Covered service methods | 35 / 35 |
| Covered service instructions | 704 / 704 |
| Covered service branches | 68 / 68 |

![Final Service Layer Coverage](evidence/03-service-coverage.png)

### 11.3. Coverage Comparison

| Metric | Before | After |
|---|---:|---:|
| Service instruction coverage | 13% | 100% |
| Service branch coverage | 20% | 100% |
| Covered service lines | 27 | 153 |
| Covered service methods | 4 | 35 |

The measured service-layer coverage exceeds
the required 70% business logic coverage threshold.

### 11.4. Overall Back-end Coverage

| Metric | Final coverage |
|---|---:|
| Overall instruction coverage | 56% |
| Overall branch coverage | 81% |
| Service layer instruction coverage | 100% |
| Service layer branch coverage | 100% |

![Overall Back-end Coverage](evidence/02-coverage-after.png)

Overall code coverage includes controllers, configuration,
DTOs, exception handling, and other application components.

Therefore, overall coverage and service-layer coverage
represent different measurement scopes.

Full service-layer coverage does not guarantee
the absence of defects and does not replace integration
or end-to-end testing.

## 12. Code Quality Verification

The project uses automated tools to verify
code formatting, static analysis, and test coverage.

| Tool | Purpose | Final result |
|---|---|---|
| Maven | Project build | SUCCESS |
| JUnit 5 | Automated testing | 79 passed |
| Mockito | Dependency isolation | PASS |
| MockMvc | Exception response verification | PASS |
| JaCoCo | Coverage report | Generated |
| Spotless | Code formatting verification | 47 clean files |
| SpotBugs | Static analysis | 0 reported violations |

### 12.1. Build Verification

The following Maven command executes the build
and configured verification tasks:

```powershell
.\mvnw.cmd clean verify
```

Final verification result:

```text
Tests run: 79, Failures: 0, Errors: 0, Skipped: 0

Spotless: 47 files clean

BugInstance size is 0
Error size is 0
No errors/warnings found

BUILD SUCCESS
```

### 12.2. Build Evidence

![Successful Maven Build](evidence/06-build-success.png)

## 13. Reproducing Test Results

### 13.1. Requirements

- Java 21.
- Git.
- Access to Maven dependencies.
- Maven Wrapper included in the repository.

### 13.2. Clone the Repository

```bash
git clone -b backend-submission https://github.com/diploma-project-2026/personal-finance-manager-API.git
cd personal-finance-manager-API
```

Access permissions may be required to clone the repository.

### 13.3. Run Verification on Windows

```powershell
.\mvnw.cmd clean verify
```

### 13.4. Run Verification on Linux or macOS

```bash
./mvnw clean verify
```

The verification process includes:

1. Source code compilation.
2. Automated test execution.
3. JaCoCo report generation.
4. JAR artifact creation.
5. Spotless formatting verification.
6. SpotBugs static analysis.

### 13.5. View Coverage Reports

The generated JaCoCo HTML report is available at:

```text
target/site/jacoco/index.html
```

To inspect business logic coverage, open:

```text
com.example.personal_finance_manager.service
```

Individual test execution reports are available at:

```text
target/surefire-reports/
```

## 14. Production Deployment

The application is containerized using Docker and deployed on Render.
PostgreSQL is used as the persistent database.

The back-end submission version was successfully verified through
GitHub Actions and deployed to the production environment.

### 14.1. Continuous Integration Results

| Parameter | Value |
|---|---|
| Workflow | CI Pipeline |
| Run number | #45 |
| Branch | backend-submission |
| Verified commit | fedc172 |
| Status | SUCCESS |
| Execution time | 3 minutes 46 seconds |
| Generated artifacts | 6 |

All pipeline stages completed successfully:

- Backend tests and quality checks.
- Frontend tests and build.
- ML Worker Docker build.
- Docker integration tests.

The pipeline generated test results, code coverage, static analysis
reports, build artifacts, and container integration reports.

Non-blocking GitHub Actions deprecation warnings were present.

### CI Verification Evidence

![Successful CI Pipeline](evidence/07-ci-pipeline-success.png)

### 14.2. Production Environment

| Parameter | Value |
|---|---|
| Hosting platform | Render |
| Deployment method | Docker |
| Deployment branch | backend-submission |
| Verified deployed code commit | fedc172 |
| Deployment status | Live |
| Deployment date | December 18, 2026 |
| Deployment trigger | Branch update |
| Database | PostgreSQL |

Public application URL:

[Personal Finance Manager](https://personal-finance-manager-api-1flr.onrender.com)

The application is available to external users. The Render free instance
may require additional startup time after periods of inactivity.

### 14.3. Production Verification

After successful deployment, the following manual functional checks
were performed:

| Verification scenario | Result |
|---|---|
| Login using an existing account | PASS |
| Retrieval of previously created transactions | PASS |
| Creation of a new transaction | PASS |
| Data persistence after page refresh | PASS |
| Deletion of a test transaction | PASS |

Existing user data remained available after deployment.

The verification confirms that the updated back-end preserves the
tested application functionality and database persistence.

### 14.4. Deployment Evidence

![Successful Production Deployment](evidence/08-production-deployment.png)

The evidence refers to the verified application code commit fedc172.
Subsequent documentation-only commits do not change this tested code.

### 14.5. Related Documentation

- [CI/CD Documentation](../ci-cd/README.md)
- [Containerization Documentation](../containerization/README.md)
- [CI Workflow](../../.github/workflows/ci.yml)
- [Automated Tests Workflow](../../.github/workflows/automated-tests.yml)

## 15. Back-end Assessment Criteria

| Assessment requirement | Implementation | Verification |
|---|---|---|
| Modern server-side framework | Spring Boot, Spring MVC | Inspect pom.xml and execute the application |
| Database and ORM | PostgreSQL, Spring Data JPA, Hibernate | Inspect entities, repositories, and database configuration |
| Layered architecture | Controller, Service, Repository, DTO | Inspect Java package structure |
| SOLID principles | Separation of responsibilities, dependency injection, repository interfaces | Review service and repository implementations |
| API documentation | OpenAPI specification, endpoint reference, Postman collection | Inspect docs/api |
| Centralized exception handling | GlobalExceptionHandler | Execute HTTP error scenarios and automated tests |
| Structured logging | Logstash JSON logging, SLF4J | Inspect application runtime logs |
| Production deployment | Render, Docker | Open the deployed application and check its active commit |
| Business logic unit tests | JUnit 5 and Mockito service tests | Execute Maven clean verify |
| Minimum 70% business logic coverage | JaCoCo service-layer report | Verify 100% instruction and branch coverage |

## 16. Current Implementation Scope

The submitted version represents the back-end
of the current application MVP.

The existence of domain entities and service logic
does not necessarily mean that all corresponding
features are exposed through public REST endpoints.

Full receipt processing integration with the ML Worker
and further expansion of application features
are separate development activities.

The coverage results in this document apply
to the analyzed Java back-end, not the Python ML Worker
or the React front-end.

## 17. Verification Evidence

| File | Description |
|---|---|
| [01-coverage-before.png](evidence/01-coverage-before.png) | Initial service-layer code coverage |
| [02-coverage-after.png](evidence/02-coverage-after.png) | Final overall JaCoCo coverage |
| [03-service-coverage.png](evidence/03-service-coverage.png) | 100% service-layer instruction and branch coverage |
| [04-error-responses.png](evidence/04-error-responses.png) | Manual HTTP error response verification |
| [05-structured-logging.png](evidence/05-structured-logging.png) | Structured JSON application logs |
| [06-build-success.png](evidence/06-build-success.png) | Successful Maven build and automated verification |
| [07-ci-pipeline-success.png](evidence/07-ci-pipeline-success.png) | Successful GitHub Actions CI Pipeline #45 |
| [08-production-deployment.png](evidence/08-production-deployment.png) | Successful production deployment on Render |

Screenshots document local verification, automated testing,
continuous integration, and production deployment.

## 18. Conclusion

The Personal Finance Manager back-end is implemented
using Spring Boot, PostgreSQL, and Hibernate.

The project provides a layered architecture,
REST API functionality, centralized exception handling,
structured logging, and automated testing.

Final verification results:

- 79 automated tests passed.
- 0 test failures.
- 0 test errors.
- 100% service-layer instruction coverage.
- 100% service-layer branch coverage.
- 56% overall instruction coverage.
- 81% overall branch coverage.
- Spotless verification passed.
- SpotBugs reported no violations.
- Maven BUILD SUCCESS.
- GitHub Actions CI Pipeline #45 completed successfully.
- Back-end code commit fedc172 successfully deployed on Render.
- Production functional verification completed successfully.
- Existing user data remained available after deployment.

The measured business logic coverage exceeds the required 70% threshold.

Public application: [Personal Finance Manager](https://personal-finance-manager-api-1flr.onrender.com).

The results are supported by the source code,
automated tests, coverage reports, application logs, CI pipeline results,
deployment records, and verification screenshots included in this repository.