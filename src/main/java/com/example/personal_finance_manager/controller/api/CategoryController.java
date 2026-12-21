package com.example.personal_finance_manager.controller.api;

import com.example.personal_finance_manager.entity.Category;
import com.example.personal_finance_manager.enums.TransactionType;
import com.example.personal_finance_manager.service.CategoryService;
import java.util.List;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/users/{userId}/categories")
@RequiredArgsConstructor
public class CategoryController {
  private final CategoryService categories;

  public record CategoryRequest(String name, TransactionType type) {}

  public record CategoryResponse(Long id, String name, TransactionType type, boolean active) {}

  private CategoryResponse response(Category c) {
    return new CategoryResponse(c.getId(), c.getName(), c.getType(), c.isActive());
  }

  @GetMapping
  public List<CategoryResponse> list(@PathVariable Long userId) {
    return categories.getAll(userId).stream().map(this::response).toList();
  }

  @PostMapping
  @ResponseStatus(HttpStatus.CREATED)
  public CategoryResponse create(@PathVariable Long userId, @RequestBody CategoryRequest request) {
    return response(categories.create(userId, request.name(), request.type()));
  }

  @DeleteMapping("/{categoryId}")
  @ResponseStatus(HttpStatus.NO_CONTENT)
  public void delete(@PathVariable Long userId, @PathVariable Long categoryId) {
    categories.delete(userId, categoryId);
  }
}
