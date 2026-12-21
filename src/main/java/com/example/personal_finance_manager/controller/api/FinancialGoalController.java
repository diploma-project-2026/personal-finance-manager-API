package com.example.personal_finance_manager.controller.api;

import com.example.personal_finance_manager.service.FinancialGoalService;
import com.example.personal_finance_manager.service.FinancialGoalService.GoalRequest;
import com.example.personal_finance_manager.service.FinancialGoalService.GoalView;
import java.util.List;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/users/{userId}/goals")
@RequiredArgsConstructor
public class FinancialGoalController {
  private final FinancialGoalService service;

  @GetMapping
  public List<GoalView> list(@PathVariable Long userId) {
    return service.list(userId);
  }

  @PostMapping
  @ResponseStatus(HttpStatus.CREATED)
  public GoalView create(@PathVariable Long userId, @RequestBody GoalRequest request) {
    return service.create(userId, request);
  }

  @PutMapping("/{id}")
  public GoalView update(
      @PathVariable Long userId, @PathVariable Long id, @RequestBody GoalRequest request) {
    return service.update(userId, id, request);
  }

  @DeleteMapping("/{id}")
  @ResponseStatus(HttpStatus.NO_CONTENT)
  public void delete(@PathVariable Long userId, @PathVariable Long id) {
    service.delete(userId, id);
  }
}
