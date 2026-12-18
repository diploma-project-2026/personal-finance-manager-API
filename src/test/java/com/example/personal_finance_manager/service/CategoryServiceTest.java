package com.example.personal_finance_manager.service;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import com.example.personal_finance_manager.entity.Category;
import com.example.personal_finance_manager.entity.User;
import com.example.personal_finance_manager.enums.TransactionType;
import com.example.personal_finance_manager.repository.CategoryRepository;
import com.example.personal_finance_manager.repository.UserRepository;
import java.util.List;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.NullAndEmptySource;
import org.junit.jupiter.params.provider.ValueSource;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

@ExtendWith(MockitoExtension.class)
class CategoryServiceTest {

  private static final long USER_ID = 7L;
  private static final long CATEGORY_ID = 12L;
  private static final TransactionType EXPENSE = TransactionType.EXPENSE;
  private final User user = User.builder().id(USER_ID).build();

  @Mock private CategoryRepository categoryRepository;
  @Mock private UserRepository userRepository;
  @InjectMocks private CategoryService service;

  @Test
  void createsActiveCategoryWithTrimmedName() {
    when(userRepository.findById(USER_ID)).thenReturn(Optional.of(user));
    when(categoryRepository.save(any(Category.class))).thenAnswer(i -> i.getArgument(0));

    Category result = service.create(USER_ID, " Food ", EXPENSE);

    assertSame(user, result.getUser());
    assertEquals("Food", result.getName());
    assertEquals(EXPENSE, result.getType());
    assertTrue(result.isActive());
    verify(categoryRepository).existsByUserIdAndNameAndType(USER_ID, "Food", EXPENSE);
    verify(categoryRepository).save(result);
  }

  @ParameterizedTest
  @NullAndEmptySource
  @ValueSource(strings = {"   "})
  void rejectsMissingOrBlankName(String name) {
    var error =
        assertThrows(ResponseStatusException.class, () -> service.create(USER_ID, name, EXPENSE));
    assertEquals(HttpStatus.BAD_REQUEST, error.getStatusCode());
    verifyNoInteractions(userRepository, categoryRepository);
  }

  @Test
  void rejectsNameLongerThan100Characters() {
    var error =
        assertThrows(
            ResponseStatusException.class, () -> service.create(USER_ID, "x".repeat(101), EXPENSE));
    assertEquals(HttpStatus.BAD_REQUEST, error.getStatusCode());
    verifyNoInteractions(userRepository, categoryRepository);
  }

  @Test
  void rejectsMissingType() {
    var error =
        assertThrows(ResponseStatusException.class, () -> service.create(USER_ID, "Food", null));
    assertEquals(HttpStatus.BAD_REQUEST, error.getStatusCode());
    verifyNoInteractions(userRepository, categoryRepository);
  }

  @Test
  void rejectsMissingUser() {
    when(userRepository.findById(USER_ID)).thenReturn(Optional.empty());

    var error =
        assertThrows(ResponseStatusException.class, () -> service.create(USER_ID, "Food", EXPENSE));

    assertEquals(HttpStatus.NOT_FOUND, error.getStatusCode());
    verifyNoInteractions(categoryRepository);
  }

  @Test
  void rejectsDuplicateCategory() {
    when(userRepository.findById(USER_ID)).thenReturn(Optional.of(user));
    when(categoryRepository.existsByUserIdAndNameAndType(USER_ID, "Food", EXPENSE))
        .thenReturn(true);

    var error =
        assertThrows(ResponseStatusException.class, () -> service.create(USER_ID, "Food", EXPENSE));

    assertEquals(HttpStatus.CONFLICT, error.getStatusCode());
    verify(categoryRepository, never()).save(any());
  }

  @Test
  void listsOnlyCategoriesOfRequestedUser() {
    List<Category> categories = List.of(category());
    when(categoryRepository.findByUserIdOrderByNameAsc(USER_ID)).thenReturn(categories);

    assertEquals(categories, service.getAll(USER_ID));
    verify(categoryRepository).findByUserIdOrderByNameAsc(USER_ID);
  }

  @Test
  void retrievesCategoryByOwnerAndId() {
    Category category = existingCategory();

    assertSame(category, service.getById(USER_ID, CATEGORY_ID));
  }

  @Test
  void rejectsCategoryNotOwnedByUserOrMissing() {
    when(categoryRepository.findByIdAndUserId(CATEGORY_ID, USER_ID)).thenReturn(Optional.empty());

    var error =
        assertThrows(ResponseStatusException.class, () -> service.getById(USER_ID, CATEGORY_ID));

    assertEquals(HttpStatus.NOT_FOUND, error.getStatusCode());
  }

  @Test
  void updateChangesNameAndType() {
    Category category = existingCategory();
    when(categoryRepository.save(category)).thenReturn(category);

    assertSame(category, service.update(USER_ID, CATEGORY_ID, " Salary ", TransactionType.INCOME));

    assertEquals("Salary", category.getName());
    assertEquals(TransactionType.INCOME, category.getType());
    verify(categoryRepository)
        .existsByUserIdAndNameAndType(USER_ID, "Salary", TransactionType.INCOME);
  }

  @Test
  void updateWithSameNameAndTypeDoesNotCheckDuplicate() {
    Category category = existingCategory();
    when(categoryRepository.save(category)).thenReturn(category);

    assertSame(category, service.update(USER_ID, CATEGORY_ID, " Food ", EXPENSE));

    verify(categoryRepository, never()).existsByUserIdAndNameAndType(anyLong(), anyString(), any());
  }

  @Test
  void updateWithOnlyTypeChangedChecksDuplicate() {
    Category category = existingCategory();
    when(categoryRepository.save(category)).thenReturn(category);

    service.update(USER_ID, CATEGORY_ID, "Food", TransactionType.INCOME);

    assertEquals(TransactionType.INCOME, category.getType());
    verify(categoryRepository)
        .existsByUserIdAndNameAndType(USER_ID, "Food", TransactionType.INCOME);
  }

  @Test
  void rejectsDuplicateDuringUpdateWithoutChangingOriginal() {
    Category category = existingCategory();
    when(categoryRepository.existsByUserIdAndNameAndType(USER_ID, "Travel", EXPENSE))
        .thenReturn(true);

    var error =
        assertThrows(
            ResponseStatusException.class,
            () -> service.update(USER_ID, CATEGORY_ID, "Travel", EXPENSE));

    assertEquals(HttpStatus.CONFLICT, error.getStatusCode());
    assertEquals("Food", category.getName());
    verify(categoryRepository, never()).save(any());
  }

  @Test
  void deleteDeactivatesInsteadOfRemovingCategory() {
    Category category = existingCategory();

    service.delete(USER_ID, CATEGORY_ID);

    assertFalse(category.isActive());
    verify(categoryRepository).save(category);
    verify(categoryRepository, never()).delete(any(Category.class));
  }

  private Category category() {
    return Category.builder()
        .id(CATEGORY_ID)
        .user(user)
        .name("Food")
        .type(EXPENSE)
        .active(true)
        .build();
  }

  private Category existingCategory() {
    Category category = category();
    when(categoryRepository.findByIdAndUserId(CATEGORY_ID, USER_ID))
        .thenReturn(Optional.of(category));
    return category;
  }
}
