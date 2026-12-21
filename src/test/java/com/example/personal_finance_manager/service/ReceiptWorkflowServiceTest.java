package com.example.personal_finance_manager.service;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import com.cloudinary.Cloudinary;
import com.example.personal_finance_manager.entity.Receipt;
import com.example.personal_finance_manager.entity.Transaction;
import com.example.personal_finance_manager.enums.ReceiptStatus;
import com.example.personal_finance_manager.repository.LineItemRepository;
import com.example.personal_finance_manager.repository.ReceiptRepository;
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;
import java.util.Optional;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

@ExtendWith(MockitoExtension.class)
class ReceiptWorkflowServiceTest {

  @Mock ReceiptRepository receipts;
  @Mock LineItemRepository items;
  @Mock ReceiptService receiptService;
  @Mock TransactionService transactions;
  @Mock Cloudinary cloudinary;
  private ReceiptWorkflowService service;

  @BeforeEach
  void setUp() {
    service = new ReceiptWorkflowService(receipts, items, receiptService, transactions, cloudinary);
  }

  private ReceiptWorkflowService.ConfirmRequest confirmation() {
    return new ReceiptWorkflowService.ConfirmRequest(
        "Shop", LocalDate.of(2026, 12, 21), new BigDecimal("10.50"), List.of());
  }

  @Test
  void otherUsersReceiptIsNotReturned() {
    when(receipts.findByIdAndUserId(12L, 7L)).thenReturn(Optional.empty());
    assertEquals(
        HttpStatus.NOT_FOUND,
        assertThrows(ResponseStatusException.class, () -> service.get(7L, 12L)).getStatusCode());
  }

  @Test
  void cannotConfirmReceiptOfAnotherUser() {
    when(receipts.lockOwnedReceipt(12L, 7L)).thenReturn(Optional.empty());
    assertEquals(
        HttpStatus.NOT_FOUND,
        assertThrows(ResponseStatusException.class, () -> service.confirm(7L, 12L, confirmation()))
            .getStatusCode());
    verifyNoInteractions(transactions);
  }

  @Test
  void cannotConfirmProcessingReceipt() {
    var receipt = Receipt.builder().id(12L).status(ReceiptStatus.PROCESSING).build();
    when(receipts.lockOwnedReceipt(12L, 7L)).thenReturn(Optional.of(receipt));
    assertEquals(
        HttpStatus.CONFLICT,
        assertThrows(ResponseStatusException.class, () -> service.confirm(7L, 12L, confirmation()))
            .getStatusCode());
    verifyNoInteractions(transactions);
  }

  @Test
  void duplicateConfirmationDoesNotCreateAnotherTransaction() {
    var receipt =
        Receipt.builder()
            .id(12L)
            .status(ReceiptStatus.DONE)
            .transaction(Transaction.builder().id(20L).build())
            .build();
    when(receipts.lockOwnedReceipt(12L, 7L)).thenReturn(Optional.of(receipt));
    assertEquals("20", service.confirm(7L, 12L, confirmation()).transactionId());
    verifyNoInteractions(transactions);
  }

  @Test
  void confirmationCreatesAndLinksTransaction() {
    var receipt = Receipt.builder().id(12L).status(ReceiptStatus.DONE).build();
    var request = confirmation();
    var transaction = Transaction.builder().id(20L).build();
    when(receipts.lockOwnedReceipt(12L, 7L)).thenReturn(Optional.of(receipt));
    when(transactions.create(7L, request.amount(), "EUR", request.date(), request.merchant()))
        .thenReturn(transaction);
    when(receipts.save(receipt)).thenReturn(receipt);
    assertEquals("20", service.confirm(7L, 12L, request).transactionId());
    assertSame(transaction, receipt.getTransaction());
  }

  @Test
  void cannotCompleteOtherUsersUpload() {
    when(receipts.lockOwnedReceipt(12L, 7L)).thenReturn(Optional.empty());
    assertEquals(
        HttpStatus.NOT_FOUND,
        assertThrows(
                ResponseStatusException.class,
                () -> service.completeUpload(7L, 12L, "receipts/8/example"))
            .getStatusCode());
    verifyNoInteractions(cloudinary, receiptService);
  }

  @Test
  void rejectsWrongPublicId() {
    var receipt =
        Receipt.builder()
            .id(12L)
            .status(ReceiptStatus.PENDING_UPLOAD)
            .imagePath("receipts/7/example")
            .build();
    when(receipts.lockOwnedReceipt(12L, 7L)).thenReturn(Optional.of(receipt));
    assertEquals(
        HttpStatus.BAD_REQUEST,
        assertThrows(
                ResponseStatusException.class,
                () -> service.completeUpload(7L, 12L, "receipts/7/different"))
            .getStatusCode());
    verifyNoInteractions(cloudinary, receiptService);
  }
}
