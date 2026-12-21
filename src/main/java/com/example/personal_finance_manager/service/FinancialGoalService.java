package com.example.personal_finance_manager.service;

import com.example.personal_finance_manager.entity.FinancialGoal;
import com.example.personal_finance_manager.entity.GoalContribution;
import com.example.personal_finance_manager.repository.CurrencyRepository;
import com.example.personal_finance_manager.repository.FinancialGoalRepository;
import com.example.personal_finance_manager.repository.GoalContributionRepository;
import com.example.personal_finance_manager.repository.UserRepository;
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

@Service
@RequiredArgsConstructor
public class FinancialGoalService {
  private static final BigDecimal MAX_AMOUNT = new BigDecimal("99999999999999999.99");
  private final FinancialGoalRepository goals;
  private final GoalContributionRepository contributions;
  private final UserRepository users;
  private final CurrencyRepository currencies;

  public record GoalRequest(String name, BigDecimal target, BigDecimal contribution) {}

  public record GoalView(String id, String name, BigDecimal target, BigDecimal saved) {}

  @Transactional(readOnly = true)
  public List<GoalView> list(Long userId) {
    return goals.findByUserIdOrderByIdAsc(userId).stream()
        .map(goal -> view(goal, saved(goal.getId())))
        .toList();
  }

  @Transactional
  public GoalView create(Long userId, GoalRequest request) {
    BigDecimal contribution = validate(request);
    var user =
        users
            .findById(userId)
            .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "User not found"));
    var currency =
        currencies
            .findById("EUR")
            .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "EUR not found"));
    var goal =
        goals.save(
            FinancialGoal.builder()
                .user(user)
                .currency(currency)
                .name(request.name().strip())
                .targetAmount(request.target())
                .build());
    contribute(goal, contribution);
    return view(goal, contribution);
  }

  @Transactional
  public GoalView update(Long userId, Long id, GoalRequest request) {
    BigDecimal contribution = validate(request);
    var goal = owned(userId, id);
    BigDecimal total = saved(id).add(contribution);
    if (total.compareTo(MAX_AMOUNT) > 0) {
      throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Saved amount is too large");
    }
    goal.setName(request.name().strip());
    goal.setTargetAmount(request.target());
    contribute(goal, contribution);
    return view(goals.save(goal), total);
  }

  @Transactional
  public void delete(Long userId, Long id) {
    var goal = owned(userId, id);
    contributions.deleteForGoal(id);
    goals.delete(goal);
  }

  private FinancialGoal owned(Long userId, Long id) {
    return goals
        .lockOwnedGoal(id, userId)
        .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Goal not found"));
  }

  private BigDecimal saved(Long id) {
    var total = contributions.sumByGoalId(id);
    return total == null ? BigDecimal.ZERO : total;
  }

  private void contribute(FinancialGoal goal, BigDecimal amount) {
    if (amount.signum() > 0) {
      contributions.save(
          GoalContribution.builder()
              .goal(goal)
              .amount(amount)
              .contributionDate(LocalDate.now())
              .build());
    }
  }

  private BigDecimal validate(GoalRequest request) {
    if (request.name() == null || request.name().isBlank() || request.name().length() > 150) {
      throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Invalid goal name");
    }
    if (!validAmount(request.target()) || request.target().signum() == 0) {
      throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Target must be positive");
    }
    var contribution = request.contribution() == null ? BigDecimal.ZERO : request.contribution();
    if (!validAmount(contribution)) {
      throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Invalid contribution");
    }
    return contribution;
  }

  private boolean validAmount(BigDecimal amount) {
    return amount != null
        && amount.signum() >= 0
        && amount.stripTrailingZeros().scale() <= 2
        && amount.compareTo(MAX_AMOUNT) <= 0;
  }

  private GoalView view(FinancialGoal goal, BigDecimal saved) {
    return new GoalView(goal.getId().toString(), goal.getName(), goal.getTargetAmount(), saved);
  }
}
