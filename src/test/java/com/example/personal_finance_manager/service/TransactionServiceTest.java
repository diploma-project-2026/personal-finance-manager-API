package com.example.personal_finance_manager.service;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import com.example.personal_finance_manager.entity.Category;
import com.example.personal_finance_manager.entity.Currency;
import com.example.personal_finance_manager.entity.Transaction;
import com.example.personal_finance_manager.entity.User;
import com.example.personal_finance_manager.enums.TransactionType;
import com.example.personal_finance_manager.repository.CategoryRepository;
import com.example.personal_finance_manager.repository.CurrencyRepository;
import com.example.personal_finance_manager.repository.TransactionRepository;
import com.example.personal_finance_manager.repository.UserRepository;
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.NullSource;
import org.junit.jupiter.params.provider.ValueSource;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

@ExtendWith(MockitoExtension.class)
class TransactionServiceTest {

  private static final long USER_ID = 7L;
  private static final long TRANSACTION_ID = 12L;
  private static final LocalDate DATE = LocalDate.of(2026, 12, 18);
  private static final BigDecimal AMOUNT = new BigDecimal("15.50");
  private final User user = User.builder().id(USER_ID).build();
  private final Currency currency = Currency.builder().code("EUR").name("Euro").build();

  @Mock private TransactionRepository transactionRepository;
  @Mock private UserRepository userRepository;
  @Mock private CurrencyRepository currencyRepository;
  @Mock private CategoryRepository categoryRepository;
  @InjectMocks private TransactionService service;

  @Test
  void createsIncomeWithOwnedCategoryAndNotes() {
    var category =
        Category.builder().id(5L).user(user).type(TransactionType.INCOME).active(true).build();
    when(categoryRepository.findByIdAndUserId(5L, USER_ID)).thenReturn(Optional.of(category));
    when(userRepository.findById(USER_ID)).thenReturn(Optional.of(user));
    when(currencyRepository.findById("EUR")).thenReturn(Optional.of(currency));
    when(transactionRepository.save(any(Transaction.class))).thenAnswer(i -> i.getArgument(0));
    Transaction result =
        service.create(
            USER_ID, AMOUNT, "EUR", DATE, "Salary", TransactionType.INCOME, 5L, "December");
    assertEquals(TransactionType.INCOME, result.getType());
    assertSame(category, result.getCategory());
    assertEquals("December", result.getNotes());
  }

  @Test
  void rejectsCategoryOfAnotherUser() {
    when(categoryRepository.findByIdAndUserId(5L, USER_ID)).thenReturn(Optional.empty());
    assertEquals(
        HttpStatus.NOT_FOUND,
        assertThrows(
                ResponseStatusException.class,
                () ->
                    service.create(
                        USER_ID, AMOUNT, "EUR", DATE, "Other", TransactionType.EXPENSE, 5L, null))
            .getStatusCode());
    verifyNoInteractions(transactionRepository);
  }

  @Test
  void rejectsMismatchedCategoryType() {
    var category =
        Category.builder().id(5L).user(user).type(TransactionType.INCOME).active(true).build();
    when(categoryRepository.findByIdAndUserId(5L, USER_ID)).thenReturn(Optional.of(category));
    assertEquals(
        HttpStatus.BAD_REQUEST,
        assertThrows(
                ResponseStatusException.class,
                () ->
                    service.create(
                        USER_ID, AMOUNT, "EUR", DATE, "Lunch", TransactionType.EXPENSE, 5L, null))
            .getStatusCode());
    verifyNoInteractions(transactionRepository);
  }

  @Test
  void rejectsArchivedCategoryForNewTransaction() {
    var category =
        Category.builder().id(5L).user(user).type(TransactionType.EXPENSE).active(false).build();
    when(categoryRepository.findByIdAndUserId(5L, USER_ID)).thenReturn(Optional.of(category));
    assertEquals(
        HttpStatus.BAD_REQUEST,
        assertThrows(
                ResponseStatusException.class,
                () ->
                    service.create(
                        USER_ID, AMOUNT, "EUR", DATE, "Lunch", TransactionType.EXPENSE, 5L, null))
            .getStatusCode());
    verifyNoInteractions(transactionRepository);
  }

