package com.example.personal_finance_manager.repository;

import com.example.personal_finance_manager.entity.FinancialGoal;
import jakarta.persistence.LockModeType;
import java.util.List;
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface FinancialGoalRepository extends JpaRepository<FinancialGoal, Long> {
  List<FinancialGoal> findByUserIdOrderByIdAsc(Long userId);

  @Lock(LockModeType.PESSIMISTIC_WRITE)
  @Query("select g from FinancialGoal g where g.id = :id and g.user.id = :userId")
  Optional<FinancialGoal> lockOwnedGoal(@Param("id") Long id, @Param("userId") Long userId);
}
