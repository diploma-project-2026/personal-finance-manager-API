package com.example.personal_finance_manager.repository;

import com.example.personal_finance_manager.entity.Budget;
import java.time.LocalDate;
import java.util.List;
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;

public interface BudgetRepository extends JpaRepository<Budget, Long> {
  List<Budget> findByUserIdOrderByBudgetMonthDescIdAsc(Long userId);

  Optional<Budget> findByIdAndUserId(Long id, Long userId);

  Optional<Budget> findByUserIdAndCategoryIdAndBudgetMonth(
      Long userId, Long categoryId, LocalDate month);
}