  @Test
  void createsTransactionWithRequestedAmountAndOwner() {
    when(userRepository.findById(USER_ID)).thenReturn(Optional.of(user));
    when(currencyRepository.findById("EUR")).thenReturn(Optional.of(currency));
    when(transactionRepository.save(any(Transaction.class))).thenAnswer(i -> i.getArgument(0));

    Transaction result = service.create(USER_ID, AMOUNT, "EUR", DATE, "Lunch");

    assertSame(user, result.getUser());
    assertSame(currency, result.getCurrency());
    assertEquals(AMOUNT, result.getAmount());
    assertEquals(DATE, result.getTransactionDate());
    assertEquals("Lunch", result.getDescription());
    verify(transactionRepository).save(result);
  }

  @ParameterizedTest
  @NullSource
  @ValueSource(strings = {"0", "-1.00"})
  void rejectsNonPositiveOrMissingAmount(String amount) {
    BigDecimal value = amount == null ? null : new BigDecimal(amount);

    var error =
        assertThrows(
            ResponseStatusException.class,
            () -> service.create(USER_ID, value, "EUR", DATE, "Lunch"));

    assertEquals(HttpStatus.BAD_REQUEST, error.getStatusCode());
    verifyNoInteractions(userRepository, currencyRepository, transactionRepository);
  }

  @Test
  void rejectsMissingTransactionDate() {
    var error =
        assertThrows(
            ResponseStatusException.class,
            () -> service.create(USER_ID, AMOUNT, "EUR", null, "Lunch"));
    assertEquals(HttpStatus.BAD_REQUEST, error.getStatusCode());
    verifyNoInteractions(userRepository, currencyRepository, transactionRepository);
  }

  @Test
  void rejectsMissingUser() {
    when(userRepository.findById(USER_ID)).thenReturn(Optional.empty());

    var error =
        assertThrows(
            ResponseStatusException.class,
            () -> service.create(USER_ID, AMOUNT, "EUR", DATE, "Lunch"));

    assertEquals(HttpStatus.NOT_FOUND, error.getStatusCode());
    verifyNoInteractions(currencyRepository, transactionRepository);
  }

  @ParameterizedTest
  @NullSource
  @ValueSource(strings = {"", "  "})
  void rejectsMissingCurrencyCode(String code) {
    when(userRepository.findById(USER_ID)).thenReturn(Optional.of(user));

    var error =
        assertThrows(
            ResponseStatusException.class,
            () -> service.create(USER_ID, AMOUNT, code, DATE, "Lunch"));

    assertEquals(HttpStatus.BAD_REQUEST, error.getStatusCode());
    verifyNoInteractions(currencyRepository, transactionRepository);
  }

  @Test
  void rejectsUnknownCurrency() {
    when(userRepository.findById(USER_ID)).thenReturn(Optional.of(user));
    when(currencyRepository.findById("ZZZ")).thenReturn(Optional.empty());

    var error =
        assertThrows(
            ResponseStatusException.class,
            () -> service.create(USER_ID, AMOUNT, "ZZZ", DATE, "Lunch"));

    assertEquals(HttpStatus.NOT_FOUND, error.getStatusCode());
    verifyNoInteractions(transactionRepository);
  }

  @Test
  void returnsHistoryOfRequestedUser() {
    List<Transaction> history = List.of(transaction());
    when(transactionRepository.findByUserIdOrderByTransactionDateDesc(USER_ID)).thenReturn(history);

    assertEquals(history, service.getHistory(USER_ID));
  }

  @Test
  void returnsRecentTransactionsOfRequestedUser() {
    List<Transaction> recent = List.of(transaction());
    when(transactionRepository.findTop5ByUserIdOrderByTransactionDateDesc(USER_ID))
        .thenReturn(recent);

    assertEquals(recent, service.getRecent(USER_ID));
  }

  @Test
  void returnsTransactionForOwner() {
    Transaction transaction = existingTransaction();

    assertSame(transaction, service.getById(USER_ID, TRANSACTION_ID));
  }

  @Test
  void rejectsUnknownTransaction() {
    when(transactionRepository.findById(TRANSACTION_ID)).thenReturn(Optional.empty());

    var error =
        assertThrows(ResponseStatusException.class, () -> service.getById(USER_ID, TRANSACTION_ID));

    assertEquals(HttpStatus.NOT_FOUND, error.getStatusCode());
  }

  @Test
  void rejectsOtherUserTransaction() {
    existingTransaction();

    var error =
        assertThrows(ResponseStatusException.class, () -> service.getById(99L, TRANSACTION_ID));

    assertEquals(HttpStatus.NOT_FOUND, error.getStatusCode());
  }

