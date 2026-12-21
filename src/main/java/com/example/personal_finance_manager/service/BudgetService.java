package com.example.personal_finance_manager.service;

import com.example.personal_finance_manager.entity.Budget;
import com.example.personal_finance_manager.entity.Category;
import com.example.personal_finance_manager.enums.TransactionType;
import com.example.personal_finance_manager.repository.BudgetRepository;
import com.example.personal_finance_manager.repository.CategoryRepository;
import com.example.personal_finance_manager.repository.CurrencyRepository;
import com.example.personal_finance_manager.repository.UserRepository;
import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.YearMonth;
import java.time.format.DateTimeParseException;
import java.util.List;
import lombok.RequiredArgsConstructor;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

@Service
@RequiredArgsConstructor
public class BudgetService {
  private final BudgetRepository budgets;
  private final CategoryRepository categories;
  private final UserRepository users;
  private final CurrencyRepository currencies;

  public record BudgetRequest(Long categoryId, String month, BigDecimal limit) {}

  public record BudgetView(String id, String categoryId, String month, BigDecimal limit) {}

  @Transactional(readOnly = true)
  public List<BudgetView> list(Long userId) {
    return budgets.findByUserIdOrderByBudgetMonthDescIdAsc(userId).stream()
        .map(this::view)
        .toList();
  }

  @Transactional
  public BudgetView create(Long userId, BudgetRequest request) {
    LocalDate month = month(request.month());
    validateLimit(request.limit());
    Category category = category(userId, request.categoryId(), null);
    checkDuplicate(userId, category.getId(), month, null);
    var user =
        users
            .findById(userId)
            .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "User not found"));
    var currency =
        currencies
            .findById("EUR")
            .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "EUR not found"));
    return save(
        Budget.builder()
            .user(user)
            .category(category)
            .currency(currency)
            .budgetMonth(month)
            .limitAmount(request.limit())
            .build());
  }

  @Transactional
  public BudgetView update(Long userId, Long id, BudgetRequest request) {
    var budget = owned(userId, id);
    LocalDate month = month(request.month());
    validateLimit(request.limit());
    Category category = category(userId, request.categoryId(), budget.getCategory().getId());
    checkDuplicate(userId, category.getId(), month, id);
    budget.setCategory(category);
    budget.setBudgetMonth(month);
    budget.setLimitAmount(request.limit());
    return save(budget);
  }

  @Transactional
  public void delete(Long userId, Long id) {
    budgets.delete(owned(userId, id));
  }

  private Budget owned(Long userId, Long id) {
    return budgets
        .findByIdAndUserId(id, userId)
        .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Budget not found"));
  }

  private Category category(Long userId, Long categoryId, Long previousId) {
    if (categoryId == null) {
      throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Select a real expense category");
    }
    var category =
        categories
            .findByIdAndUserId(categoryId, userId)
            .orElseThrow(
                () -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Category not found"));
    if (category.getType() != TransactionType.EXPENSE
        || (!category.isActive() && !categoryId.equals(previousId))) {
      throw new ResponseStatusException(
          HttpStatus.BAD_REQUEST, "Select an active expense category");
    }
    return category;
  }

  private void checkDuplicate(Long userId, Long categoryId, LocalDate month, Long id) {
    var existing = budgets.findByUserIdAndCategoryIdAndBudgetMonth(userId, categoryId, month);
    if (existing.isPresent() && !existing.get().getId().equals(id)) {
      throw new ResponseStatusException(
          HttpStatus.CONFLICT, "Budget already exists for this month and category");
    }
  }

  private BudgetView save(Budget budget) {
    try {
      return view(budgets.saveAndFlush(budget));
    } catch (DataIntegrityViolationException e) {
      throw new ResponseStatusException(
          HttpStatus.CONFLICT, "Cannot save duplicate or invalid budget");
    }
  }

  private LocalDate month(String value) {
    if (value == null || !value.matches("[0-9]{4}-[0-9]{2}")) {
      throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Month must use YYYY-MM");
    }
    try {
      YearMonth result = YearMonth.parse(value);
      if (result.getYear() < 1) {
        throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Invalid budget year");
      }
      return result.atDay(1);
    } catch (DateTimeParseException e) {
      throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Invalid budget month");
    }
  }

  private void validateLimit(BigDecimal value) {
    if (value == null
        || value.signum() <= 0
        || value.stripTrailingZeros().scale() > 2
        || value.compareTo(new BigDecimal("99999999999999999.99")) > 0) {
      throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Invalid budget limit");
    }
  }

  private BudgetView view(Budget budget) {
    return new BudgetView(
        budget.getId().toString(),
        budget.getCategory().getId().toString(),
        YearMonth.from(budget.getBudgetMonth()).toString(),
        budget.getLimitAmount());
  }
}
