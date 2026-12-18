package com.example.personal_finance_manager.controller.api;

import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import com.example.personal_finance_manager.exception.CurrencyNotFoundException;
import com.example.personal_finance_manager.exception.GlobalExceptionHandler;
import com.example.personal_finance_manager.exception.UserAlreadyExistsException;
import com.example.personal_finance_manager.exception.UserNotFoundException;
import com.example.personal_finance_manager.mapper.UserMapper;
import com.example.personal_finance_manager.service.TransactionService;
import com.example.personal_finance_manager.service.UserService;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.server.ResponseStatusException;

@ExtendWith(MockitoExtension.class)
class GlobalExceptionHandlerTest {

  @Mock private UserService userService;
  @Mock private UserMapper userMapper;
  @Mock private TransactionService transactionService;

  private MockMvc mockMvc;

  @BeforeEach
  void setUp() {
    mockMvc =
        MockMvcBuilders.standaloneSetup(
                new UserController(userService, userMapper),
                new TransactionController(transactionService))
            .setControllerAdvice(new GlobalExceptionHandler())
            .build();
  }

  @Test
  void shouldReturn404WhenUserNotFound() throws Exception {
    when(userService.getUser(7L)).thenThrow(new UserNotFoundException());

    mockMvc
        .perform(get("/api/users/7"))
        .andExpect(status().isNotFound())
        .andExpect(jsonPath("$.status").value(404))
        .andExpect(jsonPath("$.message").value("User not found"));
  }

  @Test
  void shouldReturn404WhenCurrencyNotFound() throws Exception {
    when(userService.updateUser(7L, null, "ZZZ")).thenThrow(new CurrencyNotFoundException());

    mockMvc
        .perform(
            put("/api/users/7")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"currencyCode\":\"ZZZ\"}"))
        .andExpect(status().isNotFound())
        .andExpect(jsonPath("$.status").value(404))
        .andExpect(jsonPath("$.message").value("Currency not found"));
  }

  @Test
  void shouldReturn409WhenUserAlreadyExists() throws Exception {
    when(userService.updateUser(7L, "duplicate@example.com", null))
        .thenThrow(new UserAlreadyExistsException());

    mockMvc
        .perform(
            put("/api/users/7")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"email\":\"duplicate@example.com\"}"))
        .andExpect(status().isConflict())
        .andExpect(jsonPath("$.status").value(409))
        .andExpect(jsonPath("$.message").value("User already exists with this email"));
  }

  @Test
  void shouldHandleResponseStatusException() throws Exception {
    when(transactionService.getById(7L, 99L))
        .thenThrow(new ResponseStatusException(HttpStatus.NOT_FOUND, "Transaction not found"));

    mockMvc
        .perform(get("/api/users/7/transactions/99"))
        .andExpect(status().isNotFound())
        .andExpect(jsonPath("$.status").value(404))
        .andExpect(jsonPath("$.message").value("Transaction not found"));
  }

  @Test
  void shouldHandleInvalidPathVariable() throws Exception {
    mockMvc
        .perform(get("/api/users/7/transactions/invalid"))
        .andExpect(status().isBadRequest())
        .andExpect(jsonPath("$.status").value(400))
        .andExpect(jsonPath("$.message").value("Bad Request"));
  }
}
