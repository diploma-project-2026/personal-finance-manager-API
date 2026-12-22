package com.example.personal_finance_manager.service;

import com.cloudinary.Cloudinary;
import com.cloudinary.utils.ObjectUtils;
import com.example.personal_finance_manager.entity.LineItem;
import com.example.personal_finance_manager.entity.Receipt;
import com.example.personal_finance_manager.entity.Transaction;
import com.example.personal_finance_manager.enums.ReceiptStatus;
import com.example.personal_finance_manager.enums.TransactionType;
import com.example.personal_finance_manager.repository.LineItemRepository;
import com.example.personal_finance_manager.repository.ReceiptRepository;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Set;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

@Service
@RequiredArgsConstructor
public class ReceiptWorkflowService {

  private static final long MAX_IMAGE_SIZE = 8L * 1024 * 1024;

  private static final Set<String> IMAGE_TYPES =
          Set.of("jpg", "jpeg", "png", "webp");

  private final ReceiptRepository receipts;
  private final LineItemRepository items;
  private final ReceiptService receiptService;
  private final TransactionService transactions;
  private final Cloudinary cloudinary;

  @Transactional
  public ReceiptService.UploadInitData initializeUpload(Long userId) {

    return receiptService.initializeUpload(userId);
  }

  @Transactional
  public ReceiptView completeUpload(
          Long userId,
          Long receiptId,
          String publicId) {

    var receipt =
            receipts
                    .lockOwnedReceipt(receiptId, userId)
                    .orElseThrow(
                            () ->
                                    new ResponseStatusException(
                                            HttpStatus.NOT_FOUND,
                                            "Receipt not found"));

    if (receipt.getStatus() != ReceiptStatus.PENDING_UPLOAD) {

      throw new ResponseStatusException(
              HttpStatus.CONFLICT,
              "Receipt is not waiting for upload");
    }

    if (publicId == null || !publicId.equals(receipt.getImagePath())) {

      throw new ResponseStatusException(
              HttpStatus.BAD_REQUEST,
              "Invalid Cloudinary public id");
    }

    Map<?, ?> uploaded;

    try {

      uploaded =
              cloudinary
                      .api()
                      .resource(
                              publicId,
                              ObjectUtils.asMap(
                                      "resource_type", "image",
                                      "type", "upload"));

    } catch (Exception e) {

      throw new ResponseStatusException(
              HttpStatus.BAD_GATEWAY,
              "Cannot verify receipt image in storage");
    }

    if (uploaded == null
            || !publicId.equals(uploaded.get("public_id"))
            || !(uploaded.get("secure_url") instanceof String url)
            || !url.startsWith("https://res.cloudinary.com/")
            || url.length() > 500) {

      throw new ResponseStatusException(
              HttpStatus.BAD_GATEWAY,
              "Storage returned an invalid image");
    }

    if (!(uploaded.get("bytes") instanceof Number bytes)
            || bytes.longValue() <= 0
            || bytes.longValue() > MAX_IMAGE_SIZE
            || !(uploaded.get("format") instanceof String format)
            || !IMAGE_TYPES.contains(format)) {

      throw new ResponseStatusException(
              HttpStatus.BAD_REQUEST,
              "Choose a JPG, PNG or WebP under 8 MB");
    }

    return view(
            receiptService.completeUpload(
                    receiptId,
                    publicId,
                    url));
  }

  @Transactional(readOnly = true)
  public List<ReceiptView> list(Long userId) {

    return receipts
            .findByUserIdOrderByCreatedAtDesc(userId)
            .stream()
            .map(this::view)
            .toList();
  }

  @Transactional(readOnly = true)
  public ReceiptView get(Long userId, Long receiptId) {

    return view(
            receipts
                    .findByIdAndUserId(receiptId, userId)
                    .orElseThrow(
                            () ->
                                    new ResponseStatusException(
                                            HttpStatus.NOT_FOUND,
                                            "Receipt not found")));
  }

