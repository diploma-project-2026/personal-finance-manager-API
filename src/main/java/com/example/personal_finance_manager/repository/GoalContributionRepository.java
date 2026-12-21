package com.example.personal_finance_manager.repository;

import com.example.personal_finance_manager.entity.GoalContribution;
import java.math.BigDecimal;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface GoalContributionRepository extends JpaRepository<GoalContribution, Long> {
  @Query("select sum(c.amount) from GoalContribution c where c.goal.id = :goalId")
  BigDecimal sumByGoalId(@Param("goalId") Long goalId);

  @Modifying
  @Query("delete from GoalContribution c where c.goal.id = :goalId")
  void deleteForGoal(@Param("goalId") Long goalId);
}
