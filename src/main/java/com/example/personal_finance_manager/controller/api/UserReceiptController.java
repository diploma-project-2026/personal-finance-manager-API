package com.example.personal_finance_manager.controller.api;

import com.example.personal_finance_manager.service.ReceiptService.UploadInitData;
import com.example.personal_finance_manager.service.ReceiptWorkflowService;
import com.example.personal_finance_manager.service.ReceiptWorkflowService.ConfirmRequest;
import com.example.personal_finance_manager.service.ReceiptWorkflowService.ReceiptView;
import java.util.List;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/users/{userId}/receipts")
@RequiredArgsConstructor
public class UserReceiptController {

  private final ReceiptWorkflowService workflow;

  @PostMapping("/upload-init")
  @ResponseStatus(HttpStatus.CREATED)
  public UploadInitData initializeUpload(@PathVariable Long userId) {
    return workflow.initializeUpload(userId);
  }

  @PostMapping("/{receiptId}/upload-complete")
  public ReceiptView completeUpload(
      @PathVariable Long userId,
      @PathVariable Long receiptId,
      @RequestBody CompleteUploadRequest request) {
    return workflow.completeUpload(userId, receiptId, request.publicId());
  }

  public record CompleteUploadRequest(String publicId) {}

  @GetMapping
  public List<ReceiptView> list(@PathVariable Long userId) {
    return workflow.list(userId);
  }

  @GetMapping("/{receiptId}")
  public ReceiptView get(@PathVariable Long userId, @PathVariable Long receiptId) {
    return workflow.get(userId, receiptId);
  }

  @PostMapping("/{receiptId}/confirm")
  public ReceiptView confirm(
      @PathVariable Long userId,
      @PathVariable Long receiptId,
      @RequestBody ConfirmRequest request) {
    return workflow.confirm(userId, receiptId, request);
  }
}