  @Transactional
  public ReceiptView confirm(
          Long userId,
          Long receiptId,
          ConfirmRequest request) {

    var receipt =
            receipts
                    .lockOwnedReceipt(receiptId, userId)
                    .orElseThrow(
                            () ->
                                    new ResponseStatusException(
                                            HttpStatus.NOT_FOUND,
                                            "Receipt not found"));

    if (receipt.getStatus() != ReceiptStatus.DONE) {

      throw new ResponseStatusException(
              HttpStatus.CONFLICT,
              "Receipt is not ready");
    }

    if (receipt.getTransaction() != null) {
      return view(receipt);
    }

    // Validate merchant.

    if (request.merchant() == null
            || request.merchant().isBlank()
            || request.merchant().length() > 255) {

      throw new ResponseStatusException(
              HttpStatus.BAD_REQUEST,
              "Merchant is required (max 255 characters)");
    }

    // Validate transaction amount.

    if (request.amount() == null
            || request.amount().signum() <= 0
            || request.amount().compareTo(
            new BigDecimal("99999999999999999.99"))
            > 0
            || request.amount().stripTrailingZeros().scale() > 2) {

      throw new ResponseStatusException(
              HttpStatus.BAD_REQUEST,
              "Invalid receipt amount");
    }

    // Validate all edited line items before saving anything.

    var requestedItems = request.items();

    var editedItems =
            requestedItems == null
                    ? List.<ItemView>of()
                    : requestedItems;

    if (editedItems.size() > 200) {

      throw new ResponseStatusException(
              HttpStatus.BAD_REQUEST,
              "Too many line items");
    }

    for (var item : editedItems) {

      if (item == null
              || item.name() == null
              || item.name().isBlank()
              || item.name().length() > 255
              || item.quantity() == null
              || item.quantity().signum() <= 0
              || item.quantity().compareTo(
              new BigDecimal("99999999.99"))
              > 0
              || item.quantity().stripTrailingZeros().scale() > 2
              || item.price() == null
              || item.price().signum() < 0
              || item.price().stripTrailingZeros().scale() > 2
              || item.price()
              .multiply(item.quantity())
              .compareTo(
                      new BigDecimal("99999999999999999.99"))
              > 0) {

        throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST,
                "Invalid receipt line item");
      }
    }

    // The MVP supports confirmed transactions in EUR only.

    Transaction transaction =
            request.categoryId() == null
                    ? transactions.create(
                    userId,
                    request.amount(),
                    "EUR",
                    request.date(),
                    request.merchant().strip())
                    : transactions.create(
                    userId,
                    request.amount(),
                    "EUR",
                    request.date(),
                    request.merchant().strip(),
                    TransactionType.EXPENSE,
                    request.categoryId(),
                    null);

    // Replace recognized line items with user-confirmed items.

    items.deleteAll(
            items.findByReceiptIdOrderById(receiptId));

    for (var item : editedItems) {

      items.save(
              LineItem.builder()
                      .receipt(receipt)
                      .name(item.name().strip())
                      .quantity(item.quantity())
                      .unitPrice(item.price())
                      .totalAmount(
                              item.price()
                                      .multiply(item.quantity())
                                      .setScale(2, RoundingMode.HALF_UP))
                      .build());
    }

    receipt.setTransaction(transaction);

    return view(receipts.save(receipt));
  }

  private ReceiptView view(Receipt receipt) {

    boolean pending =
            receipt.getStatus() == ReceiptStatus.PENDING_UPLOAD;

    var lines =
            items.findByReceiptIdOrderById(receipt.getId())
                    .stream()
                    .map(
                            item ->
                                    new ItemView(
                                            item.getName(),
                                            item.getQuantity(),
                                            item.getUnitPrice(),
                                            item.getTotalAmount()))
                    .toList();

    // Prefer original recognized currency.
    // The foreign key is used as a fallback for older receipts.

    String currency = receipt.getRecognizedCurrencyRaw();

    if (currency == null && receipt.getRecognizedCurrency() != null) {

      currency =
              receipt.getRecognizedCurrency().getCode();
    }

    return new ReceiptView(
            receipt.getId().toString(),

            receipt.getTransaction() == null
                    ? null
                    : receipt.getTransaction().getId().toString(),

            "Receipt #" + receipt.getId(),

            pending ? "" : receipt.getImagePath(),

            receipt.getStatus(),

            receipt.getRecognizedMerchant(),

            receipt.getRecognizedDate(),

            receipt.getRecognizedTotal(),

            currency,

            receipt.getTransaction() == null
                    || receipt.getTransaction().getCategory() == null
                    ? "uncategorized"
                    : receipt.getTransaction().getCategory().getId().toString(),

            lines);
  }

  public record ItemView(
          String name,
          BigDecimal quantity,
          BigDecimal price,
          BigDecimal totalAmount) {

    // Backward-compatible constructor.

    public ItemView(
            String name,
            BigDecimal quantity,
            BigDecimal price) {

      this(name, quantity, price, null);
    }
  }

  public record ConfirmRequest(
          String merchant,
          LocalDate date,
          BigDecimal amount,
          List<ItemView> items,
          Long categoryId) {

    public ConfirmRequest(
            String merchant,
            LocalDate date,
            BigDecimal amount,
            List<ItemView> items) {

      this(
              merchant,
              date,
              amount,
              items,
              null);
    }

    public ConfirmRequest {

      items =
              items == null
                      ? null
                      : new ArrayList<>(items);
    }

    @Override
    public List<ItemView> items() {

      return items == null
              ? null
              : new ArrayList<>(items);
    }
  }

  public record ReceiptView(
          String id,
          String transactionId,
          String fileName,
          String image,
          ReceiptStatus status,
          String merchant,
          LocalDate date,
          BigDecimal amount,
          String currencyCode,
          String categoryId,
          List<ItemView> items) {

    public ReceiptView {

      items =
              items == null
                      ? null
                      : new ArrayList<>(items);
    }

    @Override
    public List<ItemView> items() {

      return items == null
              ? null
              : new ArrayList<>(items);
    }
  }
}