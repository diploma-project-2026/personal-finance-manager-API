package com.example.personal_finance_manager.controller.api;

import com.example.personal_finance_manager.service.BudgetService;
import com.example.personal_finance_manager.service.BudgetService.BudgetRequest;
import com.example.personal_finance_manager.service.BudgetService.BudgetView;
import java.util.List;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/users/{userId}/budgets")
@RequiredArgsConstructor
public class BudgetController {
  private final BudgetService service;

  @GetMapping
  public List<BudgetView> list(@PathVariable Long userId) {
    return service.list(userId);
  }

  @PostMapping
  @ResponseStatus(HttpStatus.CREATED)
  public BudgetView create(@PathVariable Long userId, @RequestBody BudgetRequest request) {
    return service.create(userId, request);
  }

  @PutMapping("/{id}")
  public BudgetView update(
      @PathVariable Long userId, @PathVariable Long id, @RequestBody BudgetRequest request) {
    return service.update(userId, id, request);
  }

  @DeleteMapping("/{id}")
  @ResponseStatus(HttpStatus.NO_CONTENT)
  public void delete(@PathVariable Long userId, @PathVariable Long id) {
    service.delete(userId, id);
  }
}