  @Test
  void rejectsMissingOwnerId() {
    existingTransaction();

    var error =
        assertThrows(ResponseStatusException.class, () -> service.getById(null, TRANSACTION_ID));

    assertEquals(HttpStatus.NOT_FOUND, error.getStatusCode());
  }

  @Test
  void filtersByDate() {
    List<Transaction> matching = List.of(transaction());
    when(transactionRepository.findByUserIdAndTransactionDateOrderByTransactionDateDesc(
            USER_ID, DATE))
        .thenReturn(matching);

    assertEquals(matching, service.getByDate(USER_ID, DATE));
  }

  @Test
  void rejectsNullFilterDate() {
    var error = assertThrows(ResponseStatusException.class, () -> service.getByDate(USER_ID, null));
    assertEquals(HttpStatus.BAD_REQUEST, error.getStatusCode());
    verifyNoInteractions(transactionRepository);
  }

  @Test
  void filtersByInclusiveDateRangeIncludingSameDay() {
    List<Transaction> matching = List.of(transaction());
    when(transactionRepository.findByUserIdAndTransactionDateBetweenOrderByTransactionDateDesc(
            USER_ID, DATE, DATE))
        .thenReturn(matching);

    assertEquals(matching, service.getByDateRange(USER_ID, DATE, DATE));
  }

  @Test
  void rejectsMissingOrReversedDateRange() {
    assertEquals(
        HttpStatus.BAD_REQUEST,
        assertThrows(
                ResponseStatusException.class, () -> service.getByDateRange(USER_ID, null, DATE))
            .getStatusCode());
    assertEquals(
        HttpStatus.BAD_REQUEST,
        assertThrows(
                ResponseStatusException.class, () -> service.getByDateRange(USER_ID, DATE, null))
            .getStatusCode());
    assertEquals(
        HttpStatus.BAD_REQUEST,
        assertThrows(
                ResponseStatusException.class,
                () -> service.getByDateRange(USER_ID, DATE, DATE.minusDays(1)))
            .getStatusCode());
    verifyNoInteractions(transactionRepository);
  }

  @Test
  void updatesTransactionForOwner() {
    Transaction transaction = existingTransaction();
    BigDecimal newAmount = new BigDecimal("30.00");
    when(currencyRepository.findById("EUR")).thenReturn(Optional.of(currency));
    when(transactionRepository.save(transaction)).thenReturn(transaction);

    assertSame(
        transaction,
        service.update(TRANSACTION_ID, USER_ID, newAmount, "EUR", DATE.plusDays(1), "Dinner"));

    assertEquals(newAmount, transaction.getAmount());
    assertSame(user, transaction.getUser());
    assertSame(currency, transaction.getCurrency());
    assertEquals(DATE.plusDays(1), transaction.getTransactionDate());
    assertEquals("Dinner", transaction.getDescription());
    verify(transactionRepository).save(transaction);
  }

  @Test
  void rejectsUpdateForDifferentOwnerWithoutSaving() {
    Transaction transaction = existingTransaction();

    var error =
        assertThrows(
            ResponseStatusException.class,
            () -> service.update(TRANSACTION_ID, 99L, AMOUNT, "EUR", DATE, "Other"));

    assertEquals(HttpStatus.NOT_FOUND, error.getStatusCode());
    assertEquals("Lunch", transaction.getDescription());
    verify(transactionRepository, never()).save(any());
    verifyNoInteractions(currencyRepository);
  }

  @Test
  void deletesTransactionForOwner() {
    Transaction transaction = existingTransaction();

    service.delete(TRANSACTION_ID, USER_ID);

    verify(transactionRepository).delete(transaction);
  }

  @Test
  void rejectsDeleteForDifferentOwner() {
    existingTransaction();

    var error =
        assertThrows(ResponseStatusException.class, () -> service.delete(TRANSACTION_ID, 99L));

    assertEquals(HttpStatus.NOT_FOUND, error.getStatusCode());
    verify(transactionRepository, never()).delete(any(Transaction.class));
  }

  private Transaction transaction() {
    return Transaction.builder()
        .id(TRANSACTION_ID)
        .user(user)
        .currency(currency)
        .amount(AMOUNT)
        .transactionDate(DATE)
        .description("Lunch")
        .build();
  }

  private Transaction existingTransaction() {
    Transaction transaction = transaction();
    when(transactionRepository.findById(TRANSACTION_ID)).thenReturn(Optional.of(transaction));
    return transaction;
  }
}
