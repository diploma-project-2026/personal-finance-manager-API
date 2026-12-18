package com.example.personal_finance_manager.exception;

import lombok.extern.slf4j.Slf4j;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.context.request.WebRequest;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.web.servlet.mvc.method.annotation.ResponseEntityExceptionHandler;

@Slf4j
@RestControllerAdvice(basePackages = "com.example.personal_finance_manager.controller.api")
public class GlobalExceptionHandler extends ResponseEntityExceptionHandler {

  @ExceptionHandler({UserNotFoundException.class, CurrencyNotFoundException.class})
  public ResponseEntity<ApiError> handleNotFound(RuntimeException exception) {
    return buildResponse(HttpStatus.NOT_FOUND, exception.getMessage(), exception);
  }

  @ExceptionHandler(UserAlreadyExistsException.class)
  public ResponseEntity<ApiError> handleConflict(UserAlreadyExistsException exception) {
    return buildResponse(HttpStatus.CONFLICT, exception.getMessage(), exception);
  }

  @Override
  protected ResponseEntity<Object> handleExceptionInternal(
      Exception exception,
      Object body,
      HttpHeaders headers,
      HttpStatusCode status,
      WebRequest request) {

    String message = defaultMessage(status);

    if (exception instanceof ResponseStatusException responseException
        && status.is4xxClientError()
        && responseException.getReason() != null) {
      message = responseException.getReason();
    }

    logError(status, exception);

    return super.handleExceptionInternal(
        exception, new ApiError(status.value(), message), headers, status, request);
  }

  private ResponseEntity<ApiError> buildResponse(
      HttpStatusCode status, String message, Exception exception) {

    logError(status, exception);

    return ResponseEntity.status(status).body(new ApiError(status.value(), message));
  }

  private void logError(HttpStatusCode status, Exception exception) {
    var event = status.is5xxServerError() ? log.atError() : log.atWarn();

    event
        .addKeyValue("event", "api_error")
        .addKeyValue("status", status.value())
        .addKeyValue("exception", exception.getClass().getSimpleName())
        .log("API request failed");
  }

  private String defaultMessage(HttpStatusCode status) {
    if (status.is5xxServerError()) {
      return "Internal server error";
    }

    HttpStatus httpStatus = HttpStatus.resolve(status.value());

    return httpStatus != null ? httpStatus.getReasonPhrase() : "Request failed";
  }

  public record ApiError(int status, String message) {}
}
