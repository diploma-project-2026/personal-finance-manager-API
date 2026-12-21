package com.example.personal_finance_manager.service;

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
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

@Service
@RequiredArgsConstructor
public class TransactionService {

  private final TransactionRepository transactionRepository;
  private final UserRepository userRepository;
  private final CurrencyRepository currencyRepository;
  private final CategoryRepository categoryRepository;

  // CREATE
  @Transactional
  public Transaction create(
      Long userId,
      BigDecimal amount,
      String currencyCode,
      LocalDate transactionDate,
      String description) {
    return create(
        userId,
        amount,
        currencyCode,
        transactionDate,
        description,
        TransactionType.EXPENSE,
        null,
        null);
  }

  @Transactional
  public Transaction create(
      Long userId,
      BigDecimal amount,
      String currencyCode,
      LocalDate transactionDate,
      String description,
      TransactionType type,
      Long categoryId,
      String notes) {

    validateTransaction(amount, transactionDate);
    validateText(description, notes);
    TransactionType resolvedType = type == null ? TransactionType.EXPENSE : type;
    Category category = resolveCategory(userId, categoryId, resolvedType, null);

    User user =
        userRepository
            .findById(userId)
            .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "User not found"));

    Currency currency = findCurrency(currencyCode);

    Transaction transaction =
        Transaction.builder()
            .user(user)
            .amount(amount)
            .currency(currency)
            .transactionDate(transactionDate)
            .description(description)
            .type(resolvedType)
            .category(category)
            .notes(notes)
            .build();

    return transactionRepository.save(transaction);
  }

  // GET ALL TRANSACTIONS
  @Transactional(readOnly = true)
  public List<Transaction> getHistory(Long userId) {
    return transactionRepository.findByUserIdOrderByTransactionDateDesc(userId);
  }

  // GET ONE TRANSACTION
  @Transactional(readOnly = true)
  public Transaction getById(Long userId, Long transactionId) {
    return findUserTransaction(userId, transactionId);
  }

  // GET 5 MOST RECENT TRANSACTIONS
  @Transactional(readOnly = true)
  public List<Transaction> getRecent(Long userId) {
    return transactionRepository.findTop5ByUserIdOrderByTransactionDateDesc(userId);
  }

  // GET TRANSACTIONS BY SPECIFIC DATE
  @Transactional(readOnly = true)
  public List<Transaction> getByDate(Long userId, LocalDate date) {

    if (date == null) {
      throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Date is required");
    }

    return transactionRepository.findByUserIdAndTransactionDateOrderByTransactionDateDesc(
        userId, date);
  }

  // GET TRANSACTIONS BY DATE RANGE
  @Transactional(readOnly = true)
  public List<Transaction> getByDateRange(Long userId, LocalDate from, LocalDate to) {

    if (from == null || to == null || from.isAfter(to)) {
      throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Invalid date range");
    }

    return transactionRepository.findByUserIdAndTransactionDateBetweenOrderByTransactionDateDesc(
        userId, from, to);
  }

  // UPDATE TRANSACTION
  @Transactional
  public Transaction update(
      Long transactionId,
      Long userId,
      BigDecimal amount,
      String currencyCode,
      LocalDate transactionDate,
      String description) {

    Transaction transaction = findUserTransaction(userId, transactionId);
    return applyUpdate(
        transaction,
        amount,
        currencyCode,
        transactionDate,
        description,
        transaction.getType(),
        transaction.getCategory(),
        transaction.getNotes());
  }

  @Transactional
  public Transaction update(
      Long transactionId,
      Long userId,
      BigDecimal amount,
      String currencyCode,
      LocalDate transactionDate,
      String description,
      TransactionType type,
      Long categoryId,
      String notes) {
    Transaction transaction = findUserTransaction(userId, transactionId);
    TransactionType resolvedType = type == null ? transaction.getType() : type;
    Category category =
        resolveCategory(userId, categoryId, resolvedType, transaction.getCategory());
    return applyUpdate(
        transaction,
        amount,
        currencyCode,
        transactionDate,
        description,
        resolvedType,
        category,
        notes);
  }

  private Transaction applyUpdate(
      Transaction transaction,
      BigDecimal amount,
      String currencyCode,
      LocalDate transactionDate,
      String description,
      TransactionType type,
      Category category,
      String notes) {
    validateTransaction(amount, transactionDate);
    validateText(description, notes);
    Currency currency = findCurrency(currencyCode);
    transaction.setAmount(amount);
    transaction.setCurrency(currency);
    transaction.setTransactionDate(transactionDate);
    transaction.setDescription(description);
    transaction.setType(type);
    transaction.setCategory(category);
    transaction.setNotes(notes);
    return transactionRepository.save(transaction);
  }

  private Category resolveCategory(
      Long userId, Long categoryId, TransactionType type, Category previous) {
    if (categoryId == null) {
      return null;
    }
    Category category =
        categoryRepository
            .findByIdAndUserId(categoryId, userId)
            .orElseThrow(
                () -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Category not found"));
    if (category.getType() != type
        || (!category.isActive() && (previous == null || !categoryId.equals(previous.getId())))) {
      throw new ResponseStatusException(
          HttpStatus.BAD_REQUEST, "Invalid category for this transaction");
    }
    return category;
  }

  private void validateText(String description, String notes) {
    if ((description != null && description.length() > 500)
        || (notes != null && notes.length() > 500)) {
      throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Description or notes too long");
    }
  }

  // DELETE TRANSACTION
  @Transactional
  public void delete(Long transactionId, Long userId) {
    Transaction transaction = findUserTransaction(userId, transactionId);
    transactionRepository.delete(transaction);
  }

  // FIND TRANSACTION BELONGING TO USER
  private Transaction findUserTransaction(Long userId, Long transactionId) {

    Transaction transaction =
        transactionRepository
            .findById(transactionId)
            .orElseThrow(
                () -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Transaction not found"));

    if (userId == null || !transaction.getUser().getId().equals(userId)) {
      throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Transaction not found");
    }

    return transaction;
  }

  // FIND CURRENCY
  private Currency findCurrency(String currencyCode) {

    if (currencyCode == null || currencyCode.isBlank()) {
      throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Currency code is required");
    }

    return currencyRepository
        .findById(currencyCode)
        .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Currency not found"));
  }

  // VALIDATE TRANSACTION DATA
  private void validateTransaction(BigDecimal amount, LocalDate transactionDate) {

    if (amount == null || amount.signum() <= 0) {
      throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Amount must be positive");
    }

    if (amount.stripTrailingZeros().scale() > 2
        || amount.compareTo(new BigDecimal("99999999999999999.99")) > 0) {
      throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Invalid amount precision");
    }
    if (transactionDate == null) {
      throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Transaction date is required");
    }
  }
}
