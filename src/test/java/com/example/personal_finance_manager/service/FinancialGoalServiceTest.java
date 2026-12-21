package com.example.personal_finance_manager.service;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import com.example.personal_finance_manager.entity.Currency;
import com.example.personal_finance_manager.entity.FinancialGoal;
import com.example.personal_finance_manager.entity.GoalContribution;
import com.example.personal_finance_manager.entity.User;
import com.example.personal_finance_manager.repository.CurrencyRepository;
import com.example.personal_finance_manager.repository.FinancialGoalRepository;
import com.example.personal_finance_manager.repository.GoalContributionRepository;
import com.example.personal_finance_manager.repository.UserRepository;
import java.math.BigDecimal;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

@ExtendWith(MockitoExtension.class)
class FinancialGoalServiceTest {
  @Mock private FinancialGoalRepository goals;
  @Mock private GoalContributionRepository contributions;
  @Mock private UserRepository users;
  @Mock private CurrencyRepository currencies;
  @InjectMocks private FinancialGoalService service;

  @Test
  void createsGoalAndInitialContribution() {
    when(users.findById(7L)).thenReturn(Optional.of(User.builder().id(7L).build()));
    when(currencies.findById("EUR"))
        .thenReturn(Optional.of(Currency.builder().code("EUR").build()));
    when(goals.save(any(FinancialGoal.class)))
        .thenAnswer(
            i -> {
              FinancialGoal goal = i.getArgument(0);
              goal.setId(8L);
              return goal;
            });
    var response =
        service.create(
            7L,
            new FinancialGoalService.GoalRequest(
                "Laptop", new BigDecimal("1000"), new BigDecimal("200")));
    assertEquals("8", response.id());
    assertEquals(new BigDecimal("200"), response.saved());
    verify(contributions)
        .save(argThat(contribution -> contribution.getAmount().equals(new BigDecimal("200"))));
  }

  @Test
  void addsContributionToPreviousSavings() {
    var goal =
        FinancialGoal.builder().id(8L).name("Laptop").targetAmount(new BigDecimal("1000")).build();
    when(goals.lockOwnedGoal(8L, 7L)).thenReturn(Optional.of(goal));
    when(contributions.sumByGoalId(8L)).thenReturn(new BigDecimal("200"));
    when(goals.save(goal)).thenReturn(goal);
    var result =
        service.update(
            7L,
            8L,
            new FinancialGoalService.GoalRequest(
                "Laptop", new BigDecimal("1000"), new BigDecimal("50")));
    assertEquals(new BigDecimal("250"), result.saved());
    verify(contributions).save(any(GoalContribution.class));
  }

  @Test
  void rejectsNegativeContribution() {
    var request =
        new FinancialGoalService.GoalRequest("Laptop", BigDecimal.TEN, new BigDecimal("-1"));
    assertEquals(
        HttpStatus.BAD_REQUEST,
        assertThrows(ResponseStatusException.class, () -> service.create(7L, request))
            .getStatusCode());
    verifyNoInteractions(goals, contributions);
  }

  @Test
  void rejectsDeletingOtherUsersGoal() {
    when(goals.lockOwnedGoal(8L, 7L)).thenReturn(Optional.empty());
    assertEquals(
        HttpStatus.NOT_FOUND,
        assertThrows(ResponseStatusException.class, () -> service.delete(7L, 8L)).getStatusCode());
    verifyNoInteractions(contributions);
    verify(goals, never()).delete(any());
  }
}
