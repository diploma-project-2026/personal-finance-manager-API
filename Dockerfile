FROM node:22-alpine AS frontend-build

WORKDIR /app

COPY frontend/pfm-frontend/package*.json ./
RUN npm ci

COPY frontend/pfm-frontend/ ./
RUN npm run build


FROM maven:3.9-eclipse-temurin-21 AS backend-build

WORKDIR /app

COPY pom.xml .
COPY src ./src

COPY --from=frontend-build /app/dist/ ./src/main/resources/static/

RUN mvn -B package spring-boot:repackage -DskipTests


FROM eclipse-temurin:21-jre-alpine

WORKDIR /app

RUN addgroup -S app && adduser -S app -G app

COPY --from=backend-build /app/target/personal-finance-manager-0.0.1-SNAPSHOT.jar app.jar

USER app

EXPOSE 10000

ENTRYPOINT ["java", "-XX:MaxRAMPercentage=50.0", "-jar", "app.jar"]