package cn.pepsiyoung.fund.research.api;

import cn.pepsiyoung.fund.research.service.FundNotFoundException;
import jakarta.validation.ConstraintViolationException;
import java.time.OffsetDateTime;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class ApiExceptionHandler {

  @ExceptionHandler(FundNotFoundException.class)
  public ResponseEntity<ApiErrorResponse> handleNotFound(FundNotFoundException exception) {
    return ResponseEntity.status(HttpStatus.NOT_FOUND).body(
        new ApiErrorResponse("FUND_NOT_FOUND", exception.getMessage(), OffsetDateTime.now())
    );
  }

  @ExceptionHandler(ConstraintViolationException.class)
  public ResponseEntity<ApiErrorResponse> handleValidation(ConstraintViolationException exception) {
    return ResponseEntity.badRequest().body(
        new ApiErrorResponse("INVALID_REQUEST", exception.getMessage(), OffsetDateTime.now())
    );
  }
}
