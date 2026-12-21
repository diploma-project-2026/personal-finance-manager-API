package com.example.personal_finance_manager.service;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import com.example.personal_finance_manager.entity.Budget;
import com.example.personal_finance_manager.entity.Category;
import com.example.personal_finance_manager.entity.Currency;
import com.example.personal_finance_manager.entity.User;
import com.example.personal_finance_manager.enums.TransactionType;
import com.example.personal_finance_manager.repository.BudgetRepository;
import com.example.personal_finance_manager.repository.CategoryRepository;
import com.example.personal_finance_manager.repository.CurrencyRepository;
import com.example.personal_finance_manager.repository.UserRepository;
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

@ExtendWith(MockitoExtension.class)
class BudgetServiceTest {
  @Mock private BudgetRepository budgets;
  @Mock private CategoryRepository categories;
  @Mock private UserRepository users;
  @Mock private CurrencyRepository currencies;
  @InjectMocks private BudgetService service;

  private final BudgetService.BudgetRequest request =
      new BudgetService.BudgetRequest(4L, "2026-12", new BigDecimal("300.00"));

  private Category category(TransactionType type) {
    return Category.builder().id(4L).type(type).active(true).build();
  }

  @Test
  void createsMonthlyBudgetWithExpenseCategory() {
    when(categories.findByIdAndUserId(4L, 7L))
        .thenReturn(Optional.of(category(TransactionType.EXPENSE)));
    when(users.findById(7L)).thenReturn(Optional.of(User.builder().id(7L).build()));
    when(currencies.findById("EUR"))
        .thenReturn(Optional.of(Currency.builder().code("EUR").build()));
    when(budgets.saveAndFlush(any(Budget.class)))
        .thenAnswer(
            i -> {
              Budget budget = i.getArgument(0);
              budget.setId(8L);
              assertEquals(LocalDate.of(2026, 12, 1), budget.getBudgetMonth());
              return budget;
            });
    var result = service.create(7L, request);
    assertEquals("8", result.id());
    assertEquals("4", result.categoryId());
    assertEquals(new BigDecimal("300.00"), result.limit());
  }

  @Test
  void rejectsIncomeCategory() {
    when(categories.findByIdAndUserId(4L, 7L))
        .thenReturn(Optional.of(category(TransactionType.INCOME)));
    assertEquals(
        HttpStatus.BAD_REQUEST,
        assertThrows(ResponseStatusException.class, () -> service.create(7L, request))
            .getStatusCode());
    verifyNoInteractions(budgets);
  }

  @Test
  void rejectsDuplicateMonthlyBudget() {
    when(categories.findByIdAndUserId(4L, 7L))
        .thenReturn(Optional.of(category(TransactionType.EXPENSE)));
    when(budgets.findByUserIdAndCategoryIdAndBudgetMonth(7L, 4L, LocalDate.of(2026, 12, 1)))
        .thenReturn(Optional.of(Budget.builder().id(8L).build()));
    assertEquals(
        HttpStatus.CONFLICT,
        assertThrows(ResponseStatusException.class, () -> service.create(7L, request))
            .getStatusCode());
    verify(budgets, never()).saveAndFlush(any());
  }

  @Test
  void rejectsWrongOwner() {
    when(budgets.findByIdAndUserId(8L, 7L)).thenReturn(Optional.empty());
    assertEquals(
        HttpStatus.NOT_FOUND,
        assertThrows(ResponseStatusException.class, () -> service.delete(7L, 8L)).getStatusCode());
    verify(budgets, never()).delete(any());
  }

  @Test
  void rejectsInvalidMonth() {
    var invalid = new BudgetService.BudgetRequest(4L, "2026-13", BigDecimal.TEN);
    assertEquals(
        HttpStatus.BAD_REQUEST,
        assertThrows(ResponseStatusException.class, () -> service.create(7L, invalid))
            .getStatusCode());
    verifyNoInteractions(budgets, categories);
  }
}
