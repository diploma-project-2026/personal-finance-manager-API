package com.example.personal_finance_manager.service;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import com.example.personal_finance_manager.dto.auth.RegisterRequest;
import com.example.personal_finance_manager.exception.UserAlreadyExistsException;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.http.HttpStatus;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.web.server.ResponseStatusException;

@ExtendWith(MockitoExtension.class)
class AuthServiceTest {

  @Mock private UserService userService;
  @Mock private PasswordEncoder passwordEncoder;
  @InjectMocks private AuthService authService;

  @Test
  void registerTrimsEmailAndStoresEncodedPassword() {
    String password = "test-password";
    when(passwordEncoder.encode(password)).thenReturn("encoded-value");

    authService.register(new RegisterRequest(" test@example.com ", password));

    verify(userService).createUser("test@example.com", "encoded-value");
  }

  @Test
  void registerAllowsExactly72Utf8Bytes() {
    String password = "é".repeat(36);
    when(passwordEncoder.encode(password)).thenReturn("encoded-value");

    authService.register(new RegisterRequest("test@example.com", password));

    verify(userService).createUser("test@example.com", "encoded-value");
  }

  @Test
  void registerRejectsPasswordsOver72Utf8Bytes() {
    var error =
        assertThrows(
            ResponseStatusException.class,
            () -> authService.register(new RegisterRequest("test@example.com", "é".repeat(37))));

    assertEquals(HttpStatus.BAD_REQUEST, error.getStatusCode());
    verifyNoInteractions(passwordEncoder, userService);
  }

  @Test
  void registerPropagatesDuplicateUserFailure() {
    when(passwordEncoder.encode("test-password")).thenReturn("encoded-value");
    doThrow(new UserAlreadyExistsException())
        .when(userService)
        .createUser("test@example.com", "encoded-value");

    assertThrows(
        UserAlreadyExistsException.class,
        () -> authService.register(new RegisterRequest("test@example.com", "test-password")));
  }
}
