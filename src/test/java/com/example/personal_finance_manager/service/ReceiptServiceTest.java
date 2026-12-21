package com.example.personal_finance_manager.service;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import com.cloudinary.Cloudinary;
import com.example.personal_finance_manager.entity.Receipt;
import com.example.personal_finance_manager.entity.User;
import com.example.personal_finance_manager.enums.ReceiptStatus;
import com.example.personal_finance_manager.repository.ReceiptRepository;
import com.example.personal_finance_manager.repository.UserRepository;
import java.util.Map;
import java.util.Optional;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.NullAndEmptySource;
import org.junit.jupiter.params.provider.NullSource;
import org.junit.jupiter.params.provider.ValueSource;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.test.util.ReflectionTestUtils;

@ExtendWith(MockitoExtension.class)
class ReceiptServiceTest {

  private static final long USER_ID = 7L;
  private static final long RECEIPT_ID = 12L;
  private static final String PUBLIC_ID = "receipts/7/example";
  private static final String SECURE_URL =
      "https://res.cloudinary.com/test-cloud/image/upload/example.png";
  private final User user = User.builder().id(USER_ID).build();

  @Mock private ReceiptRepository receiptRepository;
  @Mock private UserRepository userRepository;
  @Mock private Cloudinary cloudinary;
  @InjectMocks private ReceiptService service;

  @BeforeEach
  void configureFakeCloudinaryValues() {
    ReflectionTestUtils.setField(service, "cloudName", "test-cloud");
    ReflectionTestUtils.setField(service, "apiKey", "not-a-real-key");
    ReflectionTestUtils.setField(service, "apiSecret", "not-a-real-secret");
  }

  @Test
  void initializeUploadSavesPendingReceiptAndReturnsSignedParameters() {
    when(userRepository.findById(USER_ID)).thenReturn(Optional.of(user));
    when(cloudinary.apiSignRequest(anyMap(), eq("not-a-real-secret"), eq(2)))
        .thenReturn("test-signature");
    when(receiptRepository.save(any(Receipt.class)))
        .thenAnswer(
            i -> {
              Receipt receipt = i.getArgument(0);
              receipt.setId(RECEIPT_ID);
              return receipt;
            });

    var result = service.initializeUpload(USER_ID);

    assertEquals(RECEIPT_ID, result.receiptId());
    assertEquals("PENDING_UPLOAD", result.status());
    assertEquals("https://api.cloudinary.com/v1_1/test-cloud/image/upload", result.uploadUrl());
    assertEquals("test-cloud", result.cloudName());
    assertEquals("not-a-real-key", result.apiKey());
    assertTrue(result.timestamp() > 0);
    assertTrue(result.publicId().startsWith("receipts/7/"));
    assertEquals("test-signature", result.signature());
    verify(cloudinary)
        .apiSignRequest(
            eq(
                Map.of(
                    "timestamp",
                    result.timestamp(),
                    "public_id",
                    result.publicId(),
                    "overwrite",
                    "false")),
            eq("not-a-real-secret"),
            eq(2));
    verify(receiptRepository)
        .save(
            argThat(
                r ->
                    r.getUser() == user
                        && r.getStatus() == ReceiptStatus.PENDING_UPLOAD
                        && result.publicId().equals(r.getImagePath())));
  }

  @Test
  void initializeUploadRejectsMissingUser() {
    when(userRepository.findById(USER_ID)).thenReturn(Optional.empty());

    assertThrows(IllegalArgumentException.class, () -> service.initializeUpload(USER_ID));

    verifyNoInteractions(cloudinary, receiptRepository);
  }

  @Test
  void completeUploadChangesPendingReceiptToUploaded() {
    Receipt receipt = existingReceipt(ReceiptStatus.PENDING_UPLOAD);
    when(receiptRepository.save(receipt)).thenReturn(receipt);

    assertSame(receipt, service.completeUpload(RECEIPT_ID, PUBLIC_ID, SECURE_URL));

    assertEquals(ReceiptStatus.UPLOADED, receipt.getStatus());
    assertEquals(SECURE_URL, receipt.getImagePath());
    verify(receiptRepository).save(receipt);
  }

  @Test
  void completeUploadRejectsUnknownReceipt() {
    when(receiptRepository.findById(RECEIPT_ID)).thenReturn(Optional.empty());

    assertThrows(
        IllegalArgumentException.class,
        () -> service.completeUpload(RECEIPT_ID, PUBLIC_ID, SECURE_URL));

    verify(receiptRepository, never()).save(any());
  }

  @Test
  void completeUploadRejectsReceiptNotWaitingForUpload() {
    Receipt receipt = existingReceipt(ReceiptStatus.UPLOADED);

    assertThrows(
        IllegalStateException.class,
        () -> service.completeUpload(RECEIPT_ID, PUBLIC_ID, SECURE_URL));

    assertEquals(ReceiptStatus.UPLOADED, receipt.getStatus());
    verify(receiptRepository, never()).save(any());
  }

  @ParameterizedTest
  @NullSource
  @ValueSource(strings = {"receipts/7/different"})
  void completeUploadRejectsMissingOrWrongPublicId(String publicId) {
    Receipt receipt = existingReceipt(ReceiptStatus.PENDING_UPLOAD);

    assertThrows(
        IllegalArgumentException.class,
        () -> service.completeUpload(RECEIPT_ID, publicId, SECURE_URL));

    assertEquals(PUBLIC_ID, receipt.getImagePath());
    assertEquals(ReceiptStatus.PENDING_UPLOAD, receipt.getStatus());
    verify(receiptRepository, never()).save(any());
  }

  @ParameterizedTest
  @NullAndEmptySource
  @ValueSource(
      strings = {
        " ",
        "http://res.cloudinary.com/test-cloud/image.png",
        "https://res.cloudinary.com/other-cloud/image.png"
      })
  void completeUploadRejectsMissingOrUntrustedUrl(String url) {
    Receipt receipt = existingReceipt(ReceiptStatus.PENDING_UPLOAD);

    assertThrows(
        IllegalArgumentException.class, () -> service.completeUpload(RECEIPT_ID, PUBLIC_ID, url));

    assertEquals(PUBLIC_ID, receipt.getImagePath());
    assertEquals(ReceiptStatus.PENDING_UPLOAD, receipt.getStatus());
    verify(receiptRepository, never()).save(any());
  }

  private Receipt existingReceipt(ReceiptStatus status) {
    Receipt receipt =
        Receipt.builder().id(RECEIPT_ID).user(user).imagePath(PUBLIC_ID).status(status).build();
    when(receiptRepository.findById(RECEIPT_ID)).thenReturn(Optional.of(receipt));
    return receipt;
  }
}
